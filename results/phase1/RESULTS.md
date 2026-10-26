# RESULTS: Phase 1, can a tool-using agent operate a Minecraft version it has never seen?

**Decision: Inconclusive.** S/E works 83% vs S/D+ 67%, but verified precision is 84% (under 90%) (26.3 test split, Sonnet).

Spend: $15.50 of the $20 cap (all Phase 1 calls made with CONSOLE_ANTHROPIC_API_KEY: S/E $7.93, S/D+ $2.99, S/A+ $1.53, S/E-nodocs $0.90, S/E-notry $0.84, H/E $0.57, H/E-notry $0.30, H/E-nodocs $0.29).

26.3 counts as **unseen**: asked about 10 ids new in 26.3 with no tools, Sonnet knew 0/10 and Haiku 0/10.

## Decision rule

- Build/publish: S/E Works ≥ S/D+ + 15 points, McNemar exact p < 0.05, and S/E verified precision ≥ 90%.
- Stop: S/E is less than 5 points above S/D+.
- Otherwise: inconclusive (nothing rerun).

S/E 83% vs S/D+ 67% on 105 paired requests that expect commands; S/E-only passes 22, S/D+-only passes 5, McNemar exact p = 0.00151; S/E verified precision 84% [74–90].

## Headline: Minecraft 26.3 test split

Rates with Wilson 95% intervals; Works counts requests that expect commands; Δ is Works minus S/D+ on the same requests, with a paired bootstrap 95% interval.

| Arm | Works | Parses | Correct answer type | Over-reach | Cost/request | Median s | Avg turns | Δ vs S/D+ (pts) |
|---|---|---|---|---|---|---|---|---|
| S/D+ | 67% [57–75] (105) | 89% [81–93] | 96% [90–98] | 8% [4–14] | $0.0119 | 7 | 1.0 | – |
| S/E | 83% [75–89] (105) | 98% [93–99] | 96% [90–98] | 23% [17–32] | $0.0281 | 15 | 4.0 | +16 [+7, +26] |
| S/A+ | 66% [56–74] (105) | 87% [79–92] | 93% [87–96] | 16% [10–23] | $0.0052 | 6 | 1.1 | -1 [-8, +6] |
| H/A+ | 39% [30–49] (105) | 69% [59–77] | 77% [69–84] | 6% [3–12] | $0.0002 | 4 | 1.0 | -28 [-38, -17] |
| H/D+ | 30% [22–40] (105) | 77% [68–84] | 83% [76–89] | 8% [4–14] | $0.0002 | 2 | 1.0 | -36 [-47, -26] |
| H/E | 72% [63–80] (105) | 86% [78–91] | 87% [80–92] | 10% [6–17] | $0.0016 | 11 | 4.3 | +6 [-6, +17] |
| H/E-nodocs | 56% [47–65] (105) | 78% [69–85] | 79% [71–86] | 10% [5–16] | $0.0012 | 13 | 3.9 | -10 [-21, +0] |
| H/E-notry | 62% [52–71] (105) | 82% [73–88] | 84% [77–90] | 6% [3–12] | $0.0011 | 7 | 3.2 | -5 [-17, +8] |
| S/E-nodocs | 69% [53–82] (36) | 92% [78–97] | 92% [80–97] | 30% [18–45] | $0.0226 | 16 | 3.9 | +11 [+0, +25] |
| S/E-notry | 81% [65–90] (36) | 97% [86–100] | 98% [87–100] | 15% [7–29] | $0.0210 | 9 | 2.9 | +22 [+8, +39] |

## By source (26.3, Works; answer_type rows: correct answer type)

| Arm | gold | reddit | theo_extra | version_trap | datapack | answer_type |
|---|---|---|---|---|---|---|
| S/D+ | 90% (10) | 58% (45) | – | 68% (25) | 72% (25) | 100% (8) |
| S/E | 90% (10) | 76% (45) | – | 100% (25) | 76% (25) | 88% (8) |
| S/A+ | 90% (10) | 56% (45) | – | 60% (25) | 80% (25) | 62% (8) |
| H/A+ | 70% (10) | 22% (45) | – | 40% (25) | 56% (25) | 75% (8) |
| H/D+ | 50% (10) | 16% (45) | – | 52% (25) | 28% (25) | 75% (8) |
| H/E | 100% (10) | 56% (45) | – | 92% (25) | 72% (25) | 100% (8) |
| H/E-nodocs | 70% (10) | 38% (45) | – | 60% (25) | 80% (25) | 100% (8) |
| H/E-notry | 80% (10) | 47% (45) | – | 72% (25) | 72% (25) | 100% (8) |
| S/E-nodocs | 100% (3) | 50% (16) | – | 75% (8) | 89% (9) | 100% (3) |
| S/E-notry | 100% (3) | 69% (16) | – | 88% (8) | 89% (9) | 100% (3) |

**Realism check:** the drafted categories (version traps, data pack) look too easy: H/A+ (48% drafted vs 31% real), H/D+ (40% drafted vs 22% real), H/E (82% drafted vs 64% real), H/E-nodocs (70% drafted vs 44% real), H/E-notry (72% drafted vs 53% real), S/E-nodocs (82% drafted vs 58% real), S/E-notry (88% drafted vs 74% real).

## Agent diagnostics (E arms, 26.3)

| Arm | Self-verified | Verified precision | Ceiling hits | Avg tries | Safety-net retries |
|---|---|---|---|---|---|
| S/E | 83% [75–89] | 84% [74–90] | 2% [0–6] | 1.8 | 0% |
| H/E | 77% [67–84] | 83% [72–90] | 0% [0–3] | 1.6 | 0% |
| H/E-nodocs | 76% [66–84] | 73% [60–82] | 0% [0–3] | 2.1 | 1% |
| H/E-notry | 69% [58–77] | 72% [59–81] | 0% [0–3] | 0.0 | 7% |
| S/E-nodocs | 85% [69–93] | 82% [64–92] | 0% [0–9] | 2.0 | 0% |
| S/E-notry | 89% [74–95] | 84% [67–93] | 0% [0–9] | 0.0 | 5% |

Tool use, S/E:

- search: used on 87% of requests (avg 1.7 calls); Works when used 81% (97), when not 100% (8)
- query: used on 43% of requests (avg 0.6 calls); Works when used 79% (47), when not 86% (58)
- try: used on 94% of requests (avg 1.8 calls); Works when used 83% (105), when not –

Tool use, H/E:

- search: used on 83% of requests (avg 1.9 calls); Works when used 76% (93), when not 42% (12)
- query: used on 37% of requests (avg 0.5 calls); Works when used 65% (40), when not 77% (65)
- try: used on 86% of requests (avg 1.6 calls); Works when used 78% (98), when not 0% (7)

Tool use, H/E-nodocs:

- search: used on 0% of requests (avg 0.0 calls); Works when used –, when not 56% (105)
- query: used on 58% of requests (avg 0.8 calls); Works when used 49% (63), when not 67% (42)
- try: used on 90% of requests (avg 2.1 calls); Works when used 59% (100), when not 0% (5)

Tool use, H/E-notry:

- search: used on 83% of requests (avg 2.2 calls); Works when used 62% (94), when not 64% (11)
- query: used on 60% of requests (avg 0.9 calls); Works when used 58% (66), when not 69% (39)
- try: used on 0% of requests (avg 0.0 calls); Works when used –, when not 62% (105)

Tool use, S/E-nodocs:

- search: used on 0% of requests (avg 0.0 calls); Works when used –, when not 69% (36)
- query: used on 68% of requests (avg 1.0 calls); Works when used 63% (27), when not 89% (9)
- try: used on 90% of requests (avg 2.0 calls); Works when used 69% (36), when not –

Tool use, S/E-notry:

- search: used on 90% of requests (avg 2.1 calls); Works when used 80% (35), when not 100% (1)
- query: used on 38% of requests (avg 0.6 calls); Works when used 80% (15), when not 81% (21)
- try: used on 0% of requests (avg 0.0 calls); Works when used –, when not 81% (36)

## Ablations

- H/E: Works 72% [63–80] (105)
- H/E-nodocs: Works 56% [47–65] (105)
- H/E-notry: Works 62% [52–71] (105)
- H/E minus H/E-nodocs: +16 points [+7, +26], McNemar p = 0.00151
- H/E minus H/E-notry: +10 points [+1, +20], McNemar p = 0.0614

Sonnet subset (40 stratified test requests):
- S/E: Works 78% [62–88] (36)
- S/E-nodocs: Works 69% [53–82] (36)
- S/E-notry: Works 81% [65–90] (36)

## Small model with tools vs big model with a prompt

H/E minus S/D+: +6 points [-6, +17] (McNemar p = 0.405); cost per request $0.0016 vs $0.0119.

## Seen (26.1.2) vs unseen (26.3)

Same arms on the requests that exist on both versions.

| Arm | Works 26.1.2 | Works 26.3 | Δ |
|---|---|---|---|
| S/D+ | 80% [71–87] (97) | 70% [60–78] (97) | -10 |
| S/E | 87% [78–92] (97) | 81% [73–88] (97) | -5 |
| S/A+ | 80% [71–87] (97) | 70% [60–78] (97) | -10 |
| H/D+ | 40% [31–50] (97) | 31% [23–41] (97) | -9 |
| H/E | 69% [59–77] (97) | 72% [63–80] (97) | +3 |

## The 10 worst failures (S/E, 26.3)

Ranked by how many arms also failed the request.

**1. r29 (reddit):** "when someone dies, put them in spectator 4 blocks above where they died, looking straight down"

- Trace: 5 turns; tools: search, search, search, try, try, try, submit
- Final answer: `{"type": "commands", "commands": ["scoreboard objectives add deathspec_d deathCount", "gamemode survival @s", "kill @s"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"death spectate\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/deathspec/function/load.mcfun`
- Hidden check: `execute if entity @a[name=Tester,x=-57.5,y=163,z=-193.5,dx=3,dy=2.5,dz=3]` → Test failed
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**2. dp20 (datapack):** "give each player one diamond whenever it starts raining"

- Trace: 4 turns; tools: search, search, try, try, try, submit
- Final answer: `{"type": "commands", "commands": ["weather clear", "weather rain"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"rain diamonds\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/raindiamond/predicate/raining.json": "{\"type\": \"minecraft:weather_check\", \"rain`
- Hidden check: `clear Tester minecraft:diamond 0` → Found 1 matching item(s) on player Tester
- Why: commands ran but the effect was wrong

**3. r23 (reddit):** "spawn a primed tnt at -50 152 -192 every 5 seconds, and let me change its fuse with a scoreboard"

- Trace: 4 turns; tools: search, search, query, try, try, submit
- Final answer: `{"type": "commands", "commands": ["function tntspawn:load"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"tnt spawner\",\"min_format\":[121,0],\"max_format\":[121,0]}}", "data/minecraft/tags/function/load.json": "{\"values\":[\"tntspawn:load\"]}", "data/minecraft/tags/function`
- Hidden check: `execute positioned -50 152 -192 if entity @e[type=minecraft:tnt,distance=..8]` → Test failed
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**4. r24 (reddit):** "give me night vision whenever im underwater, without using a data pack"

- Trace: 4 turns; tools: search, search, query, try, try, submit
- Final answer: `{"type": "commands", "commands": ["setblock ~ ~-1 ~3 minecraft:repeating_command_block[facing=up]{auto:1b,TrackOutput:0b,Command:\"execute as @a at @s if block ~ ~1.62 ~ minecraft:water run effect give @s minecraft:night_vision 15 0 true\"}", "fill ~-1 ~ ~5 ~1 ~3 ~7 minecraft:water", "tp @s ~ ~ ~6"]`
- Hidden check: `data get entity Tester active_effects` → Tester has the following entity data: [{duration: 299, show_icon: 0b, id: "minecraft:night_vision", show_particles: 0b}]
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**5. r40 (reddit):** "when someone dies, wipe everyones inventory and send everyone at least 1000 blocks away to start over"

- Trace: 4 turns; tools: search, search, query, try, try, submit
- Final answer: `{"type": "commands", "commands": ["scoreboard players set Tester deaths 1"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"Death reset\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/tags/function/load.json": "{\"values\": [\"deathreset:load\"]}", "d`
- Hidden check: `execute positioned -64 151 -192 if entity @a[name=Tester,distance=..1000]` → Test passed. Count: 1
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**6. r42 (reddit):** "make a data pack so chests never have enchanted books or enchanted gear in their loot"

- Trace: 8 turns; tools: search, search, search, search, query, search, search, search, try, try, search, try
- Final answer: `null`
- Hidden check: `execute if entity @e[type=minecraft:item,nbt={Item:{components:{"minecraft:stored_enchantm` → Test passed. Count: 45
- Why: no valid answer submitted

**7. r13 (reddit):** "keep pushing the armor stand next to me along x every tick, but let it still fall normally"

- Trace: 5 turns; tools: query, search, try, try, try, submit
- Final answer: `{"type": "commands", "commands": ["tag @e[type=minecraft:armor_stand,distance=..10,limit=1,sort=nearest] add pushed"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"push stand\",\"min_format\":94,\"max_format\":94}}", "data/minecraft/tags/function/tick.json": "{\"values\":[\"pu`
- Hidden check: `data get entity @e[type=minecraft:armor_stand,limit=1] Pos[0]` → Armor Stand has the following entity data: -60.49999999999996d
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**8. r27 (reddit):** "make the text display next to me spin around forever"

- Trace: 4 turns; tools: query, search, query, try, submit
- Final answer: `{"type": "commands", "commands": ["tag @e[type=minecraft:text_display,distance=..20,sort=nearest,limit=1] add spinner", "scoreboard objectives add spin_t dummy", "function spin:init"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"spin\",\"min_format\":1,\"max_format\":200}}", `
- Hidden check: `data get entity @e[type=minecraft:text_display,limit=1] Rotation[0]` → Text Display has the following entity data: 0.0f -> Text Display has the following entity data: 0.0f -> Text Display has
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**9. dp02 (datapack):** "make zombies also drop 2 gold ingots when killed, on top of their normal drops"

- Trace: 7 turns; tools: search, search, query, query, search, try, try, try, try, submit
- Final answer: `{"type": "commands", "commands": ["summon minecraft:zombie ~3 ~ ~ {Tags:[\"tz\"]}", "kill @e[tag=tz]"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"zombie gold\", \"min_format\": [121, 0], \"max_format\": [121, 0]}}", "data/minecraft/loot_table/entities/zombie.json": "{\"ty`
- Hidden check: `execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:gold_ingot",count:2}}]` → Test failed
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

**10. r08 (reddit):** "shoot a falling oak plank block out of me in the direction im looking, like a projectile"

- Trace: 7 turns; tools: search, try, try, try, try, submit, submit
- Final answer: `{"type": "commands", "commands": ["function shoot:fire"], "datapack": {"files": {"pack.mcmeta": "{\"pack\":{\"description\":\"shoot\",\"min_format\":94,\"max_format\":94}}", "data/shoot/function/fire.mcfunction": "summon minecraft:marker ~ ~ ~ {Tags:[\"shoot_d\"]}\nexecute anchored eyes positioned ^`
- Hidden check: `execute if entity @e[type=minecraft:falling_block,x=-62,y=150,z=-195,dx=37,dy=12,dz=6]` → Test failed
- Why: its own checks passed but the hidden check failed (checks too weak or wrong goal)

## Limitations

- One sample per request and arm; no repeats, so per-request noise is unmeasured.
- Ablations (no docs, no try) are measured on Haiku and on a 40-request Sonnet subset.
- The sandbox is the reset test world itself: `try` runs on the same world, which is then reset and set up again. Effects outside the test area and long-running schedules are only as clean as the reset.
- The player stand-in is a minimal vanilla-protocol client (Mineflayer has no 26.3 data; a Carpet fake player treats /kill as a disconnect). It has no client-side physics: Tester doesn't fall, swim or get pushed on its own, and it can't click, jump or use items, so Reddit posts needing those were skipped (see sources.yaml).
- D+ uses AI Command's prompt and reference from REALIKUN2024/AI-Command@13acc71, written for Minecraft 26.1, without the mod's Java post-processor.
- Restart-only features (custom enchantments, biomes, dimensions, timelines and other dynamic registries) are excluded.
- The harness baseline turns natural mob spawning off; requests that need spawners turn it on in their setup.
- Checks and references were written by Claude Code; every check passed the gate on both versions, and 30 are in results/phase1/REVIEW.md, but Theo hasn't reviewed them.
- Grading fix after the runs: message checks (titles, chat) compared the captured text, which includes a colour name before the text ("title: redYou died!"), so a correct coloured title failed. The matcher was fixed for every arm; dp21 and dp22 were re-graded from the cache, and r36 was re-scored from the stored check logs (its lookups read the clock, so it couldn't replay; a few r36 passes may still be missed because the stored logs are truncated).
- r13's check needs the armor stand to travel at least 5 blocks in 10 ticks; the paraphrase dropped the post's push strength (1), so the check is stricter than the request as worded. Left unchanged rather than edit a test check after seeing results.
- Docs: the pinned vanilla-mcdoc lags 26.3 in places (e.g. loot tables), which is why vanilla data files from the jar are also indexed. The wiki describes the newest Java version, which may not match the tested one.

