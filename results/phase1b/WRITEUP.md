# Can a tool-using agent operate a Minecraft version it has never seen?

*Phase 1 and Phase 1b of console-agent. Every number here comes from `results/phase1/RESULTS.md` and `results/phase1b/RESULTS.md`; the intervals are Wilson 95%.*

## The question

Minecraft Java changes its command and data-pack formats in almost every release, so a model that learned an older version writes commands that no longer parse or no longer work. Phase 0 had already shown that adding retrieved documentation to a one-shot prompt doesn't help enough: the plain prompt came within 5 points of the grounded one on 26.1.2, so that line of work stopped.

Phases 1 and 1b test something different. The agent searches documentation pinned to the version, queries the live world, tries candidate answers in a sandbox copy of the test world, and only then submits. The target is 26.3, which the models had not seen (in Phase 1, asked about ten ids new in 26.3 with no tools, Sonnet and Haiku each recognised 0 of 10). The baseline, S/D+, is Sonnet with a published command assistant's prompt plus Phase 0's lookups.

Every answer runs as a stand-in player, Tester, on a real 26.3 server. A hidden check, gated against a reference answer, decides whether it worked. Over-reach is any change to the world that the reference doesn't make.

## Phase 1: the agent works more often but changes more than it should

On 105 test requests (Reddit posts, version traps, data packs, answer-type cases), Sonnet with the agent (S/E) had Works 83% against 67% for S/D+, +16 points [+7, +26]. The rule asked for three things: at least 15 points, a significant McNemar test, and at least 90% precision for the agent's own "I verified this" signal. Precision came out at 84%, so the decision was **inconclusive**.

Two problems stood out. First, S/E over-reached on 23% of requests against S/D+'s 8%. Much of that came from the agent leaving its own test setup in the answer: killing Tester to test a death trigger, or giving items to test a pickup. Second, its "verified" signal came from checks run on the graded world after its own test steps had already changed it.

## Phase 1b: separate the test from the answer

Version 2 of the agent makes the test a first-class part of the submission. Both `try` and `submit` take `test_steps`: commands that only trigger the behaviour being tested, such as `kill @s` or a teleport into an area. They run in the sandbox and in a replay after grading, never in the graded answer. The replay, the self-test, rebuilds a fresh world and runs setup, answer, test steps, a fast-forward and the agent's checks. Its pass/fail is the new confidence signal. I tuned this on the Phase 1 dev split with Haiku for two rounds and one Sonnet pass. Then I froze it and ran it on **80 fresh 26.3 requests**: 60 Reddit posts collected backwards from 2026-09-22, excluding every Phase 1 link, plus 20 behaviour requests I drafted (death, rain, nightfall, entering an area, mob spawns).

| | S/E v2 | S/D+ | H/E v2 |
|---|---|---|---|
| Works | 80% [70–87] | 61% [50–71] | 56% [45–67] |
| Over-reach | 9% | 14% | 6% |
| Self-test precision | 86% [75–92] | – | 73% |
| Cost per request | $0.035 | $0.016 | $0.002 |

S/E v2 beat S/D+ by **+19 points [+6, +31]** (21 requests only S/E v2 passed, 6 only S/D+ passed; McNemar p = 0.006). Its over-reach fell to 9%, below the baseline's 14%. It put the trigger in `test_steps` on 19 of 20 behaviour requests. But 10 of the 69 answers whose self-test passed still failed the hidden check, so self-test precision is 86%, under the 90% bar. **The decision is inconclusive again**: three of the four tests pass, and the confidence signal still fails.

The failures where the self-test passed but the hidden check failed are instructive. On h01 ("when I die, give me a stone sword when I respawn"), the answer hands out the sword as soon as the death is counted, while the player is still dead. The agent's replayed test found the sword, but after the graded death and respawn Tester had none: the answer reacts to the death, not to the respawn. The agent's tests check what it built, not always what was asked.

## The cheaper setup: not there

The product question was whether some setup costs under $0.015 per request with Works within 3 points of S/E v2 and no more over-reach. **None does.** Haiku with the same agent costs $0.002 but works 24 points less often. A cascade (Haiku first, escalating to Sonnet when Haiku's self-test fails, it gives up, or it hits a cap) costs $0.0145 and escalates 24 of 80 requests. It only reaches 65%, because 19 of the 56 answers Haiku kept were wrong: Haiku's self-test is a weak filter (precision 73%). A lean Sonnet variant cost $0.028 per request on 15 dev requests (S/E v2: $0.038 on the same 15). Output and cache writes dominate the bill, and the lean settings barely move them. Its test run was skipped for budget.

## What the harness got wrong, and what changed

Three harness bugs turned up in Phase 1b, and all were fixed before the numbers above:

- On 26.3, `reset` never removed Tester's tags, because 26.3 prints `tag(s):` instead of `tags:`.
- The stand-in client dropped every chat or title message that named an entity, because of a JavaScript offset bug in its NBT reader. Selector names and death messages were never logged.
- A command that fails under `execute as Tester` reports nothing to the console, so the agent saw blank output for failing queries.

The affected records were re-graded by re-applying the stored answers, with no model calls. Phase 1's re-scored numbers (S/E 86% vs S/D+ 68%) and decision (inconclusive) are unchanged in substance.

## Limits

80 requests leave wide intervals; the +19 could be anywhere from +6 to +31. I wrote the hidden checks and the behaviour requests, and nobody else has reviewed them yet (`REVIEW.md` lists 20 to check). The stand-in player has no physics, so movement is tested by teleporting. Each request ran once per setup. The budget cut a second Sonnet tuning pass and the lean test run. Spend: $6.14 of the $8 cap.

## Bottom line

Grounding in the version's own docs and a sandbox, plus a separate test, makes Sonnet clearly better than a strong one-shot baseline on a version it has never seen, and it no longer over-reaches more than the baseline. What's still missing is a self-check you can trust 9 times in 10, and a cheap tier good enough to stand in for Sonnet.
