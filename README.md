# console-agent

Minecraft commands are hard to get right. They're often obscure, and their formats change almost every version, so AI assistants that turn plain English into commands break when the game updates: the model only knows the versions it was trained on. This project is an agent that looks up docs for the exact version being played, tries its commands on a sandbox server and checks the result in the world before answering, plus an evaluation harness where the game itself grades every answer.

**Result.** On 80 fresh player requests for Minecraft Java 26.3, a version the models had not seen, a tool-using agent built on Claude Sonnet 5.5 gave answers that worked 80% of the time. The same model with the best existing prompt got 61% (+19 points, 95% CI +6 to +31, McNemar exact p = 0.006). The verdict fixed in advance is **inconclusive**: when the agent's own test passed, the answer was right 86% of the time, short of the 90% set as the bar for letting it act without a human check.

## The problem

Minecraft Java changes its command and data formats in almost every release: item NBT became data components in 1.20.5, enchantments became a flat map later, entity fields such as `ArmorItems` became `equipment`, and 26.3 changed loot-table keys again. A language model writes for the versions in its training data, so its commands are often rejected by the server, or accepted and silently wrong (a pig named, literally, `{"text":"Bacon"}`). Existing assistants use a hand-written reference for one version and don't check what their commands did.

## The agent

For each request the agent has up to 8 turns and four tools:

- **search**: about 4,300 short cards pinned to the exact version: command syntax, registries, tags with their members, item-component and entity schemas from [vanilla-mcdoc](https://github.com/SpyglassMC/vanilla-mcdoc) filtered to that version, data pack formats, verified change notes, vanilla data files from the server jar, and wiki excerpts. BM25 with id-aware tokens.
- **query**: up to 5 read-only commands on the live world.
- **try**: applies a candidate answer (commands and/or a data pack) on a sandbox world, runs test steps, fast-forwards game time, runs its own checks, then resets the world. At most 4 per request.
- **submit**: the answer (commands, a question, or "not supported") plus the test that proves it.

The index is generated from the version's server jar, the schemas and the wiki, so a new version needs a rebuild rather than a hand-written reference (a few change-note tables are written by hand).

## How answers are graded

- Real servers run in Docker. Every answer runs as a stand-in player, `Tester`, over RCON, on a world reset before each request.
- A **hidden check**, never shown to the model, queries the world to prove the effect. Every check passed a gate: it fails on a fresh world and passes after a known-good reference answer.
- **Works**: the hidden check passed. **Parses**: the server accepted every command. **Over-reach**: something changed that the reference answer doesn't change (inventory, effects, game rules, scoreboards, data packs, entities in the test area, ...).
- Decision rules were written before each run. In Phases 1 and 1b, prompts were tuned on a dev split, frozen (hashes recorded), then run once on the test split. Every model call is cached by prompt hash, so reruns are free and identical.

## Results

### Phase 0: one-shot prompts on 26.1.2 (Stop)

150 requests (12 written by hand before seeing any model output, 138 drafted), Claude Sonnet 5. Every answer graded on the server.

| Setup | Works |
|---|---|
| A: plain prompt | 73% |
| B: + the version's command tree | 73% |
| C: + one retry with the server's parse error | 87% |
| D: the AI Command mod's prompt and reference | 83% |

The command tree didn't help, because what changes between versions lives inside argument formats, not in the tree. The retry did. Of C's 16 remaining failures, 12 were silent: the server accepted a command that did the wrong thing. D came within 5 points of C, so the rule said stop. Corrected report: [`results/phase0/RESULTS.md`](results/phase0/RESULTS.md).

### Phase 1: a tool-using agent on 26.3 (Inconclusive)

105 test requests that expect commands (10 of the 12 hand-written ones, 45 r/MinecraftCommands posts, 25 version traps, 25 data pack and behaviour requests), plus 10 that should get a question or a refusal. Claude Sonnet 5.5 (S) and Haiku 5.5 (H). Every setup gets one retry on parse errors. Asked about 10 things new in 26.3 with no tools, both models knew none.

| Setup | Works | Over-reach | Cost/request |
|---|---|---|---|
| S agent | 83% | 23% | $0.028 |
| S + AI Command's prompt | 67% | 8% | $0.012 |
| S plain | 66% | 16% | $0.005 |
| H agent | 72% | 10% | $0.002 |
| H agent, no docs search | 56% | 10% | $0.001 |
| H agent, no try | 62% | 6% | $0.001 |

+16 points over the baseline (McNemar p = 0.0015), but the agent's "verified" signal was right 84% of the time, under the 90% bar. The logs showed why: to test a trigger such as "when someone dies", the agent put the trigger in its answer, and its checks ran on the graded world. Full report: [`results/phase1/RESULTS.md`](results/phase1/RESULTS.md).

### Phase 1b: separate test steps, fresh requests (Inconclusive)

Agent v2 keeps test-only commands (`kill @s`, a teleport, rain) in a separate `test_steps` field that never reaches the player's world, and its test is replayed on a fresh world after grading. 80 new 26.3 requests: 60 r/MinecraftCommands posts not used before and 20 drafted behaviour requests.

| Setup | Works | Over-reach | Self-test precision | Cost/request |
|---|---|---|---|---|
| S agent v2 | 80% | 9% | 86% | $0.035 |
| S + AI Command's prompt | 61% | 14% | – | $0.016 |
| H agent v2 | 56% | 6% | 73% | $0.002 |

Three of the four pre-set conditions held (at least +15 points, p < 0.05, over-reach within 5 points of the baseline's); self-test precision did not. About half of the answers that passed their own test but failed the hidden check had tests too weak to catch the mistake (one checked only that the player existed): the agent tends to test what it built rather than what was asked. For "when I die, give me a stone sword when I respawn", it gave the sword at the moment of death. Most of the rest look like over-strict hidden checks. A Haiku-first cascade cost $0.0145 per request but worked only 65% of the time. Full report: [`results/phase1b/RESULTS.md`](results/phase1b/RESULTS.md); write-up: [`results/phase1b/WRITEUP.md`](results/phase1b/WRITEUP.md).

## Limitations

- One sample per request and setup; sampling noise isn't measured. 80 to 105 requests give wide intervals.
- Hidden checks and references were written by Claude Code and gated, but not reviewed by a person; a few misses look like over-strict checks.
- The stand-in player has no physics, so movement is tested by teleporting it.
- The sandbox is the test world itself, reset after each try. A real server would need a copy of the world.
- The AI Command baseline runs without the mod's Java post-processor, and its reference targets 26.1.
- Features that need a server restart (custom enchantments, biomes, dimensions) are excluded.

## How it was built

I came up with the idea, wrote the 12 hand-written test requests, made the main design calls, and read the results and decided where to go after each phase, including pushing on when Phase 0 said stop. Claude researched existing approaches and worked through the experiment designs with me. Claude Code wrote and ran all the code from the task files in this repo ([`PHASE0_TASK.md`](PHASE0_TASK.md), [`PHASE1_TASK.md`](PHASE1_TASK.md), [`PHASE1B_TASK.md`](PHASE1B_TASK.md)), with [`STATUS.md`](STATUS.md) as its log. Model API spend for all three phases was about $30.

## Repository layout

| Path | What's there |
|---|---|
| `agent/` | the agent: tools, loop, docs search, model calls with caching and a budget cap |
| `harness/` | RCON client, world reset, over-reach snapshot, requests and checks, the Phase 0 runner |
| `catalog/` | per-version command catalogs and the docs-index builder |
| `prompts/` | prompts for every setup; `aicommand/` holds AI Command's prompt (CC0) |
| `servers/` | Docker Compose, the Mineflayer bot, and the vanilla-protocol stand-in client used for 26.3 |
| `results/` | every run record, plus each phase's RESULTS, WRITEUP and REVIEW |
| `demo/` | readable agent traces |
| `tests/` | pytest suite |

The `RESULTS.md`, `WRITEUP.md` and `REVIEW.md` at the top level are Phase 0 as first written; the corrected versions are in `results/phase0/`.

## Running it

This is a research harness, not a packaged tool. It needs Docker, Python 3.12, and an Anthropic API key in `.env` as `CONSOLE_ANTHROPIC_API_KEY` (plus `RCON_PASSWORD`, `SEED` and `EULA=TRUE` for the local servers). Server jars, worlds, data-generator output, the docs index and the model-call cache are git-ignored, so reproducing a phase means rebuilding them (`catalog/build.py`, `catalog/docs.py`) and paying for the model calls again. [`CLAUDE.md`](CLAUDE.md) lists the Phase 0 commands; [`STATUS.md`](STATUS.md) records how each phase was run.

## Credits and licences

- Code: MIT, see [`LICENSE`](LICENSE).
- `prompts/aicommand/` and `prompts/phase1/aicommand/`: from [AI Command](https://github.com/REALIKUN2024/AI-Command) by REALIKUN2024, CC0.
- The docs index is built from [SpyglassMC/vanilla-mcdoc](https://github.com/SpyglassMC/vanilla-mcdoc) (MIT; not included) and [minecraft.wiki](https://minecraft.wiki) (CC BY-NC-SA 3.0; the cache isn't included, but agent traces under `results/` quote short excerpts, which remain under that licence).
- Request sources: r/MinecraftCommands posts, stored as links and paraphrases only.
- Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.
