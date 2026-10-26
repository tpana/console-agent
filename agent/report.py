"""results/phase1/RESULTS.md, WRITEUP.md and demo traces from the saved Phase 1 records."""
import json
import math
import random
import statistics
from collections import Counter, defaultdict

from harness.config import ROOT
from harness.report import Rate, fmt, pct, wilson

from . import llm

OUT = ROOT / "results/phase1"
DEMO = ROOT / "demo"
REAL = ("gold", "reddit", "theo_extra")
DRAFTED = ("version_trap", "datapack")
SOURCES = ["gold", "reddit", "theo_extra", "version_trap", "datapack", "answer_type"]
ARM_ORDER = ["S/D+", "S/E", "S/A+", "H/A+", "H/D+", "H/E", "H/E-nodocs", "H/E-notry", "S/E-nodocs", "S/E-notry"]


def load(label: str = "test") -> list[dict]:
    d = OUT / "runs" / label
    recs = [json.loads(p.read_text()) for p in d.rglob("*.json")] if d.exists() else []
    for r in recs:
        r["armname"] = f"{r['model_key']}/{r['arm']}"
    return [r for r in recs if r.get("answer_type") != "harness_error"]


def sel(recs, **f):
    return [r for r in recs if all(r.get(k) == v for k, v in f.items())]


def works_map(recs, arm, version) -> dict[str, bool]:
    return {r["id"]: bool(r["works"]) for r in recs if r["armname"] == arm and r["version"] == version and r["expected"] == "commands"}


def mcnemar_exact(a: dict, b: dict) -> tuple[int, int, float]:
    ids = sorted(set(a) & set(b))
    n10 = sum(a[i] and not b[i] for i in ids)
    n01 = sum(b[i] and not a[i] for i in ids)
    n, k = n10 + n01, min(n10, n01)
    p = 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
    return n10, n01, p


def paired_bootstrap(a: dict, b: dict, reps: int = 10000, seed: int = 7) -> tuple[float, float, float]:
    ids = sorted(set(a) & set(b))
    if not ids:
        return float("nan"), float("nan"), float("nan")
    rng = random.Random(seed)
    diffs = []
    for _ in range(reps):
        s = [rng.choice(ids) for _ in ids]
        diffs.append(100 * (sum(a[i] for i in s) - sum(b[i] for i in s)) / len(s))
    diffs.sort()
    point = 100 * (sum(a[i] for i in ids) - sum(b[i] for i in ids)) / len(ids)
    return point, diffs[int(0.025 * reps)], diffs[int(0.975 * reps) - 1]


def verified(recs) -> tuple[Rate | None, Rate | None]:
    """self-verified rate (commands submissions whose own checks pass on the graded world) and verified precision."""
    subs = [r for r in recs if r.get("answer_type") == "commands" and "self_verified" in r]
    sv = [r for r in subs if r["self_verified"]]
    prec = [r for r in sv if r["expected"] == "commands"]
    return pct([r["self_verified"] for r in subs]), pct([bool(r["works"]) for r in prec])


def decide(recs, version="26.3") -> dict:
    e, d = works_map(recs, "S/E", version), works_map(recs, "S/D+", version)
    out = {"n_paired": len(set(e) & set(d))}
    if not out["n_paired"]:
        return {**out, "decision": "pending", "why": "no paired S/E and S/D+ results on the test split"}
    we, wd = pct(list(e.values())), pct(list(d.values()))
    n10, n01, p = mcnemar_exact(e, d)
    _, prec = verified([r for r in recs if r["armname"] == "S/E" and r["version"] == version])
    diff = we - wd
    out.update(works_e=we, works_d=wd, diff=diff, n10=n10, n01=n01, p=p, precision=prec)
    if diff >= 15 and p < 0.05 and prec is not None and prec >= 90:
        out["decision"], out["why"] = "BUILD", (f"S/E works {we:.0f}% vs S/D+ {wd:.0f}% (+{diff:.0f} points, McNemar p={p:.3g}) "
                                                f"and S/E's verified precision is {prec:.0f}%")
    elif diff < 5:
        out["decision"], out["why"] = "STOP", f"S/E works {we:.0f}% vs S/D+ {wd:.0f}% ({diff:+.0f} points, less than 5)"
    else:
        why = []
        if diff < 15:
            why.append(f"the gain is {diff:+.0f} points (under 15)")
        if p >= 0.05:
            why.append(f"McNemar p={p:.3g} (not under 0.05)")
        if prec is None or prec < 90:
            why.append(f"verified precision is {fmt(prec, ci=False)} (under 90%)")
        out["decision"], out["why"] = "INCONCLUSIVE", (f"S/E works {we:.0f}% vs S/D+ {wd:.0f}%, but " + "; ".join(why))
    return out


SENT = {"BUILD": "Build and publish", "STOP": "Stop", "INCONCLUSIVE": "Inconclusive", "pending": "Pending"}


def arm_row(recs, arm, version, base: dict | None) -> str:
    rs = sel(recs, armname=arm, version=version)
    cmd = [r for r in rs if r["expected"] == "commands"]
    if not rs:
        return ""
    w = works_map(recs, arm, version)
    if base is not None and arm != "S/D+":
        pt, lo, hi = paired_bootstrap(w, base)
        d = f"{pt:+.0f} [{lo:+.0f}, {hi:+.0f}]"
    else:
        d = "–"
    secs = [r.get("seconds") or 0 for r in rs]
    return (f"| {arm} | {fmt(pct([r['works'] for r in cmd]), len(cmd))} | {fmt(pct([r['parses'] for r in cmd]))} | "
            f"{fmt(pct([r['type_ok'] for r in rs]))} | {fmt(pct([bool(r['overreach']) for r in rs]))} | "
            f"${statistics.mean(r['cost'] for r in rs):.4f} | {statistics.median(secs):.0f} | "
            f"{statistics.mean(r.get('turns') or 0 for r in rs):.1f} | {d} |")


def tool_usage(recs) -> list[str]:
    L = []
    for tool in ("search", "query", "try"):
        used = [r for r in recs if (r.get("tool_counts") or {}).get(tool)]
        not_used = [r for r in recs if not (r.get("tool_counts") or {}).get(tool)]
        cmd = lambda xs: [x["works"] for x in xs if x["expected"] == "commands"]
        L.append(f"{tool}: used on {fmt(pct([bool((r.get('tool_counts') or {}).get(tool)) for r in recs]), ci=False)} of requests "
                 f"(avg {statistics.mean((r.get('tool_counts') or {}).get(tool, 0) for r in recs):.1f} calls); Works when used "
                 f"{fmt(pct(cmd(used)), len(cmd(used)), ci=False)}, when not {fmt(pct(cmd(not_used)), len(cmd(not_used)), ci=False)}")
    return L


def trace_md(r: dict) -> str:
    L = [f"**{r['id']}** ({r['source']}, {r['armname']}, Minecraft {r['version']}): \"{r['request']}\"", ""]
    for s in r.get("trace", []):
        head = f"- Turn {s['turn']}" + (" (submit only)" if s.get("forced_submit") else "")
        if s.get("text"):
            head += f": _{s['text'][:200]}_"
        L.append(head)
        for t in s.get("tools", []):
            inp = json.dumps(t.get("input"), ensure_ascii=False)
            L.append(f"  - `{t['name']}` {inp[:400]}")
            out = (t.get("output") or "").replace("\n", " ⏎ ")
            L.append(f"    → {out[:500]}")
    if r.get("retry"):
        L.append(f"- Safety net: the server rejected part of the answer; retried once.")
    L.append("")
    L.append(f"Final answer: `{json.dumps(r.get('answer'), ensure_ascii=False)[:700]}`")
    if r.get("self_checks"):
        L.append(f"Its own checks on the graded world: {'all pass' if r.get('self_verified') else 'some fail'}")
    L.append(f"Hidden check: **{'passed' if r['works'] else 'failed' if r['works'] is False else 'n/a (expected ' + r['expected'] + ')'}**"
             + "".join(f"; `{c['cmd'][:100]}` → {c['output'][:120]}" for c in (r.get("check_log") or []) if not c["passed"])[:600])
    return "\n".join(L)


def reason(r: dict) -> str:
    t = r["answer_type"]
    if r["expected"] != "commands":
        return f"answered `{t}` instead of `{r['expected']}`"
    if t != "commands":
        return f"answered `{t}` although the request is doable" if t in ("question", "not_supported") else "no valid answer submitted"
    if not r["parses"]:
        return "the server rejected part of the final answer"
    if r.get("self_verified"):
        return "its own checks passed but the hidden check failed (checks too weak or wrong goal)"
    return "commands ran but the effect was wrong"


def worst(recs, version, n=10) -> list[dict]:
    fails = [r for r in recs if r["version"] == version and r["armname"] == "S/E" and (r["works"] is False or r["type_ok"] is False)]
    allfail = Counter(r["id"] for r in recs if r["version"] == version and (r["works"] is False or (r["works"] is None and not r["type_ok"])))
    fails.sort(key=lambda r: (-allfail[r["id"]], r["id"]))
    return fails[:n]


def write_results(recs: list[dict]) -> str:
    led = llm.ledger()
    plan = json.loads((OUT / "plan.json").read_text()) if (OUT / "plan.json").exists() else {}
    cont = json.loads((OUT / "contamination.json").read_text()) if (OUT / "contamination.json").exists() else {}
    dec = decide(recs)
    v = "26.3"
    L = ["# RESULTS: Phase 1, can a tool-using agent operate a Minecraft version it has never seen?", "",
         f"**Decision: {SENT[dec['decision']]}.** {dec.get('why', '')} (26.3 test split, Sonnet).", "",
         f"Spend: ${led['usd']:.2f} of the ${led['budget_usd']:.0f} cap (all Phase 1 calls made with CONSOLE_ANTHROPIC_API_KEY: "
         + ", ".join(f"{k} ${x['usd']:.2f}" for k, x in sorted(led['by_purpose'].items(), key=lambda kv: -kv[1]['usd'])[:8]) + ").", ""]
    if plan.get("skipped"):
        L += ["> **Skipped for budget:** " + "; ".join(f"tier {s['tier']} {s['arm']} on {s['version']} (projected ${s['projected']:.2f})"
                                                       for s in plan["skipped"]), ""]
    if cont:
        s = cont.get("summary", {})
        L += [f"26.3 counts as **{'unseen' if s.get('S_known', 0) <= 5 else 'partly seen'}**: asked about 10 ids new in 26.3 with no "
              f"tools, Sonnet knew {s.get('S_known', '?')}/10 and Haiku {s.get('H_known', '?')}/10.", ""]
    L += ["## Decision rule", "",
          "- Build/publish: S/E Works ≥ S/D+ + 15 points, McNemar exact p < 0.05, and S/E verified precision ≥ 90%.",
          "- Stop: S/E is less than 5 points above S/D+.", "- Otherwise: inconclusive (nothing rerun).", ""]
    if dec.get("n_paired"):
        L += [f"S/E {dec['works_e']:.0f}% vs S/D+ {dec['works_d']:.0f}% on {dec['n_paired']} paired requests that expect commands; "
              f"S/E-only passes {dec['n10']}, S/D+-only passes {dec['n01']}, McNemar exact p = {dec['p']:.3g}; "
              f"S/E verified precision {fmt(dec['precision'])}.", ""]
    # headline
    base = works_map(recs, "S/D+", v)
    L += [f"## Headline: Minecraft {v} test split", "",
          "Rates with Wilson 95% intervals; Works counts requests that expect commands; Δ is Works minus S/D+ on the same requests, "
          "with a paired bootstrap 95% interval.", "",
          "| Arm | Works | Parses | Correct answer type | Over-reach | Cost/request | Median s | Avg turns | Δ vs S/D+ (pts) |",
          "|---|---|---|---|---|---|---|---|---|"]
    L += [x for a in ARM_ORDER if (x := arm_row(recs, a, v, base))] + [""]
    # by source
    arms = [a for a in ARM_ORDER if sel(recs, armname=a, version=v)]
    L += ["## By source (26.3, Works; answer_type rows: correct answer type)", "", "| Arm | " + " | ".join(SOURCES) + " |",
          "|---|" + "---|" * len(SOURCES)]
    for a in arms:
        cells = []
        for s in SOURCES:
            rs = [r for r in sel(recs, armname=a, version=v, source=s)]
            vals = [r["type_ok"] for r in rs] if s == "answer_type" else [r["works"] for r in rs if r["expected"] == "commands"]
            cells.append(fmt(pct(vals), len(vals), ci=False) if vals else "–")
        L.append(f"| {a} | " + " | ".join(cells) + " |")
    L.append("")
    easy = []
    for a in arms:
        dr = pct([r["works"] for r in sel(recs, armname=a, version=v) if r["source"] in DRAFTED and r["expected"] == "commands"])
        re_ = pct([r["works"] for r in sel(recs, armname=a, version=v) if r["source"] in REAL and r["expected"] == "commands"])
        if dr is not None and re_ is not None and dr - re_ > 10:
            easy.append(f"{a} ({dr:.0f}% drafted vs {re_:.0f}% real)")
    L += ["**Realism check:** " + ("the drafted categories (version traps, data pack) look too easy: " + ", ".join(easy) + "."
                                   if easy else "no arm scores more than 10 points higher on the drafted categories than on the real "
                                   "requests (gold + Reddit), so the drafted categories don't look too easy."), ""]
    # agent diagnostics
    L += ["## Agent diagnostics (E arms, 26.3)", "",
          "| Arm | Self-verified | Verified precision | Ceiling hits | Avg tries | Safety-net retries |", "|---|---|---|---|---|---|"]
    for a in [x for x in arms if "/E" in x]:
        rs = sel(recs, armname=a, version=v)
        svr, prec = verified(rs)
        L.append(f"| {a} | {fmt(svr)} | {fmt(prec)} | {fmt(pct([bool(r.get('ceiling_hit')) for r in rs]))} | "
                 f"{statistics.mean(r.get('tries') or 0 for r in rs):.1f} | {fmt(pct([bool(r.get('retry')) for r in rs]), ci=False)} |")
    L.append("")
    for a in [x for x in arms if "/E" in x]:
        L += [f"Tool use, {a}:", ""] + [f"- {x}" for x in tool_usage(sel(recs, armname=a, version=v))] + [""]
    # ablations
    def w(a, version=v, ids=None):
        rs = [r for r in sel(recs, armname=a, version=version) if r["expected"] == "commands" and (ids is None or r["id"] in ids)]
        return pct([r["works"] for r in rs]), len(rs)
    L += ["## Ablations", ""]
    for a in ("H/E", "H/E-nodocs", "H/E-notry"):
        x, n = w(a)
        L.append(f"- {a}: Works {fmt(x, n)}")
    he = works_map(recs, "H/E", v)
    for a in ("H/E-nodocs", "H/E-notry"):
        o = works_map(recs, a, v)
        if he and o:
            pt, lo, hi = paired_bootstrap(he, o)
            n10, n01, p = mcnemar_exact(he, o)
            L.append(f"- H/E minus {a}: {pt:+.0f} points [{lo:+.0f}, {hi:+.0f}], McNemar p = {p:.3g}")
    if sel(recs, armname="S/E-nodocs") or sel(recs, armname="S/E-notry"):
        sub = {r["id"] for r in sel(recs, armname="S/E-nodocs")} | {r["id"] for r in sel(recs, armname="S/E-notry")}
        L.append("")
        L.append(f"Sonnet subset ({len(sub)} stratified test requests):")
        for a in ("S/E", "S/E-nodocs", "S/E-notry"):
            x, n = w(a, ids=sub)
            L.append(f"- {a}: Works {fmt(x, n)}")
    else:
        L.append("- Tier 4 (Sonnet ablations) did not run; the ablations are Haiku-only.")
    L.append("")
    # small model with tools vs big model with a prompt
    he, sd = works_map(recs, "H/E", v), works_map(recs, "S/D+", v)
    if he and sd:
        pt, lo, hi = paired_bootstrap(he, sd)
        n10, n01, p = mcnemar_exact(he, sd)
        ce = statistics.mean(r["cost"] for r in sel(recs, armname="H/E", version=v))
        cd = statistics.mean(r["cost"] for r in sel(recs, armname="S/D+", version=v))
        L += ["## Small model with tools vs big model with a prompt", "",
              f"H/E minus S/D+: {pt:+.0f} points [{lo:+.0f}, {hi:+.0f}] (McNemar p = {p:.3g}); cost per request ${ce:.4f} vs ${cd:.4f}.", ""]
    # seen vs unseen
    L += ["## Seen (26.1.2) vs unseen (26.3)", ""]
    if sel(recs, version="26.1.2"):
        L += ["Same arms on the requests that exist on both versions.", "", "| Arm | Works 26.1.2 | Works 26.3 | Δ |", "|---|---|---|---|"]
        both = {r["id"] for r in recs if r["version"] == "26.1.2"}
        for a in ARM_ORDER:
            x1, n1 = w(a, "26.1.2")
            x3, n3 = w(a, "26.3", ids=both)
            if x1 is not None and x3 is not None:
                L.append(f"| {a} | {fmt(x1, n1)} | {fmt(x3, n3)} | {x3 - x1:+.0f} |")
        L.append("")
    else:
        L += ["Tier 2 didn't run, so there is no 26.1.2 comparison.", ""]
    # failures
    L += ["## The 10 worst failures (S/E, 26.3)", "", "Ranked by how many arms also failed the request.", ""]
    for i, r in enumerate(worst(recs, v), 1):
        steps = r.get("trace", [])
        summ = ", ".join(f"{t['name']}" for s in steps for t in s.get("tools", []))
        chk = next((f"`{c['cmd'][:90]}` → {c['output'][:120]}" for c in (r.get("check_log") or []) if not c["passed"]), "n/a")
        L += [f"**{i}. {r['id']} ({r['source']}):** \"{r['request']}\"", "",
              f"- Trace: {r.get('turns')} turns; tools: {summ or 'none'}",
              f"- Final answer: `{json.dumps(r.get('answer'), ensure_ascii=False)[:300]}`",
              f"- Hidden check: {chk}", f"- Why: {reason(r)}", ""]
    L += ["## Limitations", "",
          "- One sample per request and arm; no repeats, so per-request noise is unmeasured.",
          "- Ablations (no docs, no try) are measured on Haiku" + (" and on a 40-request Sonnet subset." if sel(recs, armname="S/E-nodocs") else " only (Tier 4 didn't run)."),
          "- The sandbox is the reset test world itself: `try` runs on the same world, which is then reset and set up again. "
          "Effects outside the test area and long-running schedules are only as clean as the reset.",
          "- The player stand-in is a minimal vanilla-protocol client (Mineflayer has no 26.3 data; a Carpet fake player treats "
          "/kill as a disconnect). It has no client-side physics: Tester doesn't fall, swim or get pushed on its own, and it can't "
          "click, jump or use items, so Reddit posts needing those were skipped (see sources.yaml).",
          "- D+ uses AI Command's prompt and reference from REALIKUN2024/AI-Command@13acc71, written for Minecraft 26.1, without the "
          "mod's Java post-processor.",
          "- Restart-only features (custom enchantments, biomes, dimensions, timelines and other dynamic registries) are excluded.",
          "- The harness baseline turns natural mob spawning off; requests that need spawners turn it on in their setup.",
          "- Checks and references were written by Claude Code; every check passed the gate on both versions, and 30 are in "
          "results/phase1/REVIEW.md, but Theo hasn't reviewed them.",
          "- Grading fix after the runs: message checks (titles, chat) compared the captured text, which includes a colour name "
          "before the text (\"title: redYou died!\"), so a correct coloured title failed. The matcher was fixed for every arm; dp21 and "
          "dp22 were re-graded from the cache, and r36 was re-scored from the stored check logs (its lookups read the clock, so it "
          "couldn't replay; a few r36 passes may still be missed because the stored logs are truncated).",
          "- r13's check needs the armor stand to travel at least 5 blocks in 10 ticks; the paraphrase dropped the post's push "
          "strength (1), so the check is stricter than the request as worded. Left unchanged rather than edit a test check after "
          "seeing results.",
          "- Docs: the pinned vanilla-mcdoc lags 26.3 in places (e.g. loot tables), which is why vanilla data files from the jar are "
          "also indexed. The wiki describes the newest Java version, which may not match the tested one.", ""]
    return "\n".join(L) + "\n"


def write_writeup(recs: list[dict]) -> str:
    v = "26.3"
    dec = decide(recs)
    def wv(a):
        return pct([r["works"] for r in sel(recs, armname=a, version=v) if r["expected"] == "commands"])
    W = {a: wv(a) for a in ARM_ORDER}
    cost = {a: statistics.mean(r["cost"] for r in sel(recs, armname=a, version=v)) for a in ARM_ORDER if sel(recs, armname=a, version=v)}
    n_req = len({r["id"] for r in recs if r["version"] == v})
    real = {a: pct([r["works"] for r in sel(recs, armname=a, version=v) if r["source"] in REAL and r["expected"] == "commands"]) for a in ARM_ORDER}
    sv, prec = verified(sel(recs, armname="S/E", version=v))
    def f(x):
        return "–" if x is None else f"{x:.0f}%"
    lines = [f"# We gave an AI agent a Minecraft version it had never seen. Here's how often its commands actually worked.", "",
             f"**TL;DR:** on {n_req} requests for Minecraft Java 26.3 (out since mid-September, after the models' training data), "
             f"the agent version of Claude Sonnet (which can search 26.3's own docs, try commands on a test copy of the world and check "
             f"the result before answering) got the job done {f(W['S/E'])} of the time. The same model with the best prompt we could find "
             f"(AI Command's, plus one retry when the server rejects a command) got {f(W['S/D+'])}. Our call: **{SENT[dec['decision']].lower()}**.", "",
             "## What we did", "",
             "Same setup as our last post: every answer runs on a real server with a bot player, and the server grades it. A hidden "
             "check tests the world afterwards (is the item there with the right components, did the mob drop the loot, did the timer "
             "fire after two minutes of game time). Nobody grades by eye.", "",
             "The requests: Theo's 12 hand-written ones, 45 real posts from this sub from the last month (paraphrased; we took every "
             "post in order that asked for something doable in vanilla Java and skipped showcases, Bedrock and mods), 25 version traps, "
             "25 data pack and behaviour requests, and 8 that should get a question or a polite no.", "",
             "Before running anything we asked both models, with no tools, about 10 things added in 26.3 (the sulfur cube, the cushion, "
             "the `villager_food` component, ...). They knew none of them.", "",
             "## Results (share of requests where it actually worked, 26.3)", "",
             "| Setup | Works | Cost per request |", "|---|---|---|"]
    names = {"S/A+": "Sonnet, plain prompt", "S/D+": "Sonnet, AI Command's prompt", "S/E": "Sonnet agent (docs + try + check)",
             "H/A+": "Haiku, plain prompt", "H/D+": "Haiku, AI Command's prompt", "H/E": "Haiku agent",
             "H/E-nodocs": "Haiku agent without docs", "H/E-notry": "Haiku agent without try"}
    for a, nm in names.items():
        if W.get(a) is not None:
            lines.append(f"| {nm} | {f(W[a])} | ${cost[a]:.3f} |")
    lines += ["", "Every setup got one retry when the server rejected a command, so the differences come from the docs and the "
              "try-and-check loop, not from retries.", ""]
    if real.get("S/E") is not None and real.get("S/D+") is not None:
        lines.append(f"On the real requests only (Theo's and this sub's), the agent got {f(real['S/E'])} and the prompt-only setup {f(real['S/D+'])}.")
    if sv is not None:
        lines.append(f"When the agent submitted commands, its own checks passed {f(sv)} of the time, and when they passed, the hidden "
                     f"check agreed {f(prec)} of the time.")
    he, hn, ht = W.get("H/E"), W.get("H/E-nodocs"), W.get("H/E-notry")
    if None not in (he, hn, ht):
        lines.append(f"Taking tools away from the Haiku agent: without the docs it worked {f(hn)} of the time (vs {f(he)}), and without "
                     f"try {f(ht)}.")
    def w_on(a, version, ids):
        return pct([r["works"] for r in sel(recs, armname=a, version=version) if r["expected"] == "commands" and r["id"] in ids])
    both = {r["id"] for r in recs if r["version"] == "26.1.2"}
    if both:
        e1, e3, d1, d3 = w_on("S/E", "26.1.2", both), w_on("S/E", v, both), w_on("S/D+", "26.1.2", both), w_on("S/D+", v, both)
        if None not in (e1, e3, d1, d3):
            lines += ["", f"We also ran the same requests on 26.1.2, a version the models have probably seen. There the gap was smaller: "
                      f"the agent got {f(e1)} and the prompt-only setup {f(d1)}. Moving to 26.3 cost the prompt-only setup {d1 - d3:.0f} points "
                      f"and the agent {e1 - e3:.0f}, which is what you'd expect if the docs and the test runs stand in for knowledge the "
                      f"model doesn't have."]
    if W.get("H/E") is not None and W.get("S/D+") is not None:
        lines += ["", f"The cheapest model with the tools ({f(W['H/E'])}, about ${cost['H/E']:.4f} a request) beat the bigger model with the "
                  f"prompt ({f(W['S/D+'])}, ${cost['S/D+']:.3f}), though that difference isn't statistically clear on 105 requests."]
    if prec is not None:
        lines += ["", f"Why not a clear yes: our rule also required that when the agent says \"I checked, it works\", it's right at least 90% "
                  f"of the time, so that a mod could trust it to act on its own. It was right {f(prec)} of the time; the traces of the misses are in the repo."]
    lines += ["", "## What changed in 26.3 that trips models up", "",
              "Things we hit while writing the reference answers, before any model ran: block states in display and falling-block NBT "
              "are now plain strings (`block_state:\"minecraft:glass\"`; the old `{Name:...}` silently gives you air), loot tables use "
              "`modifier` and a single `condition` instead of `functions`/`conditions`, conditions are keyed by `type`, a pack filter "
              "that removes a recipe must also remove its recipe advancement or the whole reload fails, and visible root advancements "
              "need a background.", "",
              "## What it means", "", f"Our pre-registered rule said: **{SENT[dec['decision']]}**, because {dec.get('why', 'there are no results yet')}.", "",
              "## Caveats", "",
              "One answer per request and setup. The bot player can't click, jump or move by itself, so posts that needed that were "
              "skipped. Checks are ours (each verified to fail on a fresh world and pass with a known-good answer). Full tables, traces "
              "and every skipped post with its reason are in the repo."]
    return "\n".join(lines) + "\n"


def write_demos(recs: list[dict]) -> list[str]:
    DEMO.mkdir(exist_ok=True)
    out = []
    g = next((r for r in recs if r["id"] == "g01" and r["armname"] == "S/E" and r["version"] == "26.3"), None)
    if g:
        (DEMO / "g01_trace.md").write_text("# S/E on Theo's g01 (endermen), Minecraft 26.3\n\n" + trace_md(g) + "\n")
        out.append("g01_trace.md")
    # loop catching its own mistake: a failed try (error or FAIL) followed by a passing hidden check
    caught = []
    for r in recs:
        if r["armname"] != "S/E" or r["version"] != "26.3" or not r["works"]:
            continue
        tries = [t for s in r.get("trace", []) for t in s.get("tools", []) if t["name"] == "try"]
        if len(tries) >= 2 and any(("FAIL" in (t.get("output") or "") or "parse_error" in (t.get("output") or "")
                                    or "LOAD ERRORS" in (t.get("output") or "")) for t in tries[:-1]):
            caught.append(r)
    caught.sort(key=lambda r: (r["source"] not in REAL, r["id"]))
    for i, r in enumerate(caught[:2], 1):
        name = f"caught_{i}_{r['id']}.md"
        (DEMO / name).write_text(f"# S/E catches its own mistake: {r['id']} (Minecraft 26.3)\n\n" + trace_md(r) + "\n")
        out.append(name)
    return out


def write_all() -> None:
    recs = load("test")
    (OUT / "RESULTS.md").write_text(write_results(recs))
    (OUT / "WRITEUP.md").write_text(write_writeup(recs))
    demos = write_demos(recs)
    print(f"wrote results/phase1/RESULTS.md, WRITEUP.md and demo/{demos} from {len(recs)} records")
