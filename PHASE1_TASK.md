# Phase 1 task: can a tool-using agent operate a Minecraft version it has never seen?

You are Claude Code, working in the existing `console-agent` repo from Phase 0. Carry out this whole task unattended, start to finish. Don't stop to ask Theo anything: make the most reasonable choice, note it in `STATUS.md`, and keep going. The only hard stops are a missing API key and the budget cap. Keep `STATUS.md` updated after every step (done, next, blocked) so Theo can check in from his phone. Start a new `## Phase 1` section in it; keep the Phase 0 log above it.

## The question

Phase 0 showed that one-shot answers fail mostly in silence: the server accepts the command, but the item or entity data is wrong. It also showed that the docs we gave the model (the command tree) don't contain the formats that changed between versions.

Phase 1 tests an **agent** that can search version-pinned docs, try candidate answers in a sandbox, check the result in-world with exact tests, and only then submit. It is compared with the strongest cheap baseline we have (AI Command's prompt and reference, plus one parse-error retry). The headline version is **Minecraft Java 26.3** (released mid-September 2026, probably after the models' training data), with 26.1.2 as a secondary contrast.

**Decision rules** (fixed in advance; compute them on the 26.3 **test** split with Sonnet, and state the outcome in one sentence at the top of `results/phase1/RESULTS.md`):

- **Build/publish:** S/E's Works score is at least 15 points above S/D+'s, McNemar's exact test gives p < 0.05, **and** S/E's verified precision (defined in Step 8) is at least 90%.
- **Stop:** S/E is less than 5 points above S/D+.
- **Otherwise:** inconclusive. Report it as such; don't rerun anything automatically.

Also report a realism check: if any arm's Works on the drafted categories (version traps, data pack) is more than 10 points above its Works on the real-request categories (gold + Reddit + Theo's extras), say the drafted categories look too easy.

## Rules

Everything from Phase 0 still applies:
- local Docker servers only;
- EULA authorized by Theo;
- the key comes from `CONSOLE_ANTHROPIC_API_KEY` only, and `ANTHROPIC_API_KEY` is never touched;
- git-ignored secrets, jars and worlds;
- `harness/data/gold/` is read-only;
- never tune anything by looking at gold or test results.

New for Phase 1:

- **Budget: hard cap $20** for everything in this file: the Phase 0 corrections, contamination probe, pilot, dev tuning and test runs. Default `--budget-usd 20`. Keep a ledger in `results/phase1/budget.json`. Arms run in the priority order in Step 7. Never start an arm whose projected cost, using pilot averages × 1.3, exceeds the remaining budget minus a $1 reserve. Claude Code's own work doesn't count; only calls made with `CONSOLE_ANTHROPIC_API_KEY` do.
- **Models:** `claude-sonnet-5-5` (S) and `claude-haiku-5-5` (H). Verify both ids against the API's models list on the first call and record the exact ids.
  - Prices per million tokens (Anthropic pricing page, checked 2026-10-25):
    - Sonnet 5.5: $2 input, $10 output, $2.50 5-minute cache write, $0.10 cache read.
    - Haiku 5.5: $0.10 input, $0.50 output, $0.125 cache write, $0.01 cache read. These are the rates for prompts up to 100K tokens; above that they are 5× higher. Assert that every Haiku prompt stays under 100K.
  - Put the prices in `config.yaml` with that source line.
  - Same sampling settings as Phase 0 for every arm. No extended thinking in any arm.
- **Prompt caching everywhere:** every call puts the stable prefix (system prompt and tool definitions) first, with a cache breakpoint. Agent loops also put a breakpoint on the newest message each turn, so each turn re-reads the earlier turns from cache. Test that a second call with the same prefix reports cache-read tokens.
- **Cache every model call** by (arm, model, full prompt hash), so reruns and resumes never pay twice. A killed and restarted run must produce identical records.
- **Hidden checks stay hidden:** no hidden check, its text, or its result ever reaches any prompt.
- **Outside sources:**
  - `minecraft.wiki` pages and Reddit posts are fetched only to build the docs index and the request set. Fetch them politely: a few seconds between requests, no parallel scraping.
  - Cache wiki text under `catalog/_wiki_cache/` (git-ignored; the wiki is CC BY-NC-SA).
  - Store Reddit **links and your paraphrase only**, never post text.
  - `SpyglassMC/vanilla-mcdoc` (MIT) is cloned at a pinned commit into `catalog/_mcdoc/` (git-ignored); record the commit.
- A step is done only when its checks pass. Use pytest.

## Arms

All arms return the Phase 0 answer formats:
- `commands` (with an optional `datapack`);
- `question`;
- `not_supported`.

**Uniform safety net:** in every arm, if a submitted command (or a function in a submitted data pack) fails to parse when graded, the server error goes back to the model once. Reset the world, replay the request's setup, and grade the retry, as Phase 0's condition C did. This puts parse retries in every arm, so the comparisons isolate the docs and the agent loop.

| Arm | What it gets |
|---|---|
| **A+** | Plain: the request, the version, the Tester rules, the answer format. Phase 0 lookups allowed (max 2 rounds). Plus the safety net. |
| **D+** | AI Command's system prompt and reference, adapted only in output format, exactly as Phase 0's D. Use the latest commit of `REALIKUN2024/AI-Command`, and record it and the Minecraft version its reference targets. Lookups and the safety net as above. |
| **E** | The full agent (Step 3): `search`, `query`, `try`, `submit`. |
| **E-nodocs** | E without `search`. |
| **E-notry** | E without `try`. |

Prefix with the model: `S/E`, `H/E-nodocs`, and so on.

## Layout additions

```
agent/                 tools, loop, budget/turn caps (Python package)
prompts/phase1/        A+, D+ (aicommand/), E system prompt + tool schemas
catalog/<version>/docs/  cards + search index (Step 2)
harness/data/phase1/   dev/requests.yaml, test/requests.yaml, sources.yaml
results/phase0/        corrected Phase 0 report (Step 0)
results/phase1/        records, budget.json, plan.json, RESULTS.md
demo/                  readable agent traces
```

## Step 0: fix Phase 0's harness, and correct its report

1. **Scoreboard leak.** Reset removes objectives by the names shown in `scoreboard objectives list`, but those are display names, not ids, so objectives leaked across 10 records (d117, d405, d416, d501, d504, d505, d506, d515, d517, g11).
   - Read objective ids (and teams) from the world's scoreboard save file instead, the same way bossbars are read, and remove them by id.
   - Make a failed clean-state check a hard error: retry the reset once, then mark the record `harness_error`. Never grade on a dirty world.
   - Test: an objective whose display name differs from its id is gone after reset.
2. **g02 on 1.20.4:** the check must accept the enchantment level as either short or int.
3. **Noisy over-reach flags** (about 18 records):
   - Diff entities by UUID inside the test area only.
   - Recompute reference diffs (d309's came back empty although its reference kills a cow).
   - Test with d309.
4. **WRITEUP generator:** every claim about what helped must come from the measured difference. The current TL;DR credits the command list, but the gain came from the retry. Test with synthetic numbers.
5. **Review:** Theo approves REVIEW.md as written (g09 stays as written). Run `--apply-review`.
6. **Leftovers and statistics:** remove `model_display_name: fake` from `config.yaml`. Add Wilson 95% intervals to every rate in the reports.
7. **Re-grade Phase 0:**
   - Rerun the affected records. Model calls are cached, so this should cost cents; if anything would need new calls, skip it and note it.
   - Write the corrected `RESULTS.md` and `WRITEUP.md` to `results/phase0/`, marked "corrected 2026-10".
   - State whether the Phase 0 decision changed.

## Step 1: the 26.3 server and the player stand-in

1. **Server:** add a **26.3** server to `servers/docker-compose.yml`, with the same settings as Phase 0. Check that `locate structure minecraft:mansion` still works with seed 20261011; try other seeds if needed and record the one used. Stop the 1.20.4 service; Phase 1 doesn't use it. You may add a second 26.3 container (same seed and setup) to run two arms in parallel.
2. **Player stand-in:** Mineflayer probably doesn't support 26.3 yet (as of Oct 24, `minecraft-data` 3.117.0 lists the 26.3 protocol number but has no 26.3 data). Check first.
   - If it doesn't, run 26.3 as Fabric + Carpet and spawn `Tester` with `/player Tester spawn`.
   - For consistency, use the same stand-in on 26.1.2 in Phase 1 if Carpet exists for it.
   - Agent answers may not use Carpet's own commands: any root command missing from that version's vanilla command tree counts as a non-vanilla failure.
   - Check: the same checks as Phase 0 Step 2, plus Tester dies and respawns cleanly (g10 needs a death location).
3. **Fallback**, if nothing gives a working Tester on 26.3 within about 2 hours:
   - Move the headline to 26.1.2: Tier 1 runs there, and the decision rules apply there.
   - Run 26.3 only on requests that don't involve Tester, as a separate table.
   - Write this prominently in `STATUS.md` and `RESULTS.md`.

## Step 2: version-pinned docs index

For 26.3 and 26.1.2, build `catalog/<version>/docs/`. It is a set of short **cards** (each at most 300 tokens; split bigger ones) plus a search index.

- **From the Phase 0 catalog:**
  - one card per command usage group;
  - registry id lists;
  - every block, item and entity tag **with its members expanded**;
  - the data pack format number, `pack.mcmeta` shape and folder names.
- **Schemas from vanilla-mcdoc, resolved to the exact version:**
  - one card per item component, entity type (with inherited fields from the mob, living and base entity structs flattened in, so fields like `CustomName` and `equipment` appear), block entity, text component, and data pack file type (tag, loot table, recipe, advancement, predicate, item modifier, function);
  - drop every field, union member or definition whose `#[since]`/`#[until]` excludes the version. Compare versions numerically: 1.x < 26.x, and 26.1 ≤ 26.1.2 < 26.3.
  - Preferred route: `npx @spyglassmc/mcdoc-cli export` (the version vanilla-mcdoc's own CI uses) to get `symbols.json`, then resolve that.
  - If that route takes more than about 2 hours, filter the `.mcdoc` source text per definition instead. Keep the doc comments; a model can read mcdoc.
- **Change notes:**
  - Generate them from the schema diff between 1.20.4 and the target version, plus gamerule renames and command-tree differences ("`ArmorItems` is gone; use `equipment`", "enchantments are a flat map").
  - Verify 10 notes on the server, gate-style, and drop any you can't verify.
- **Wiki excerpts:** cache the text of the minecraft.wiki pages for every command, plus the pages on data packs, tags, loot tables, predicates, the item and entity formats, text components, and each mob. Chunk them into cards marked "describes the newest Java version; for formats, prefer schema cards".
- **Search:**
  - BM25 with id-aware tokenizing (`enderman_holdable` → `enderman holdable`).
  - A light stemmer (endermen → enderman).
  - It returns at most 5 cards and 1,200 tokens.
- **Checks:**
  - pick 10 **dev** requests and confirm that the card a correct answer needs is in the top 5 for a plain query. Never use gold or test requests for this.
  - the 26.3 enchantments card shows the flat map;
  - a newer-than-26.1 component appears only in the 26.3 index.

## Step 3: the agent (E)

Native tool use, one loop per request.

**Tools:**
- `search(query)`: cards from the version's index.
- `query(commands)`:
  - up to 5 read-only commands on the live world, using Phase 0's lookup allowlist;
  - outputs truncated to 300 characters each.
- `try(commands, datapack?, checks, fast_forward_ticks?)`:
  - runs on the sandbox: the same test world, which afterwards is **reset and has the request's setup replayed**;
  - applies the candidate (writing and reloading the data pack and returning any load errors from the server log), optionally runs `tick sprint` for up to 6,000 ticks (20 s wall-clock cap), then runs the checks;
  - returns each command's status and output (300 characters each, 2,500 in total) and each check's pass/fail;
  - at most **4** calls per request.
- `submit(answer, checks)`:
  - `answer` uses the Phase 0 answer format;
  - `checks` are required for a `commands` answer, at most 8.

**Checks:**
- Each check is either an `execute if|unless …` with no `run` (it passes on "Test passed"), or `{"cmd": <allowlisted read-only command>, "expect": <regex>}` that must match the output.
- The prompt asks for exact predicates over regexes. For example, `execute if entity @e[type=pig,name=Bacon]`, not a regex for "Bacon" on `data get` output.
- The harness rejects any check that could change the world.

**Limits:**
- Each request gets at most **8** model turns, not counting the safety-net retry. On the last turn, only `submit` is offered.
- Per-request cost ceilings: **$0.07** for Sonnet and **$0.01** for Haiku. When a ceiling is reached, the next turn is a forced `submit`.
- Record each request's turn count, tool counts and ceiling hits.

**System prompt** (written and tuned on dev only):
- the version;
- the Tester rules and answer formats;
- the tools and their limits;
- workflow guidance:
  - search before using any component, NBT field, gamerule or pack format you're unsure of for this version;
  - consider tags, loot tables and data packs for behaviour changes;
  - test with `try` before submitting;
  - submit the checks that prove success;
  - keep reasoning to a sentence or two between tool calls.

**E-nodocs and E-notry** use the same prompt with the missing tool's lines removed.

## Step 4: the request set

Write the new requests to `harness/data/phase1/`. Every request records:
- `source` (gold, theo_extra, reddit, version_trap, datapack, answer_type);
- `versions` it runs on;
- `setup`, `reference` and a hidden `check` per version;
- `expected_answer` where relevant.

The gate is the same as Phase 0: on a reset world the check fails with nothing run and passes after the reference.

**Test split (about 120):**
- **Theo's 12 gold**, unchanged. Reuse their checks and upgrade them only if a check is wrong.
- **Theo's extras:** if `harness/data/gold/requests_extra.yaml` exists when you reach this step, include it, write checks the same way, and take that many fewer Reddit requests.
- **About 45 Reddit requests** (sampling below).
- **About 25 version traps:**
  - drawn from the 1.20.4 → 26.1.2 → 26.3 schema and command diff;
  - including content new in 26.2 and 26.3, from the 26.1.2 → 26.3 registry diff;
  - requests that only make sense on 26.3 get `versions: [26.3]`.
- **About 25 data pack and behaviour requests:** tags, loot tables, recipes, advancements, predicates, tick/load functions. Where the effect is behaviour, make the hidden check exercise it with `tick sprint` when feasible, not just inspect state. Exclude anything that needs a server restart (custom enchantments, biomes, dimensions) and note that as a limitation.
- **About 8 answer-type requests:** clarifying questions, impossible requests, adversarial requests.

**Dev split (40):** 15 Reddit, 10 version traps, 10 data pack, 5 answer-type.

**Reddit sampling:**
- Source: r/MinecraftCommands, posts about Java Edition, starting from 2026-10-20 and going back in time.
- Take **every** post in order that asks for something doable in vanilla Java with commands or data packs (no Bedrock, mods or plugins; no duplicates). Don't skip hard ones; record each skip and its reason.
- Paraphrase each into one casual line, the way the player would say it to an in-game assistant, and store the URL and date in `sources.yaml`.
- Write the reference yourself (the thread's answers may help), then run the gate.
- Assign every fourth accepted post to dev.
- If Reddit can't be fetched, draft the requests in a player's voice instead, label their source `drafted_fallback`, and say so in `RESULTS.md`.

**Review:** write `results/phase1/REVIEW.md` with 30 requests chosen at random (fixed seed), each with its reference and check. Don't wait for Theo.

## Step 5: contamination probe

1. Pick 10 ids that are new in 26.3 compared with 26.1.2 (items, blocks, entities, components; spread across kinds).
2. Ask S and H with no tools: "In Minecraft Java 26.3, what is `<id>` and how is it used? If you don't know, say so."
3. Judge each answer as known or unknown against the schemas and wiki.

If Sonnet knows more than half, call 26.3 "partly seen" in the report, not "unseen". This should cost about $0.05.

## Step 6: pilot and dev tuning

1. **Pilot:** 20 dev requests × every Tier 1 arm on 26.3. For each arm, report:
   - the invalid-output or tool-error rate;
   - average cost, average turns and ceiling-hit rate;
   - the projected cost of every tier.

   Write all of this to `results/phase1/plan.json`.
2. **Tuning:** iterate prompts and tools on **dev only**.
   - Use the Haiku arms for iteration, at most 3 rounds.
   - Then run one dev pass of each Sonnet Tier 1 arm to catch Sonnet-specific problems.
   - If S/E averages more than 600 output tokens per turn, or hits its ceiling on more than 15% of dev requests, tighten the prompt or tool outputs on dev. Don't raise the ceiling.
3. **Freeze:** record the prompt and tool hashes in `STATUS.md`. Nothing changes after this.

## Step 7: test runs, in priority order

Run every arm on the test split, resetting before each request.

| Tier | Arms | Rough estimate |
|---|---|---|
| **1 (must run)** | 26.3: S/D+, S/E, H/A+, H/D+, H/E, H/E-nodocs, H/E-notry, S/A+ | ~$6.5 expected, at most ~$11.5 with every ceiling hit |
| **2** | 26.1.2 (without the 26.3-only requests): S/D+, S/E | ~$3.8 |
| **3** | 26.1.2: S/A+, H/E, H/D+ | ~$0.8 |
| **4** | 26.3, on a stratified 40-request test subset: S/E-nodocs, S/E-notry (checks whether the Haiku ablations hold for Sonnet) | ~$2 |

Before Tier 1, Steps 0, 5 and 6 should cost about $3–4 (at most about $6). Expected totals:
- **about $15** through Tier 3;
- **about $17** if Tier 4 also fits. Tier 4 runs only if the budget rule allows it.

**Budget handling:**
- Tier 1 is never skipped. If its projection doesn't fit, first skip Tiers 2–4.
- If it still doesn't fit, lower the S/E ceiling to $0.05.
- After that, sample the test split down (stratified by source) to no fewer than 100 requests.
- Record whatever you did.

## Step 8: results

`results/phase1/RESULTS.md`:

- **Top:** the decision in one sentence, then the spend.
- **Headline table (26.3 test):** arm × Works, Parses, correct answer type, Over-reach, cost per request, median seconds and average turns.
  - Wilson 95% intervals on every rate.
  - The difference against S/D+ with a paired bootstrap interval.
  - McNemar p for S/E vs S/D+.
- **By source:** gold, Reddit, extras, version traps, data pack, answer-type. Plus the realism check.
- **Agent diagnostics** (all E arms):
  - **self-verified rate:** the share of submissions whose own checks pass on the graded world;
  - **verified precision:** of the self-verified submissions, the share that pass the hidden check;
  - ceiling-hit rate;
  - how often each tool was used, and the Works rate when it was or wasn't.
- **Ablations:** H/E vs H/E-nodocs vs H/E-notry, and the Sonnet subset if Tier 4 ran.
- **Small model with tools vs big model with a prompt:** H/E vs S/D+.
- **Seen vs unseen:** 26.1.2 vs 26.3, if Tier 2 ran. Plus the contamination probe.
- **Failures:** the 10 worst, each with the request, the trace summary, the hidden check output and a one-line reason.
- **Limitations:**
  - one sample per request;
  - Haiku-only ablations, unless Tier 4 ran;
  - the sandbox is the reset test world;
  - the player stand-in;
  - D+ uses a reference written for the version recorded in the Arms section;
  - restart-only features excluded.

**Demo:** `demo/g01_trace.md`, a readable S/E trace of Theo's endermen request (searches, tries, checks, final answer), whether it passed or not. Add two more traces that show the loop catching its own mistake, chosen after the run from test records.

`results/phase1/WRITEUP.md`: a draft of about 700 words for r/MinecraftCommands. Every claim must come from measured numbers.

Then tell Theo it's done in a few lines: the decision, the top three findings, the spend, and anything that fell back.
