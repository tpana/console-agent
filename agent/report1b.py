"""results/phase1b/RESULTS.md, demo/test_steps_trace.md and the cascades, from the saved Phase 1b records.

  python -m agent.report1b
"""
import json
import statistics
from collections import Counter

from harness.config import ROOT
from harness.report import fmt, pct

from . import llm
from .report import SENT, mcnemar_exact, paired_bootstrap, trace_md

OUT = ROOT / "results/phase1b"
RUNS = ROOT / "results/phase1/runs"
RESCORED = OUT / "phase1_rescored/runs"
DEMO = ROOT / "demo"
LABEL = "test1b"
ARMS = ["S/E2", "S/D+", "H/E2", "S/E2-lean"]
NAMES = {"S/E2": "S/E v2", "S/D+": "S/D+", "H/E2": "H/E v2", "S/E2-lean": "S/E-lean"}
SOURCES = ["reddit", "behaviour", "theo_extra"]


def load_dir(d) -> list[dict]:
    recs = [json.loads(p.read_text()) for p in d.rglob("*.json")] if d.exists() else []
    for r in recs:
        r["armname"] = f"{r['model_key']}/{r['arm']}"
    return [r for r in recs if r.get("answer_type") != "harness_error"]


def by_arm(recs, arm, ids=None) -> list[dict]:
    return [r for r in recs if r["armname"] == arm and (ids is None or r["id"] in ids)]


def wmap(rs) -> dict:
    return {r["id"]: bool(r["works"]) for r in rs if r["expected"] == "commands"}


def omap(rs) -> dict:
    return {r["id"]: bool(r["overreach"]) for r in rs}


# ---------------------------------------------------------------- per-arm metrics
def metrics(rs) -> dict:
    cmd = [r for r in rs if r["expected"] == "commands"]
    subs = [r for r in rs if r.get("self_tested") is not None]
    st = [r for r in subs if r["self_tested"] and r["expected"] == "commands"]
    lt = [r for r in rs if r.get("last_try_passed") and r["expected"] == "commands"]
    return {"n": len(rs), "works": pct([r["works"] for r in cmd]), "n_cmd": len(cmd),
            "parses": pct([r["parses"] for r in cmd]), "overreach": pct([bool(r["overreach"]) for r in rs]),
            "self_tested": pct([r["self_tested"] for r in subs]) if subs else None,
            "st_precision": pct([r["works"] for r in st]) if st else None,
            "lt_precision": pct([r["works"] for r in lt]) if lt else None,
            "cost": statistics.mean(r["cost"] for r in rs) if rs else 0,
            "secs": statistics.median(r.get("seconds") or 0 for r in rs) if rs else 0,
            "turns": statistics.mean(r.get("turns") or 0 for r in rs) if rs else 0}


def row(name, m, d="–", mc="–") -> str:
    return (f"| {name} | {fmt(m['works'], m['n_cmd'])} | {fmt(m['parses'])} | {fmt(m['overreach'])} | "
            f"{fmt(m['self_tested'])} | {fmt(m['st_precision'])} | {fmt(m['lt_precision'])} | ${m['cost']:.4f} | "
            f"{m['secs']:.0f} | {m['turns']:.1f} | {d} | {mc} |")


HEAD = ["| Setup | Works | Parses | Over-reach | Self-tested | Self-test precision | Last-try precision | Cost/request | "
        "Median s | Avg turns | Δ Works vs S/D+ (pts, 95% CI) | McNemar vs S/D+ |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|"]


def delta(rs, base) -> tuple[str, str]:
    a, b = wmap(rs), wmap(base)
    if not set(a) & set(b):
        return "–", "–"
    pt, lo, hi = paired_bootstrap(a, b)
    n10, n01, p = mcnemar_exact(a, b)
    return f"{pt:+.0f} [{lo:+.0f}, {hi:+.0f}]", f"{n10}/{n01}, p = {p:.3g}"


# ---------------------------------------------------------------- decision
def decide(recs) -> dict:
    e, d = by_arm(recs, "S/E2"), by_arm(recs, "S/D+")
    we, wd = wmap(e), wmap(d)
    ids = sorted(set(we) & set(wd))
    if not ids:
        return {"decision": "pending", "why": "no paired S/E v2 and S/D+ results"}
    pe = 100 * sum(we[i] for i in ids) / len(ids)
    pd = 100 * sum(wd[i] for i in ids) / len(ids)
    n10, n01, p = mcnemar_exact(we, wd)
    me, md = metrics(e), metrics(d)
    prec = me["st_precision"]
    or_gap = (me["overreach"] or 0) - (md["overreach"] or 0)
    diff = pe - pd
    tests = {"works +15": diff >= 15, "McNemar p < 0.05": p < 0.05, "self-test precision ≥ 90%": prec is not None and prec >= 90,
             "over-reach ≤ S/D+ + 5": or_gap <= 5}
    if all(tests.values()):
        dec = "BUILD"
    elif diff < 5:
        dec = "STOP"
    else:
        dec = "INCONCLUSIVE"
    why = (f"S/E v2 {pe:.0f}% vs S/D+ {pd:.0f}% Works on {len(ids)} paired requests ({diff:+.0f} points; S/E-only passes {n10}, "
           f"S/D+-only {n01}, McNemar exact p = {p:.3g}); self-test precision {fmt(prec)}; over-reach {me['overreach']:.0f}% vs "
           f"{md['overreach']:.0f}% ({or_gap:+.0f} points). Rule checks: "
           + ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in tests.items()) + ".")
    return {"decision": dec, "why": why, "diff": diff, "p": p, "tests": tests, "n": len(ids)}


# ---------------------------------------------------------------- cascades
def escalate(h: dict) -> bool:
    if h["answer_type"] == "question":
        return False
    capped = bool(h.get("ceiling_hit")) or any(s.get("forced_submit") for s in h.get("trace", []))
    return (h.get("self_tested") is not True or h["answer_type"] in ("not_supported", "invalid", "invalid_json")
            or h.get("answer") is None or capped)


def cascade(recs, big: str, ids=None) -> list[dict]:
    hs = {r["id"]: r for r in by_arm(recs, "H/E2", ids)}
    ss = {r["id"]: r for r in by_arm(recs, big, ids)}
    out = []
    for i in sorted(set(hs) & set(ss)):
        h, s = hs[i], ss[i]
        esc = escalate(h)
        f = dict(s if esc else h)
        f["armname"] = f"H/E2→{big}"
        f["escalated"] = esc
        f["cost"] = h["cost"] + (s["cost"] if esc else 0)
        f["seconds"] = (h.get("seconds") or 0) + (h.get("selftest_seconds") or 0) + ((s.get("seconds") or 0) if esc else 0)
        f["turns"] = (h.get("turns") or 0) + ((s.get("turns") or 0) if esc else 0)
        out.append(f)
    return out


# ---------------------------------------------------------------- token-type cost breakdown
def token_costs(rs) -> dict:
    tot = Counter()
    for r in rs:
        p = llm.p1cfg()["prices"][r["model"]]
        for c in r.get("calls", []):
            u = c["usage"]
            tot["input"] += u.get("input_tokens", 0) * p["input"] / 1e6
            tot["cache_write"] += u.get("cache_creation_input_tokens", 0) * p["cache_write"] / 1e6
            tot["cache_read"] += u.get("cache_read_input_tokens", 0) * p["cache_read"] / 1e6
            tot["output"] += u.get("output_tokens", 0) * p["output"] / 1e6
            for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
                tot["tok_" + k] += u.get(k, 0)
    n = max(1, len(rs))
    return {k: v / n for k, v in tot.items()}


def cost_rows(name, rs) -> str:
    t = token_costs(rs)
    total = sum(t[k] for k in ("input", "cache_write", "cache_read", "output"))
    cell = lambda k, tk: f"${t[k]:.4f} ({t['tok_' + tk]:,.0f} tok)"
    return (f"| {name} | {cell('input', 'input_tokens')} | {cell('cache_write', 'cache_creation_input_tokens')} | "
            f"{cell('cache_read', 'cache_read_input_tokens')} | {cell('output', 'output_tokens')} | ${total:.4f} |")


# ---------------------------------------------------------------- failures
def reason(r: dict) -> str:
    t = r["answer_type"]
    if r["expected"] != "commands":
        return f"answered `{t}` instead of `{r['expected']}`"
    if t != "commands":
        return f"answered `{t}` although the request is doable" if t in ("question", "not_supported") else "no valid answer submitted"
    if not r["parses"]:
        return "the server rejected part of the final answer"
    if r.get("self_tested"):
        return "its own replayed test passed but the hidden check failed (test too weak or wrong goal)"
    return "commands ran but the effect was wrong"


def answer_cmds(r) -> str:
    a = r.get("answer") or {}
    parts = list(a.get("commands") or [])
    for path, body in ((a.get("datapack") or {}).get("files") or {}).items():
        if path.endswith(".mcfunction"):
            parts += [f"{path.rsplit('/', 1)[-1]}: {line}" for line in str(body).splitlines() if line.strip()]
    return "; ".join(f"`{c[:110]}`" for c in parts[:4]) + (" …" if len(parts) > 4 else "")


# ---------------------------------------------------------------- RESULTS.md
def write_results() -> str:
    recs = load_dir(RUNS / LABEL)
    led = llm.ledger()
    fz = json.loads((OUT / "freeze.json").read_text()) if (OUT / "freeze.json").exists() else {}
    dec = decide(recs)
    base = by_arm(recs, "S/D+")
    lean = by_arm(recs, "S/E2-lean")
    lean_ids = {r["id"] for r in lean}
    c1 = cascade(recs, "S/E2")
    c2 = cascade(recs, "S/E2-lean", lean_ids) if lean else []
    me = metrics(by_arm(recs, "S/E2"))

    # product question: under $0.015/request, Works within 3 points of S/E v2, over-reach ≤ S/E v2's (on the same requests)
    cands = [("H/E v2", by_arm(recs, "H/E2")), ("Cascade H/E v2 → S/E v2", c1)]
    if lean:
        cands += [("S/E-lean", lean), ("Cascade H/E v2 → S/E-lean", c2)]
    prod = []
    for name, rs in cands:
        ids = {r["id"] for r in rs}
        ref = metrics(by_arm(recs, "S/E2", ids))
        m = metrics(rs)
        if not rs or ref["works"] is None:
            continue
        ok = m["cost"] < 0.015 and m["works"] >= ref["works"] - 3 and m["overreach"] <= ref["overreach"]
        prod.append((name, m, ref, ok))
    winners = [p for p in prod if p[3]]

    L = ["# RESULTS: Phase 1b, agent v2 with separate test steps on unseen Minecraft 26.3", "",
         f"**Decision: {SENT[dec['decision']]}.** {dec['why']}", ""]
    if winners:
        best = min(winners, key=lambda p: p[1]["cost"])
        L += [f"**Product answer: yes.** {best[0]} costs ${best[1]['cost']:.4f}/request with Works {best[1]['works']:.0f}% vs S/E v2 "
              f"{best[2]['works']:.0f}% on the same requests and over-reach {best[1]['overreach']:.0f}% vs {best[2]['overreach']:.0f}%.", ""]
    else:
        L += ["**Product answer: no.** No setup under $0.015/request reached Works within 3 points of S/E v2 with over-reach no higher "
              "than S/E v2's. Closest: " + "; ".join(
                  f"{n} ${m['cost']:.4f}/request, Works {m['works']:.0f}% vs {ref['works']:.0f}%, over-reach {m['overreach']:.0f}% vs "
                  f"{ref['overreach']:.0f}%" for n, m, ref, _ in prod) + ".", ""]
    L += [f"Spend: ${led['usd']:.2f} of the ${led['budget_usd']:.0f} cap (" + ", ".join(
        f"{k} ${x['usd']:.2f}" for k, x in sorted(led['by_purpose'].items(), key=lambda kv: -kv[1]['usd'])[:8]) + ").", ""]
    if fz.get("skipped"):
        L += ["> **Skipped for budget:** " + "; ".join(f"tier {s['tier']} {s['arm']} (projected ${s['projected']:.2f}, "
                                                       f"remaining ${s['remaining']:.2f})" for s in fz["skipped"]), ""]
    L += ["## Decision rule", "",
          "- Build: S/E v2 Works ≥ S/D+ + 15 points, McNemar exact p < 0.05, S/E v2 self-test precision ≥ 90%, and S/E v2 over-reach "
          "no more than 5 points above S/D+'s.", "- Stop: S/E v2 is less than 5 points above S/D+.", "- Otherwise: inconclusive.", "",
          f"## Headline: 26.3, {len({r['id'] for r in recs})} fresh test requests", "",
          "Wilson 95% intervals. Works counts requests that expect commands. Self-tested = the agent's own test (setup → answer → "
          "test steps → fast-forward → its checks) passed when replayed on a fresh world after grading; self-test precision = Works "
          "among self-tested; last-try precision = Works among requests whose last `try` passed. Δ and McNemar (S/E-only passes / "
          "S/D+-only passes) are paired on the same requests." + (" S/E-lean ran on the 40-request Tier 2 subset; its Δ is "
          "against S/D+ on those 40." if lean else ""), ""] + HEAD
    for a in ARMS:
        rs = by_arm(recs, a)
        if not rs:
            continue
        d, mc = delta(rs, base) if a != "S/D+" else ("–", "–")
        L.append(row(NAMES[a], metrics(rs), d, mc))
    if lean:
        L.append(row("S/E v2, same 40", metrics(by_arm(recs, "S/E2", lean_ids)), *delta(by_arm(recs, "S/E2", lean_ids), base)))
    L.append("")

    # over-reach detail
    L += ["## Over-reach detail", "",
          "Over-reach = something in the world changed that the reference answer does not change (sentinel keys), or a blocked server "
          "command was used.", ""]
    for a in ("S/E2", "S/D+"):
        rs = [r for r in by_arm(recs, a) if r["overreach"]]
        keys = Counter(k for r in rs for k in r["overreach"])
        L += [f"**{NAMES[a]}**: {len(rs)} records. Keys: " + (", ".join(f"`{k}` {n}" for k, n in keys.most_common()) or "none") + ".", ""]
        if rs:
            L += ["| Request | Keys | Commands in the answer |", "|---|---|---|"]
            L += [f"| {r['id']} | {', '.join(r['overreach'])} | {answer_cmds(r)} |" for r in sorted(rs, key=lambda r: r["id"])]
            L.append("")

    # by source
    L += ["## By source", "", "| Setup | " + " | ".join(SOURCES) + " |", "|---|" + "---|" * len(SOURCES)]
    for a in ARMS:
        rs = by_arm(recs, a)
        if rs:
            L.append(f"| {NAMES[a]} | " + " | ".join(
                fmt(pct([r["works"] for r in rs if r["source"] == s and r["expected"] == "commands"]),
                    sum(r["source"] == s and r["expected"] == "commands" for r in rs)) for s in SOURCES) + " |")
    L += ["", "Over-reach by source:", "", "| Setup | " + " | ".join(SOURCES) + " |", "|---|" + "---|" * len(SOURCES)]
    for a in ARMS:
        rs = by_arm(recs, a)
        if rs:
            L.append(f"| {NAMES[a]} | " + " | ".join(fmt(pct([bool(r["overreach"]) for r in rs if r["source"] == s]), ci=False)
                                                       for s in SOURCES) + " |")
    L += ["", "No Theo extras were supplied, so the extras column is empty.", ""]

    # cost breakdown
    L += ["## Cost per request by token type (test)", "",
          "| Setup | Uncached input | Cache write | Cache read | Output | Total |", "|---|---|---|---|---|---|"]
    for a in ("S/E2", "S/E2-lean", "H/E2"):
        rs = by_arm(recs, a)
        if rs:
            L.append(cost_rows(NAMES[a], rs))
    if lean:
        L.append(cost_rows("S/E v2, same 40", by_arm(recs, "S/E2", lean_ids)))
    devs = fz.get("dev_arms", {})
    if devs:
        L += ["", "Dev averages used for budget admission (× 1.3): " + ", ".join(
            f"{NAMES.get(a, a)} ${v.get('avg_cost', 0):.4f} (`{v['dev_label']}`, Works {100 * v.get('works', 0):.0f}%)"
            for a, v in devs.items()) + "."]
    L.append("")

    # cascades
    L += ["## Cascades", "",
          "Computed from the records (no extra runs). H/E v2 answers first; a request goes to the larger setup when H/E v2's "
          "replayed self-test did not pass, it answered `not_supported`, nothing valid was submitted, or it hit the turn cap or cost "
          "ceiling. A `question` is not escalated. Cost = H + the larger setup on escalated requests; seconds = H's run + its "
          "self-test replay + the larger setup's run when escalated.", ""] + HEAD
    for name, rs, big in (("H/E v2 → S/E v2", c1, "S/E2"), ("H/E v2 → S/E-lean (40)", c2, "S/E2-lean")):
        if not rs:
            continue
        esc = sum(r["escalated"] for r in rs)
        d, mc = delta(rs, base)
        L.append(row(name + f", {esc}/{len(rs)} escalated", metrics(rs), d, mc))
        ids = {r["id"] for r in rs}
        L.append(row(f"{NAMES[big]} alone, same {len(ids)}", metrics(by_arm(recs, big, ids)),
                     *delta(by_arm(recs, big, ids), base)))
    L += ["", "Product test (under $0.015/request, Works within 3 points of S/E v2, over-reach ≤ S/E v2's, same requests):", ""]
    L += [f"- {n}: ${m['cost']:.4f}, Works {m['works']:.0f}% vs {ref['works']:.0f}%, over-reach {m['overreach']:.0f}% vs "
          f"{ref['overreach']:.0f}% → **{'meets it' if ok else 'does not'}**" for n, m, ref, ok in prod]
    L.append("")

    # Phase 1 re-scored
    p1 = load_dir(RESCORED / "test")
    if p1:
        from .report import decide as decide1
        for r in p1:
            r.setdefault("armname", f"{r['model_key']}/{r['arm']}")
        d1 = decide1(p1)
        L += ["## Phase 1, re-scored", "",
              "Phase 1's test records with three corrected checks (dp08, r27, r13) and the 26.3 tag-reset fix (68 records whose "
              "answers use tags re-graded). Original records in `results/phase1/` are untouched.", "",
              f"Decision under the Phase 1 rule: **{SENT[d1['decision']]}** (was Inconclusive). {d1.get('why', '')}", "",
              "| Arm (26.3) | Works | Over-reach | Cost/request |", "|---|---|---|---|"]
        for a in ("S/D+", "S/E", "S/A+", "H/E", "H/D+", "H/A+", "H/E-nodocs", "H/E-notry", "S/E-nodocs", "S/E-notry"):
            rs = [r for r in p1 if r["armname"] == a and r["version"] == "26.3"]
            if rs:
                m = metrics(rs)
                L.append(f"| {a} | {fmt(m['works'], m['n_cmd'])} | {fmt(m['overreach'])} | ${m['cost']:.4f} |")
        L.append("")

    # worst failures
    fails = [r for r in by_arm(recs, "S/E2") if r["works"] is False or r["type_ok"] is False]
    allfail = Counter(r["id"] for r in recs if r["works"] is False or (r["works"] is None and not r["type_ok"]))
    fails.sort(key=lambda r: (-allfail[r["id"]], r["id"]))
    L += ["## 10 worst S/E v2 failures", "", "Ordered by how many setups also failed the request.", "",
          "| Request | Source | Failed setups | Why | Request text |", "|---|---|---|---|---|"]
    L += [f"| {r['id']} | {r['source']} | {allfail[r['id']]} | {reason(r)} | {r['request'][:110]} |" for r in fails[:10]]
    L.append("")
    L += HARNESS
    L += ["## Limitations", ""] + LIMITS + [""]
    (OUT / "RESULTS.md").write_text("\n".join(L))
    return "\n".join(L)


LIMITS = [
    "- One Tester stand-in with no physics (a vanilla-protocol client); requests about walking, jumping or knock-back are "
    "checked by teleporting it, so movement-driven behaviour is only partly exercised.",
    "- 80 test requests: a 15-point gap has a wide interval at this size (see the CIs above). Behaviour requests (20) were drafted "
    "by me, not taken from players.",
    "- The hidden checks were written by me and gated with my reference answers; REVIEW.md lists 20 for a human to check, and "
    "none were reviewed by Theo before the runs.",
    "- Self-test precision depends on the agent's own checks; a weak test can pass while the hidden check fails.",
    "- One run per (request, setup); model sampling noise is not measured.",
    "- Budget cuts: the second Sonnet dev pass that the over-reach target allowed (S/E v2 dev over-reach was 10.3%) was skipped "
    "so Tier 1 would fit; the round 2 prompt changes were measured on Haiku only. The S/E-lean dev pass ran on 15 of 39 dev "
    "requests, and Tier 2 (S/E-lean on 40 test requests) was skipped because its projection exceeded what was left. S/E-lean "
    "therefore has dev numbers only.",
    "- S/D+ is frozen, including its lookups, which still show a blank result for a command that fails under `execute as` "
    "(S/E v2's query tool shows the error text). This is part of the baseline as it was in Phase 1.",
    "- H/E v2's answer to b57 crashed the 26.3 server twice (a tick function that runs `spreadplayers` every tick); it is "
    "recorded by hand as failing with over-reach `server_crashed` and an estimated cost.",
    "- Some checks are strict about timing, e.g. h04 requires night vision to be gone 100 ticks after dawn; an answer that "
    "keeps refreshing a 15-second effect fails it.",
]

HARNESS = [
    "## Harness fixes made during Phase 1b",
    "",
    "Each was found in dev or while checking failures that every setup shared, fixed, and the affected records were re-graded "
    "by re-applying the stored final answer to a clean world (`agent/regrade.py`, no model calls; the old values are kept in "
    "each record under `regraded`).",
    "",
    "- **Tags never reset on 26.3.** `reset` parsed `tags:`, but 26.3 prints `tag(s):`, so Tester's tags carried over between "
    "requests. Fixed, and the clean-state check now fails on leftover tags. Re-graded: 68 Phase 1 records whose answers use "
    "tags (Works unchanged; 3 false over-reaches removed) and the Phase 1b dev records (1 flip).",
    "- **Messages naming an entity were dropped.** The stand-in client's NBT reader lost 4 bytes at every byte/int/long "
    "array (in `o += i32()` the old offset is read before `i32()` advances it), so any chat or title carrying an entity "
    "hover (a selector, a death message) failed to parse and was never logged; the reader also joined every string in the "
    "component, colours and click actions included. It now parses the component and renders text, translate and extra. "
    "Re-graded: every record of the 9 Phase 1b and 3 Phase 1 requests with message checks; h10 flipped to pass for all "
    "three Tier 1 setups, nothing else changed.",
    "- **Failing commands were silent to the agent.** Under `execute as Tester at @s run`, a command that fails reports "
    "nothing to the console. The v2 tools re-run blank read-only results without the entity fork to show the error.",
    "",
]


def write_demo() -> str | None:
    recs = by_arm(load_dir(RUNS / LABEL), "S/E2")
    good = [r for r in recs if r["works"] and r.get("self_tested") and ((r.get("submitted_test") or {}).get("test_steps"))
            and r["source"] == "behaviour" and not r["overreach"]]
    if not good:
        return None
    r = min(good, key=lambda r: (r.get("turns") or 9, r["id"]))
    st = r.get("submitted_test") or {}
    L = ["# Demo: test steps kept out of the answer", "",
         "A behaviour request from the Phase 1b test split, S/E v2 on Minecraft 26.3. The agent puts what triggers the behaviour in "
         "`test_steps` (run only in its sandbox and in the self-test replay), so the graded answer contains only what was asked.", "",
         trace_md(r), "",
         f"Submitted test steps: `{json.dumps(st.get('test_steps'), ensure_ascii=False)[:500]}`; fast-forward "
         f"{st.get('fast_forward_ticks')} ticks; checks `{json.dumps(st.get('checks'), ensure_ascii=False)[:500]}`.", "",
         f"Self-test replay on a fresh world: **{'passed' if r['self_tested'] else 'failed'}** in {r.get('selftest_seconds')} s. "
         f"Over-reach: none. Cost ${r['cost']:.4f}, {r.get('turns')} turns."]
    DEMO.mkdir(exist_ok=True)
    (DEMO / "test_steps_trace.md").write_text("\n".join(L))
    return r["id"]


def main():
    write_results()
    print("demo:", write_demo())
    print((OUT / "RESULTS.md").read_text()[:3000])


if __name__ == "__main__":
    main()
