"""Live-server tests (skipped if the docker servers aren't running)."""
import pytest

from harness.config import load_config

from harness.game import classify, is_blocked, is_read_only, normalize

GOOD = {
    "26.1.2": ["time set day", "weather clear", "gamemode creative @s", "tp @s ~ ~1 ~",
               "give @s minecraft:diamond_sword[minecraft:unbreakable={}]", "effect give @s minecraft:speed 10 1",
               "gamerule spawn_mobs false", "time query day", "kill @e[type=minecraft:zombie,distance=..5]",
               "execute if entity @s[gamemode=survival] run say hi", "scoreboard objectives add test_obj dummy"],
    "1.20.4": ["time set day", "weather clear", "gamemode creative @s", "tp @s ~ ~1 ~",
               "give @s minecraft:diamond_sword{Unbreakable:1b}", "effect give @s minecraft:speed 10 1",
               "gamerule doMobSpawning false", "time query daytime", "kill @e[type=minecraft:zombie,distance=..5]",
               "execute if entity @s[gamemode=survival] run say hi", "scoreboard objectives add test_obj dummy"],
}
BAD = {
    "26.1.2": ["foobar", "give @s", "give @s diamond_sword{Unbreakable:1b}", "gamerule doMobSpawning false",
               "time query daytime", "effect give @s minecraft:speedy 10", "kill @e[distanc=5]", "weather sunny",
               "scoreboard objectives add x dummyy", "summon minecraft:zombiee", "give @s stone 0"],
    "1.20.4": ["foobar", "give @s", "give @s diamond_sword[unbreakable={}]", "gamerule spawn_mobs false",
               "effect give @s minecraft:speedy 10", "kill @e[distanc=5]", "weather sunny",
               "scoreboard objectives add x dummyy", "summon minecraft:zombiee", "give @s stone 0", "give @s minecraft:mace"],
}


def test_classify_offline():
    assert classify("Unknown or incomplete command, see below for errorfoobar<--[HERE]") == "parse_error"
    assert classify("Can't find element 'minecraft:speedy' of type 'minecraft:mob_effect'") == "parse_error"
    assert classify("No player was found") == "parsed"
    assert classify("Gave 1 [Stone] to Tester") == "parsed"


def test_helpers():
    assert normalize("/time set day") == "time set day"
    assert is_blocked("stop") and is_blocked("execute as @a run ban Tester") and not is_blocked("time set day")
    assert is_read_only("locate structure minecraft:mansion")
    assert is_read_only("execute if entity @e[type=zombie]")
    assert not is_read_only("execute if entity @s run kill @e")
    assert is_read_only("gamerule keepInventory") and not is_read_only("gamerule keepInventory true")
    assert not is_read_only("execute store result score @s x run data get entity @s Pos[0]")


@pytest.mark.server
def test_known_good_commands_parse(live_game):
    g = live_game
    g.reset()
    for c in GOOD.get(g.version, GOOD["26.1.2"]):  # 26.3 shares 26.1's syntax for these
        r = g.run_as_tester(c)
        assert r.status == "parsed", (c, r.output)
    g.reset()


@pytest.mark.server
def test_known_bad_commands_dont_parse(live_game):
    g = live_game
    for c in BAD.get(g.version, BAD["26.1.2"]):
        r = g.run_as_tester(c)
        assert r.status == "parse_error", (c, r.output)
    g.reset()


@pytest.mark.server
def test_reset_really_resets(live_game):
    g = live_game
    g.reset()
    assert g.clean_state_problems() == []
    clean = g.sentinel()
    rules = g.gamerule_names()
    keep = "keep_inventory" if "keep_inventory" in rules else "keepInventory"
    dirty = ["gamemode creative Tester", "give Tester minecraft:diamond 5", "effect give Tester minecraft:speed 100 1",
             "tp Tester ~5 ~3 ~5", f"gamerule {keep} true", "time set 13000", "weather rain",
             "summon minecraft:zombie ~2 ~ ~2", "summon minecraft:pig ~-2 ~ ~2", "setblock ~1 ~ ~1 minecraft:command_block",
             "scoreboard objectives add dirt dummy", "tag Tester add dirty", "team add dirtyteam", "xp add Tester 5 levels",
             "difficulty hard", "damage Tester 12", "effect give Tester minecraft:hunger 3 100"]
    for c in dirty:
        assert g.run_as_tester(c).status == "parsed", c
    g.install_datapack("agent_test", {"pack.mcmeta": '{"pack":{"pack_format":26,"description":"x"}}'})
    from harness.game import sentinel_diff
    dirty_s = g.sentinel()
    assert {"tester.playerGameType", "tester.Inventory", "gamerules", "difficulty", "objectives", "teams", "datapacks", "time"} <= sentinel_diff(clean, dirty_s)
    g.reset()
    assert g.clean_state_problems() == []
    after = g.sentinel()
    from harness.game import sentinel_diff
    assert sentinel_diff(clean, after) - {"time"} == set(), {k: (clean[k], after[k]) for k in sentinel_diff(clean, after)}
    a = g.area
    assert "minecraft:air" in g.cmd(f"execute if block {a.spot[0] + 1} {a.spot[1]} {a.spot[2] + 1} minecraft:air") or \
        "passed" in g.cmd(f"execute if block {a.spot[0] + 1} {a.spot[1]} {a.spot[2] + 1} minecraft:air").lower()


@pytest.mark.server
def test_reset_removes_objective_by_id_not_display_name(live_game):
    g = live_game
    g.reset_clean()
    disp = '"Zombie Kills"' if not g.is_new else "'Zombie Kills'"
    assert g.run_as_tester(f"scoreboard objectives add zk_id dummy {disp}").status == "parsed"
    assert g.run_as_tester("team add team_id \"Red Team\"").status == "parsed"
    assert g.run_as_tester("data modify storage leak:test value set value 5").status == "parsed"
    assert "zk_id" in g.scoreboard_ids()[0]
    g.reset()
    assert g.clean_state_problems() == []
    assert g.scoreboard_ids() == ([], [])
    assert g.storage_keys() == {}


@pytest.mark.server
def test_overreach_entities_by_uuid_d309(live_game):
    """d309: the reference kills Bessie; its diff must include entities.area, and a no-op answer's must not."""
    from harness.requests import load_split, run_setup
    from harness.execute import apply_answer
    from harness.game import sentinel_diff
    import time
    g = live_game
    if g.version not in load_config().get("phase0_versions", [g.version]):
        pytest.skip("Phase 0 request")
    req = next(r for r in load_split("dev") if r.id == "d309")
    g.reset_clean()
    run_setup(g, req.setup(g.version))
    before = g.sentinel()
    apply_answer(g, req.id, req.reference(g.version))
    time.sleep(0.5)
    assert "entities.area" in sentinel_diff(before, g.sentinel())
    g.reset_clean()
    run_setup(g, req.setup(g.version))
    before = g.sentinel()
    g.run_as_tester("give @s minecraft:diamond 7")  # touches only the inventory
    time.sleep(0.5)
    assert sentinel_diff(before, g.sentinel()) == {"tester.Inventory"}


@pytest.mark.server
def test_tester_dies_and_respawns_cleanly(live_game):
    """g10/g11 need a real death: death count, LastDeathLocation, respawn at the spawn point, clean reset after."""
    import time
    g = live_game
    g.reset_clean()
    g.cmd("scoreboard objectives add died deathCount")
    g.cmd("setblock -20 199 -192 minecraft:stone")
    g.cmd("tp Tester -20 200 -192")
    time.sleep(0.5)
    g.cmd("kill Tester")
    for _ in range(40):
        time.sleep(0.25)
        if "Tester" in g.cmd("list").split(":", 1)[1] and "20.0f" in g.cmd("data get entity Tester Health"):
            break
    assert "[died]: 1" in g.cmd("scoreboard players list Tester")
    if g.is_new:
        assert "pos: [I; -20, 200, -192]" in g.cmd("data get entity Tester LastDeathLocation")
    pos = g.cmd("data get entity Tester Pos")
    assert "-63.5d" in pos and "-191.5d" in pos, pos
    g.reset_clean()
    assert g.clean_state_problems() == []
