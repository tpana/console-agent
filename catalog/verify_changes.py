"""Verify change notes on a live server, gate-style: the old (1.20.4 / 26.1) form must fail and the
note's new form must work. Writes catalog/<v>/docs/verified_changes.json; catalog.docs drops
any change card whose verification failed.

    .venv/bin/python -m catalog.verify_changes 26.3
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

E = "@e[tag=vc,limit=1]"
# (note id, card id prefix, old commands, new commands, check command, regex the check output must match)
CHECKS = [
    ("equipment", "change:entity_fields",
     ['summon minecraft:zombie ~2 ~ ~ {NoAI:1b,Tags:["vc"],ArmorItems:[{},{},{},{id:"minecraft:diamond_helmet",Count:1b}]}'],
     ['summon minecraft:zombie ~2 ~ ~ {NoAI:1b,Tags:["vc"],equipment:{head:{id:"minecraft:diamond_helmet"}}}'],
     f"execute if entity @e[tag=vc,nbt={{equipment:{{head:{{id:\"minecraft:diamond_helmet\"}}}}}}]", r"(?i)passed"),
    ("enchantments_flat", "change:item_components",
     ["give @s minecraft:diamond_sword[minecraft:enchantments={levels:{'minecraft:sharpness':5}}]"],
     ["give @s minecraft:diamond_sword[minecraft:enchantments={'minecraft:sharpness':5}]"],
     "data get entity Tester Inventory[0]", r'"minecraft:sharpness": 5'),
    ("item_nbt", "change:item_components",
     ["give @s minecraft:diamond_pickaxe{Unbreakable:1b}"], ["give @s minecraft:diamond_pickaxe[minecraft:unbreakable={}]"],
     "data get entity Tester Inventory[0]", r"minecraft:unbreakable"),
    ("custom_name", "change:item_components",
     ["give @s minecraft:stick{display:{Name:'\"Wand\"'}}"], ["give @s minecraft:stick[minecraft:custom_name='Wand']"],
     "data get entity Tester Inventory[0]", r'custom_name": "Wand"'),
    ("gamerule_daylight", "change:gamerules",
     ["gamerule doDaylightCycle false"], ["gamerule advance_time false"], "gamerule advance_time", r"false"),
    ("gamerule_firetick", "change:gamerules",
     ["gamerule doFireTick false"], ["gamerule fire_spread_radius_around_player 0"], "gamerule fire_spread_radius_around_player", r"\b0\b"),
    ("time_query", "change:commands_vs_1.20.4",
     ["time query daytime"], ["time query day"], None, r"(?i)\d+ tick"),  # None: check the side's own output
    ("item_entity_count", "change:item_components",
     ['summon minecraft:item ~2 ~ ~ {Tags:["vc"],Item:{id:"minecraft:stone",Count:5b}}'],
     ['summon minecraft:item ~2 ~ ~ {Tags:["vc"],Item:{id:"minecraft:stone",count:5}}'],
     f"data get entity {E} Item.count", r"\b5\b"),
    ("pack_format", "change:datapack_layout", "PACK_OLD", "PACK_NEW", "function vc:hello", r"(?i)executed|function"),
    ("loot_type_key", "change:loot_type_key_vs_26.1.2", "PRED_OLD", "PRED_NEW",
     "execute if predicate vc:on_stone", r"(?i)passed"),
]


def _pack(g, fmt_new: bool, folder: str, files: dict) -> list:
    from harness.catalog import load as load_catalog
    dp = load_catalog(g.version).datapack
    mcmeta = dp["pack_mcmeta_example"] if fmt_new else {"pack": {"pack_format": 26, "description": "old"}}
    return g.install_datapack("agent_verify", {"pack.mcmeta": json.dumps(mcmeta), **{k.replace("FOLDER", folder): v for k, v in files.items()}})


def run_side(g, spec, new: bool) -> str:
    if spec in ("PACK_OLD", "PACK_NEW"):
        _pack(g, new, "function" if new else "functions", {"data/vc/FOLDER/hello.mcfunction": "say hello"})
    elif spec in ("PRED_OLD", "PRED_NEW"):
        # 26.1 form vs 26.3 form of the same always-true predicate (match_block needs a block loot context)
        cond = ({"type": "minecraft:random_chance", "chance": 1.0} if new else
                {"condition": "minecraft:random_chance", "chance": 1.0})
        _pack(g, True, "predicate", {"data/vc/FOLDER/on_stone.json": json.dumps(cond)})
    else:
        out = ""
        for c in spec:
            out = g.run_as_tester(c).output
        time.sleep(0.3)
        return out
    time.sleep(0.3)
    return ""


def verify(version: str) -> dict:
    import re
    from harness.game import Game
    g = Game(version)
    results = {}
    for nid, card_prefix, old, new, check, expect in CHECKS:
        g.reset_clean()
        side = run_side(g, old, new=False)
        old_out = g.run_as_tester(check).output if check else side
        g.reset_clean()
        side = run_side(g, new, new=True)
        new_out = g.run_as_tester(check).output if check else side
        ok = not re.search(expect, old_out) and bool(re.search(expect, new_out))
        results[nid] = {"card": card_prefix, "ok": ok, "old_output": old_out[:200], "new_output": new_out[:200]}
        print(f"{version} {nid}: {'ok' if ok else 'FAILED'}  old→ {old_out[:80]!r}  new→ {new_out[:80]!r}")
    g.reset_clean()
    out = ROOT / "catalog" / version / "docs/verified_changes.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=1))
    return results


if __name__ == "__main__":
    for v in sys.argv[1:] or ["26.3"]:
        verify(v)
