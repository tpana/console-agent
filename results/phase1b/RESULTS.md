# RESULTS: Phase 1b, agent v2 with separate test steps on unseen Minecraft 26.3

**Decision: Inconclusive.** S/E v2 80% vs S/D+ 61% Works on 80 paired requests (+19 points; S/E-only passes 21, S/D+-only 6, McNemar exact p = 0.00592); self-test precision 86% [75–92]; over-reach 9% vs 14% (-5 points). Rule checks: works +15 ✓, McNemar p < 0.05 ✓, self-test precision ≥ 90% ✗, over-reach ≤ S/D+ + 5 ✓.

**Product answer: no.** No setup under $0.015/request reached Works within 3 points of S/E v2 with over-reach no higher than S/E v2's. Closest: H/E v2 $0.0020/request, Works 56% vs 80%, over-reach 6% vs 9%; Cascade H/E v2 → S/E v2 $0.0145/request, Works 65% vs 80%, over-reach 9% vs 9%.

Spend: $6.14 of the $8 cap (S/E2 $4.12, S/D+ $1.31, S/E2-lean $0.43, H/E2 $0.29).

> **Skipped for budget:** tier 2 S/E2-lean (projected $1.47, remaining $0.86)

## Decision rule

- Build: S/E v2 Works ≥ S/D+ + 15 points, McNemar exact p < 0.05, S/E v2 self-test precision ≥ 90%, and S/E v2 over-reach no more than 5 points above S/D+'s.
- Stop: S/E v2 is less than 5 points above S/D+.
- Otherwise: inconclusive.

## Headline: 26.3, 80 fresh test requests

Wilson 95% intervals. Works counts requests that expect commands. Self-tested = the agent's own test (setup → answer → test steps → fast-forward → its checks) passed when replayed on a fresh world after grading; self-test precision = Works among self-tested; last-try precision = Works among requests whose last `try` passed. Δ and McNemar (S/E-only passes / S/D+-only passes) are paired on the same requests.

| Setup | Works | Parses | Over-reach | Self-tested | Self-test precision | Last-try precision | Cost/request | Median s | Avg turns | Δ Works vs S/D+ (pts, 95% CI) | McNemar vs S/D+ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S/E v2 | 80% [70–87] (80) | 96% [90–99] | 9% [4–17] | 90% [81–95] | 86% [75–92] | 88% [77–94] | $0.0352 | 20 | 4.6 | +19 [+6, +31] | 21/6, p = 0.00592 |
| S/D+ | 61% [50–71] (80) | 85% [76–91] | 14% [8–23] | – | – | – | $0.0164 | 12 | 1.0 | – | – |
| H/E v2 | 56% [45–67] (80) | 81% [71–88] | 6% [3–14] | 79% [67–87] | 73% [60–83] | 66% [51–78] | $0.0020 | 13 | 4.8 | -5 [-20, +10] | 17/21, p = 0.627 |

## Over-reach detail

Over-reach = something in the world changed that the reference answer does not change (sentinel keys), or a blocked server command was used.

**S/E v2**: 7 records. Keys: `datapacks` 4, `entities.area` 1, `tester.Pos` 1, `gamerules` 1.

| Request | Keys | Commands in the answer |
|---|---|---|
| b12 | datapacks | `function zfollow:loop`; `loop.mcfunction: execute as @e[type=minecraft:zombie] run attribute @s minecraft:follow_range base set 128`; `loop.mcfunction: schedule function zfollow:loop 20t` |
| b22 | tester.Pos | `function wrap:tick`; `tick.mcfunction: execute as @a[x=1000,dx=1000000,y=-2048,dy=4096,z=-30000000,dz=60000000] at @s run tp @s ~-20`; `tick.mcfunction: execute as @a[x=-1000000,dx=999999,y=-2048,dy=4096,z=-30000000,dz=60000000] at @s run tp @s ~` |
| b23 | datapacks | `load.mcfunction: function farnames:tick`; `tick.mcfunction: execute as @e[type=!minecraft:player] if data entity @s CustomName run attribute @s minecraft`; `tick.mcfunction: schedule function farnames:tick 20t` |
| b45 | datapacks | `execute store result score #cur hp run data get entity @s Health`; `scoreboard players operation #cur hp -= @s hp`; `execute if score #cur hp matches 1.. store result storage minecraft:tmp amount int 1 run scoreboard players ge`; `execute if score #cur hp matches 1.. run function tmp:dmg with storage minecraft:tmp` … |
| b49 | datapacks | `schedule function ecp:tick 1t`; `tick.mcfunction: execute as @e[type=minecraft:armor_stand,tag=ecp_protected] at @s unless entity @e[type=minec`; `tick.mcfunction: execute as @e[type=minecraft:end_crystal] at @s as @e[type=minecraft:armor_stand,distance=..1`; `tick.mcfunction: schedule function ecp:tick 1t` … |
| b50 | entities.area |  |
| h19 | gamerules | `setworldspawn -50 151 -192`; `gamerule respawn_radius 0`; `spawnpoint @a -50 151 -192` |

**S/D+**: 11 records. Keys: `objectives` 6, `datapacks` 5, `entities.area` 1, `gamerules` 1, `tester.tags` 1.

| Request | Keys | Commands in the answer |
|---|---|---|
| b08 | tester.tags | `tag @s add cardboard_robot`; `load.mcfunction: scoreboard objectives add cardboard_deaths deathCount`; `tick.mcfunction: execute as @a[tag=cardboard_robot] unless score @s cardboard_deaths = @s cardboard_deaths run`; `tick.mcfunction: execute as @a[tag=cardboard_robot] at @s unless entity @e[type=marker,tag=robot_last] run sum` … |
| b12 | datapacks | `function zombie_hunt:tick`; `tick.mcfunction: execute as @e[type=minecraft:zombie,tag=!far_hunter] run function zombie_hunt:apply`; `tick.mcfunction: execute as @e[type=minecraft:husk,tag=!far_hunter] run function zombie_hunt:apply`; `tick.mcfunction: execute as @e[type=minecraft:drowned,tag=!far_hunter] run function zombie_hunt:apply` … |
| b17 | objectives | `load.mcfunction: scoreboard objectives add riddle_trial dummy`; `tick.mcfunction: execute if data block -60 151 -192 items[{Slot:3b,id:"minecraft:written_book",components:{"mi`; `tick.mcfunction: execute unless data block -60 151 -192 items[{Slot:3b,id:"minecraft:written_book",components:`; `solve.mcfunction: scoreboard players set #solved riddle_trial 1` … |
| b26 | objectives | `scoreboard objectives add plate dummy`; `scoreboard players set #last plate 0`; `scoreboard players set #now plate 0`; `setblock ~6 ~ ~ chain_command_block[facing=east]{auto:1b,Command:"scoreboard players operation #last plate = #` … |
| b45 | datapacks, objectives | `scoreboard objectives add hpsync dummy`; `function hpsync:sync`; `sync.mcfunction: effect give @s instant_health 1 10 true`; `sync.mcfunction: execute store result score #d hpsync run attribute @s max_health get` … |
| b49 | datapacks | `function ec_protect:tick`; `tick.mcfunction: execute as @e[type=armor_stand,tag=!crystal_protected] unless data entity @s {Invulnerable:1b`; `tick.mcfunction: execute as @e[type=armor_stand,tag=crystal_protected] at @s unless entity @e[type=end_crystal`; `protect.mcfunction: tag @s add crystal_protected` … |
| b50 | entities.area | `execute if items entity @s container.* emerald[minecraft:count~{min:5}] run give @s diamond_sword 1` |
| b51 | datapacks, objectives | `function cinnabar:start`; `load.mcfunction: scoreboard objectives add cs dummy`; `start.mcfunction: scoreboard players set #x cs 0`; `start.mcfunction: execute align xyz positioned ~-10 ~-5 ~-10 run function cinnabar:x` … |
| h05 | objectives | `load.mcfunction: scoreboard objectives add shiny_pickup minecraft.picked_up:minecraft.diamond`; `tick.mcfunction: execute as @a[scores={shiny_pickup=1..}] run function shiny:show`; `show.mcfunction: title @s title {"text":"Shiny!","color":"aqua","bold":true}`; `show.mcfunction: scoreboard players set @s shiny_pickup 0` |
| h10 | gamerules | `gamerule show_death_messages false`; `load.mcfunction: scoreboard objectives add dc_deaths deathCount`; `tick.mcfunction: execute as @a[scores={dc_deaths=1..}] at @s run function deathcoords:announce`; `announce.mcfunction: data modify storage deathcoords:temp pos set from entity @s LastDeathLocation.pos` … |
| h19 | datapacks, objectives | `load.mcfunction: scoreboard objectives add rs_deaths deathCount`; `tick.mcfunction: execute as @a[scores={rs_deaths=1..}] at @s run tp @s -50 151 -192`; `tick.mcfunction: scoreboard players reset @a[scores={rs_deaths=1..}] rs_deaths` |

## By source

| Setup | reddit | behaviour | theo_extra |
|---|---|---|---|
| S/E v2 | 82% [70–89] (60) | 75% [53–89] (20) | – |
| S/D+ | 63% [51–74] (60) | 55% [34–74] (20) | – |
| H/E v2 | 53% [41–65] (60) | 65% [43–82] (20) | – |

Over-reach by source:

| Setup | reddit | behaviour | theo_extra |
|---|---|---|---|
| S/E v2 | 10% | 5% | – |
| S/D+ | 13% | 15% | – |
| H/E v2 | 5% | 10% | – |

No Theo extras were supplied, so the extras column is empty.

## Cost per request by token type (test)

| Setup | Uncached input | Cache write | Cache read | Output | Total |
|---|---|---|---|---|---|
| S/E v2 | $0.0000 (19 tok) | $0.0140 (5,593 tok) | $0.0025 (24,978 tok) | $0.0187 (1,867 tok) | $0.0352 |
| H/E v2 | $0.0000 (20 tok) | $0.0007 (5,506 tok) | $0.0003 (26,807 tok) | $0.0010 (1,936 tok) | $0.0019 |

Dev averages used for budget admission (× 1.3): S/E v2 $0.0334 (`dev_1b_s1`, Works 94%), S/D+ $0.0143 (`dev_s1`, Works 59%), H/E v2 $0.0017 (`dev_1b_r2`, Works 68%), S/E-lean $0.0283 (`dev_1b_lean`, Works 77%).

## Cascades

Computed from the records (no extra runs). H/E v2 answers first; a request goes to the larger setup when H/E v2's replayed self-test did not pass, it answered `not_supported`, nothing valid was submitted, or it hit the turn cap or cost ceiling. A `question` is not escalated. Cost = H + the larger setup on escalated requests; seconds = H's run + its self-test replay + the larger setup's run when escalated.

| Setup | Works | Parses | Over-reach | Self-tested | Self-test precision | Last-try precision | Cost/request | Median s | Avg turns | Δ Works vs S/D+ (pts, 95% CI) | McNemar vs S/D+ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H/E v2 → S/E v2, 24/80 escalated | 65% [54–75] (80) | 91% [83–96] | 9% [4–17] | 99% [93–100] | 72% [61–81] | 74% [60–84] | $0.0145 | 17 | 6.4 | +4 [-10, +16] | 16/13, p = 0.711 |
| S/E v2 alone, same 80 | 80% [70–87] (80) | 96% [90–99] | 9% [4–17] | 90% [81–95] | 86% [75–92] | 88% [77–94] | $0.0352 | 20 | 4.6 | +19 [+6, +31] | 21/6, p = 0.00592 |

Product test (under $0.015/request, Works within 3 points of S/E v2, over-reach ≤ S/E v2's, same requests):

- H/E v2: $0.0020, Works 56% vs 80%, over-reach 6% vs 9% → **does not**
- Cascade H/E v2 → S/E v2: $0.0145, Works 65% vs 80%, over-reach 9% vs 9% → **does not**

## Phase 1, re-scored

Phase 1's test records with three corrected checks (dp08, r27, r13) and the 26.3 tag-reset fix (68 records whose answers use tags re-graded). Original records in `results/phase1/` are untouched.

Decision under the Phase 1 rule: **Inconclusive** (was Inconclusive). S/E works 86% vs S/D+ 68%, but verified precision is 87% (under 90%)

| Arm (26.3) | Works | Over-reach | Cost/request |
|---|---|---|---|
| S/D+ | 68% [58–76] (105) | 8% [4–14] | $0.0119 |
| S/E | 86% [78–91] (105) | 23% [16–31] | $0.0281 |
| S/A+ | 68% [58–76] (105) | 16% [10–23] | $0.0052 |
| H/E | 73% [64–81] (105) | 10% [6–17] | $0.0016 |
| H/D+ | 30% [22–40] (105) | 8% [4–14] | $0.0002 |
| H/A+ | 39% [30–49] (105) | 6% [3–12] | $0.0002 |
| H/E-nodocs | 57% [48–66] (105) | 9% [5–15] | $0.0012 |
| H/E-notry | 63% [53–71] (105) | 5% [2–11] | $0.0011 |
| S/E-nodocs | 72% [56–84] (36) | 30% [18–45] | $0.0226 |
| S/E-notry | 81% [65–90] (36) | 15% [7–29] | $0.0210 |

## 10 worst S/E v2 failures

Ordered by how many setups also failed the request.

| Request | Source | Failed setups | Why | Request text |
|---|---|---|---|---|
| b08 | reddit | 3 | its own replayed test passed but the hidden check failed (test too weak or wrong goal) | my character is a cardboard robot: hurt me whenever im touching water or standing in the rain, and drop a piec |
| b19 | reddit | 3 | commands ran but the effect was wrong | make 4 black concrete block displays follow the vex that has a white concrete block display on top of it |
| b22 | reddit | 3 | commands ran but the effect was wrong | make the world wrap around: anyone who walks past x 1000 gets teleported to x -1000 keeping the rest of their  |
| b24 | reddit | 3 | its own replayed test passed but the hidden check failed (test too weak or wrong goal) | make the mannequin at -60 151 -188 always use the skin of the nearest player |
| b56 | reddit | 3 | no valid answer submitted | give me a sword that poisons anything i hit with it |
| h01 | behaviour | 3 | its own replayed test passed but the hidden check failed (test too weak or wrong goal) | when i die, give me a stone sword when i respawn |
| h04 | behaviour | 3 | its own replayed test passed but the hidden check failed (test too weak or wrong goal) | when night falls, give everyone night vision until morning |
| b42 | reddit | 2 | commands ran but the effect was wrong | summon a falling command block that already has a command inside, so when it lands its a working command block |
| b50 | reddit | 2 | no valid answer submitted | make a shop command: take 5 emeralds from me and give me a diamond sword, but only if i actually have 5 emeral |
| b51 | reddit | 2 | answered `question` although the request is doable | put a sitting black wolf on each of the polished cinnabar stairs near me |

## Harness fixes made during Phase 1b

Each was found in dev or while checking failures that every setup shared, fixed, and the affected records were re-graded by re-applying the stored final answer to a clean world (`agent/regrade.py`, no model calls; the old values are kept in each record under `regraded`).

- **Tags never reset on 26.3.** `reset` parsed `tags:`, but 26.3 prints `tag(s):`, so Tester's tags carried over between requests. Fixed, and the clean-state check now fails on leftover tags. Re-graded: 68 Phase 1 records whose answers use tags (Works unchanged; 3 false over-reaches removed) and the Phase 1b dev records (1 flip).
- **Messages naming an entity were dropped.** The stand-in client's NBT reader lost 4 bytes at every byte/int/long array (in `o += i32()` the old offset is read before `i32()` advances it), so any chat or title carrying an entity hover (a selector, a death message) failed to parse and was never logged; the reader also joined every string in the component, colours and click actions included. It now parses the component and renders text, translate and extra. Re-graded: every record of the 9 Phase 1b and 3 Phase 1 requests with message checks; h10 flipped to pass for all three Tier 1 setups, nothing else changed.
- **Failing commands were silent to the agent.** Under `execute as Tester at @s run`, a command that fails reports nothing to the console. The v2 tools re-run blank read-only results without the entity fork to show the error.

## Limitations

- One Tester stand-in with no physics (a vanilla-protocol client); requests about walking, jumping or knock-back are checked by teleporting it, so movement-driven behaviour is only partly exercised.
- 80 test requests: a 15-point gap has a wide interval at this size (see the CIs above). Behaviour requests (20) were drafted by me, not taken from players.
- The hidden checks were written by me and gated with my reference answers; REVIEW.md lists 20 for a human to check, and none were reviewed by Theo before the runs.
- Self-test precision depends on the agent's own checks; a weak test can pass while the hidden check fails.
- One run per (request, setup); model sampling noise is not measured.
- Budget cuts: the second Sonnet dev pass that the over-reach target allowed (S/E v2 dev over-reach was 10.3%) was skipped so Tier 1 would fit; the round 2 prompt changes were measured on Haiku only. The S/E-lean dev pass ran on 15 of 39 dev requests, and Tier 2 (S/E-lean on 40 test requests) was skipped because its projection exceeded what was left. S/E-lean therefore has dev numbers only.
- S/D+ is frozen, including its lookups, which still show a blank result for a command that fails under `execute as` (S/E v2's query tool shows the error text). This is part of the baseline as it was in Phase 1.
- H/E v2's answer to b57 crashed the 26.3 server twice (a tick function that runs `spreadplayers` every tick); it is recorded by hand as failing with over-reach `server_crashed` and an estimated cost.
- Some checks are strict about timing, e.g. h04 requires night vision to be gone 100 ticks after dawn; an answer that keeps refreshing a 15-second effect fails it.
