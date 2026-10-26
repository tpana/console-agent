"""Phase 1 runner.

  python -m agent.cli --pilot                    # 20 dev requests x Tier 1 arms on 26.3 -> results/phase1/plan.json
  python -m agent.cli --dev H/E,H/E-nodocs --tag r1   # a dev pass of some arms (tuning)
  python -m agent.cli --tier 1                   # test runs, in the priority order of PHASE1_TASK.md Step 7
  python -m agent.cli --report                   # results/phase1/RESULTS.md and WRITEUP.md

Resumable: finished records stay under results/phase1/runs/ and every model call is cached in cache/phase1/.
Budget: every call is checked against the $20 cap (results/phase1/budget.json); an arm only starts if its
projected cost (pilot average x 1.3) fits in the remaining budget minus a $1 reserve.
"""
import argparse
import json
import queue
import random
import sys
import threading
import time

from harness.config import ROOT, load_config
from harness.game import Game
from harness.requests import load_split

from . import llm
from .run import record_path, run_one, save

PLAN = ROOT / "results/phase1/plan.json"
LOG = ROOT / "logs/phase1.log"
TIER1 = ["S/D+", "S/E", "H/A+", "H/D+", "H/E", "H/E-nodocs", "H/E-notry", "S/A+"]
TIERS = {1: [("26.3", a) for a in TIER1],
         2: [("26.1.2", "S/D+"), ("26.1.2", "S/E")],
         3: [("26.1.2", "S/A+"), ("26.1.2", "H/E"), ("26.1.2", "H/D+")],
         4: [("26.3", "S/E-nodocs"), ("26.3", "S/E-notry")]}
_plock = threading.Lock()


def log(msg: str) -> None:
    with _plock:
        print(msg, flush=True)
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def split_arm(a: str) -> tuple[str, str]:
    k, arm = a.split("/", 1)
    return k, arm


def instances(version: str) -> list[int]:
    import os
    every = [0] + list(range(1, len(load_config()["versions"][version].get("instances", [])) + 1))
    only = os.environ.get("P1_INSTANCES")  # e.g. "1": use only the second server (the other is busy)
    return [i for i in every if str(i) in only.split(",")] if only else every


def run_jobs(jobs: list[tuple], label: str, budget: float, force: bool = False) -> dict:
    """jobs: (request, version, model_key, arm). One worker per server instance of each version."""
    todo = [j for j in jobs if force or not record_path(label, j[1], j[2], j[3], j[0].id).exists()]
    log(f"[{label}] {len(jobs)} jobs, {len(todo)} to run; spent ${llm.spent():.2f} of ${budget}")
    stats = {"done": 0, "budget_stopped": 0, "errors": 0}
    if not todo:
        return stats
    stop = threading.Event()
    queues = {v: queue.Queue() for v in {j[1] for j in todo}}
    for j in todo:
        queues[j[1]].put(j)

    def worker(version: str, inst: int):
        g = Game(version, instance=inst)
        q = queues[version]
        while not stop.is_set():
            try:
                req, v, key, arm = q.get_nowait()
            except queue.Empty:
                break
            try:
                rec = run_one(arm, key, g, req, v, budget)
            except llm.BudgetExceeded as e:
                stats["budget_stopped"] += 1
                log(f"BUDGET {req.id} {v} {key}/{arm}: {e}")
                stop.set()
                break
            except llm.MissingKey as e:
                log(f"STOP: {e}")
                stop.set()
                break
            except Exception as e:  # record missing; retried on the next run
                stats["errors"] += 1
                log(f"ERROR {req.id} {v} {key}/{arm}: {type(e).__name__}: {e}")
                continue
            rec["split"] = label
            save(rec)
            stats["done"] += 1
            log(f"[{label}] {req.id} {v} {key}/{arm} type={rec['answer_type']} works={rec['works']} "
                f"type_ok={rec['type_ok']} turns={rec.get('turns')} ${rec['cost']:.4f} {rec.get('seconds')}s"
                + (f" HARNESS_ERROR" if rec["answer_type"] == "harness_error" else ""))
        try:
            g.reset_clean()
        except Exception:
            pass

    threads = [threading.Thread(target=worker, args=(v, i)) for v in queues for i in instances(v)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if stop.is_set():
        log(f"[{label}] stopped early: {stats}")
    return stats


def load_records(label: str) -> list[dict]:
    d = ROOT / "results/phase1/runs" / label
    return [json.loads(p.read_text()) for p in d.rglob("*.json")] if d.exists() else []


# ---------------------------------------------------------------- pilot
def pilot_requests() -> list:
    dev = load_split("p1dev")
    rng = random.Random(20261025)
    want = {"reddit": 7, "version_trap": 5, "datapack": 5, "answer_type": 3}
    out = []
    for src, n in want.items():
        out += rng.sample([r for r in dev if r.source == src and "26.3" in r.versions], n)
    return out


def arm_stats(recs: list[dict]) -> dict:
    n = len(recs)
    if not n:
        return {}
    tool_calls = sum(len(s.get("tools", [])) for r in recs for s in r.get("trace", []))
    tool_errs = sum(1 for r in recs for s in r.get("trace", []) for t in s.get("tools", []) if t.get("error"))
    return {"n": n, "invalid_output_rate": sum(r["answer_type"] in ("invalid", "invalid_json") or r.get("answer") is None for r in recs) / n,
            "tool_error_rate": tool_errs / tool_calls if tool_calls else 0.0,
            "avg_cost": sum(r["cost"] for r in recs) / n, "max_cost": max(r["cost"] for r in recs),
            "avg_turns": sum(r.get("turns") or 0 for r in recs) / n,
            "ceiling_hit_rate": sum(bool(r.get("ceiling_hit")) for r in recs) / n,
            "works": sum(bool(r["works"]) for r in recs if r["expected"] == "commands") / max(1, sum(r["expected"] == "commands" for r in recs)),
            "avg_output_tokens_per_turn": (sum(c["usage"].get("output_tokens", 0) for r in recs for c in r.get("calls", []))
                                           / max(1, sum(len(r.get("calls", [])) for r in recs)))}


def n_test_runs(version: str, subset: int | None = None) -> int:
    reqs = [r for r in load_split("p1test") if version in r.versions]
    return subset or len(reqs)


def do_pilot(budget: float) -> None:
    reqs = pilot_requests()
    jobs = [(r, "26.3", *split_arm(a)) for r in reqs for a in TIER1]
    run_jobs(jobs, "pilot", budget)
    recs = load_records("pilot")
    per_arm = {a: arm_stats([r for r in recs if f"{r['model_key']}/{r['arm']}" == a]) for a in TIER1}
    write_plan(per_arm)


def avg_cost(per_arm: dict, arm: str) -> float:
    if arm in per_arm and per_arm[arm]:
        return per_arm[arm]["avg_cost"]
    # Tier 4's Sonnet ablations: scale the Haiku ablation by the Sonnet/Haiku E ratio
    k, a = split_arm(arm)
    base = per_arm.get(f"H/{a}") or {}
    ratio = (per_arm.get("S/E") or {}).get("avg_cost", 0) / max(1e-9, (per_arm.get("H/E") or {}).get("avg_cost", 1e-9))
    return base.get("avg_cost", 0) * ratio


def write_plan(per_arm: dict) -> dict:
    tiers = {}
    for t, arms in TIERS.items():
        rows = []
        for v, a in arms:
            n = 40 if t == 4 else n_test_runs(v)
            c = avg_cost(per_arm, a)
            rows.append({"version": v, "arm": a, "runs": n, "avg_cost": c, "projected": c * n, "projected_x1_3": c * n * 1.3})
        tiers[t] = {"arms": rows, "projected": sum(r["projected"] for r in rows), "projected_x1_3": sum(r["projected_x1_3"] for r in rows)}
    plan = {"pilot_arms": per_arm, "tiers": tiers, "spent": llm.spent(), "budget": llm.p1cfg()["budget_usd"]}
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps(plan, indent=1))
    log(json.dumps({"spent": plan["spent"], "tiers": {t: round(v["projected_x1_3"], 2) for t, v in tiers.items()}}))
    return plan


# ---------------------------------------------------------------- dev passes and test tiers
def do_dev(arms: list[str], tag: str, budget: float) -> None:
    reqs = [r for r in load_split("p1dev") if "26.3" in r.versions]
    jobs = [(r, "26.3", *split_arm(a)) for r in reqs for a in arms]
    run_jobs(jobs, f"dev_{tag}", budget)
    recs = load_records(f"dev_{tag}")
    for a in arms:
        log(f"dev_{tag} {a}: {json.dumps(arm_stats([r for r in recs if f'{r['model_key']}/{r['arm']}' == a]))}")


def tier4_subset() -> list:
    reqs = [r for r in load_split("p1test") if "26.3" in r.versions]
    rng = random.Random(4040)
    out = []
    for src in sorted({r.source for r in reqs}):
        pool = [r for r in reqs if r.source == src]
        out += rng.sample(pool, max(1, round(40 * len(pool) / len(reqs))))
    return sorted(out, key=lambda r: r.id)[:40]


def do_tier(t: int, budget: float) -> None:
    plan = json.loads(PLAN.read_text())
    per_arm = plan["pilot_arms"]
    reserve = llm.p1cfg()["reserve_usd"]
    for v, a in TIERS[t]:
        reqs = tier4_subset() if t == 4 else [r for r in load_split("p1test") if v in r.versions]
        todo = [r for r in reqs if not record_path("test", v, *split_arm(a), r.id).exists()]
        proj = avg_cost(per_arm, a) * len(todo) * 1.3
        remaining = budget - llm.spent() - reserve
        if proj > remaining:
            log(f"SKIP tier {t} {v} {a}: projected ${proj:.2f} > remaining ${remaining:.2f} (after the $1 reserve)")
            plan.setdefault("skipped", []).append({"tier": t, "version": v, "arm": a, "projected": proj, "remaining": remaining})
            PLAN.write_text(json.dumps(plan, indent=1))
            continue
        log(f"tier {t} {v} {a}: {len(todo)} runs, projected ${proj:.2f}, remaining ${remaining:.2f}")
        run_jobs([(r, v, *split_arm(a)) for r in reqs], "test", budget)


def do_tiers(tiers: list[int], budget: float) -> None:
    """Admit arms in priority order (each must fit, at pilot average x 1.3, in what's left after the arms admitted before
    it and the $1 reserve), then run every admitted job in one process: 26.3 on its servers, 26.1.2 on its own."""
    plan = json.loads(PLAN.read_text())
    per_arm = plan["pilot_arms"]
    remaining = budget - llm.spent() - llm.p1cfg()["reserve_usd"]
    jobs, admitted = [], []
    for t in tiers:
        for v, a in TIERS[t]:
            reqs = tier4_subset() if t == 4 else [r for r in load_split("p1test") if v in r.versions]
            todo = [r for r in reqs if not record_path("test", v, *split_arm(a), r.id).exists()]
            proj = avg_cost(per_arm, a) * len(todo) * 1.3
            if proj > remaining:
                log(f"SKIP tier {t} {v} {a}: projected ${proj:.2f} > remaining ${remaining:.2f} (after the $1 reserve)")
                plan.setdefault("skipped", []).append({"tier": t, "version": v, "arm": a, "projected": proj, "remaining": remaining})
                continue
            remaining -= proj
            admitted.append({"tier": t, "version": v, "arm": a, "runs": len(todo), "projected": round(proj, 3)})
            jobs += [(r, v, *split_arm(a)) for r in reqs]
    plan["admitted"] = admitted
    PLAN.write_text(json.dumps(plan, indent=1))
    log(f"admitted {len(admitted)} arms, {len(jobs)} jobs; left after projections ${remaining:.2f}")
    run_jobs(jobs, "test", budget)


# ---------------------------------------------------------------- Phase 1b
FREEZE1B = ROOT / "results/phase1b/freeze.json"
TIER1B = ["S/E2", "S/D+", "H/E2"]
TIER2B = ["S/E2-lean"]
LABEL1B = "test1b"


def freeze1b(spec: str) -> dict:
    """spec: arm=dev label,... The dev records give the per-arm average cost used for budget admission."""
    import hashlib
    files = sorted((ROOT / "prompts/phase1b").glob("*")) + [ROOT / p for p in
             ("agent/loop2.py", "agent/tools2.py", "agent/search.py", "agent/tools.py", "agent/loop.py", "agent/run.py")]
    arms = {}
    for part in spec.split(","):
        arm, label = part.split("=")
        recs = [r for r in load_records(label) if f"{r['model_key']}/{r['arm']}" == arm]
        arms[arm] = {"dev_label": label, **arm_stats(recs)}
    out = {"frozen_at": time.strftime("%Y-%m-%d %H:%M"), "hashes": {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                                                                    for f in files},
           "phase1b_config": load_config()["phase1b"], "dev_arms": arms}
    FREEZE1B.write_text(json.dumps(out, indent=1))
    log(f"froze phase 1b: {json.dumps({a: round(v.get('avg_cost', 0), 4) for a, v in arms.items()})}")
    return out


def lean_subset() -> list:
    """Tier 2: 40 test requests stratified by source (fixed seed)."""
    reqs = load_split("p1btest")
    rng = random.Random(1026)
    out = []
    for src in sorted({r.source for r in reqs}):
        pool = sorted([r for r in reqs if r.source == src], key=lambda r: r.id)
        out += rng.sample(pool, round(40 * len(pool) / len(reqs)))
    return sorted(out, key=lambda r: r.id)


def do_tiers1b(budget: float, tiers: list[int]) -> None:
    fz = json.loads(FREEZE1B.read_text())
    remaining = budget - llm.spent() - llm.p1cfg()["reserve_usd"]
    jobs, admitted = [], []
    for t in tiers:
        for a in (TIER1B if t == 1 else TIER2B):
            reqs = lean_subset() if t == 2 else load_split("p1btest")
            todo = [r for r in reqs if not record_path(LABEL1B, "26.3", *split_arm(a), r.id).exists()]
            proj = fz["dev_arms"][a]["avg_cost"] * len(todo) * 1.3
            if proj > remaining:
                log(f"SKIP 1b tier {t} {a}: projected ${proj:.2f} > remaining ${remaining:.2f} (after the $1 reserve)")
                fz.setdefault("skipped", []).append({"tier": t, "arm": a, "projected": proj, "remaining": remaining})
                continue
            remaining -= proj
            admitted.append({"tier": t, "arm": a, "runs": len(todo), "projected": round(proj, 3)})
            jobs += [(r, "26.3", *split_arm(a)) for r in reqs]
    fz.setdefault("admitted", []).extend(admitted)
    FREEZE1B.write_text(json.dumps(fz, indent=1))
    log(f"1b: admitted {admitted}; left after projections ${remaining:.2f}")
    run_jobs(jobs, LABEL1B, budget)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-usd", type=float, default=None)
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--dev")
    ap.add_argument("--tag", default="r0")
    ap.add_argument("--tier", type=int)
    ap.add_argument("--tiers", help="e.g. 1,2,3,4: admit in priority order, run together")
    ap.add_argument("--plan", action="store_true", help="recompute plan.json from pilot records")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--freeze1b", help="arm=dev label,...: write results/phase1b/freeze.json")
    ap.add_argument("--tiers1b", help="1 or 1,2: Phase 1b test runs on harness/data/phase1b/test")
    a = ap.parse_args()
    budget = a.budget_usd if a.budget_usd is not None else llm.p1cfg()["budget_usd"]
    llm.verify_models()
    if a.pilot:
        do_pilot(budget)
    if a.plan:
        recs = load_records("pilot")
        write_plan({x: arm_stats([r for r in recs if f"{r['model_key']}/{r['arm']}" == x]) for x in TIER1})
    if a.dev:
        do_dev(a.dev.split(","), a.tag, budget)
    if a.tier:
        do_tier(a.tier, budget)
    if a.tiers:
        do_tiers([int(x) for x in a.tiers.split(",")], budget)
    if a.freeze1b:
        freeze1b(a.freeze1b)
    if a.tiers1b:
        do_tiers1b(budget, [int(x) for x in a.tiers1b.split(",")])
    if a.report:
        from .report import write_all
        write_all()


if __name__ == "__main__":
    try:
        main()
    except llm.MissingKey as e:
        print(f"STOP: {e}", file=sys.stderr)
        sys.exit(2)
