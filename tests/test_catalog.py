import json

from harness.catalog import load, tokenize


def test_catalog_files_exist(version):
    c = load(version)
    assert c.usage and c.registries["item"] and c.tags["block" if version.startswith("26") else "blocks"]


def test_catalogs_differ_where_expected():
    new, old = load("26.1.2"), load("1.20.4")
    # item components: 26.1 has a data component registry, 1.20.4 does not
    assert "minecraft:unbreakable" in new.registries["data_component"]
    assert "data_component" not in old.registries
    # gamerules were renamed to snake_case
    assert "spawn_mobs" in new.tree["children"]["gamerule"]["children"]
    assert "doMobSpawning" in old.tree["children"]["gamerule"]["children"]
    # /time changed: 26.1 has timelines, 1.20.4 has `time query daytime`
    assert "daytime" in old.tree["children"]["time"]["children"]["query"]["children"]
    assert "daytime" not in new.tree["children"]["time"]["children"]["query"]["children"]
    # commands that only exist in 26.1
    assert {"dialog", "rotate", "waypoint"} <= set(new.tree["children"]) - set(old.tree["children"])
    # data pack format and folder names
    assert new.datapack["data_pack_format"] == 101 and new.datapack["function_folder"] == "function"
    assert old.datapack["data_pack_format"] == 26 and old.datapack["function_folder"] == "functions"
    # newer items
    assert "minecraft:mace" in new.registries["item"] and "minecraft:mace" not in old.registries["item"]


def test_enderman_tag_dumped(version):
    folder = "block" if version.startswith("26") else "blocks"
    assert "minecraft:enderman_holdable" in load(version).tags[folder]


def test_retrieval_finds_relevant_lines():
    c = load("1.20.4")
    g = c.grounding("make it stop raining and turn off mob griefing", 1500)
    assert "weather clear" in g and "gamerule mobGriefing" in g
    assert len(g) <= 1500 * 4


def test_tokenize_splits_camel_case():
    assert "grief" in tokenize("mobGriefing")
