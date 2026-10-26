"""Vanilla data files from the version's own server jar (data generator output) as doc cards, and
change notes generated from how their JSON keys differ between versions.

The schemas (vanilla-mcdoc at a pinned commit) can lag behind a release; the jar's own files can't.
Example: 26.3 loot tables write "modifier" where 26.1 wrote "functions", and a single "condition"
where 26.1 wrote a "conditions" list.
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTE = "real file from this version's server jar; copy its format"
PICKS = {  # data type -> files (relative to data/minecraft/<type>/); "*" = every file in that folder
    "loot_table": ["entities/*", "blocks/diamond_ore", "blocks/oak_leaves", "blocks/chest", "chests/simple_dungeon",
                   "chests/village/village_weaponsmith", "gameplay/fishing", "gameplay/fishing/fish", "gameplay/fishing/treasure"],
    "predicate": ["*", "*/*"],
    "recipe": ["torch", "bread", "iron_ingot_from_smelting_raw_iron", "stone_bricks_from_stone_stonecutting",
               "netherite_sword_smithing", "golden_apple", "white_wool_from_string", "firework_rocket_simple"],
    "advancement": ["story/mine_stone", "story/root", "adventure/kill_a_mob", "husbandry/breed_an_animal",
                    "adventure/trade", "nether/obtain_blaze_rod", "story/enter_the_nether", "adventure/sleep_in_bed"],
    "item_modifier": ["*"],
}


def _data(v: str) -> Path:
    return ROOT / "catalog" / v / "raw/generated/data/minecraft"


def example_cards(v: str) -> list[dict]:
    out = []
    for kind, picks in PICKS.items():
        base = _data(v) / kind
        if not base.exists():
            continue
        files = []
        for p in picks:
            files += sorted(base.glob(p + ".json")) if "*" in p else [base / f"{p}.json"]
        for f in dict.fromkeys(files):
            if not f.exists():
                continue
            rel = f.relative_to(_data(v).parent.parent).as_posix()  # data/minecraft/<kind>/...
            rid = f"minecraft:{f.relative_to(base).with_suffix('').as_posix()}"
            body = json.dumps(json.loads(f.read_text()), separators=(",", ":"))
            # one JSON line wraps on ", " boundaries in split_card; give it break points
            body = body.replace(",\"", ", \"")
            out.append({"id": f"example:{kind}:{rid}", "kind": "example", "title": f"Vanilla {kind} {rid}",
                        "version": v, "source": "server jar data",
                        "text": f"# Vanilla {kind} {rid} ({rel}) [Minecraft {v}] ({NOTE})\n{body}"})
    return out


def _keys(o, out: Counter) -> None:
    if isinstance(o, dict):
        for k, val in o.items():
            out[k] += 1
            _keys(val, out)
    elif isinstance(o, list):
        for val in o:
            _keys(val, out)


def key_usage(v: str, kind: str) -> Counter:
    c: Counter = Counter()
    base = _data(v) / kind
    for f in base.rglob("*.json") if base.exists() else []:
        try:
            _keys(json.loads(f.read_text()), c)
        except ValueError:
            pass
    return c


def data_change_cards(v: str, bases: list[str]) -> list[dict]:
    """Per data type: JSON keys vanilla files used in `base` but no longer use in `v`, and new ones."""
    out = []
    for base in bases:
        if not _data(base).exists():
            continue
        lines = []
        for kind in ("loot_table", "predicate", "advancement", "recipe", "enchantment", "item_modifier"):
            a, b = key_usage(base, kind), key_usage(v, kind)
            if not a or not b:
                continue
            gone = sorted(k for k in a if k not in b and not k.startswith("has_"))
            new = sorted(k for k in b if k not in a and not k.startswith("has_"))
            if gone or new:
                lines.append(f"{kind} files: keys no longer used: {', '.join(gone) or 'none'}; new keys: {', '.join(new) or 'none'}.")
        if lines:
            if base == "26.1.2" and v == "26.3":
                lines.insert(0, "26.3 rewrote data file formats: loot entries and pools use \"modifier\" (was \"functions\") and a single "
                                "\"condition\" (was a \"conditions\" list; it can name a predicate file like \"minecraft:tool/can_silk_touch\"); "
                                "conditions/functions are keyed by \"type\"; entity predicates use component-style keys "
                                "(\"minecraft:equipment\", \"minecraft:flags\", ...). See the Vanilla example cards for exact shapes.")
            out.append({"id": f"change:data_keys_vs_{base}", "kind": "change", "title": f"data pack JSON keys changed since {base}",
                        "version": v, "source": "server jar data diff",
                        "text": "\n".join([f"# Change note: data pack JSON keys changed since {base} [Minecraft {v}] "
                                           "(from the vanilla files in both server jars)"] + lines)})
    return out
