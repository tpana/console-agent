"""Phase 0 runner.

  python -m harness.run --pilot                 # 15 dev requests (3/tier) x A,B,C,D on 26.1; writes results/pilot.json
  python -m harness.run                         # full run (dev + gold), sampled if the pilot said so; then RESULTS.md
  python -m harness.run --split gold            # draft+gate checks for new gold requests, run all conditions, RESULTS.md
  python -m harness.run --apply-review          # apply corrections marked in REVIEW.md, rerun affected requests
  python -m harness.run --report                # just regenerate RESULTS.md / WRITEUP.md from saved records

Resumable: finished records are kept under results/runs/ and every model call is cached in cache/model/,
so killing and restarting repeats no API calls. --budget-usd caps total API spend (cache/ledger.json).
"""
import argparse
import concurrent.futures as cf
import json
import os
import random
import sys
import threading

from . import model, prompts
from .config import ROOT, load_config
from .game import Game
from .requests import load_split
from .runner import record_path, run_one, save

CONDITIONS_BY_VERSION = lambda v: ["A", "B", "C", "D"] if v == load_config()["primary_version"] else ["A", "B", "C"]
PLAN = ROOT / "results/plan.json"
LOG = ROOT / "logs/run.log"
_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a") as f:
            f.write(msg + "\n")


def pilot_requests() -> list:
    dev = load_split("dev")
    rng = random.Random(20261011)
    out = []
    for tier in range(1, 6):
        pool = [r for r in dev if r.tier == tier and r.kind == "normal"]
        out += rng.sample(pool, 3)
    return out


def prefetch(jobs: list[tuple], budget: float, workers: int = 6) -> None:
    """First-turn prompts don't depend on the world, so fetch them concurrently (cached)."""
    def one(job):
        req, version, cond = job
        system, messages = prompts.initial(cond, version, req.request)
        try:
            model.call(cond, system, messages, budget)
        except Exception:  # BudgetExceeded / MissingKey / API errors surface again in the main loop
            pass
    with cf.ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, jobs))


def run_jobs(jobs: list[tuple], budget: float, force: bool = False) -> dict:
    """jobs: (request, version, condition). Runs each version's jobs on its own server, in parallel."""
    todo = [j for j in jobs if force or not record_path(j[0], j[1], j[2]).exists()]
    log(f"{len(jobs)} jobs, {len(todo)} to run; spent so far ${model.spent():.2f} of ${budget}")
    if todo and os.environ.get("HARNESS_CACHE_ONLY") != "1":
        log(f"model: {model.check_key_and_model()}")
    prefetch(todo, budget)
    stats = {"done": 0, "budget_stopped": 0, "errors": 0}

    def version_worker(version: str):
        g = Game(version)
        for req, v, cond in [j for j in todo if j[1] == version]:
            try:
                rec = run_one(g, req, v, cond, budget)
            except model.BudgetExceeded as e:
                stats["budget_stopped"] += 1
                log(f"BUDGET {req.id} {v} {cond}: {e}")
                continue
            except model.CacheMiss as e:  # re-grade: keep the old record, note it
                stats.setdefault("cache_miss", []).append(f"{req.id}/{v}/{cond}")
                log(f"CACHE-MISS {req.id} {v} {cond}: kept the previous record")
                continue
            except model.MissingKey as e:
                log(f"STOP: {e}")
                raise
            except Exception as e:  # keep going; the record is simply missing and will be retried next run
                stats["errors"] += 1
                log(f"ERROR {req.id} {v} {cond}: {type(e).__name__}: {e}")
                continue
            save(rec, req)
            stats["done"] += 1
            log(f"{req.id} {v} {cond} type={rec['answer_type']} parses={rec['parses']} works={rec['works']} "
                f"asked_ok={rec['asked_or_declined_ok']} overreach={rec['overreach']} ${rec['cost']:.4f}")
        g.reset()

    versions = sorted({j[1] for j in todo})
    with cf.ThreadPoolExecutor(len(versions) or 1) as ex:
        for f in [ex.submit(version_worker, v) for v in versions]:
            f.result()
    return stats


def all_jobs(reqs: list) -> list[tuple]:
    return [(r, v, c) for v in load_config()["versions"] for r in reqs for c in CONDITIONS_BY_VERSION(v)]


def do_pilot(budget: float) -> None:
    v = load_config()["primary_version"]
    reqs = pilot_requests()
    jobs = [(r, v, c) for r in reqs for c in ["A", "B", "C", "D"]]
    run_jobs(jobs, budget)
    recs = [json.loads(record_path(r, v, c).read_text()) for r, _, c in jobs if record_path(r, v, c).exists()]
    calls = sum(len(x["calls"]) for x in recs)
    invalid = sum(1 for x in recs for raw in x.get("raw", []) if model.parse_answer(raw) is None)
    cost = sum(x["cost_incl_cached"] for x in recs)
    per_run = cost / max(len(recs), 1)
    # full run = every request x (A,B,C on both versions + D on 26.1)
    n_req = len(load_split("dev")) + len(load_split("gold"))
    n_runs = n_req * (3 * len(load_config()["versions"]) + 1)
    projected = per_run * n_runs
    remaining = budget - model.spent()
    plan = {"pilot_runs": len(recs), "calls": calls, "invalid_json_rate": invalid / max(calls, 1),
            "avg_cost_per_run": per_run, "avg_cost_per_request_all_conditions": per_run * 4,
            "full_runs": n_runs, "projected_full_cost": projected, "budget": budget,
            "remaining_budget": remaining}
    if projected > remaining * 0.9:
        frac = max(0.1, remaining * 0.9 / projected)
        plan["sample_fraction"] = round(frac, 3)
        plan["note"] = "projection exceeds budget: sampling requests evenly across tiers, all conditions and versions kept"
    else:
        plan["sample_fraction"] = 1.0
    PLAN.write_text(json.dumps(plan, indent=1))
    log(json.dumps(plan, indent=1))


def sampled(reqs: list, fraction: float) -> list:
    if fraction >= 1:
        return reqs
    rng = random.Random(7)
    out = []
    for split in ("dev", "gold"):
        for tier in range(1, 6):
            pool = [r for r in reqs if r.split == split and r.tier == tier]
            k = max(1, round(len(pool) * fraction)) if pool else 0
            out += rng.sample(pool, k) if split == "dev" else pool  # gold is always run in full
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-usd", type=float, default=None)
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--split", choices=["dev", "gold", "all"], default="all")
    ap.add_argument("--apply-review", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--force", action="store_true", help="rerun records that already exist (uses the cache)")
    a = ap.parse_args()
    budget = a.budget_usd if a.budget_usd is not None else load_config()["budget_usd"]
    from . import report, review
    if a.report:
        report.write_all()
        return
    if a.apply_review:
        review.apply_review(budget, run_jobs, all_jobs)
        report.write_all()
        return
    if a.pilot:
        do_pilot(budget)
        return
    if a.split == "gold":
        from .gold_checks import draft_missing
        draft_missing(budget)
        run_jobs(all_jobs(load_split("gold")), budget)
        report.write_all()
        return
    plan = json.loads(PLAN.read_text()) if PLAN.exists() else {"sample_fraction": 1.0}
    reqs = []
    if a.split in ("dev", "all"):
        reqs += load_split("dev")
    if a.split in ("gold", "all"):
        reqs += load_split("gold")
    reqs = sampled(reqs, plan.get("sample_fraction", 1.0))
    stats = run_jobs(all_jobs(reqs), budget, force=a.force)
    log(f"run finished: {stats}; spent ${model.spent():.2f}")
    report.write_all()


if __name__ == "__main__":
    try:
        main()
    except model.MissingKey as e:
        print(f"STOP: {e}", file=sys.stderr)
        sys.exit(2)
