"""Step 2 checks for the version-pinned docs index (dev requests only; never gold or test)."""
import json

import pytest

from agent.search import index, search, tokenize
from catalog.docs import MAX_TOKENS, tokens

# (dev request, plain query, a card id fragment or text a correct answer needs)
DEV_QUERIES = [
    ("vtd01", "bow enchantments component", "component:enchantments"),
    ("vtd02", "skeleton holding item in main hand equipment", "equipment:{head"),
    ("vtd03", "turn off natural regeneration gamerule", "natural_health_regeneration"),
    ("vtd07", "firework rocket explosion colors component", "component:fireworks"),
    ("vtd09", "sign item with text on the front component", "component:sign_text_front"),
    ("dpd01", "pig loot table", "example:loot_table:minecraft:entities/pig"),
    ("dpd02", "blasting recipe", "recipe_serializer:blasting"),
    ("dpd06", "ore block tag", "_ores"),
    ("dpd08", "advancement trigger standing on a block location", "trigger:location"),
    ("rd12", "trial spawner spawn potentials config", "block_entity:trial_spawner"),
]


def cards(v):
    return [json.loads(l) for l in open(f"catalog/{v}/docs/cards.jsonl")]


@pytest.mark.parametrize("rid,query,need", DEV_QUERIES)
def test_needed_card_in_top5(rid, query, need):
    hits = search("26.3", query)
    assert len(hits) <= 5 and sum(tokens(c["text"]) for c in hits) <= 1200
    assert any(need in c["id"] or need in c["text"] for c in hits), [c["id"] for c in hits]


def test_cards_are_small():
    for v in ("26.3", "26.1.2"):
        assert all(tokens(c["text"]) <= MAX_TOKENS for c in cards(v))


def test_enchantments_card_shows_flat_map_on_263():
    c = next(c for c in cards("26.3") if c["id"] == "component:enchantments")
    assert "[#[id=enchantment] string]: int" in c["text"]
    assert "levels" not in c["text"]


def test_new_component_only_in_263_index():
    ids63 = {c["id"] for c in cards("26.3")}
    ids61 = {c["id"] for c in cards("26.1.2")}
    for comp in ("component:villager_food", "component:cooking_fuel"):
        assert comp in ids63 and comp not in ids61


def test_id_aware_tokenizer_and_stemmer():
    t = tokenize("Make endermen stop picking up #minecraft:enderman_holdable")
    assert "enderman_holdable" in t and "holdable" in t and t.count("enderman") >= 2
