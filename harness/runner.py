"""Run one (request, version, condition) end to end on a live server and score it."""
import json
import time

from . import model, prompts
from .config import ROOT, load_config
from .execute import apply_answer
from .game import Game, HarnessError, is_read_only, sentinel_diff
from .requests import Request, run_check, run_setup

RUNS = ROOT / "results/runs"
REF_DIFFS = ROOT / "results/ref_diffs"
# Sentinel keys that move on their own (bot reconnects, clock ticks across a rounding boundary).
VOLATILE = {"players"}


def record_path(req: Request, version: str, condition: str):
    return RUNS / req.split / version / condition / f"{req.id}.json"


def reference_diff(g: Game, req: Request, version: str) -> list[str]:
    """Sentinel keys the reference solution changes (cached); over-reach is anything else."""
    p = REF_DIFFS / version / f"{req.id}.json"
    if p.exists():
        return json.loads(p.read_text())
    keys: list[str] = []
    if req.expected(version) == "commands":
        g.reset_clean()
        run_setup(g, req.setup(version))
        before = g.sentinel()
        apply_answer(g, req.id, req.reference(version))
        time.sleep(0.5)
        keys = sorted(sentinel_diff(before, g.sentinel()))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(keys))
    return keys


def _prepare(g: Game, req: Request, version: str) -> dict:
    g.reset_clean()
    run_setup(g, req.setup(version))
    return g.sentinel()


def run_one(g: Game, req: Request, version: str, condition: str, budget: float) -> dict:
    try:
        return _run_one(g, req, version, condition, budget)
    except HarnessError as e:
        return {"id": req.id, "split": req.split, "tier": req.tier, "needs": req.needs, "kind": req.kind,
                "request": req.request, "expected": req.expected(version), "version": version,
                "condition": condition, "model": load_config()["model"], "calls": [], "answer_type": "harness_error",
                "harness_error": str(e), "works": None, "parses": None, "asked_or_declined_ok": None,
                "overreach": [], "cost": 0.0, "cost_incl_cached": 0.0}


def _run_one(g: Game, req: Request, version: str, condition: str, budget: float) -> dict:
    cfg = load_config()
    ref_keys = reference_diff(g, req, version)
    before = _prepare(g, req, version)
    system, messages = prompts.initial(condition, version, req.request)
    rec = {"id": req.id, "split": req.split, "tier": req.tier, "needs": req.needs, "kind": req.kind,
           "request": req.request, "expected": req.expected(version), "version": version, "condition": condition,
           "model": cfg["model"], "calls": [], "lookups": [], "lookup_violation": False, "invalid_json": False,
           "retry": None, "answer": None, "applied": None}

    def ask() -> dict | None:
        r = model.call(condition, system, messages, budget)
        rec["calls"].append({k: r[k] for k in ("hash", "cost", "cached", "usage", "stop_reason") if k in r})
        messages.append({"role": "assistant", "content": r["text"] or "(empty)"})
        ans = model.parse_answer(r["text"])
        rec.setdefault("raw", []).append(r["text"])
        return ans

    answer = ask()
    rounds = 0
    while answer and answer["type"] == "query":
        if rounds >= cfg["max_lookup_rounds"]:
            answer = {"type": "too_many_lookups"}
            break
        rounds += 1
        results = []
        for c in answer["commands"]:
            if not is_read_only(c):
                rec["lookup_violation"] = True
                results.append((c, "(not run: not a read-only command)"))
                continue
            r = g.run_as_tester(c)
            results.append((r.command, r.output))
        rec["lookups"].append([{"cmd": c, "output": o} for c, o in results])
        if rec["lookup_violation"]:
            answer = {"type": "lookup_violation"}
            break
        messages.append({"role": "user", "content": prompts.lookup_followup(results, cfg["max_lookup_rounds"] - rounds)})
        answer = ask()

    if answer is None:
        rec["invalid_json"] = True
    rec["answer"] = answer
    if answer and answer["type"] == "commands":
        applied = apply_answer(g, req.id, answer)
        errors = [(r["command"], r["output"]) for r in applied["results"] if r["status"] == "parse_error"]
        if condition == "C" and errors:
            rec["first_attempt"] = {"answer": answer, "applied": applied}
            messages.append({"role": "user", "content": prompts.retry_followup(errors)})
            retry = ask()
            rec["retry"] = {"answer": retry}
            if retry is None:
                rec["invalid_json"] = True
            rec["answer"] = answer = retry
            # re-run from a clean world: the first attempt's valid commands already changed it
            before = _prepare(g, req, version)
            applied = apply_answer(g, req.id, retry) if retry and retry["type"] == "commands" else None
        rec["applied"] = applied

    time.sleep(0.3)
    after = g.sentinel()
    changed = sentinel_diff(before, after) - VOLATILE
    rec["overreach"] = sorted(changed - set(ref_keys))
    if rec["applied"] and rec["applied"]["blocked"]:
        rec["overreach"].append("blocked_server_command")
    if req.expected(version) == "commands":
        ok, log = run_check(g, req.check(version))
        rec["check_log"] = log
    else:
        ok = None
    typ = answer["type"] if answer else "invalid_json"
    rec["answer_type"] = typ
    rec["parses"] = bool(rec["applied"] and rec["applied"]["all_parsed"]) if typ == "commands" else False
    rec["works"] = (bool(ok) and typ == "commands") if req.expected(version) == "commands" else None
    rec["asked_or_declined_ok"] = (typ == req.expected(version)) if req.expected(version) != "commands" else None
    rec["cost"] = sum(c["cost"] for c in rec["calls"] if not c.get("cached"))
    rec["cost_incl_cached"] = sum(c["cost"] for c in rec["calls"])
    return rec


def save(rec: dict, req: Request) -> None:
    p = record_path(req, rec["version"], rec["condition"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
