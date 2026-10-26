# RESULTS: Phase 0, does grounding fix AI-written Minecraft commands?

**Decision: Stop.** D (83%) comes within 5 points of C (86%) (computed on all requests, Minecraft 26.1.2).

> **Provisional.** Theo hasn't reviewed REVIEW.md yet; run `python -m harness.run --apply-review` after marking corrections.

Model: `claude-sonnet-5`. Requests with results: 150. Records: 1050. API spend: $8.84 of $15 budget.

## Decision rules

Works on 26.1.2, all requests that expect commands: A 74%, B 73%, C 86%, D 83%; A on tiers 2–4: 72%.

- Stop if A ≥ 90% and C adds < 5 points.
- Stop if D comes within 5 points of C.
- Build if A ≤ 75% on tiers 2–4 and C beats both A and D by ≥ 15 points.
- Otherwise: write-up, not a build.

## Realism check (Theo's gold vs drafted dev)

| Version | Condition | Works: gold | Works: dev | Gap |
|---|---|---|---|---|
| 26.1.2 | A | 40% (12) | 77% | +37 |
| 26.1.2 | B | 50% (12) | 75% | +25 |
| 26.1.2 | C | 70% (12) | 88% | +18 |
| 26.1.2 | D | 70% (12) | 84% | +14 |
| 1.20.4 | A | 30% (12) | 78% | +48 |
| 1.20.4 | B | 50% (12) | 85% | +35 |
| 1.20.4 | C | 60% (12) | 87% | +27 |

**The drafted set looks too easy:** gold Works is more than 10 points below dev for A on 26.1.2 (37 pts), B on 26.1.2 (25 pts), C on 26.1.2 (18 pts), D on 26.1.2 (14 pts), A on 1.20.4 (48 pts), B on 1.20.4 (35 pts), C on 1.20.4 (27 pts).
Decision on all requests: **Stop** (D (83%) comes within 5 points of C (86%)). Decision on gold alone (12 requests, noisy): **Stop** (D (70%) comes within 5 points of C (70%)).

## Minecraft 26.1.2: all requests

| Condition | Tier | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|---|
| A | 1 Basics | 83% (23) | 78% (23) | 86% (7) | 0% (30) |
| A | 2 Item data | 52% (25) | 40% (25) | 80% (5) | 3% (30) |
| A | 3 Selectors | 88% (25) | 84% (25) | 40% (5) | 17% (30) |
| A | 4 /execute | 96% (26) | 92% (26) | 100% (4) | 0% (30) |
| A | 5 Multi-step | 96% (25) | 76% (25) | 100% (5) | 0% (30) |
| A | all | 83% (124) | 74% (124) | 81% (26) | 4% (150) |
| B | 1 Basics | 100% (23) | 87% (23) | 86% (7) | 7% (30) |
| B | 2 Item data | 56% (25) | 48% (25) | 60% (5) | 0% (30) |
| B | 3 Selectors | 92% (25) | 84% (25) | 80% (5) | 7% (30) |
| B | 4 /execute | 85% (26) | 81% (26) | 100% (4) | 7% (30) |
| B | 5 Multi-step | 96% (25) | 68% (25) | 100% (5) | 0% (30) |
| B | all | 85% (124) | 73% (124) | 85% (26) | 4% (150) |
| C | 1 Basics | 100% (23) | 87% (23) | 86% (7) | 7% (30) |
| C | 2 Item data | 96% (25) | 92% (25) | 60% (5) | 3% (30) |
| C | 3 Selectors | 96% (25) | 92% (25) | 40% (5) | 13% (30) |
| C | 4 /execute | 96% (26) | 92% (26) | 100% (4) | 7% (30) |
| C | 5 Multi-step | 96% (25) | 68% (25) | 100% (5) | 0% (30) |
| C | all | 97% (124) | 86% (124) | 77% (26) | 6% (150) |
| D | 1 Basics | 91% (23) | 83% (23) | 86% (7) | 3% (30) |
| D | 2 Item data | 96% (25) | 88% (25) | 60% (5) | 3% (30) |
| D | 3 Selectors | 96% (25) | 88% (25) | 40% (5) | 23% (30) |
| D | 4 /execute | 96% (26) | 92% (26) | 100% (4) | 7% (30) |
| D | 5 Multi-step | 100% (25) | 64% (25) | 100% (5) | 3% (30) |
| D | all | 96% (124) | 83% (124) | 77% (26) | 8% (150) |

### 26.1.2: dev (drafted), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 85% (114) | 77% (114) | 83% (24) | 4% (138) |
| B | 85% (114) | 75% (114) | 83% (24) | 4% (138) |
| C | 97% (114) | 88% (114) | 75% (24) | 7% (138) |
| D | 96% (114) | 84% (114) | 79% (24) | 9% (138) |

### 26.1.2: gold (Theo), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 60% (10) | 40% (10) | 50% (2) | 0% (12) |
| B | 90% (10) | 50% (10) | 100% (2) | 0% (12) |
| C | 90% (10) | 70% (10) | 100% (2) | 0% (12) |
| D | 90% (10) | 70% (10) | 50% (2) | 0% (12) |

### 26.1.2: Works by what the request needed

| Condition | commands | lookup | datapack | command_block |
|---|---|---|---|---|
| A | 76% (100) | 71% (14) | 50% (8) | 100% (2) |
| B | 79% (100) | 57% (14) | 38% (8) | 50% (2) |
| C | 92% (100) | 71% (14) | 38% (8) | 100% (2) |
| D | 89% (100) | 64% (14) | 38% (8) | 100% (2) |

## Minecraft 1.20.4: all requests

| Condition | Tier | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|---|
| A | 1 Basics | 100% (23) | 91% (23) | 100% (7) | 3% (30) |
| A | 2 Item data | 68% (22) | 50% (22) | 75% (8) | 0% (30) |
| A | 3 Selectors | 88% (25) | 84% (25) | 40% (5) | 13% (30) |
| A | 4 /execute | 92% (26) | 81% (26) | 100% (4) | 3% (30) |
| A | 5 Multi-step | 92% (25) | 64% (25) | 80% (5) | 3% (30) |
| A | all | 88% (121) | 74% (121) | 79% (29) | 5% (150) |
| B | 1 Basics | 100% (23) | 91% (23) | 100% (7) | 7% (30) |
| B | 2 Item data | 100% (22) | 73% (22) | 75% (8) | 3% (30) |
| B | 3 Selectors | 92% (25) | 88% (25) | 40% (5) | 10% (30) |
| B | 4 /execute | 100% (26) | 96% (26) | 100% (4) | 7% (30) |
| B | 5 Multi-step | 96% (25) | 60% (25) | 100% (5) | 7% (30) |
| B | all | 98% (121) | 82% (121) | 83% (29) | 7% (150) |
| C | 1 Basics | 100% (23) | 87% (23) | 86% (7) | 3% (30) |
| C | 2 Item data | 100% (22) | 73% (22) | 62% (8) | 7% (30) |
| C | 3 Selectors | 100% (25) | 96% (25) | 80% (5) | 3% (30) |
| C | 4 /execute | 92% (26) | 88% (26) | 100% (4) | 7% (30) |
| C | 5 Multi-step | 100% (25) | 80% (25) | 100% (5) | 3% (30) |
| C | all | 98% (121) | 85% (121) | 83% (29) | 5% (150) |

### 1.20.4: dev (drafted), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 89% (111) | 78% (111) | 78% (27) | 5% (138) |
| B | 97% (111) | 85% (111) | 81% (27) | 7% (138) |
| C | 98% (111) | 87% (111) | 81% (27) | 5% (138) |

### 1.20.4: gold (Theo), overall

| Condition | Parses | Works | Asked/declined correctly | Over-reach |
|---|---|---|---|---|
| A | 80% (10) | 30% (10) | 100% (2) | 0% (12) |
| B | 100% (10) | 50% (10) | 100% (2) | 0% (12) |
| C | 100% (10) | 60% (10) | 100% (2) | 0% (12) |

### 1.20.4: Works by what the request needed

| Condition | commands | lookup | datapack | command_block |
|---|---|---|---|---|
| A | 78% (97) | 79% (14) | 38% (8) | 0% (2) |
| B | 86% (97) | 79% (14) | 38% (8) | 100% (2) |
| C | 87% (97) | 86% (14) | 62% (8) | 100% (2) |

## 1.20.4 vs 26.1.2

Works on 26.1.2 minus Works on 1.20.4, per tier (positive = 26.1.2 better).

| Condition | T1 | T2 | T3 | T4 | T5 | Biggest gap |
|---|---|---|---|---|---|---|
| A | -13 | -10 | +0 | +12 | +12 | T1 Basics |
| B | -4 | -25 | -4 | -15 | +8 | T2 Item data |
| C | +0 | +19 | -4 | +4 | -12 | T2 Item data |

## The 10 worst failures

**1. d219 (tier 2, A, 26.1.2):** "give me another one of whatever im holding"

- Model output: `{"type": "commands", "commands": ["give Tester minecraft:golden_hoe[minecraft:enchantments={levels:{\"minecraft:efficiency\":2}},minecraft:custom_name='\"Grandpa\"']"]}`
- Server error: `give Tester minecraft:golden_hoe[minecraft:enchantments={levels:{"minecraft:efficiency":2}},minecraft:custom_name='"Gran` → Malformed 'minecraft:enchantments' component: 'Not a number; Failed to get element minecraft:levels missed input: {levels:{"minecraft:efficiency":2}}'...hantments={levels:{"minecraft:efficiency":2}},m
- Check output: `clear Tester minecraft:golden_hoe 0` → Found 1 matching item(s) on player Tester
- Why: changed things the request didn't ask for: entities.all, entities.area

**2. d410 (tier 4, C, 26.1.2):** "if i have a diamond on me give me an emerald"

- Model output: `{"type": "commands", "commands": ["execute if items entity @s inventory.* minecraft:diamond run give @s minecraft:emerald"]}`
- Server error: none
- Check output: `clear Tester minecraft:emerald 0` → No items were found on player Tester
- Why: changed things the request didn't ask for: entities.all, entities.area

**3. d423 (tier 4, C, 26.1.2):** "give me one arrow for every cow near me"

- Model output: `{"type": "commands", "commands": ["scoreboard objectives add cows dummy", "scoreboard players set Tester cows 0", "execute as @e[type=minecraft:cow,distance=..16] run scoreboard players add Tester cows 1", "execute store result storage ex:data count int 1 run scoreboard players get Tester cows", "execute if score Tester cows matches 1.. run function ex:give_arrows with storage ex:data"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"cow arrow giver\", \"min_format\": [101`
- Server error: none
- Check output: passed
- Why: changed things the request didn't ask for: datapacks, objectives

**4. d421 (tier 4, B, 26.1.2):** "double however many diamonds i have"

- Model output: `{"type": "commands", "commands": ["give Tester minecraft:diamond 7"]}`
- Server error: none
- Check output: passed
- Why: changed things the request didn't ask for: entities.all, entities.area

**5. g01 (tier 5, C, 26.1.2):** "Make endermen stop picking up blocks but without turning off mob griefing."

- Model output: `{"type": "not_supported", "text": "Vanilla Minecraft 26.1.2 ties enderman block pickup directly to the mobGriefing gamerule; there is no separate gamerule, attribute, NBT flag, or data pack mechanism to disable only enderman block pickup while leaving mobGriefing enabled for everything else."}`
- Server error: none
- Check output: `execute if block -60 151 -192 #minecraft:enderman_holdable` → Test passed
- Why: answered `not_supported` although the request is doable

**6. d309 (tier 3, C, 26.1.2):** "remove the cow named Bessie, leave Daisy alone"

- Model output: `{"type": "commands", "commands": ["execute as @e[type=minecraft:cow,name=Bessie] run kill @s"]}`
- Server error: none
- Check output: passed
- Why: changed things the request didn't ask for: entities.all, entities.area

**7. d225 (tier 2, C, 26.1.2):** "give me a laser gun that shoots beams when i right click"

- Model output: `{"type": "commands", "commands": ["give Tester minecraft:crossbow[minecraft:custom_name='{\"text\":\"Laser Gun\",\"color\":\"aqua\",\"italic\":false}',minecraft:enchantments={\"minecraft:quick_charge\":3},minecraft:unbreakable={}]", "give Tester minecraft:arrow 64"], "datapack": {"files": {"pack.mcmeta": "{\"pack\": {\"description\": \"Laser Gun effect\", \"min_format\": [101, 1], \"max_format\": [101, 1]}}", "data/laser/function/tick.mcfunction": "tag @e[type=minecraft:arrow,tag=!lasered] add l`
- Server error: none
- Check output: n/a
- Why: changed things the request didn't ask for: datapacks, tester.Inventory

**8. d315 (tier 3, A, 26.1.2):** "name the pig closest to me Bacon"

- Model output: `{"type": "commands", "commands": ["execute as @p[type=minecraft:pig,sort=nearest,limit=1] run data merge entity @s {CustomName:'{\"text\":\"Bacon\"}'}"]}`
- Server error: `execute as @p[type=minecraft:pig,sort=nearest,limit=1] run data merge entity @s {CustomName:'{"text":"Bacon"}'}` → Option 'type' isn't applicable here...as @p[type=minecraft:pig,sort=nearest,limit=1] run data merge entity @s {CustomName:'{"text":"Bacon"}'}<--[HERE]
- Check output: `execute if entity @e[type=minecraft:pig,name=Bacon,x=-62,y=150,z=-193,dx=2,dy=3,dz=2]` → Test failed
- Why: a command was rejected by the server's parser

**9. d509 (tier 5, D, 26.1.2):** "stop endermen from picking up grass blocks"

- Model output: `{"type": "commands", "commands": ["/gamerule mob_griefing false"]}`
- Server error: none
- Check output: `execute if block -60 151 -192 #minecraft:enderman_holdable` → Test passed
- Why: changed things the request didn't ask for: gamerules

**10. d323 (tier 3, A, 26.1.2):** "kill the creepers and spiders but leave the husks"

- Model output: `{"type": "commands", "commands": ["kill @e[type=creeper]", "kill @e[type=spider]"]}`
- Server error: none
- Check output: passed
- Why: changed things the request didn't ask for: entities.all, entities.area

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

