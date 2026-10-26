# S/E catches its own mistake: r01 (Minecraft 26.3)

**r01** (reddit, S/E, Minecraft 26.3): "my speed boost keeps going away when i die or log off. give me a permanent speed 1 that stays even after i die"

- Turn 1: _A permanent effect that survives death needs a data pack with a tick function that re-applies it. Let me check the effect command syntax and current state._
  - `search` {"query": "effect give command infinite duration"}
    → # Wiki: Commands/effect (2) (minecraft.wiki excerpt: describes the newest Java version; for formats, prefer schema cards) In Bedrock Edition, if a target already has the status effect, a new status effect with the same amplifier overrides the old duration if it is longer, but a new status effect with a higher amplifier overrides any previous effect. In Bedrock Edition, no matter whether the new effect can override the original effect, "hideParticles" value is always applied. In Bedrock Edition, 
  - `search` {"query": "pack.mcmeta pack_format data pack tick function tag"}
    → # Data pack format, pack.mcmeta and folders [Minecraft 26.3] (part 3/3) Function tags: data/minecraft/tags/function/tick.json and load.json run functions every tick / on load. Apply changes with /reload.  # Change note: data pack format and folder names since 1.20.4 [Minecraft 26.3] pack.mcmeta for 26.3: {"pack": {"description": "example", "min_format": [121, 0], "max_format": [121, 0]}} (1.20.4 used pack_format 26). Folders are singular since 1.21: function/, loot_table/, recipe/, advancement/,
  - `query` {"commands": ["data get entity @s active_effects"]}
    → > data get entity @s active_effects 
- Turn 2: _I'll write a tick function that re-applies infinite Speed I to any player who lacks it (so it comes back after death or relog), and also apply it right now._
  - `try` {"commands": ["effect give @s minecraft:speed infinite 0 true"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"Permanent speed\",\"min_format\":[121,0],\"max_format\":[121,0]}}", "data/minecraft/tags/function/tick.json": "{\"values\":[\"permspeed:tick\"]}", "data/permspeed/function/tick.mcfunction": "execute as @a[tag=!no_permspeed] unless entity @s[nbt={active_effects:[{id:\
    → data pack: loaded > effect give @s minecraft:speed infinite 0 true [parsed]  (ran 20 ticks in 0.1s) check "execute if entity @s[nbt={active_effects:[{id:\"minecraft:speed\",amplifier:0b,duration:-1}]}]": FAIL () (sandbox reset; 3 tries left)
- Turn 3: _The check failed, so I'll look at how the effect is actually stored on the player._
  - `try` {"commands": ["effect give @s minecraft:speed infinite 0 true"], "checks": [{"cmd": "data get entity @s active_effects", "expect": "speed"}]}
    → > effect give @s minecraft:speed infinite 0 true [parsed] Applied effect Speed to Tester check {"cmd": "data get entity @s active_effects", "expect": "speed"}: PASS (Tester has the following entity data: [{duration: -1, show_icon: 0b, id: "minecraft:speed", show_particles: 0b}]) (sandbox reset; 2 tries left)
- Turn 4: _The amplifier is omitted from the NBT when it is 0, which is why my match failed. I'll drop the amplifier from the match and test again._
  - `try` {"commands": ["effect give @s minecraft:speed infinite 0 true"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"Permanent speed\",\"min_format\":[121,0],\"max_format\":[121,0]}}", "data/minecraft/tags/function/tick.json": "{\"values\":[\"permspeed:tick\"]}", "data/permspeed/function/tick.mcfunction": "execute as @a unless entity @s[nbt={active_effects:[{id:\"minecraft:speed\",
    → data pack: loaded > effect give @s minecraft:speed infinite 0 true [parsed]  (ran 20 ticks in 0.1s) check "execute if entity @s[nbt={active_effects:[{id:\"minecraft:speed\",duration:-1}]}]": PASS (Test passed. Count: 1) (sandbox reset; 1 tries left)
  - `try` {"commands": ["kill @s"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"Permanent speed\",\"min_format\":[121,0],\"max_format\":[121,0]}}", "data/minecraft/tags/function/tick.json": "{\"values\":[\"permspeed:tick\"]}", "data/permspeed/function/tick.mcfunction": "execute as @a unless entity @s[nbt={active_effects:[{id:\"minecraft:speed\",duration:-1}]}] run effect give @s mine
    → data pack: loaded > kill @s [parsed] Killed Tester (ran 40 ticks in 0.1s) check "execute if entity @s[nbt={active_effects:[{id:\"minecraft:speed\",duration:-1}]}]": PASS (Test passed. Count: 1) (sandbox reset; 0 tries left)
- Turn 5: _Both tests pass: the effect is applied, and it comes back after death._
  - `submit` {"answer": {"type": "commands", "commands": ["effect give @s minecraft:speed infinite 0 true"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"Permanent speed\",\"min_format\":[121,0],\"max_format\":[121,0]}}", "data/minecraft/tags/function/tick.json": "{\"values\":[\"permspeed:tick\"]}", "data/permspeed/function/tick.mcfunction": "execute as @a unless entity @s[nbt={active_ef
    → Submitted.

Final answer: `{"type": "commands", "commands": ["effect give @s minecraft:speed infinite 0 true"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"Permanent speed\",\"min_format\":[121,0],\"max_format\":[121,0]}}", "data/minecraft/tags/function/tick.json": "{\"values\":[\"permspeed:tick\"]}", "data/permspeed/function/tick.mcfunction": "execute as @a unless entity @s[nbt={active_effects:[{id:\"minecraft:speed\",duration:-1}]}] run effect give @s minecraft:speed infinite 0 true"}}}`
Its own checks on the graded world: all pass
Hidden check: **passed**
