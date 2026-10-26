# Phase 1b task: confirm the agent with clean answers and a real self-test, and price a cheaper setup

You are Claude Code, working in the `console-agent` repo after Phase 1. Carry out this whole task unattended, start to finish. Don't stop to ask Theo anything: make the most reasonable choice, note it in `STATUS.md`, and keep going. The only hard stops are a missing API key and the budget cap. Add a `## Phase 1b` section to `STATUS.md` and update it after every step.

## Why this run exists

Phase 1 (26.3 test split, Sonnet) came out inconclusive. S/E worked on 83% of requests against 67% for S/D+ (+16 points, McNemar p = 0.0015). But verified precision was 84%, under the 90% bar. Theo's reading of the logs, with Claude's help, found two problems in the Phase 1 design, not in the agent:

1. **Test steps leaked into answers.** The agent's own checks were graded on the real world after its answer was applied. To make a check like "when someone dies…" pass there, the agent had to put the trigger in its answer. So answers killed Tester, teleported Tester into water the agent had placed, spawned and killed mobs, and toggled the weather. S/E's over-reach was 23%, against 8% for S/D+. The same leftovers broke at least five hidden checks whose "before" condition the agent had already triggered (dp06, dp09, dp17, r15, r24).
2. **"Self-verified" measured the wrong thing.** Self-checks were re-run 0.3 s after applying the answer, without the triggers or fast-forward the agent had used in `try`. Some also referred to sandbox-only names. As a result, verified answers passed the hidden check 84% of the time and unverified ones 89%. The metric carried no signal.

Phase 1b fixes both. It confirms the result on **fresh requests**, because Phase 1's test failures have now been studied, and judging the fix on them would be grading on what we tuned to. It also prices a cheaper setup for the product.

**Decision rules** (fixed in advance; computed on the Phase 1b test split, Minecraft 26.3, Sonnet; state the outcome in one sentence at the top of `results/phase1b/RESULTS.md`):

- **Build/publish** only if all four hold:
  - S/E's Works score is at least 15 points above S/D+'s;
  - McNemar's exact test gives p < 0.05;
  - self-test precision (Step 2) is at least 90%;
  - S/E's over-reach rate is no more than 5 points above S/D+'s.
- **Stop:** S/E is less than 5 points above S/D+.
- **Otherwise:** inconclusive. Report it as such; don't rerun anything automatically.

**Product question** (also fixed in advance; it doesn't affect the decision):
- The target is a setup that costs **under $0.015 per request**, with Works within 3 points of S/E and over-reach no higher than S/E's.
- Report whether the cascade in Step 6 meets it.

## Rules

- Everything in Phase 0 and Phase 1 still applies:
  - local Docker servers only;
  - the EULA authorization;
  - the API key from `CONSOLE_ANTHROPIC_API_KEY` only;
  - git-ignored secrets, jars and worlds;
  - `harness/data/gold/` is read-only;
  - prompt caching;
  - every call cached by (arm, model, full prompt hash);
  - resumable runs.
- **Budget: hard cap $8** for everything in this file. Keep a separate ledger in `results/phase1b/budget.json`. The Phase 1 budget rule applies: never start an arm whose projected cost (dev averages × 1.3) exceeds what's left minus a $1 reserve, and run arms in priority order.
- **Tuning:** tune only on the Phase 1 **dev** split (39 requests). Never on the Phase 1 test split, and never on the new Phase 1b test split.
- **Models and settings** are the same as Phase 1: `claude-sonnet-5-5` with `{"type": "between_tools"}`, and `claude-haiku-5-5` with thinking disabled.
- **S/D+ is frozen:** use exactly Phase 1's prompt files (the hashes in `results/phase1/freeze.json`).

## Step 1: separate test steps from the answer

Change the E tools (the new versions are E v2):

- `try(commands, datapack?, test_steps?, fast_forward_ticks?, checks)` runs in this order:
  1. apply the candidate (the commands and the data pack);
  2. run `test_steps`;
  3. run `tick sprint` for `fast_forward_ticks`;
  4. run the checks.

  It then resets and replays the setup, as before.
- `submit(answer, test_steps, fast_forward_ticks, checks)`:
  - `answer` is exactly what the player gets;
  - `test_steps` and `checks` are the agent's own test, and **never run on the graded world**.
- **The sandbox data pack is named `agent_<request id>`,** the same name it gets when graded, so checks that mention it work in both places.
- **Add to the system prompt, in plain words:**
  - The answer contains only what the player asked for.
  - Anything that only sets up a test goes in `test_steps`: killing, damaging, teleporting or giving items to a player; spawning or killing test mobs; changing the weather or time.
  - Changing anything the request didn't ask for is graded as over-reach.
- **The harness never strips commands from answers.** Keeping answers clean is the agent's job, and over-reach measures it.
- **Tests:**
  - `test_steps` run in `try` and never run in grading;
  - the sandbox pack name matches the graded one;
  - a scripted fake agent that puts a trigger in `test_steps` leaves the graded world untouched by it.

## Step 2: measure the self-test where it means something

After the hidden check has been graded:
1. reset the world and replay the setup;
2. apply the submitted `answer`;
3. run its `test_steps`;
4. fast-forward;
5. run its `checks`.

`self_tested` = every check passes in this replay. **Self-test precision** = the share of self-tested submissions that pass the hidden check. This replay costs no API calls.

Also record `last_try_passed` (all checks passed in the agent's final `try`) as a second signal, and report the precision of both signals.

## Step 3: correct three Phase 1 checks, and re-score Phase 1

Three checks were too strict:
- **dp08:** accept `playerKillCount` **or** `minecraft.custom:minecraft.player_kills`. Both arms used the second, and it counts the same thing.
- **r27:** sample `Rotation` and `transformation` over at least 40 ticks, so a display that spins with a once-a-second interpolation counts.
- **r13:** match the request as worded. The armor stand must keep moving in +x and still fall; there is no minimum speed.

Re-score every Phase 1 test record from the cache (`HARNESS_CACHE_ONLY=1`, $0). Write the re-scored headline table and diagnostics to `results/phase1b/RESULTS.md` under "Phase 1, re-scored". Keep the original Phase 1 decision as it was; this is a correction for the record, not a new decision.

## Step 4: fresh test requests (Minecraft 26.3 only)

Write them to `harness/data/phase1b/test/`. The schema and gate are the same as Phase 1; every check must fail on a reset world and pass after the reference.

- **About 60 Reddit requests.** Use the Phase 1 sampling protocol, continuing **back in time from 2026-09-22** (older than everything Phase 1 scanned), and skip anything already in `harness/data/phase1/sources.yaml`.
  - Take every qualifying post in order until 60 are accepted; record skips with reasons.
  - If older posts can't be reached, use posts from 2026-10-21 onward, then fill up with drafted requests labelled `drafted_fallback`. Say so in `RESULTS.md`.
- **About 20 behaviour requests** drafted by you, labelled `behaviour`. Each is something you can only test by triggering it: a death, a kill, rain starting, night falling, picking an item up, entering water or an area, crafting, a mob spawning.
  - Their hidden checks include a "before" step where it makes sense.
  - This is the class that produced the Phase 1 leftovers, so it tests the fix directly.
- **Theo's extras:** if `harness/data/gold/requests_extra.yaml` exists, include it.
- **No requests from the Phase 1 dev or test splits.**
- **Review:** write `results/phase1b/REVIEW.md` with 20 of the new requests chosen at random (fixed seed), each with its reference and check. Don't wait for Theo.

## Step 5: E v2 on dev, and a lean Sonnet variant

1. **Check the fix on Phase 1 dev (39 requests).**
   - Run H/E v2 for at most 2 rounds of prompt and tool fixes, then one S/E v2 pass.
   - Targets on dev:
     - S/E v2 over-reach at or below 10%;
     - `test_steps` used on most behaviour-type dev requests;
     - Works not more than 5 points below S/E's Phase 1 dev score (82%).
   - If over-reach is still above 10%, do one more Haiku round and one more Sonnet pass. Then freeze whatever you have.
2. **S/E-lean**, the same agent made cheaper. In Phase 1, S/E's cost was about 52% output tokens, 42% cache writes and 6% cache reads. Changes:
   - `search` returns at most 3 cards and 700 tokens;
   - `try` returns at most 150 characters per command and 1,200 in total;
   - the first message already contains the top 3 search cards for the request text, at most 600 tokens;
   - between tool calls, at most one short sentence;
   - at most 6 turns, with a $0.04 ceiling;
   - **the same tool list on every turn**, so the prompt cache is never rebuilt. The final tool result says "Last turn: call submit". Only if the model calls another tool anyway, give one extra turn that offers only `submit`.

   Run one S/E-lean pass on dev. Record its cost per request, broken down by token type, and its Works.
3. **Freeze:** record every prompt and tool file hash in `results/phase1b/freeze.json`. Nothing changes after this.

## Step 6: test runs and the cascade

Run on the Phase 1b test split, 26.3, resetting before each request. Rough estimates for about 80 requests:

| Tier | Arms | Rough estimate |
|---|---|---|
| **1 (must run)** | S/E v2, S/D+, H/E v2 | ~$3.5 |
| **2 (if the budget rule allows)** | S/E-lean on a 40-request subset, stratified by source (fixed seed) | ~$0.8 |

Step 5 should cost about $2. Expected total: **about $6–7**.

**The cascade** costs no extra API calls; it is computed from the records:
- H/E v2 answers first.
- **Escalate** to S/E v2 when any of these holds:
  - H/E's `self_tested` is false;
  - it answered `not_supported`;
  - it submitted nothing valid;
  - it hit its turn cap or cost ceiling.
- Otherwise H/E's answer is used. A `question` answer is not escalated.
- **Cost** = H/E's cost, plus S/E's cost on the escalated requests.
- **Latency** = H/E's seconds, plus S/E's seconds when it escalates. Note that a real product would also spend the self-test replay's time; record that time and include it.
- Works and over-reach come from whichever answer was used.
- If Tier 2 ran, compute a second cascade that escalates to S/E-lean, on its subset.

## Step 7: results

`results/phase1b/RESULTS.md`:

- **Top:** the decision in one sentence, the product-question answer in one sentence, then the spend.
- **Headline table (Phase 1b test):** arm × Works, Parses, Over-reach, self-tested rate, self-test precision, last-try precision, cost per request, median seconds and average turns.
  - Wilson 95% intervals on every rate.
  - The difference against S/D+ with a paired bootstrap interval.
  - McNemar p for S/E v2 vs S/D+.
- **Over-reach detail:** for S/E v2 and S/D+, every over-reach record, with its sentinel keys and the commands that caused it.
- **By source:** Reddit, behaviour, extras.
- **Cost:** per-request cost broken into output, cache-write, cache-read and input tokens, for S/E v2, S/E-lean and H/E v2.
- **The cascade(s):** escalation rate, Works, over-reach, cost and median latency, against S/E v2 and S/D+. The product question is answered here.
- **Phase 1, re-scored** (Step 3).
- **Failures:** the 10 worst, as in Phase 1.
- **Limitations.**

**Demo:** `demo/test_steps_trace.md`, a readable S/E v2 trace of a behaviour request where the agent tests a trigger in `test_steps` and submits a clean answer.

`results/phase1b/WRITEUP.md`: update the Phase 1 draft into one post covering Phase 1 and Phase 1b, about 900 words. Every claim must come from measured numbers.

Then tell Theo it's done in a few lines: the decision, the product answer, the top three findings, the spend, and anything that fell back.
