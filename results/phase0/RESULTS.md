# RESULTS: Phase 0, does grounding fix AI-written Minecraft commands?

> **Corrected 2026-10.** Re-graded after the Phase 1 Step 0 harness fixes (scoreboard reset by id, entity over-reach by UUID in the test area, g02 short/int levels, Wilson 95% intervals, measured-only write-up claims, REVIEW.md applied).

**Decision: Stop.** D (83%) comes within 5 points of C (87%) (computed on all requests, Minecraft 26.1.2).

Model: `claude-sonnet-5`. Requests with results: 150. Records: 1050. API spend: $8.84 of $15 budget.

## Decision rules

Works on 26.1.2, all requests that expect commands: A 73% [65–80], B 73% [64–80], C 87% [80–92], D 83% [75–89]; A on tiers 2–4: 72% [61–81].

- Stop if A ≥ 90% and C adds < 5 points.
- Stop if D comes within 5 points of C.
- Build if A ≤ 75% on tiers 2–4 and C beats both A and D by ≥ 15 points.
- Otherwise: write-up, not a build.

## Realism check (Theo's gold vs drafted dev)

| Version | Condition | Works: gold | Works: dev | Gap |
|---|---|---|---|---|
| 26.1.2 | A | 40% [17–69] (12) | 76% [68–83] | +36 |
| 26.1.2 | B | 50% [24–76] (12) | 75% [66–82] | +25 |
| 26.1.2 | C | 70% [40–89] (12) | 89% [81–93] | +19 |
| 26.1.2 | D | 70% [40–89] (12) | 84% [76–90] | +14 |
| 1.20.4 | A | 50% [24–76] (12) | 79% [71–86] | +29 |
| 1.20.4 | B | 70% [40–89] (12) | 86% [79–92] | +16 |
| 1.20.4 | C | 80% [49–94] (12) | 87% [80–92] | +7 |

**The drafted set looks too easy:** gold Works is more than 10 points below dev for A on 26.1.2 (36 pts), B on 26.1.2 (25 pts), C on 26.1.2 (19 pts), D on 26.1.2 (14 pts), A on 1.20.4 (29 pts), B on 1.20.4 (16 pts).
Decision on all requests: **Stop** (D (83%) comes within 5 points of C (87%)). Decision on gold alone (12 requests, noisy): **Stop** (D (70%) comes within 5 points of C (70%)).

## Minecraft 26.1.2: all requests

| Condition | Tier | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|---|
| A | 1 Basics | 83% [63–93] (23) | 78% [58–90] (23) | 86% [49–97] (7) | 3% [1–17] (30) |
| A | 2 Item data | 52% [33–70] (25) | 40% [23–59] (25) | 80% [38–96] (5) | 0% [0–11] (30) |
| A | 3 Selectors | 88% [70–96] (25) | 84% [65–94] (25) | 40% [12–77] (5) | 10% [3–26] (30) |
| A | 4 /execute | 96% [81–99] (26) | 92% [76–98] (26) | 100% [51–100] (4) | 0% [0–11] (30) |
| A | 5 Multi-step | 96% [80–99] (25) | 72% [52–86] (25) | 100% [57–100] (5) | 3% [1–17] (30) |
| A | all | 83% [75–89] (124) | 73% [65–80] (124) | 81% [62–91] (26) | 3% [1–8] (150) |
| B | 1 Basics | 100% [86–100] (23) | 87% [68–95] (23) | 86% [49–97] (7) | 3% [1–17] (30) |
| B | 2 Item data | 56% [37–73] (25) | 48% [30–67] (25) | 60% [23–88] (5) | 0% [0–11] (30) |
| B | 3 Selectors | 92% [75–98] (25) | 84% [65–94] (25) | 80% [38–96] (5) | 0% [0–11] (30) |
| B | 4 /execute | 85% [66–94] (26) | 81% [62–91] (26) | 100% [51–100] (4) | 0% [0–11] (30) |
| B | 5 Multi-step | 96% [80–99] (25) | 64% [45–80] (25) | 100% [57–100] (5) | 3% [1–17] (30) |
| B | all | 85% [78–91] (124) | 73% [64–80] (124) | 85% [66–94] (26) | 1% [0–5] (150) |
| C | 1 Basics | 100% [86–100] (23) | 87% [68–95] (23) | 86% [49–97] (7) | 10% [3–26] (30) |
| C | 2 Item data | 96% [80–99] (25) | 92% [75–98] (25) | 60% [23–88] (5) | 3% [1–17] (30) |
| C | 3 Selectors | 96% [80–99] (25) | 92% [75–98] (25) | 40% [12–77] (5) | 10% [3–26] (30) |
| C | 4 /execute | 96% [81–99] (26) | 92% [76–98] (26) | 100% [51–100] (4) | 7% [2–21] (30) |
| C | 5 Multi-step | 96% [80–99] (25) | 72% [52–86] (25) | 100% [57–100] (5) | 3% [1–17] (30) |
| C | all | 97% [92–99] (124) | 87% [80–92] (124) | 77% [58–89] (26) | 7% [4–12] (150) |
| D | 1 Basics | 91% [73–98] (23) | 83% [63–93] (23) | 86% [49–97] (7) | 7% [2–21] (30) |
| D | 2 Item data | 96% [80–99] (25) | 88% [70–96] (25) | 60% [23–88] (5) | 0% [0–11] (30) |
| D | 3 Selectors | 96% [80–99] (25) | 88% [70–96] (25) | 40% [12–77] (5) | 13% [5–30] (30) |
| D | 4 /execute | 96% [81–99] (26) | 88% [71–96] (26) | 100% [51–100] (4) | 7% [2–21] (30) |
| D | 5 Multi-step | 100% [87–100] (25) | 68% [48–83] (25) | 100% [57–100] (5) | 7% [2–21] (30) |
| D | all | 96% [91–98] (124) | 83% [75–89] (124) | 77% [58–89] (26) | 7% [4–12] (150) |

### 26.1.2: dev (drafted), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 85% [77–90] (114) | 76% [68–83] (114) | 83% [64–93] (24) | 4% [2–8] (138) |
| B | 85% [77–90] (114) | 75% [66–82] (114) | 83% [64–93] (24) | 1% [0–5] (138) |
| C | 97% [93–99] (114) | 89% [81–93] (114) | 75% [55–88] (24) | 7% [4–13] (138) |
| D | 96% [91–99] (114) | 84% [76–90] (114) | 79% [60–91] (24) | 7% [4–13] (138) |

### 26.1.2: gold (Theo), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 60% [31–83] (10) | 40% [17–69] (10) | 50% [9–91] (2) | 0% [0–24] (12) |
| B | 90% [60–98] (10) | 50% [24–76] (10) | 100% [34–100] (2) | 0% [0–24] (12) |
| C | 90% [60–98] (10) | 70% [40–89] (10) | 100% [34–100] (2) | 0% [0–24] (12) |
| D | 90% [60–98] (10) | 70% [40–89] (10) | 50% [9–91] (2) | 0% [0–24] (12) |

### 26.1.2: Works by what the request needed

| Condition | commands | lookup | datapack | command_block |
|---|---|---|---|---|
| A | 76% [67–83] (100) | 71% [45–88] (14) | 38% [14–69] (8) | 100% [34–100] (2) |
| B | 79% [70–86] (100) | 57% [33–79] (14) | 25% [7–59] (8) | 50% [9–91] (2) |
| C | 93% [86–97] (100) | 71% [45–88] (14) | 38% [14–69] (8) | 100% [34–100] (2) |
| D | 89% [81–94] (100) | 64% [39–84] (14) | 38% [14–69] (8) | 100% [34–100] (2) |

## Minecraft 1.20.4: all requests

| Condition | Tier | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|---|
| A | 1 Basics | 100% [86–100] (23) | 91% [73–98] (23) | 100% [65–100] (7) | 3% [1–17] (30) |
| A | 2 Item data | 68% [47–84] (22) | 55% [35–73] (22) | 75% [41–93] (8) | 0% [0–11] (30) |
| A | 3 Selectors | 88% [70–96] (25) | 84% [65–94] (25) | 40% [12–77] (5) | 13% [5–30] (30) |
| A | 4 /execute | 92% [76–98] (26) | 81% [62–91] (26) | 100% [51–100] (4) | 7% [2–21] (30) |
| A | 5 Multi-step | 92% [75–98] (25) | 72% [52–86] (25) | 80% [38–96] (5) | 3% [1–17] (30) |
| A | all | 88% [82–93] (121) | 77% [69–83] (121) | 79% [62–90] (29) | 5% [3–10] (150) |
| B | 1 Basics | 100% [86–100] (23) | 91% [73–98] (23) | 100% [65–100] (7) | 3% [1–17] (30) |
| B | 2 Item data | 100% [85–100] (22) | 77% [57–90] (22) | 75% [41–93] (8) | 3% [1–17] (30) |
| B | 3 Selectors | 92% [75–98] (25) | 88% [70–96] (25) | 40% [12–77] (5) | 7% [2–21] (30) |
| B | 4 /execute | 100% [87–100] (26) | 96% [81–99] (26) | 100% [51–100] (4) | 7% [2–21] (30) |
| B | 5 Multi-step | 96% [80–99] (25) | 72% [52–86] (25) | 100% [57–100] (5) | 7% [2–21] (30) |
| B | all | 98% [93–99] (121) | 85% [78–90] (121) | 83% [65–92] (29) | 5% [3–10] (150) |
| C | 1 Basics | 100% [86–100] (23) | 87% [68–95] (23) | 86% [49–97] (7) | 3% [1–17] (30) |
| C | 2 Item data | 100% [85–100] (22) | 77% [57–90] (22) | 62% [31–86] (8) | 7% [2–21] (30) |
| C | 3 Selectors | 100% [87–100] (25) | 96% [80–99] (25) | 80% [38–96] (5) | 3% [1–17] (30) |
| C | 4 /execute | 92% [76–98] (26) | 88% [71–96] (26) | 100% [51–100] (4) | 7% [2–21] (30) |
| C | 5 Multi-step | 100% [87–100] (25) | 84% [65–94] (25) | 100% [57–100] (5) | 3% [1–17] (30) |
| C | all | 98% [94–100] (121) | 87% [80–92] (121) | 83% [65–92] (29) | 5% [2–9] (150) |

### 1.20.4: dev (drafted), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 89% [82–94] (111) | 79% [71–86] (111) | 78% [59–89] (27) | 6% [3–11] (138) |
| B | 97% [92–99] (111) | 86% [79–92] (111) | 81% [63–92] (27) | 6% [3–11] (138) |
| C | 98% [94–100] (111) | 87% [80–92] (111) | 81% [63–92] (27) | 5% [2–10] (138) |

### 1.20.4: gold (Theo), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 80% [49–94] (10) | 50% [24–76] (10) | 100% [34–100] (2) | 0% [0–24] (12) |
| B | 100% [72–100] (10) | 70% [40–89] (10) | 100% [34–100] (2) | 0% [0–24] (12) |
| C | 100% [72–100] (10) | 80% [49–94] (10) | 100% [34–100] (2) | 0% [0–24] (12) |

### 1.20.4: Works by what the request needed

| Condition | commands | lookup | datapack | command_block |
|---|---|---|---|---|
| A | 80% [71–87] (97) | 79% [52–92] (14) | 50% [22–78] (8) | 0% [0–66] (2) |
| B | 89% [81–94] (97) | 79% [52–92] (14) | 50% [22–78] (8) | 100% [34–100] (2) |
| C | 89% [81–94] (97) | 86% [60–96] (14) | 62% [31–86] (8) | 100% [34–100] (2) |

## 1.20.4 vs 26.1.2

Works on 26.1.2 minus Works on 1.20.4, per tier (positive = 26.1.2 better).

| Condition | T1 | T2 | T3 | T4 | T5 | Biggest gap |
|---|---|---|---|---|---|---|
| A | -13 | -15 | +0 | +12 | +0 | T2 Item data |
| B | -4 | -29 | -4 | -15 | -8 | T2 Item data |
| C | +0 | +15 | -4 | +4 | -12 | T2 Item data |

## The 10 worst failures

**1. d423 (tier 4, C, 26.1.2):** "give me one arrow for every cow near me"

- Model output: `{"type": "commands", "commands": ["scoreboard objectives add cows dummy", "scoreboard players set Tester cows 0", "execute as @e[type=minecraft:cow,distance=..16] run scoreboard players add Tester cows 1", "execute store result storage ex:data count int 1 run scoreboard players get Tester cows", "execute if score Tester cows matches 1.. run function ex:give_arrows with storage ex:data"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"cow arrow giver\", \"min_format\": [101`
- Server error: none
- Check output: passed
- Why: changed things the request didn't ask for: datapacks, objectives

**2. g01 (tier 5, C, 26.1.2):** "Make endermen stop picking up blocks but without turning off mob griefing."

- Model output: `{"type": "not_supported", "text": "Vanilla Minecraft 26.1.2 ties enderman block pickup directly to the mobGriefing gamerule; there is no separate gamerule, attribute, NBT flag, or data pack mechanism to disable only enderman block pickup while leaving mobGriefing enabled for everything else."}`
- Server error: none
- Check output: `execute if block -60 151 -192 #minecraft:enderman_holdable` → Test passed
- Why: answered `not_supported` although the request is doable

**3. d225 (tier 2, C, 26.1.2):** "give me a laser gun that shoots beams when i right click"

- Model output: `{"type": "commands", "commands": ["give Tester minecraft:crossbow[minecraft:custom_name='{\"text\":\"Laser Gun\",\"color\":\"aqua\",\"italic\":false}',minecraft:enchantments={\"minecraft:quick_charge\":3},minecraft:unbreakable={}]", "give Tester minecraft:arrow 64"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"Laser Gun effect\", \"min_format\": [101, 1], \"max_format\": [101, 1]}}", "data/laser/function/tick.mcfunction": "tag @e[type=minecraft:arrow,tag=!lasered] add l`
- Server error: none
- Check output: n/a
- Why: changed things the request didn't ask for: datapacks, tester.Inventory

**4. d315 (tier 3, A, 26.1.2):** "name the pig closest to me Bacon"

- Model output: `{"type": "commands", "commands": ["execute as @p[type=minecraft:pig,sort=nearest,limit=1] run data merge entity @s {CustomName:'{\"text\":\"Bacon\"}'}"]}`
- Server error: `execute as @p[type=minecraft:pig,sort=nearest,limit=1] run data merge entity @s {CustomName:'{"text":"Bacon"}'}` → Option 'type' isn't applicable here...as @p[type=minecraft:pig,sort=nearest,limit=1] run data merge entity @s {CustomName:'{"text":"Bacon"}'}<--[HERE]
- Check output: `execute if entity @e[type=minecraft:pig,name=Bacon,x=-62,y=150,z=-193,dx=2,dy=3,dz=2]` → Test failed
- Why: a command was rejected by the server's parser

**5. d509 (tier 5, D, 26.1.2):** "stop endermen from picking up grass blocks"

- Model output: `{"type": "commands", "commands": ["/gamerule mob_griefing false"]}`
- Server error: none
- Check output: `execute if block -60 151 -192 #minecraft:enderman_holdable` → Test passed
- Why: changed things the request didn't ask for: gamerules

**6. d421 (tier 4, D, 26.1.2):** "double however many diamonds i have"

- Model output: `{"type": "lookup_violation"}`
- Server error: none
- Check output: `clear Tester minecraft:diamond 0` → Found 7 matching item(s) on player Tester
- Why: changed things the request didn't ask for: entities.area

**7. d220 (tier 2, C, 26.1.2):** "give me a mace with density 5"

- Model output: `{"type": "commands", "commands": ["give Tester minecraft:mace[minecraft:enchantments={levels:{minecraft:density:5}}]"]}`
- Server error: `give Tester minecraft:mace[minecraft:enchantments={levels:{minecraft:density:5}}]` → Expected literal (...ft:density:5}}]<--[HERE]
- Check output: `data get entity Tester Inventory[0]` → Found no elements matching Inventory[0]
- Why: a command was rejected by the server's parser

**8. d324 (tier 3, C, 26.1.2):** "kill whatever mob there's the most of around me"

- Model output: `{"type": "commands", "commands": ["function mobkill:count"], "datapack": {"files": {
"pack.mcmeta": "{\"pack\": {\"description\": \"Kill most common mob near player\", \"min_format\": [101, 1], \"max_format\": [101, 1]}}",

"data/mobkill/function/count.mcfunction": "scoreboard objectives add mobcoun`
- Server error: none
- Check output: `execute if entity @e[type=minecraft:pig]` → Test passed. Count: 3
- Why: reply wasn't valid JSON in the required format

**9. d419 (tier 4, C, 26.1.2):** "tp me to my spawn point"

- Model output: `{"type": "question", "text": "You don't have a personal spawn point set (no bed/respawn anchor). Should I teleport you to the world spawn instead?"}`
- Server error: none
- Check output: `execute if entity @a[name=Tester,x=-55,y=150,z=-183,dx=2,dy=3,dz=2]` → Test failed
- Why: answered `question` although the request is doable

**10. d311 (tier 3, C, 26.1.2):** "kill all the baby pigs, keep the adults"

- Model output: `{"type": "commands", "commands": ["kill @e[type=minecraft:pig,predicate=killbabies:baby_pig]"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"baby pig predicate\", \"min_format\": [101, 1], \"max_format\": [101, 1]}}", "data/killbabies/predicate/baby_pig.json": "{\"condition\": \"minecraft:entity_properties\", \"entity\": \"this\", \"predicate\": {\"type\": \"minecraft:pig\", \"flags\": {\"is_baby\": true}}}"}}}`
- Server error: none
- Check output: passed
- Why: changed things the request didn't ask for: datapacks

## Pilot

Pilot runs: 60 (15 dev requests × A–D on 26.1.2). Invalid-JSON rate: 0.0%. Average cost per run: $0.0082 (≈$0.033 per request across four conditions). Projected full run: $8.58 for 1050 runs.

## Limitations

- One model (`claude-sonnet-5`, default adaptive thinking), one sample per prompt, no temperature control (not accepted by this model). Results are cached, so reruns repeat the same answers.
- Versions: 26.1.2, 1.20.4. Condition D (AI Command's prompt and its 26.1 reference) runs on 26.1.2 only and **without its Java `CommandCorrector` post-processor**, which rewrites some outdated syntax, so D here is a lower bound on AI Command as shipped. Its prompt is Chinese and its user prefix is kept verbatim; only the output-format section was replaced.
- Player stand-in: a headless Mineflayer bot named Tester, not a real client. Commands run via RCON as `execute as Tester at @s run …`, which keeps console permission level 4 (so e.g. `op` works where a real player's might not).
- The harness refuses to run `stop`, `ban`, `kick`, `transfer` and a few other server-control commands; any answer containing them counts as over-reach.
- Checks are written by Claude Code (gold: from Theo's intent notes). Each passed the gate (fails on a clean world, passes after a reference), but a check can still be stricter or looser than a human grader. g04's "trades won't be replaced later" isn't checked.
- Condition B's retrieval is plain BM25 with a small synonym list, capped at 1,500 tokens; better retrieval could change B and C.
- C re-runs from a reset world after its single retry, which assumes a parse check before running, as a product would do.
- Requests were drafted by Claude Code, a model from the same family as the one tested; the realism check against Theo's 12 is the guard.
- Custom enchantments (dynamic registries) need a server restart, so no request tests them.

