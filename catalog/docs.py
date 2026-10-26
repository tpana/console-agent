"""Version-pinned docs for the Phase 1 agent: short cards plus a BM25 search index.

    .venv/bin/python -m catalog.docs [version ...]      -> catalog/<v>/docs/cards.jsonl

Card sources (each card <= 300 tokens; bigger ones are split into parts):
  - the Phase 0 catalog: one card per command usage group, registry id lists, every tag with its
    members expanded, the data pack format / pack.mcmeta / folder names;
  - vanilla-mcdoc schemas resolved to the exact version (catalog/mcdoc.py): item components,
    entity types (inherited fields flattened in), block entities, text components, data pack files
    (tag, loot table + conditions/functions/entries, recipe types, advancement + triggers,
    predicate, item modifier, function);
  - change notes (catalog/changes.py), verified on the server where marked;
  - vanilla data files from the version's own server jar (loot tables, predicates, recipes, advancements) and
    notes on how their JSON keys changed between versions (catalog/examples.py);
  - minecraft.wiki excerpts (catalog/wiki.py), marked as describing the newest Java version.
"""
import json
import math
import re
import sys
from pathlib import Path

from .mcdoc import Renderer, dispatcher, symbols, visible

ROOT = Path(__file__).resolve().parent.parent
MAX_TOKENS = 300
CHARS_PER_TOKEN = 3.5  # conservative for code-like text


def tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def split_card(card: dict) -> list[dict]:
    """Split on line boundaries so every part stays under MAX_TOKENS (header repeated)."""
    head, *body = card["text"].split("\n")
    if tokens(card["text"]) <= MAX_TOKENS:
        return [card]
    budget = int(MAX_TOKENS * CHARS_PER_TOKEN) - len(head) - 20
    parts, cur = [], []
    wrapped = []
    for line in body:  # long id lists wrap at ", " so nothing is cut off
        while len(line) > budget:
            cut = line.rfind(", ", 0, budget)
            cut = cut + 1 if cut > 0 else budget
            wrapped.append(line[:cut])
            line = "  " + line[cut:].lstrip()
        wrapped.append(line)
    for line in wrapped:
        if cur and sum(len(x) + 1 for x in cur) + len(line) > budget:
            parts.append(cur)
            cur = []
        cur.append(line)
    if cur:
        parts.append(cur)
    out = []
    for i, p in enumerate(parts, 1):
        out.append({**card, "id": f"{card['id']}#{i}", "title": f"{card['title']} (part {i}/{len(parts)})",
                    "text": f"{head} (part {i}/{len(parts)})\n" + "\n".join(p)})
    return out


def card(cid: str, kind: str, title: str, lines: list[str], version: str, source: str) -> dict:
    return {"id": cid, "kind": kind, "title": title, "version": version, "source": source,
            "text": "\n".join([f"# {title} [Minecraft {version}]"] + lines)}


# ---------------------------------------------------------------- from the Phase 0 catalog
def catalog_cards(v: str) -> list[dict]:
    d = ROOT / "catalog" / v
    out = []
    groups: dict[str, list[str]] = {}
    for line in (d / "usage.txt").read_text().splitlines():
        root = line.split()[0]
        sub = line.split()[1] if root in ("execute", "data", "scoreboard", "item", "attribute", "team", "bossbar",
                                          "worldborder", "time", "place", "random", "advancement", "tick") \
            and len(line.split()) > 1 else ""
        groups.setdefault(f"{root} {sub}".strip(), []).append("/" + line)
    for g, lines in groups.items():
        out.append(card(f"cmd:{g}", "command", f"Command /{g}: usage", lines, v, "command tree"))
    reg = json.loads((d / "registries.json").read_text())
    for name, ids in reg.items():
        out.append(card(f"reg:{name}", "registry", f"Registry: {name} ids ({len(ids)})", [", ".join(ids)], v, "registries"))
    tags = json.loads((d / "tags.json").read_text())
    for kind, tmap in tags.items():
        def expand(t, seen=()):
            res = []
            for m in tmap.get(t, []):
                m = m["id"] if isinstance(m, dict) else m
                if m.startswith("#") and m[1:] not in seen:
                    res += expand(m[1:], seen + (m[1:],))
                else:
                    res.append(m.lstrip("#"))
            return res
        for t, members in tmap.items():
            direct = [m["id"] if isinstance(m, dict) else m for m in members]
            full = sorted(dict.fromkeys(expand(t)))
            lines = [f"Data pack file: data/{t.split(':')[0]}/tags/{kind}/{t.split(':')[1]}.json",
                     f"Direct entries: {', '.join(direct)}", f"All members ({len(full)}): {', '.join(full)}"]
            out.append(card(f"tag:{kind}:{t}", "tag", f"{kind} tag #{t}", lines, v, "tags"))
    dp = json.loads((d / "datapack.json").read_text())
    out.append(card("datapack:format", "datapack", "Data pack format, pack.mcmeta and folders", [
        f"Data pack format: {dp['data_pack_format']}" + (f".{dp.get('data_pack_format_minor')}" if dp.get("data_pack_format_minor") is not None else ""),
        "pack.mcmeta: " + json.dumps(dp["pack_mcmeta_example"]),
        f"Layout: {dp['layout']}",
        f"Function folder: data/<namespace>/{dp['function_folder']}/",
        "Data folders: " + ", ".join(dp["data_folders"]),
        "Tag folders: data/<namespace>/tags/<" + "|".join(dp["tag_folders"]) + ">/",
        "Function tags: data/minecraft/tags/function/tick.json and load.json run functions every tick / on load.",
        "Apply changes with /reload."], v, "datapack.json"))
    return out


# ---------------------------------------------------------------- from vanilla-mcdoc
def schema_card(v: str, cid: str, kind: str, title: str, t, extra_refs: int = 6, intro: str = "") -> list[dict]:
    r = Renderer(v)
    lines = ([intro] if intro else []) + r.definition(title.split()[-1].split(":")[-1], t)
    done = set()
    for p in list(r.refs)[:extra_refs]:  # definitions of the named types it uses, one level deep
        if p in done:
            continue
        done.add(p)
        target = symbols()["mcdoc"].get(p)
        if target is None or not visible(target, v):
            continue
        lines += r.definition(p.rsplit("::", 1)[-1], target, max_fields=40)
    return split_card(card(cid, kind, title, lines, v, "vanilla-mcdoc"))


def entity_card(v: str, key: str, t, bases: dict) -> list[dict]:
    """Own fields with docs; inherited fields (mob, living, base entity...) flattened in by name."""
    r = Renderer(v)
    st = r.resolve(t)
    own, inherited = [], []
    for f in st.get("fields", []) if isinstance(st, dict) else []:
        if not visible(f, v):
            continue
        if f.get("kind") == "spread":
            base = r.resolve(f["type"])
            path = f["type"].get("path") if f["type"].get("kind") == "reference" else None
            if isinstance(base, dict) and base.get("kind") == "struct":
                names = [r._key(x) for x in r.fields(base)]
                label = path.rsplit("::", 1)[-1] if path else "base"
                inherited.append(f"Inherited from {label}: " + ", ".join(names))
                if path:
                    bases.setdefault(path, base)
        else:
            own.append(f)
    lines = [f"Fields for /summon minecraft:{key} ~ ~ ~ {{...}} and /data on this entity."]
    lines.append(f"struct {key} {{")
    for f in own:
        desc = re.sub(r"\s+", " ", (f.get("desc") or "").strip().split("\n")[0])[:90]
        lines.append(f"  {r._key(f)}: {r.ty(f.get('type'))}" + (f"  // {desc}" if desc else ""))
    lines.append("}")
    lines += inherited
    for p in list(r.refs)[:3]:
        target = symbols()["mcdoc"].get(p)
        if target is not None and visible(target, v) and len(lines) < 60:
            lines += r.definition(p.rsplit("::", 1)[-1], target, max_fields=20)
    return split_card(card(f"entity:{key}", "entity", f"Entity data (NBT) minecraft:{key}", lines, v, "vanilla-mcdoc"))


def mcdoc_cards(v: str) -> list[dict]:
    reg = json.loads((ROOT / "catalog" / v / "registries.json").read_text())
    out = []
    comp = dispatcher("minecraft:data_component")
    for cid in reg.get("data_component", []):
        key = cid.split(":", 1)[1]
        t = comp.get(key)
        if t is None or not visible(t, v):
            continue
        out += schema_card(v, f"component:{key}", "component", f"Item component minecraft:{key}", t,
                           intro=f"Use in /give and item stacks as {key}=<value>, e.g. item[minecraft:{key}=...]; remove with !{key}.")
    ent = dispatcher("minecraft:entity")
    bases: dict[str, dict] = {}
    for eid in reg.get("entity", []):
        key = eid.split(":", 1)[1]
        t = ent.get(key)
        if t is None or not visible(t, v):
            continue
        out += entity_card(v, key, t, bases)
    for path, bt in bases.items():  # one card per inherited base struct, with field docs
        name = path.rsplit("::", 1)[-1]
        r = Renderer(v)
        out += split_card(card(f"entity_base:{name}", "entity", f"Entity base fields {name} (inherited by many entities)",
                               r.definition(name, bt), v, "vanilla-mcdoc"))
    for key, t in dispatcher("minecraft:block_entity").items():
        if key.startswith("%") or not visible(t, v):
            continue
        out += schema_card(v, f"block_entity:{key}", "block_entity", f"Block entity data (NBT) minecraft:{key}", t, extra_refs=3)
    mc = symbols()["mcdoc"]
    for name in ("Text", "TextObject", "TextBase", "ClickEvent", "HoverEvent"):
        p = next((k for k in mc if k.endswith(f"::text::{name}")), None)
        if p:
            out += schema_card(v, f"text:{name}", "text", f"Text component {name}", mc[p], extra_refs=4,
                               intro="Text components (custom names, lore, tellraw, titles) are SNBT/JSON objects like {text:'Hi',color:'red'}.")
    res = dispatcher("minecraft:resource")
    for key in ("tag", "loot_table", "recipe", "advancement", "predicate", "item_modifier", "villager_trade", "trade_set",
                "block_transformer", "sulfur_cube_archetype", "damage_type", "enchantment", "dialog", "timeline", "world_clock"):
        t = res.get(key)
        if t is not None and visible(t, v):
            out += schema_card(v, f"file:{key}", "datapack_file", f"Data pack file type {key}", t, extra_refs=5,
                               intro=f"JSON file under data/<namespace>/{key}/<name>.json.")
    for disp, label in (("minecraft:loot_condition", "Loot/predicate condition"), ("minecraft:loot_function", "Loot/item modifier function"),
                        ("minecraft:loot_pool_entry", "Loot pool entry"), ("minecraft:recipe_serializer", "Recipe type"),
                        ("minecraft:trigger", "Advancement trigger"), ("minecraft:number_provider", "Number provider"),
                        ("minecraft:entity_sub_predicate", "Entity sub-predicate")):
        for key, t in dispatcher(disp).items():
            if key.startswith("%") or not visible(t, v):
                continue
            from .mcdoc import vkey
            new_keys = vkey(v) >= vkey("26.3")  # 26.3: loot conditions/functions dispatch on "type"
            field = {"minecraft:loot_condition": "type" if new_keys else "condition",
                     "minecraft:loot_function": "type" if new_keys else "function",
                     "minecraft:trigger": "trigger"}.get(disp, "type")
            out += schema_card(v, f"{disp.split(':')[1]}:{key}", "datapack_file", f"{label} minecraft:{key}", t, extra_refs=3,
                               intro=f'Use as {{"{field}": "minecraft:{key}", ...}}.')
    out.append(card("file:function", "datapack_file", "Data pack file type function (.mcfunction)", [
        "Text file data/<namespace>/function/<path>.mcfunction: one command per line, no leading slash, # comments.",
        "Run with /function <namespace>:<path>. Macro lines start with $ and use $(key), called with /function ns:f {key:value} or `with storage ns:id`.",
        "Every-tick / on-load functions: list them in data/minecraft/tags/function/tick.json or load.json: {\"values\": [\"ns:f\"]}."], v, "manual"))
    return out


def build(v: str) -> int:
    cards = catalog_cards(v) + mcdoc_cards(v)
    from .changes import change_cards
    cards += change_cards(v)
    from .examples import data_change_cards, example_cards
    cards += example_cards(v) + data_change_cards(v, [b for b in ("1.20.4", "26.1.2") if b != v])
    from .wiki import wiki_cards
    cards += wiki_cards(v)
    out = []
    for c in cards:
        out += split_card(c)
    seen = set()
    for c in out:
        assert c["id"] not in seen, c["id"]
        seen.add(c["id"])
        assert tokens(c["text"]) <= MAX_TOKENS, (c["id"], tokens(c["text"]))
    d = ROOT / "catalog" / v / "docs"
    d.mkdir(parents=True, exist_ok=True)
    with (d / "cards.jsonl").open("w") as f:
        for c in out:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    kinds: dict[str, int] = {}
    for c in out:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    print(v, len(out), "cards", kinds)
    return len(out)


if __name__ == "__main__":
    for v in sys.argv[1:] or ["26.3", "26.1.2"]:
        build(v)
