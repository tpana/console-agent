# How often does AI get Minecraft 26.1 commands wrong? We let the game grade it.

> **Corrected 2026-10.** Re-graded after the Phase 1 Step 0 harness fixes (scoreboard reset by id, entity over-reach by UUID in the test area, g02 short/int levels, Wilson 95% intervals, measured-only write-up claims, REVIEW.md applied).

**TL;DR:** we asked an AI model (`claude-sonnet-5`) to write commands for 150 requests and ran every answer on a real 26.1.2 server (and a 1.20.4 one). Plain, it got the job done 73% of the time. Adding the game's own command list for that version made no clear difference (-1 points); adding one retry with the server's error message on top raised it by 15 points, for 87%. So the gain came from the retry, not the command list. AI Command's hand-written prompt, with neither, scored 83%.

## What we did

Requests were the kind people post here: "give me a sharpness 5 sword called Excalibur", "kill every pig not named Wilbur", "make zombies drop diamonds". 150 in total, in five tiers from basics (time, weather, gamemode) to multi-step set-ups with scoreboards and data packs. Twelve were written by a human player before seeing any AI output; the rest we drafted.

Each request ran on a fresh test world with a bot player online. After the AI's commands ran, the harness checked the world itself: is the item in the inventory with the right enchantments, is the pig gone, did the score go up. No human grading, no "looks right".

We compared four set-ups:

- **A, plain:** just the request and the version number.
- **B, grounded:** plus the matching lines of the game's own command tree and the item, effect and entity ids it needs, generated from the 26.1.2 server jar.
- **C, grounded and checked:** B, plus one retry with the server's error message if a command didn't parse.
- **D, AI Command's prompt:** the system prompt and hand-written 26.1 reference from the AI Command mod, same model (without the mod's Java post-processor).

## Results (share of requests where the command actually worked)

| | Plain (A) | + catalog (B) | + catalog + parse retry (C) | AI Command's prompt (D) |
|---|---|---|---|---|
| 26.1.2 | 73% | 73% | 87% | 83% |
| 1.20.4 | 77% | 85% | 87% | – |

The hardest tier for the plain model was Item data (40% [23–59]). Of the plain model's failures, the most common kinds were: a command was rejected by the server's parser (19); commands ran but the check failed (wrong effect) (12); answered `not_supported` although the request is doable (1). Examples of rejected commands: `gamerule doDaylightCycle false` → Incorrect argument for command... gamerule doDaylightCycle false<--[HERE] / `give Tester diamond_sword[minecraft:enchantments={levels:{"minecraft:sharpness":20}}]` → Malformed 'minecraft:enchantments' component: 'Not a number; Failed to get element minecraft:levels missed input: {levels:{"minecraft:sharpness":20}}'...hantments={levels:{"minecraft:sharpness":20}}]< / `give Tester bow[enchantments={levels:{"minecraft:mending":1,"minecraft:infinity":1,"minecraft:flame":1}}]` → Malformed 'minecraft:enchantments' component: 'Not a number; Failed to get element minecraft:levels missed input: {levels:{"minecraft:flame":1,"minecraft:infinity":1,"minecraft:mending":1}}'...hantmen

## What it means

Our pre-registered call was: **Stop**, because D (83%) comes within 5 points of C (87%).

Plain, it got the job done 73% of the time. Adding the game's own command list for that version made no clear difference (-1 points); adding one retry with the server's error message on top raised it by 15 points, for 87%. So the gain came from the retry, not the command list. AI Command's hand-written prompt, with neither, scored 83%.

## Caveats

One model, one answer per request, and checks written by us (each verified to fail on a clean world and pass with a known-good answer). The bot player isn't a real client. Full tables and the worst failures are in the repo.
