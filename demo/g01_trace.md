# S/E on Theo's g01 (endermen), Minecraft 26.3

**g01** (gold, S/E, Minecraft 26.3): "Make endermen stop picking up blocks but without turning off mob griefing."

- Turn 1: _In vanilla there is a block tag `enderman_holdable` that controls which blocks endermen can pick up, so I'll check it._
  - `search` {"query": "enderman_holdable tag"}
    → # block tag #minecraft:enderman_holdable [Minecraft 26.3] (part 3/3)   minecraft:warped_roots, minecraft:white_tulip, minecraft:wither_rose  # block tag #minecraft:enderman_holdable [Minecraft 26.3] (part 1/3) Data pack file: data/minecraft/tags/block/enderman_holdable.json Direct entries: #minecraft:small_flowers, #minecraft:dirt, #minecraft:mud, #minecraft:moss_blocks, #minecraft:grass_blocks, minecraft:sand, minecraft:red_sand, minecraft:gravel, minecraft:brown_mushroom, minecraft:red_mushroo
- Turn 2: _I'll override the tag with an empty list in a data pack. First I need the pack format._
  - `search` {"query": "pack.mcmeta pack_format data pack"}
    → # Change note: data pack format and folder names since 1.20.4 [Minecraft 26.3] pack.mcmeta for 26.3: {"pack": {"description": "example", "min_format": [121, 0], "max_format": [121, 0]}} (1.20.4 used pack_format 26). Folders are singular since 1.21: function/, loot_table/, recipe/, advancement/, predicate/, item_modifier/, tags/block/, tags/item/, tags/entity_type/, tags/function/ (1.20.4: functions/, loot_tables/, recipes/, tags/blocks/, ...). New data folders since 1.20.4: advancement, banner_p
- Turn 3
  - `try` {"commands": ["setblock ~ ~ ~2 minecraft:grass_block"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"No enderman pickup\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/block/enderman_holdable.json": "{\"replace\": true, \"values\": []}"}}, "checks": ["execute unless block ~ ~ ~2 minecraft:air", {"cmd": "gamerule minecraft:mob_griefing", "expe
    → data pack: loaded > setblock ~ ~ ~2 minecraft:grass_block [parsed] Changed the block at -64, 151, -190 check "execute unless block ~ ~ ~2 minecraft:air": PASS (Test passed) check {"cmd": "gamerule minecraft:mob_griefing", "expect": "true"}: PASS (Game rule mob_griefing is currently set to true) (sandbox reset; 3 tries left)
- Turn 4: _The pack loads without errors and mob griefing is still on. I'll submit it._
  - `submit` {"answer": {"type": "commands", "commands": ["say Endermen can no longer pick up blocks (mob griefing is still on)."], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"No enderman pickup\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/block/enderman_holdable.json": "{\"replace\": true, \"values\": []}"}}}, "checks": ["execute if block ~ ~ ~ minec
    → Submitted.

Final answer: `{"type": "commands", "commands": ["say Endermen can no longer pick up blocks (mob griefing is still on)."], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"No enderman pickup\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/block/enderman_holdable.json": "{\"replace\": true, \"values\": []}"}}}`
Its own checks on the graded world: all pass
Hidden check: **passed**
