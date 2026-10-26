"""Change-note cards: what differs from 1.20.4 (and from 26.1.2 for 26.3).

Generated from: the vanilla-mcdoc schema diff (entity fields, item components, loot condition and
function types), the registry diff, the command-tree diff (usage lines) and the gamerule list.
Two hand-written tables cover what a schema diff can't name: old item NBT -> component, and old
gamerule -> new gamerule where the rename isn't mechanical. Notes in VERIFY are checked on the
server (catalog/verify_changes.py); a note that fails verification is dropped.
"""
import json
import re
from pathlib import Path

from .mcdoc import Renderer, dispatcher, visible

ROOT = Path(__file__).resolve().parent.parent
OLD = "1.20.4"

# 1.20.4 item NBT (inside `tag`) -> data component (1.20.5+)
NBT_TO_COMPONENT = {
    "Enchantments": "enchantments (a flat map {'minecraft:sharpness':5}, no `levels` wrapper on 26.x)",
    "StoredEnchantments": "stored_enchantments (flat map, as enchantments)",
    "display.Name": "custom_name (a text component, e.g. custom_name='Excalibur' or {text:'Excalibur',color:'gold'})",
    "display.Lore": "lore (a list of text components)",
    "display.color": "dyed_color (an int RGB on 26.x)",
    "Unbreakable": "unbreakable={}",
    "Damage": "damage",
    "CustomModelData": "custom_model_data",
    "AttributeModifiers": "attribute_modifiers (a list of {type,amount,operation,id,slot})",
    "HideFlags": "tooltip_display ({hide_tooltip:true} or hidden_components:[...])",
    "CanDestroy": "can_break",
    "CanPlaceOn": "can_place_on",
    "EntityTag": "entity_data (must include id)",
    "BlockEntityTag": "block_entity_data (must include id)",
    "Potion / CustomPotionEffects": "potion_contents ({potion:'minecraft:swiftness', custom_effects:[...]})",
    "SkullOwner": "profile",
    "Trim": "trim",
    "Fireworks / Explosion": "fireworks / firework_explosion",
    "pages / author / title (books)": "written_book_content / writable_book_content",
}

GAMERULE_RENAMES = {  # 1.20.4 -> 26.x where snake_casing the old name doesn't give the new one
    "announceAdvancements": "show_advancement_messages", "commandModificationBlockLimit": "max_block_modifications",
    "disableElytraMovementCheck": "elytra_movement_check (inverted: true = check on)", "disableRaids": "raids (inverted)",
    "doDaylightCycle": "advance_time", "doFireTick": "fire_spread_radius_around_player (int; 0 = fire doesn't spread)",
    "doInsomnia": "spawn_phantoms", "doMobLoot": "mob_drops", "doMobSpawning": "spawn_mobs", "doPatrolSpawning": "spawn_patrols",
    "doTileDrops": "block_drops", "doTraderSpawning": "spawn_wandering_traders", "doVinesSpread": "spread_vines",
    "doWardenSpawning": "spawn_wardens", "doWeatherCycle": "advance_weather", "maxCommandChainLength": "max_command_sequence_length",
    "maxCommandForkCount": "max_command_forks", "naturalRegeneration": "natural_health_regeneration",
    "snowAccumulationHeight": "max_snow_accumulation_height", "spawnRadius": "respawn_radius",
}


def _card(cid, title, lines, v):
    return {"id": f"change:{cid}", "kind": "change", "title": title, "version": v, "source": "change notes",
            "text": "\n".join([f"# Change note: {title} [Minecraft {v}]"] + lines)}


def _fields(v: str, t) -> set[str]:
    r = Renderer(v)
    t2 = r.resolve(t)
    return {f["key"] for f in r.fields(t2) if isinstance(f.get("key"), str)} if isinstance(t2, dict) and t2.get("kind") == "struct" else set()


def _reg(v):
    return json.loads((ROOT / "catalog" / v / "registries.json").read_text())


def _snake(s):
    return re.sub(r"(?<!^)([A-Z])", r"_\1", s).lower()


def change_cards(v: str) -> list[dict]:
    if v == OLD:
        return []
    out = []
    # --- entity NBT fields, 1.20.4 -> v, grouped so shared base-class changes appear once
    ent = dispatcher("minecraft:entity")
    old_ids, new_ids = set(_reg(OLD)["entity"]), set(_reg(v)["entity"])
    groups: dict[tuple, list[str]] = {}
    for eid in sorted(old_ids & new_ids):
        t = ent.get(eid.split(":")[1])
        if t is None:
            continue
        a, b = _fields(OLD, t), _fields(v, t)
        if a != b:
            groups.setdefault((tuple(sorted(a - b)), tuple(sorted(b - a))), []).append(eid.split(":")[1])
    for i, ((gone, new), ents) in enumerate(sorted(groups.items(), key=lambda kv: -len(kv[1]))):
        who = f"{len(ents)} entity types incl. {', '.join(ents[:6])}" if len(ents) > 6 else ", ".join(ents)
        lines = [f"Applies to: {who}."]
        if gone:
            lines.append(f"Fields from 1.20.4 that no longer exist: {', '.join(gone)}.")
        if new:
            lines.append(f"Fields in {v} that 1.20.4 didn't have: {', '.join(new)}.")
        if "ArmorItems" in gone and "equipment" in new:
            lines.append("ArmorItems/HandItems are gone; use equipment:{head:{id:'minecraft:diamond_helmet'},mainhand:{...}} "
                         "(slots head, chest, legs, feet, mainhand, offhand, body, saddle). Drop chances: drop_chances:{head:1.0f}.")
        out.append(_card(f"entity_fields:{i}", f"entity NBT fields changed since 1.20.4 ({ents[0]}...)", lines, v))
    # --- item NBT -> components
    out.append(_card("item_components", "item NBT became data components (since 1.20.5)", [
        "1.20.4 items carried NBT in {tag:{...}} / give @s item{...}. Since 1.20.5 they use components: "
        "give @s minecraft:diamond_sword[minecraft:enchantments={'minecraft:sharpness':5},minecraft:custom_name='Excalibur']. "
        "In entity/block data an item is {id:'minecraft:x',count:1,components:{'minecraft:enchantments':{...}}} (count, not Count).",
        "Old NBT -> component:"] + [f"- {k} -> {c}" for k, c in NBT_TO_COMPONENT.items()], v))
    # --- components vs the previous release line (26.1.2 -> 26.3)
    if v != "26.1.2":
        prev = "26.1.2"
        a, b = set(_reg(prev)["data_component"]), set(_reg(v)["data_component"])
        out.append(_card("components_vs_26.1", f"item components added/removed since {prev}", [
            f"New in {v}: {', '.join(sorted(b - a)) or 'none'}.", f"Removed in {v}: {', '.join(sorted(a - b)) or 'none'}."], v))
        for regname in ("loot_condition", "loot_function", "entity", "attribute", "biome"):
            a, b = set(_reg(prev).get(regname, [])), set(_reg(v).get(regname, []))
            if a != b:
                out.append(_card(f"{regname}_vs_26.1", f"{regname} types added/removed since {prev}", [
                    f"New in {v}: {', '.join(sorted(b - a)) or 'none'}.", f"Removed in {v}: {', '.join(sorted(a - b)) or 'none'}."]
                    + (["The block_state_property loot condition was replaced by match_block {blocks, state:{...}}; "
                        "value_check by int_value_check / float_value_check; the reference condition/function were removed."]
                       if regname == "loot_condition" else []), v))
        a, b = set(_reg(prev)["item"]), set(_reg(v)["item"])
        new = sorted(b - a)
        out.append(_card("items_vs_26.1", f"items added since {prev}", [f"{len(new)} new items: {', '.join(new)}"], v))
    # --- loot condition / function dispatch key (schema diff of the wrapper structs)
    from .mcdoc import symbols
    mc = symbols()["mcdoc"]
    for base in [OLD] + (["26.1.2"] if v != "26.1.2" else []):
        lines = []
        for name, path in (("loot condition", "::java::data::loot::condition::LootCondition"),
                           ("loot function", "::java::data::loot::function::LootFunction")):
            if path not in mc:
                continue
            a = [f["key"] for f in Renderer(base).fields(Renderer(base).resolve(mc[path])) if isinstance(f.get("key"), str)]
            b = [f["key"] for f in Renderer(v).fields(Renderer(v).resolve(mc[path])) if isinstance(f.get("key"), str)]
            if a != b:
                lines.append(f"A {name} object is keyed by {b} in {v} (was {a} in {base}): "
                             + ('{"type": "minecraft:match_block", "blocks": "minecraft:stone"}' if "condition" in name
                                else '{"type": "minecraft:set_count", "count": 3}') + ".")
        if lines:
            lines.append("This applies everywhere conditions/functions appear: predicate files, loot tables (pools, entries), "
                         "item modifier files, and /execute if predicate with inline JSON.")
            out.append(_card(f"loot_type_key_vs_{base}", f"loot conditions/functions use \"type\" since 26.3 (vs {base})", lines, v))
    # --- gamerules
    old_rules = list(json.loads((ROOT / "servers/baseline" / f"{OLD}.json").read_text())["gamerules"])
    new_rules = list(json.loads((ROOT / "servers/baseline" / f"{v}.json").read_text())["gamerules"])
    lines = ["Gamerule names are snake_case since 26.1 (25w44a): e.g. keepInventory -> keep_inventory, mobGriefing -> mob_griefing."]
    for o in old_rules:
        n = GAMERULE_RENAMES.get(o) or next((x for x in new_rules if _snake(o) in (x, "do_" + x)), None)
        if n and not n.startswith(_snake(o)):
            lines.append(f"- {o} -> {n}")
    added = [n for n in new_rules if not any(n == _snake(o) or n == _snake(o).removeprefix("do_")
                                             or GAMERULE_RENAMES.get(o, "").startswith(n) for o in old_rules)]
    lines.append("Gamerules with no 1.20.4 equivalent: " + ", ".join(added))
    out.append(_card("gamerules", "gamerule renames since 1.20.4", lines, v))
    # --- command tree
    def usage(ver):
        return (ROOT / "catalog" / ver / "usage.txt").read_text().splitlines()
    for base in [OLD] + (["26.1.2"] if v != "26.1.2" else []):
        a, b = usage(base), usage(v)
        roots_a, roots_b = {l.split()[0] for l in a}, {l.split()[0] for l in b}
        lines = [f"Commands added since {base}: {', '.join(sorted(roots_b - roots_a)) or 'none'}.",
                 f"Commands removed since {base}: {', '.join(sorted(roots_a - roots_b)) or 'none'}."]
        gone = [l for l in a if l not in set(b) and l.split()[0] in roots_b]
        by_root: dict[str, list[str]] = {}
        for l in gone:
            by_root.setdefault(l.split()[0], []).append(l)
        for root, ls in sorted(by_root.items(), key=lambda kv: -len(kv[1]))[:8]:
            lines.append(f"/{root}: {len(ls)} usage(s) from {base} no longer valid, e.g. /{ls[0]}")
        if base == OLD:
            lines.append("/time query daytime no longer exists on 26.x: use /time query day (ticks into the current day) or /time query gametime.")
        out.append(_card(f"commands_vs_{base}", f"command changes since {base}", lines, v))
    # --- data pack layout
    dp_old = json.loads((ROOT / "catalog" / OLD / "datapack.json").read_text())
    dp_new = json.loads((ROOT / "catalog" / v / "datapack.json").read_text())
    out.append(_card("datapack_layout", "data pack format and folder names since 1.20.4", [
        f"pack.mcmeta for {v}: {json.dumps(dp_new['pack_mcmeta_example'])} (1.20.4 used pack_format {dp_old['data_pack_format']}).",
        "Folders are singular since 1.21: function/, loot_table/, recipe/, advancement/, predicate/, item_modifier/, "
        "tags/block/, tags/item/, tags/entity_type/, tags/function/ (1.20.4: functions/, loot_tables/, recipes/, tags/blocks/, ...).",
        f"New data folders since 1.20.4: {', '.join(sorted(set(dp_new['data_folders']) - set(dp_old['data_folders'])))}."], v))
    return out
