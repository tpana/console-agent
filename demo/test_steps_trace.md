# Demo: test steps kept out of the answer

A behaviour request from the Phase 1b test split, S/E v2 on Minecraft 26.3. The agent puts what triggers the behaviour in `test_steps` (run only in its sandbox and in the self-test replay), so the graded answer contains only what was asked.

**h07** (behaviour, S/E2, Minecraft 26.3): "when a player walks into the area from -60 151 -200 to -50 155 -184, tag them visited"

- Turn 1: _I need a repeating check. The simplest approach is a `tick` function in a data pack, since the request is an ongoing behavior._
  - `search` {"query": "data pack function tags tick.json pack.mcmeta format"}
    → # Data pack format, pack.mcmeta and folders [Minecraft 26.3] (part 3/3) Function tags: data/minecraft/tags/function/tick.json and load.json run functions every tick / on load. Apply changes with /reload.  # Data pack format, pack.mcmeta and folders [Minecraft 26.3] (part 1/3) Data pack format: 121.0 pack.mcmeta: {"pack": {"description": "example", "min_format": [121, 0], "max_format": [121, 0]}} Layout: data/<namespace>/function/<name>.mcfunction; tags in data/<namespace>/tags/<banner_pattern|bl
  - `query` {"commands": ["execute if entity @a[x=-60,y=151,z=-200,dx=10,dy=4,dz=16]"]}
    → > execute if entity @a[x=-60,y=151,z=-200,dx=10,dy=4,dz=16] Test failed
- Turn 2
  - `try` {"commands": [], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"visited\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/function/tick.json": "{\"values\": [\"visited:tick\"]}", "data/visited/function/tick.mcfunction": "tag @a[x=-60,y=151,z=-200,dx=11,dy=5,dz=17] add visited"}}, "test_steps": ["tp @s -55 151 -190"], "fast_forward_ticks": 5, "che
    → data pack: loaded test step > tp @s -55 151 -190 [parsed] Teleported Tester to -54.500000, 151.000000, -189.500000 (ran 5 ticks in 0.1s) check "execute if entity @a[tag=visited]": PASS (Test passed. Count: 1) (sandbox reset; 3 tries left)
- Turn 3: _Let me also verify that a player outside the area is not tagged._
  - `submit` {"answer": {"type": "commands", "commands": [], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"visited\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/function/tick.json": "{\"values\": [\"visited:tick\"]}", "data/visited/function/tick.mcfunction": "tag @a[x=-60,y=151,z=-200,dx=11,dy=5,dz=17] add visited"}}}, "test_steps": ["tp @s -55 151 -190"
    → Submitted.

Final answer: `{"type": "commands", "commands": [], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"visited\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/function/tick.json": "{\"values\": [\"visited:tick\"]}", "data/visited/function/tick.mcfunction": "tag @a[x=-60,y=151,z=-200,dx=11,dy=5,dz=17] add visited"}}}`
Hidden check: **passed**

Submitted test steps: `["tp @s -55 151 -190"]`; fast-forward 5 ticks; checks `["execute if entity @a[tag=visited]"]`.

Self-test replay on a fresh world: **passed** in 1.5 s. Over-reach: none. Cost $0.0163, 3 turns.