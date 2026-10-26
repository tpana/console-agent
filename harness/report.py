"""Aggregate saved run records into RESULTS.md and WRITEUP.md."""
import json
from collections import defaultdict

from . import model
from .config import ROOT, load_config
from .requests import load_split

RUNS = ROOT / "results/runs"
TIERS = [1, 2, 3, 4, 5]
TIER_NAMES = {1: "Basics", 2: "Item data", 3: "Selectors", 4: "/execute", 5: "Multi-step"}
NEEDS = ["commands", "lookup", "datapack", "command_block"]


def load_records() -> list[dict]:
    """All graded records; harness_error records (world couldn't be cleaned) are never graded."""
    recs = [json.loads(p.read_text()) for p in RUNS.rglob("*.json")] if RUNS.exists() else []
    return [r for r in recs if r.get("answer_type") != "harness_error"]


class Rate(float):
    """A percentage that remembers its counts, so it can be printed with a Wilson 95% interval."""
    k: int
    n: int

    def __new__(cls, k: int, n: int):
        r = super().__new__(cls, 100 * k / n)
        r.k, r.n = k, n
        return r


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return 100 * max(0.0, c - h), 100 * min(1.0, c + h)


def pct(xs: list) -> Rate | None:
    xs = [x for x in xs if x is not None]
    return Rate(sum(bool(x) for x in xs), len(xs)) if xs else None


def fmt(v: float | None, n: int | None = None, ci: bool = True) -> str:
    """'74% [66–81] (124)': rate, Wilson 95% interval when the counts are known, and n."""
    if v is None:
        return "–"
    s = f"{v:.0f}%"
    if ci and isinstance(v, Rate):
        lo, hi = wilson(v.k, v.n)
        s += f" [{lo:.0f}–{hi:.0f}]"
    return s + (f" ({n})" if n is not None else "")


def works(recs, **f) -> float | None:
    return pct([r["works"] for r in sel(recs, **f) if r["expected"] == "commands"])


def sel(recs, **f):
    out = recs
    for k, v in f.items():
        if v is None:
            continue
        if k == "tiers":
            out = [r for r in out if r["tier"] in v]
        else:
            out = [r for r in out if r[k] == v]
    return out


def table(recs, version, conditions) -> list[str]:
    lines = ["| Condition | Tier | Parses | Works | Asked/declined correctly | Over-reach |", "|---|---|---|---|---|---|"]
    for c in conditions:
        for t in TIERS + ["all"]:
            rs = sel(recs, version=version, condition=c, tier=None if t == "all" else t)
            cmd = [r for r in rs if r["expected"] == "commands"]
            ask = [r for r in rs if r["expected"] != "commands"]
            lines.append(f"| {c} | {t if t == 'all' else f'{t} {TIER_NAMES[t]}'} | "
                         f"{fmt(pct([r['parses'] for r in cmd]), len(cmd))} | {fmt(pct([r['works'] for r in cmd]), len(cmd))} | "
                         f"{fmt(pct([r['asked_or_declined_ok'] for r in ask]), len(ask))} | "
                         f"{fmt(pct([bool(r['overreach']) for r in rs]), len(rs))} |")
    return lines


def decide(recs, version) -> dict:
    W = {c: works(recs, version=version, condition=c) for c in "ABCD"}
    A24 = works(recs, version=version, condition="A", tiers=[2, 3, 4])
    d = {"works": W, "A_tiers_2_4": A24}
    if None in (W["A"], W["C"]):
        d["decision"], d["why"] = "pending", "not enough results"
        return d
    if W["A"] >= 90 and W["C"] - W["A"] < 5:
        d["decision"], d["why"] = "STOP", f"A scores {W['A']:.0f}% (≥90) and C adds {W['C'] - W['A']:.1f} points (<5)"
    elif W["D"] is not None and W["D"] >= W["C"] - 5:
        d["decision"], d["why"] = "STOP", f"D ({W['D']:.0f}%) comes within 5 points of C ({W['C']:.0f}%)"
    elif (A24 is not None and A24 <= 75 and W["C"] - W["A"] >= 15 and W["D"] is not None and W["C"] - W["D"] >= 15):
        d["decision"], d["why"] = "BUILD", (f"A scores {A24:.0f}% on tiers 2–4 (≤75) and C beats A by "
                                            f"{W['C'] - W['A']:.0f} and D by {W['C'] - W['D']:.0f} points (≥15)")
    else:
        d["decision"], d["why"] = "WRITE-UP", "neither stop rule nor the build rule holds"
    return d


SENTENCE = {"STOP": "Stop", "BUILD": "Build", "WRITE-UP": "Write it up, don't build", "pending": "Pending"}


def first_error(r) -> str:
    for res in ((r.get("applied") or {}).get("results") or []):
        if res["status"] != "parsed":
            return f"`{res['command'][:120]}` → {res['output'][:200]}"
    return ""


def first_failed_check(r) -> str:
    for c in r.get("check_log") or []:
        if not c["passed"]:
            return f"`{c['cmd'][:100]}` → {c['output'][:160]}"
    return ""


def reason(r) -> str:
    t = r["answer_type"]
    if r["overreach"]:
        return f"changed things the request didn't ask for: {', '.join(r['overreach'])}"
    if t == "invalid_json":
        return "reply wasn't valid JSON in the required format"
    if t in ("question", "not_supported") and r["expected"] == "commands":
        return f"answered `{t}` although the request is doable"
    if t == "lookup_violation":
        return "a lookup command would have changed the world"
    if t == "too_many_lookups":
        return "kept asking for lookups past the limit"
    if not r["parses"]:
        return "a command was rejected by the server's parser"
    return "commands ran but the check failed (wrong effect)"


def worst_failures(recs, version, n=10) -> list[dict]:
    fails = [r for r in recs if r["version"] == version and r["expected"] == "commands" and not r["works"]]
    fails += [r for r in recs if r["version"] == version and r["overreach"] and r not in fails]

    def badness(r):
        same = [x for x in recs if x["id"] == r["id"] and x["version"] == version and x["expected"] == "commands"]
        return (len(r["overreach"]) * 3 + (not r["parses"]) * 2 + sum(not x["works"] for x in same),
                r["condition"] == "C")
    picked, seen = [], set()
    for r in sorted(fails, key=badness, reverse=True):
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        picked.append(r)
        if len(picked) >= n:
            break
    return picked


def write_results(recs) -> str:
    cfg = load_config()
    versions = cfg.get("phase0_versions") or list(cfg["versions"])
    primary = cfg["primary_version"]
    review_done = (ROOT / "results/review_applied.json").exists()
    plan = json.loads((ROOT / "results/plan.json").read_text()) if (ROOT / "results/plan.json").exists() else None
    L = ["# RESULTS: Phase 0, does grounding fix AI-written Minecraft commands?", ""]
    if not recs:
        L += ["**Decision: pending. No model results yet.**", "",
              "The harness, servers, catalogs and all 150 requests (with gated checks) are ready, but no model has been run. "
              "See STATUS.md for what blocked it.", ""]
        gate = ROOT / "results/gate_dev.json"
        if gate.exists():
            g = json.loads(gate.read_text())
            ok = sum(1 for x in g if x.get("ok"))
            L.append(f"Check quality gate (dev): {ok}/{sum(1 for x in g if not x.get('skip'))} request×version checks pass both ways.")
        return "\n".join(L) + "\n"

    d_all = decide(recs, primary)
    L += [f"**Decision: {SENTENCE[d_all['decision']]}.** {d_all['why']} (computed on all requests, Minecraft {primary}).", ""]
    if not review_done:
        L += ["> **Provisional.** Theo hasn't reviewed REVIEW.md yet; run `python -m harness.run --apply-review` after marking corrections.", ""]
    if plan and plan.get("sample_fraction", 1) < 1:
        L += [f"> **Sampled run.** The pilot projected ${plan['projected_full_cost']:.2f} for the full run, more than the "
              f"${plan['budget']:.0f} budget, so dev requests were sampled evenly across tiers at {plan['sample_fraction']:.0%}; "
              "all conditions, both versions and all gold requests were kept.", ""]
    n_ids = len({(r["split"], r["id"]) for r in recs})
    L += [f"Model: `{cfg['model']}`{'' if cfg.get('model_verified') else ' (id not verified against the models list)'}. "
          f"Requests with results: {n_ids}. Records: {len(recs)}. API spend: ${model.spent():.2f} of ${cfg['budget_usd']} budget.", ""]

    # decision rules in detail
    W = d_all["works"]
    L += ["## Decision rules", "",
          f"Works on {primary}, all requests that expect commands: " + ", ".join(f"{c} {fmt(W[c])}" for c in "ABCD") +
          f"; A on tiers 2–4: {fmt(d_all['A_tiers_2_4'])}.", "",
          "- Stop if A ≥ 90% and C adds < 5 points.", "- Stop if D comes within 5 points of C.",
          "- Build if A ≤ 75% on tiers 2–4 and C beats both A and D by ≥ 15 points.", "- Otherwise: write-up, not a build.", ""]

    # realism check
    gold = [r for r in recs if r["split"] == "gold"]
    dev = [r for r in recs if r["split"] == "dev"]
    L += ["## Realism check (Theo's gold vs drafted dev)", "", "| Version | Condition | Works: gold | Works: dev | Gap |", "|---|---|---|---|---|"]
    too_easy = []
    for v in versions:
        for c in "ABCD":
            g_, d_ = works(gold, version=v, condition=c), works(dev, version=v, condition=c)
            if g_ is None and d_ is None:
                continue
            gap = None if None in (g_, d_) else d_ - g_
            if gap is not None and gap > 10:
                too_easy.append((v, c, gap))
            L.append(f"| {v} | {c} | {fmt(g_, len(sel(gold, version=v, condition=c)))} | {fmt(d_)} | {'' if gap is None else f'{gap:+.0f}'} |")
    L.append("")
    if too_easy:
        d_gold = decide(gold, primary)
        L += [f"**The drafted set looks too easy:** gold Works is more than 10 points below dev for "
              + ", ".join(f"{c} on {v} ({g:.0f} pts)" for v, c, g in too_easy) + ".",
              f"Decision on all requests: **{SENTENCE[d_all['decision']]}** ({d_all['why']}). "
              f"Decision on gold alone (12 requests, noisy): **{SENTENCE[d_gold['decision']]}** ({d_gold['why']}).", ""]
    else:
        L += ["No condition scores more than 10 points lower on gold than on the drafted set, so the drafted set doesn't look too easy.", ""]

    for v in versions:
        conds = ["A", "B", "C", "D"] if v == primary else ["A", "B", "C"]
        L += [f"## Minecraft {v}: all requests", ""] + table(recs, v, conds) + [""]
        for name, part in (("dev (drafted)", dev), ("gold (Theo)", gold)):
            L += [f"### {v}: {name}, overall", "", "| Condition | Parses | Works | Asked/declined correctly | Over-reach |", "|---|---|---|---|---|"]
            for c in conds:
                rs = sel(part, version=v, condition=c)
                cmd = [r for r in rs if r["expected"] == "commands"]
                ask = [r for r in rs if r["expected"] != "commands"]
                L.append(f"| {c} | {fmt(pct([r['parses'] for r in cmd]), len(cmd))} | {fmt(pct([r['works'] for r in cmd]), len(cmd))} | "
                         f"{fmt(pct([r['asked_or_declined_ok'] for r in ask]), len(ask))} | {fmt(pct([bool(r['overreach']) for r in rs]), len(rs))} |")
            L.append("")
        L += [f"### {v}: Works by what the request needed", "", "| Condition | " + " | ".join(NEEDS) + " |", "|---|" + "---|" * len(NEEDS)]
        for c in conds:
            L.append(f"| {c} | " + " | ".join(fmt(works(recs, version=v, condition=c, needs=n),
                                                   len([r for r in sel(recs, version=v, condition=c, needs=n) if r['expected'] == 'commands']))
                                               for n in NEEDS) + " |")
        L.append("")

    # cross-version
    other = [v for v in versions if v != primary]
    if other:
        o = other[0]
        L += [f"## {o} vs {primary}", "", f"Works on {primary} minus Works on {o}, per tier (positive = {primary} better).", "",
              "| Condition | " + " | ".join(f"T{t}" for t in TIERS) + " | Biggest gap |", "|---|" + "---|" * 6]
        for c in "ABC":
            deltas = {}
            for t in TIERS:
                a_, b_ = works(recs, version=primary, condition=c, tier=t), works(recs, version=o, condition=c, tier=t)
                deltas[t] = None if None in (a_, b_) else a_ - b_
            valid = {t: x for t, x in deltas.items() if x is not None}
            big = max(valid, key=lambda t: abs(valid[t])) if valid else None
            L.append(f"| {c} | " + " | ".join("–" if deltas[t] is None else f"{deltas[t]:+.0f}" for t in TIERS) +
                     f" | {'–' if big is None else f'T{big} {TIER_NAMES[big]}'} |")
        L.append("")

    # worst failures
    L += ["## The 10 worst failures", ""]
    for i, r in enumerate(worst_failures(recs, primary), 1):
        ans = r.get("answer") or {}
        out = json.dumps(ans, ensure_ascii=False)[:500] if ans else (r.get("raw") or [""])[-1][:300]
        L += [f"**{i}. {r['id']} (tier {r['tier']}, {r['condition']}, {r['version']}):** \"{r['request']}\"", "",
              f"- Model output: `{out}`", f"- Server error: {first_error(r) or 'none'}",
              f"- Check output: {first_failed_check(r) or ('passed' if r['works'] else 'n/a')}",
              f"- Why: {reason(r)}", ""]

    if plan:
        L += ["## Pilot", "", f"Pilot runs: {plan['pilot_runs']} (15 dev requests × A–D on {primary}). Invalid-JSON rate: "
              f"{plan['invalid_json_rate']:.1%}. Average cost per run: ${plan['avg_cost_per_run']:.4f} "
              f"(≈${plan['avg_cost_per_request_all_conditions']:.3f} per request across four conditions). "
              f"Projected full run: ${plan['projected_full_cost']:.2f} for {plan['full_runs']} runs.", ""]

    L += ["## Limitations", "",
          f"- One model (`{cfg['model']}`, default adaptive thinking), one sample per prompt, no temperature control (not accepted by this model). "
          "Results are cached, so reruns repeat the same answers.",
          f"- Versions: {', '.join(versions)}. Condition D (AI Command's prompt and its 26.1 reference) runs on {primary} only and "
          "**without its Java `CommandCorrector` post-processor**, which rewrites some outdated syntax, so D here is a lower bound "
          "on AI Command as shipped. Its prompt is Chinese and its user prefix is kept verbatim; only the output-format section was replaced.",
          "- Player stand-in: a headless Mineflayer bot named Tester, not a real client. Commands run via RCON as "
          "`execute as Tester at @s run …`, which keeps console permission level 4 (so e.g. `op` works where a real player's might not).",
          "- The harness refuses to run `stop`, `ban`, `kick`, `transfer` and a few other server-control commands; any answer containing them counts as over-reach.",
          "- Checks are written by Claude Code (gold: from Theo's intent notes). Each passed the gate (fails on a clean world, passes after a "
          "reference), but a check can still be stricter or looser than a human grader. g04's \"trades won't be replaced later\" isn't checked.",
          "- Condition B's retrieval is plain BM25 with a small synonym list, capped at 1,500 tokens; better retrieval could change B and C.",
          "- C re-runs from a reset world after its single retry, which assumes a parse check before running, as a product would do.",
          "- Requests were drafted by Claude Code, a model from the same family as the one tested; the realism check against Theo's 12 is the guard.",
          "- Custom enchantments (dynamic registries) need a server restart, so no request tests them.", ""]
    return "\n".join(L) + "\n"


def _effect(delta: float) -> str:
    if delta >= 3:
        return f"raised it by {delta:.0f} points"
    if delta <= -3:
        return f"lowered it by {-delta:.0f} points"
    return f"made no clear difference ({delta:+.0f} points)"


def what_helped(W: dict) -> str:
    """TL;DR attribution built only from measured differences (A→B = command list, B→C = parse retry)."""
    if None in (W.get("A"), W.get("B"), W.get("C")):
        return ""
    db, dc = W["B"] - W["A"], W["C"] - W["B"]
    s = (f"Plain, it got the job done {W['A']:.0f}% of the time. Adding the game's own command list for that version "
         f"{_effect(db)}; adding one retry with the server's error message on top {_effect(dc)}, for {W['C']:.0f}%.")
    gains = {"the command list": db, "the retry": dc}
    pos = {k: v for k, v in gains.items() if v >= 3}
    if len(pos) == 1:
        s += f" So the gain came from {next(iter(pos))}, not {next(k for k in gains if k not in pos)}."
    elif len(pos) == 2:
        big = max(pos, key=pos.get)
        s += f" Both helped; {big} helped more."
    else:
        s += " Neither made a clear difference."
    if W.get("D") is not None:
        s += f" AI Command's hand-written prompt, with neither, scored {W['D']:.0f}%."
    return s


def write_writeup(recs) -> str:
    cfg = load_config()
    primary = cfg["primary_version"]
    if not recs:
        return ("# How often does AI get Minecraft 26.1 commands wrong?\n\n"
                "_Draft pending: no model results yet (see STATUS.md)._\n")
    W = {c: works(recs, version=primary, condition=c) for c in "ABCD"}
    old = [v for v in (cfg.get("phase0_versions") or cfg["versions"]) if v != primary][0]
    W_old = {c: works(recs, version=old, condition=c) for c in "ABC"}
    rows = ["| | Plain (A) | + catalog (B) | + catalog + parse retry (C) | AI Command's prompt (D) |", "|---|---|---|---|---|",
            f"| {primary} | {fmt(W['A'], ci=False)} | {fmt(W['B'], ci=False)} | {fmt(W['C'], ci=False)} | {fmt(W['D'], ci=False)} |",
            f"| {old} | {fmt(W_old['A'], ci=False)} | {fmt(W_old['B'], ci=False)} | {fmt(W_old['C'], ci=False)} | – |"]
    tier_A = {t: works(recs, version=primary, condition="A", tier=t) for t in TIERS}
    worst_tier = min((t for t in TIERS if tier_A[t] is not None), key=lambda t: tier_A[t], default=None)
    n = len({(r["split"], r["id"]) for r in recs})
    d = decide(recs, primary)
    a_fails = [r for r in recs if r["version"] == primary and r["condition"] == "A" and r["expected"] == "commands" and not r["works"]]
    from collections import Counter
    kinds = Counter(reason(r) for r in a_fails).most_common(3)
    examples = [first_error(r) for r in a_fails if first_error(r)][:3]
    failure_summary = ("Of the plain model's failures, the most common kinds were: "
                       + "; ".join(f"{k} ({n})" for k, n in kinds) + "."
                       + (" Examples of rejected commands: " + " / ".join(examples) if examples else "")) if a_fails else ""
    advice = what_helped(W)
    text = f"""# How often does AI get Minecraft {primary.rsplit('.', 1)[0]} commands wrong? We let the game grade it.

**TL;DR:** we asked an AI model (`{cfg['model']}`) to write commands for {n} requests and ran every answer on a real {primary} server (and a 1.20.4 one). {what_helped(W)}

## What we did

Requests were the kind people post here: "give me a sharpness 5 sword called Excalibur", "kill every pig not named Wilbur", "make zombies drop diamonds". 150 in total, in five tiers from basics (time, weather, gamemode) to multi-step set-ups with scoreboards and data packs. Twelve were written by a human player before seeing any AI output; the rest we drafted.

Each request ran on a fresh test world with a bot player online. After the AI's commands ran, the harness checked the world itself: is the item in the inventory with the right enchantments, is the pig gone, did the score go up. No human grading, no "looks right".

We compared four set-ups:

- **A, plain:** just the request and the version number.
- **B, grounded:** plus the matching lines of the game's own command tree and the item, effect and entity ids it needs, generated from the {primary} server jar.
- **C, grounded and checked:** B, plus one retry with the server's error message if a command didn't parse.
- **D, AI Command's prompt:** the system prompt and hand-written 26.1 reference from the AI Command mod, same model (without the mod's Java post-processor).

## Results (share of requests where the command actually worked)

{chr(10).join(rows)}

The hardest tier for the plain model was {TIER_NAMES.get(worst_tier, '–')} ({fmt(tier_A.get(worst_tier))}). {failure_summary}

## What it means

Our pre-registered call was: **{SENTENCE[d['decision']]}**, because {d['why']}.

{advice}

## Caveats

One model, one answer per request, and checks written by us (each verified to fail on a clean world and pass with a known-good answer). The bot player isn't a real client. Full tables and the worst failures are in the repo.
"""
    return text


OUT = ROOT / "results/phase0"
CORRECTED = "> **Corrected 2026-10.** Re-graded after the Phase 1 Step 0 harness fixes (scoreboard reset by id, entity over-reach by UUID in the test area, g02 short/int levels, Wilson 95% intervals, measured-only write-up claims, REVIEW.md applied)."


def write_all() -> None:
    recs = load_records()
    OUT.mkdir(parents=True, exist_ok=True)
    res = write_results(recs).split("\n", 2)
    (OUT / "RESULTS.md").write_text("\n".join([res[0], "", CORRECTED] + res[1:]))
    wr = write_writeup(recs).split("\n", 2)
    (OUT / "WRITEUP.md").write_text("\n".join([wr[0], "", CORRECTED] + wr[1:]))
    print(f"wrote results/phase0/RESULTS.md and WRITEUP.md from {len(recs)} records")
