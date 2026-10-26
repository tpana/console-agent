# We gave an AI agent a Minecraft version it had never seen. Here's how often its commands actually worked.

**TL;DR:** on 115 requests for Minecraft Java 26.3 (out since mid-September, after the models' training data), the agent version of Claude Sonnet (which can search 26.3's own docs, try commands on a test copy of the world and check the result before answering) got the job done 83% of the time. The same model with the best prompt we could find (AI Command's, plus one retry when the server rejects a command) got 67%. Our call: **inconclusive**.

## What we did

Same setup as our last post: every answer runs on a real server with a bot player, and the server grades it. A hidden check tests the world afterwards (is the item there with the right components, did the mob drop the loot, did the timer fire after two minutes of game time). Nobody grades by eye.

The requests: Theo's 12 hand-written ones, 45 real posts from this sub from the last month (paraphrased; we took every post in order that asked for something doable in vanilla Java and skipped showcases, Bedrock and mods), 25 version traps, 25 data pack and behaviour requests, and 8 that should get a question or a polite no.

Before running anything we asked both models, with no tools, about 10 things added in 26.3 (the sulfur cube, the cushion, the `villager_food` component, ...). They knew none of them.

## Results (share of requests where it actually worked, 26.3)

| Setup | Works | Cost per request |
|---|---|---|
| Sonnet, plain prompt | 66% | $0.005 |
| Sonnet, AI Command's prompt | 67% | $0.012 |
| Sonnet agent (docs + try + check) | 83% | $0.028 |
| Haiku, plain prompt | 39% | $0.000 |
| Haiku, AI Command's prompt | 30% | $0.000 |
| Haiku agent | 72% | $0.002 |
| Haiku agent without docs | 56% | $0.001 |
| Haiku agent without try | 62% | $0.001 |

Every setup got one retry when the server rejected a command, so the differences come from the docs and the try-and-check loop, not from retries.

On the real requests only (Theo's and this sub's), the agent got 78% and the prompt-only setup 64%.
When the agent submitted commands, its own checks passed 83% of the time, and when they passed, the hidden check agreed 84% of the time.
Taking tools away from the Haiku agent: without the docs it worked 56% of the time (vs 72%), and without try 62%.

We also ran the same requests on 26.1.2, a version the models have probably seen. There the gap was smaller: the agent got 87% and the prompt-only setup 80%. Moving to 26.3 cost the prompt-only setup 10 points and the agent 5, which is what you'd expect if the docs and the test runs stand in for knowledge the model doesn't have.

The cheapest model with the tools (72%, about $0.0016 a request) beat the bigger model with the prompt (67%, $0.012), though that difference isn't statistically clear on 105 requests.

Why not a clear yes: our rule also required that when the agent says "I checked, it works", it's right at least 90% of the time, so that a mod could trust it to act on its own. It was right 84% of the time; the traces of the misses are in the repo.

## What changed in 26.3 that trips models up

Things we hit while writing the reference answers, before any model ran: block states in display and falling-block NBT are now plain strings (`block_state:"minecraft:glass"`; the old `{Name:...}` silently gives you air), loot tables use `modifier` and a single `condition` instead of `functions`/`conditions`, conditions are keyed by `type`, a pack filter that removes a recipe must also remove its recipe advancement or the whole reload fails, and visible root advancements need a background.

## What it means

Our pre-registered rule said: **Inconclusive**, because S/E works 83% vs S/D+ 67%, but verified precision is 84% (under 90%).

## Caveats

One answer per request and setup. The bot player can't click, jump or move by itself, so posts that needed that were skipped. Checks are ours (each verified to fail on a fresh world and pass with a known-good answer). Full tables, traces and every skipped post with its reason are in the repo.
