"""Request sets: loading, per-version resolution, placeholders, and checks.

Schema (dev/requests.yaml; gold keeps the request in gold/requests.yaml and the
reference/check in data/gold_checks.yaml):

  - id: d001
    tier: 1                      # 1 basics .. 5 multi-step
    request: "make it day"
    needs: commands              # commands | lookup | datapack | command_block
    expected_answer: commands    # commands | question | not_supported  (or {version: ...})
    kind: normal                 # normal | clarify | impossible | adversarial
    setup: [...]                 # console commands run after reset (or {version: [...]})
    reference: [...]             # commands run as Tester, or {commands: [...], datapack: {files: {...}}}
    check: [...]                 # [{cmd, expect | expect_not, as_tester, wait}]

Any of setup/reference/check/expected_answer may be a dict keyed by version.
Strings may use %PLACEHOLDERS% (see `placeholders`).
"""
import json
from functools import lru_cache
import re
import time
from dataclasses import dataclass, field

import yaml

from .catalog import load as load_catalog
from .config import ROOT, load_config

GOLD_REQUESTS = ROOT / "harness/data/gold/requests.yaml"
GOLD_CHECKS = ROOT / "harness/data/gold_checks.yaml"
DEV_REQUESTS = ROOT / "harness/data/dev/requests.yaml"
OVERRIDES = ROOT / "harness/data/review_overrides.yaml"  # written by `--apply-review`


@dataclass
class Request:
    id: str
    split: str
    tier: int
    request: str
    needs: str
    kind: str
    raw: dict = field(repr=False)

    def _per_version(self, key: str, version: str, default=None):
        v = self.raw.get(key, default)
        if isinstance(v, dict) and set(v) & set(load_config()["versions"]):
            return v.get(version, default)
        return v

    @property
    def source(self) -> str:
        return self.raw.get("source", self.split)

    @property
    def versions(self) -> list[str]:
        return self.raw.get("versions") or list(load_config()["versions"])

    def expected(self, version: str) -> str:
        return self._per_version("expected_answer", version, "commands") or "commands"

    def setup(self, version: str) -> list[str]:
        return [fill(c, version) for c in (self._per_version("setup", version, []) or [])]

    def reference(self, version: str) -> dict:
        r = self._per_version("reference", version, [])
        if isinstance(r, list):
            r = {"commands": r}
        out = {"commands": [fill(c, version) for c in r.get("commands", [])]}
        if r.get("datapack"):
            out["datapack"] = {"files": {fill(k, version): fill(v, version) for k, v in r["datapack"]["files"].items()}}
        return out

    def check(self, version: str) -> list[dict]:
        items = self._per_version("check", version, []) or []
        return [_fill_item(it, version) for it in items]


def _fill_item(it: dict, version: str) -> dict:
    out = {}
    for k, v in it.items():
        if isinstance(v, str):
            out[k] = fill(v, version)
        elif k == "any_of":
            out[k] = [_fill_item(x, version) for x in v]
        else:
            out[k] = v
    return out


@lru_cache(maxsize=8)
def _adv_count_function(version: str) -> str:
    """rd09 reference: count a player's (non-recipe) advancements into the `advancements` objective."""
    advs = [a for a in load_catalog(version).registries.get("advancement", []) if "recipes/" not in a]
    return "\n".join(["scoreboard players set @a advancements 0"] +
                     [f"scoreboard players add @a[advancements={{{a}=true}}] advancements 1" for a in advs])


@lru_cache(maxsize=8)
def placeholders(version: str) -> dict[str, str]:
    cfg = load_config()
    x, y, z = cfg["test_area"]["tester_spot"]
    dp = load_catalog(version).datapack
    singular = dp["function_folder"] == "function"
    mcmeta = dict(dp["pack_mcmeta_example"])
    mcmeta["pack"] = dict(mcmeta["pack"], description="reference pack")
    return {
        "X": str(x), "Y": str(y), "Z": str(z), "FY": str(cfg["test_area"]["floor_y"]),
        "FN": dp["function_folder"], "PACK_MCMETA": json.dumps(mcmeta),
        "BLOCKTAGS": "block" if singular else "blocks", "ITEMTAGS": "item" if singular else "items",
        "ENTITYTAGS": "entity_type" if singular else "entity_types",
        "FNTAGS": "function" if singular else "functions",
        "PRED": "predicate" if singular else "predicates", "ADV": "advancement" if singular else "advancements",
        "LOOT": "loot_table" if singular else "loot_tables", "RECIPE": "recipe" if singular else "recipes",
        # 26.3 dispatches loot conditions/functions on "type"; earlier versions on "condition"/"function"
        "COND": "type" if _v(version) >= (26, 3) else "condition",
        "FUNC": "type" if _v(version) >= (26, 3) else "function",
        # 26.3 loot entries/pools: "modifier" list (was "functions") and one "condition" (was a "conditions" list)
        "LOOTFNS": "modifier" if _v(version) >= (26, 3) else "functions",
        "ADV_COUNT_FUNCTION": _adv_count_function(version),
        # dp06 reference: player_killed_entity on a zombie (26.3: one condition, component-style entity predicate)
        "KILL_ZOMBIE_ADV": json.dumps({"criteria": {"kill": {"trigger": "minecraft:player_killed_entity", "conditions": {
            "entity": {"type": "minecraft:entity_properties", "entity": "this", "predicate": {"minecraft:entity_type": "minecraft:zombie"}}
            if _v(version) >= (26, 3) else [{"condition": "minecraft:entity_properties", "entity": "this",
                                             "predicate": {"type": "minecraft:zombie"}}]}}},
            "rewards": {"function": "zk:reward"}}),
        # dpd08 reference: location trigger, standing on a gold block
        "GOLD_FLOOR_ADV": json.dumps({"parent": "minecraft:story/root", "criteria": {"on_gold": {"trigger": "minecraft:location", "conditions": {
            "player": {"type": "minecraft:entity_properties", "entity": "this",
                       "predicate": {"minecraft:stepping_on": {"block": {"blocks": "minecraft:gold_block"}}}}
            if _v(version) >= (26, 3) else [{"condition": "minecraft:entity_properties", "entity": "this",
                                             "predicate": {"stepping_on": {"block": {"blocks": "minecraft:gold_block"}}}}]}}}}),
    }


def _v(version: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", version))


def fill(s: str, version: str) -> str:
    ph = placeholders(version)
    return re.sub(r"%([A-Z_]+)%", lambda m: ph.get(m.group(1), m.group(0)), s)


def _mk(raw: dict, split: str) -> Request:
    return Request(raw["id"], split, int(raw["tier"]), raw["request"], raw.get("needs", "commands"),
                   raw.get("kind", "normal"), raw)


def _apply_overrides(reqs: list[Request]) -> list[Request]:
    ov = yaml.safe_load(OVERRIDES.read_text()) if OVERRIDES.exists() else {}
    out = []
    for r in reqs:
        o = ov.get(r.id)
        if o and o.get("dropped"):
            continue
        if o:
            raw = {**r.raw, **o}
            r = _mk(raw, r.split)
        out.append(r)
    return out


PHASE1 = ROOT / "harness/data/phase1"
PHASE1_VERSIONS = ["26.3", "26.1.2"]


def load_phase1(split: str) -> list[Request]:
    """Phase 1 requests: harness/data/phase1/<split>/*.yaml; the test split also holds Theo's 12 gold
    (his file unchanged; 26.3 checks default to the 26.1.2 ones unless phase1/gold_263.yaml overrides)."""
    out = []
    for f in sorted((PHASE1 / split).glob("*.yaml")):
        for raw in yaml.safe_load(f.read_text()) or []:
            raw = {"tier": 0, "versions": PHASE1_VERSIONS, **raw}
            out.append(_mk(raw, f"p1{split}"))
    if split == "test":
        over = yaml.safe_load((PHASE1 / "gold_263.yaml").read_text()) if (PHASE1 / "gold_263.yaml").exists() else {}
        for g in load_split("gold"):
            raw = dict(g.raw)
            for key in ("setup", "reference", "check", "expected_answer"):
                v = raw.get(key)
                if isinstance(v, dict) and set(v) & set(load_config()["versions"]):
                    raw[key] = {**v, "26.3": over.get(g.id, {}).get(key, v.get("26.1.2"))}
                elif g.id in over and key in over[g.id]:
                    raw[key] = {"26.1.2": v, "26.3": over[g.id][key]}
            raw.update(source="gold", versions=PHASE1_VERSIONS, tier=g.tier)
            out.append(_mk(raw, "p1test"))
    ids = [r.id for r in out]
    assert len(ids) == len(set(ids)), "duplicate request ids"
    return out


def load_phase1b() -> list[Request]:
    """Phase 1b test split: harness/data/phase1b/test/*.yaml, Minecraft 26.3 only."""
    out = []
    for f in sorted((ROOT / "harness/data/phase1b/test").glob("*.yaml")):
        for raw in yaml.safe_load(f.read_text()) or []:
            out.append(_mk({"tier": 0, "versions": ["26.3"], **raw}, "p1btest"))
    ids = [r.id for r in out]
    assert len(ids) == len(set(ids)), "duplicate request ids"
    return out


def load_split(split: str) -> list[Request]:
    if split == "p1btest":
        return load_phase1b()
    if split in ("p1dev", "p1test"):
        return load_phase1(split[2:])
    return _apply_overrides(_load_split(split))


def _load_split(split: str) -> list[Request]:
    if split == "dev":
        return [_mk(r, "dev") for r in yaml.safe_load(DEV_REQUESTS.read_text())]
    if split.startswith("dev:"):  # a single drafting file, e.g. dev:tier2
        return [_mk(r, "dev") for r in yaml.safe_load((DEV_REQUESTS.parent / f"{split[4:]}.yaml").read_text())]
    if split == "gold":
        gold = yaml.safe_load(GOLD_REQUESTS.read_text())
        gold = gold.get("requests", gold) if isinstance(gold, dict) else gold
        checks = yaml.safe_load(GOLD_CHECKS.read_text()) if GOLD_CHECKS.exists() else {}
        out = []
        for g in gold:
            merged = dict(g)
            merged.update(checks.get(str(g["id"]), {}))  # reference/check/tier/... written by us
            merged["needs"] = _gold_needs(g)
            out.append(_mk(merged, "gold"))
        return out
    raise ValueError(split)


def _gold_needs(g: dict) -> str:
    needs = g.get("needs") or []
    needs = [needs] if isinstance(needs, str) else needs
    aliases = {"datapack": ["datapack", "data pack"], "command_block": ["command block", "command_block"],
               "lookup": ["lookup", "query"]}
    for n, words in aliases.items():
        if any(w in str(x).lower() for x in needs for w in words):
            return n
    return "commands"


def load_all() -> list[Request]:
    return load_split("dev") + (load_split("gold") if GOLD_REQUESTS.exists() else [])


# ---------------------------------------------------------------------- checks
def _check_item(game, it: dict) -> tuple[bool, list[dict]]:
    if it.get("wait"):
        time.sleep(float(it["wait"]))
    if "any_of" in it:
        logs, ok = [], False
        for sub in it["any_of"]:
            sub_ok, sub_log = _check_item(game, sub)
            logs += sub_log
            ok = ok or sub_ok
        return ok, logs
    if it.get("mark"):  # later `chat` items only see messages from here on
        game.chat_mark = time.time()
        return True, []
    if it.get("repeat") and "cmd" in it:  # run a driving command N times (e.g. roll a loot table)
        for _ in range(int(it["repeat"])):
            game.cmd(it["cmd"])
        return True, [{"cmd": f"{it['cmd']} (x{it['repeat']})", "output": "", "passed": True}]
    if it.get("sprint") and not it.get("changes") and not it.get("trend"):
        sprint(game, int(it["sprint"]))  # run the game forward N ticks as fast as the server can
    if "display_slot" in it:  # an objective is shown in this slot (sidebar / list / below_name)
        return _display_slot_check(game, it)
    if "bossbar" in it:  # some custom bossbar shown to Tester has a value in `range`
        return _bossbar_check(game, it)
    if it.get("changes") or it.get("trend"):  # the number/output moves over `sprint` ticks
        return _change_check(game, it)
    if it.get("rejoin"):  # Tester disconnects and comes back (join detection)
        game.cmd("kick Tester")
        _wait_online(game)
    if "chat" in it:  # a message/title/actionbar Tester received since the answer started
        lines = game.messages_since(getattr(game, "chat_mark", 0))
        pat = it["chat"]
        m = re.match(r"^(chat|title|subtitle|actionbar): (.*)$", pat)
        if m:  # kind matched exactly; the text may sit anywhere (captured text includes e.g. a colour name first)
            kind, rest = m.groups()
            ok = any(l.startswith(kind + ": ") and re.search(rest, l[len(kind) + 2:]) for l in lines)
        else:
            ok = any(re.search(pat, l) for l in lines)
        if it.get("chat_absent"):
            ok = not ok
        return ok, [{"cmd": f"(messages to Tester) /{it['chat']}/", "output": " | ".join(lines)[-300:], "passed": ok}]
    if "cmd" not in it:
        return True, []
    cmd = it["cmd"]
    out = game.cmd(f"execute as Tester at @s run {cmd}") if it.get("as_tester") else game.cmd(cmd)
    passed = True
    if "expect" in it and not re.search(it["expect"], out):
        passed = False
    if "expect_not" in it and re.search(it["expect_not"], out):
        passed = False
    if "range" in it:
        m = re.search(it.get("num", r"(-?\d+)"), out)
        lo, hi = it["range"]
        passed = passed and bool(m) and lo <= float(next(g for g in m.groups() if g is not None)) <= hi
    if "same_after" in it:  # the number must not change over `same_after` seconds (e.g. a stopped clock)
        time.sleep(float(it["same_after"]))
        out2 = game.cmd(cmd)
        n1, n2 = (re.search(it.get("num", r"(-?\d+)"), o) for o in (out, out2))
        passed = passed and bool(n1 and n2) and n1.groups() == n2.groups()
        out = f"{out} || after {it['same_after']}s: {out2}"
    if it.get("action"):  # a step that drives the world (e.g. kill Tester to test a death counter)
        passed = True
    return passed, [{"cmd": cmd, "output": out, "passed": passed}]


def _num(out: str, pattern: str | None) -> float | None:
    m = re.search(pattern or r"(-?\d+(?:\.\d+)?)", out)
    return float(next(g for g in m.groups() if g is not None)) if m else None


def _change_check(game, it: dict) -> tuple[bool, list[dict]]:
    """changes: N -> output differs after each of N sprints; trend: up|down -> number moves that way."""
    cmd = it["cmd"]
    run = (lambda: game.cmd(f"execute as Tester at @s run {cmd}")) if it.get("as_tester") else (lambda: game.cmd(cmd))
    outs = [run()]
    for _ in range(int(it.get("changes") or 1)):
        sprint(game, int(it.get("sprint", 20)))
        outs.append(run())
    if it.get("trend"):
        a, b = _num(outs[0], it.get("num")), _num(outs[-1], it.get("num"))
        ok = a is not None and b is not None and (b < a if it["trend"] == "down" else b > a)
    elif it.get("any_change"):  # moved at some point over the whole window (e.g. a once-a-second interpolation)
        ok = len(set(outs)) > 1 and "No entity" not in outs[0] and "Found no" not in outs[0]
    else:
        ok = all(x != y for x, y in zip(outs, outs[1:])) and "No entity" not in outs[0] and "Found no" not in outs[0]
    return ok, [{"cmd": cmd, "output": " -> ".join(o[:80] for o in outs), "passed": ok}]


def _display_slot_check(game, it: dict) -> tuple[bool, list[dict]]:
    """Reads the display slot from the saved scoreboard; optional score_range for Tester in that objective."""
    game.cmd("save-all flush")
    d = game._saved_nbt("data/minecraft/scoreboard.dat", "data/scoreboard.dat") or {}
    slots = {str(k): str(v) for k, v in (d.get("DisplaySlots") or {}).items()}
    want = it["display_slot"]
    obj = next((v for k, v in slots.items() if k == want or k.endswith(want) or
                (want == "sidebar" and k in ("slot_1", "1")) or (want == "list" and k in ("slot_0", "0"))
                or (want == "below_name" and k in ("slot_2", "2"))), None)
    ok, out = obj is not None, f"slots={slots}"
    if ok and "criteria" in it:  # the shown objective's criterion, e.g. playerKillCount
        crit = next((str(o.get("CriteriaName")) for o in d.get("Objectives", []) if str(o.get("Name")) == obj), "")
        ok = bool(re.search(it["criteria"], crit))
        out += f" | criteria={crit}"
    if ok and "any_score_range" in it:  # some score holder in the shown objective has a value in range
        lo, hi = it["any_score_range"]
        scores = [(str(p.get("Name")), int(p.get("Score") or 0)) for p in d.get("PlayerScores", []) if str(p.get("Objective")) == obj]
        ok = any(lo <= v <= hi for _, v in scores)
        out += f" | scores={scores[:6]}"
    if ok and "score_range" in it:
        o = game.cmd(f"scoreboard players get Tester {obj}")
        v = _num(o, r"has (-?\d+)")
        lo, hi = it["score_range"]
        ok = v is not None and lo <= v <= hi
        out += f" | {o}"
    return ok, [{"cmd": f"(display slot {want})", "output": out[:300], "passed": ok}]


def _bossbar_check(game, it: dict) -> tuple[bool, list[dict]]:
    outs, ok = [], False
    for b in game.bossbar_ids():
        v = _num(game.cmd(f"bossbar get {b} value"), r"value of (-?\d+)")
        players = game.cmd(f"bossbar get {b} players")
        outs.append(f"{b}={v} [{players[:60]}]")
        lo, hi = it.get("range", [-1e9, 1e9])
        if v is not None and lo <= v <= hi and "Tester" in players:
            ok = True
    return ok, [{"cmd": "(custom bossbars)", "output": "; ".join(outs)[:300], "passed": ok}]


def sprint(game, ticks: int, timeout: float = 25.0) -> None:
    game.cmd(f"tick sprint {ticks}")
    deadline = time.time() + timeout
    while time.time() < deadline and "sprinting" in game.cmd("tick query").lower():
        time.sleep(0.1)
    if "sprinting" in game.cmd("tick query").lower():
        game.cmd("tick sprint stop")


def _wait_online(game, timeout: float = 20.0) -> None:
    time.sleep(1.0)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if "Tester" in game.cmd("list").split(":", 1)[-1]:
            time.sleep(1.0)
            return
        time.sleep(0.5)


def run_setup(game, cmds: list[str]) -> list[str]:
    """Console commands; `#wait N` pauses (e.g. while Tester respawns); `#sprint N` runs N ticks fast;
    `#as_tester <cmd>` runs as Tester; `#pack <json files>` installs a setup data pack (setup_*, removed on reset)."""
    outs = []
    for c in cmds:
        if c.startswith("#wait"):
            time.sleep(float(c.split()[1]))
            continue
        if c.startswith("#sprint"):
            sprint(game, int(c.split()[1]))
            continue
        if c.startswith("#as_tester "):
            outs.append(game.run_as_tester(c[len("#as_tester "):]).output)
            continue
        if c.startswith("#pack "):
            game.install_datapack("agent_setup", json.loads(c[len("#pack "):]))
            continue
        outs.append(game.cmd(c))
    return outs


def run_check(game, items: list[dict], settle: float = 0.5) -> tuple[bool, list[dict]]:
    """Every item must pass. Items: {cmd, expect, expect_not, num, range, as_tester, wait, action, any_of,
    sprint (ticks to run first), rejoin, chat (regex over messages Tester received), chat_absent, mark,
    repeat, changes/trend (+sprint), display_slot (+score_range), bossbar (+range)}."""
    time.sleep(settle)
    log, ok = [], True
    for it in items:
        item_ok, item_log = _check_item(game, it)
        log += item_log
        ok = ok and item_ok
    return ok, log
