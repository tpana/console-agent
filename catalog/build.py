"""Build a per-version command catalog from the data generator output.

Inputs  (per version): catalog/<v>/raw/generated/{reports,data}, servers/jars/server-<v>.jar
Outputs (per version): catalog/<v>/
    command_tree.json   the full brigadier tree (reports/commands.json)
    usage.txt           one usage line per executable command path
    registries.json     item / enchantment / effect / entity / ... id lists
    tags.json           built-in tags: {"block": {"minecraft:enderman_holdable": [...]}, ...}
    datapack.json       pack format number(s) and folder layout
    syntax_notes.json   argument-syntax notes derived from the registries/tree
    index.json          documents for the BM25 index (usage lines, registry ids, tags)

Usage: .venv/bin/python -m catalog.build [version ...]
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Registries worth showing to the model; key = short name used in the catalog.
REGISTRIES = {
    "item": "minecraft:item",
    "block": "minecraft:block",
    "effect": "minecraft:mob_effect",
    "entity": "minecraft:entity_type",
    "enchantment": "minecraft:enchantment",
    "attribute": "minecraft:attribute",
    "particle": "minecraft:particle_type",
    "sound": "minecraft:sound_event",
    "potion": "minecraft:potion",
    "data_component": "minecraft:data_component_type",
    "game_event": "minecraft:game_event",
    "structure_type": "minecraft:worldgen/structure_type",
    "stat_type": "minecraft:stat_type",
    "custom_stat": "minecraft:custom_stat",
    "criteria_trigger": "minecraft:trigger_type",
    "loot_condition": "minecraft:loot_condition_type",
    "loot_function": "minecraft:loot_function_type",
    "villager_profession": "minecraft:villager_profession",
}
# Data-driven registries (from generated data files, not registries.json)
DATA_REGISTRIES = {
    "enchantment": "enchantment",
    "structure": "worldgen/structure",
    "biome": "worldgen/biome",
    "damage_type": "damage_type",
    "trim_material": "trim_material",
    "trim_pattern": "trim_pattern",
    "advancement": ["advancement", "advancements"],
    "jukebox_song": "jukebox_song",
    "dialog": "dialog",
}


# ---------------------------------------------------------------- usage lines
def _arg_label(name: str, node: dict) -> str:
    parser = node.get("parser", "?").removeprefix("minecraft:").removeprefix("brigadier:")
    props = node.get("properties") or {}
    extra = ""
    if parser == "entity":
        extra = "(" + ("single " if props.get("amount") == "single" else "") + (
            "players" if props.get("type") == "players" else "entities") + ")"
    elif parser in ("integer", "float", "double", "long") and props:
        extra = f"({props.get('min', '')}..{props.get('max', '')})"
    elif parser == "resource" or parser == "resource_key" or parser == "resource_or_tag" or parser == "resource_or_tag_key":
        extra = f"({props.get('registry', '').removeprefix('minecraft:')})"
    elif parser == "string" and props:
        extra = f"({props.get('type')})"
    return f"<{name}:{parser}{extra}>"


def usage_lines(tree: dict) -> list[str]:
    lines: list[str] = []

    def walk(node: dict, path: list[str], depth: int) -> None:
        children = node.get("children", {})
        if node.get("executable") and path:
            lines.append(" ".join(path))
        if "redirect" in node and path:
            target = "/".join(node["redirect"]) or "<command>"
            lines.append(" ".join(path) + f" -> {target} ...")
        elif node.get("type") != "root" and not children and not node.get("executable") and path:
            # e.g. "execute run" redirects to root (no "redirect" key, no children)
            lines.append(" ".join(path) + " <command>")
        if depth > 14:
            return
        for name, child in children.items():
            label = name if child["type"] == "literal" else _arg_label(name, child)
            walk(child, path + [label], depth + 1)

    walk(tree, [], 0)
    return lines


# ---------------------------------------------------------------- registries
def registries(raw: Path) -> dict[str, list[str]]:
    reg = json.loads((raw / "reports/registries.json").read_text())
    out: dict[str, list[str]] = {}
    for short, key in REGISTRIES.items():
        if key in reg:
            out[short] = sorted(reg[key]["entries"])
    data = raw / "data/minecraft"
    for short, folders in DATA_REGISTRIES.items():
        for folder in [folders] if isinstance(folders, str) else folders:
            d = data / folder
            if d.is_dir():
                ids = sorted("minecraft:" + str(p.relative_to(d).with_suffix("")) for p in d.rglob("*.json"))
                if ids:
                    out[short] = ids
                break
    return out


def tags(raw: Path) -> dict[str, dict[str, list[str]]]:
    out: dict[str, dict[str, list[str]]] = {}
    base = raw / "data/minecraft/tags"
    for kind_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        for f in sorted(kind_dir.rglob("*.json")):
            tag = "minecraft:" + str(f.relative_to(kind_dir).with_suffix(""))
            values = json.loads(f.read_text()).get("values", [])
            out.setdefault(kind_dir.name, {})[tag] = [v if isinstance(v, str) else v.get("id") for v in values]
    return out


def datapack_info(version: str, raw: Path) -> dict:
    with zipfile.ZipFile(ROOT / f"servers/jars/server-{version}.jar") as z:
        vj = json.loads(z.read("version.json"))
    pv = vj["pack_version"]
    data = raw / "data/minecraft"
    folders = sorted(p.name for p in data.iterdir() if p.is_dir() and p.name not in ("datapacks", "worldgen"))
    tag_folders = sorted(p.name for p in (data / "tags").iterdir() if p.is_dir())
    info = {
        "version": version,
        "data_pack_format": pv.get("data", pv.get("data_major")),
        "data_pack_format_minor": pv.get("data_minor"),
        "function_folder": "function" if "advancement" in folders else "functions",  # 1.21 made folders singular
        "data_folders": folders,
        "tag_folders": tag_folders,
    }
    if "data_major" in pv:
        info["pack_mcmeta_example"] = {"pack": {"description": "example",
                                                "min_format": [pv["data_major"], pv["data_minor"]],
                                                "max_format": [pv["data_major"], pv["data_minor"]]}}
    else:
        info["pack_mcmeta_example"] = {"pack": {"description": "example", "pack_format": pv["data"]}}
    info["layout"] = (f"data/<namespace>/{info['function_folder']}/<name>.mcfunction; "
                      f"tags in data/<namespace>/tags/<{'|'.join(tag_folders[:6])}...>/")
    return info


# ---------------------------------------------------------------- index docs
def syntax_notes(regs: dict[str, list[str]], tree: dict) -> list[str]:
    """Rule-based notes on argument syntax that the tree's parser names don't show."""
    notes = []
    if "data_component" in regs:
        notes.append("item_stack / item_predicate: item data uses components, e.g. "
                     "`minecraft:diamond_sword[minecraft:unbreakable={},minecraft:custom_name='Excalibur']` "
                     "(component ids are in the data_component list); NBT `{...}` after an item id is not accepted.")
    else:
        notes.append("item_stack / item_predicate: item data uses NBT after the id, e.g. "
                     "`minecraft:diamond_sword{Unbreakable:1b,display:{Name:'\"Excalibur\"'}}`; "
                     "`[components]` are not accepted.")
    rules = list(tree["children"]["gamerule"]["children"])
    notes.append(f"gamerule names look like `{rules[0]}`, `{rules[1]}` (see usage lines for the full list).")
    return notes


def index_docs(usage: list[str], regs: dict[str, list[str]], tag_map: dict) -> list[dict]:
    docs = [{"kind": "usage", "text": line} for line in usage]
    for folder, entries in tag_map.items():
        for tag, values in entries.items():
            docs.append({"kind": f"tag/{folder}", "text": "#" + tag, "values": values[:20]})
    for short, ids in regs.items():
        if short in ("sound", "game_event", "custom_stat", "stat_type", "loot_condition", "loot_function", "criteria_trigger"):
            continue  # noisy; rarely needed
        for i in ids:
            docs.append({"kind": short, "text": i})
    return docs


def build(version: str) -> None:
    out = ROOT / "catalog" / version
    raw = out / "raw/generated"
    tree = json.loads((raw / "reports/commands.json").read_text())
    (out / "command_tree.json").write_text(json.dumps(tree, indent=1))
    usage = usage_lines(tree)
    (out / "usage.txt").write_text("\n".join(usage) + "\n")
    regs = registries(raw)
    (out / "registries.json").write_text(json.dumps(regs, indent=1))
    (out / "tags.json").write_text(json.dumps(tags(raw), indent=1))  # noqa
    dp = datapack_info(version, raw)
    (out / "datapack.json").write_text(json.dumps(dp, indent=1))
    tag_map = tags(raw)
    (out / "syntax_notes.json").write_text(json.dumps(syntax_notes(regs, tree), indent=1))
    (out / "index.json").write_text(json.dumps(index_docs(usage, regs, tag_map)))
    print(f"{version}: {len(tree['children'])} commands, {len(usage)} usage lines, "
          f"{sum(map(len, regs.values()))} registry ids, pack format {dp['data_pack_format']}")


if __name__ == "__main__":
    import yaml
    versions = sys.argv[1:] or list(yaml.safe_load((ROOT / "config.yaml").read_text())["versions"])
    for v in versions:
        build(v)
