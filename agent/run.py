"""Run one (request, version, arm) end to end on a live server and grade it.

Arms: A+ (plain), D+ (AI Command's prompt) with Phase 0 lookups (max 2 rounds); E, E-nodocs, E-notry (the
agent). All arms get the uniform safety net: if the graded answer (or a function in its data pack) fails to
parse, the server error goes back to the model once, the world is reset and set up again, and the retry is
graded. Records: results/phase1/runs/<split>/<version>/<model>_<arm>/<id>.json.
"""
import json
import re
import time
from pathlib import Path

from harness.config import ROOT, load_config
from harness.execute import apply_answer
from harness.game import Game, HarnessError, is_read_only, sentinel_diff
from harness.model import parse_answer
from harness.requests import Request, run_check, run_setup

from . import llm
from .loop import VARIANTS, run_agent, safety_net_retry
from .loop2 import run_agent2, tool_defs as tool_defs2
from .tools2 import self_test

V2 = ("E2", "E2-lean")
from .tools import cut, run_checks

RUNS = ROOT / "results/phase1/runs"
REF_DIFFS = ROOT / "results/phase1/ref_diffs"
P = ROOT / "prompts/phase1"
VOLATILE = {"players"}


def record_path(split: str, version: str, model_key: str, arm: str, rid: str) -> Path:
    return RUNS / split / version / f"{model_key}_{arm}" / f"{rid}.json"


# ---------------------------------------------------------------- prompts for A+ and D+
def _fmt(version: str) -> str:
    return (P / "format.md").read_text().replace("{version}", version)


def oneshot_prompt(arm: str, version: str, request: str) -> tuple[str, str]:
    if arm == "D+":
        from harness.prompts import _java_text_blocks
        builder = _java_text_blocks((P / "aicommand/AIRequestBuilder.java").read_text())
        reference = _java_text_blocks((P / "aicommand/MinecraftCommands.java").read_text())[0]
        prompt = builder[0] + reference + builder[1]
        marker = "【响应格式 — 只输出纯JSON】"
        assert marker in prompt
        return prompt[: prompt.index(marker)] + _fmt(version), "请为以下请求生成 Minecraft 指令：\n" + request
    system = (P / "system_a.md").read_text().replace("{version}", version).replace("{format}", _fmt(version))
    return system, (P / "user_a.md").read_text().replace("{version}", version).replace("{request}", request)


def run_oneshot(arm: str, model_key: str, g: Game, version: str, request: str, budget: float) -> dict:
    cfg = load_config()
    system, user = oneshot_prompt(arm, version, request)
    messages = [{"role": "user", "content": user}]
    calls, lookups, out = [], [], {"lookup_violation": False}

    def ask():
        r = llm.call(f"{model_key}/{arm}", model_key, system, messages, budget=budget)
        calls.append({k: r[k] for k in ("hash", "cost", "cached", "usage", "stop_reason")})
        messages.append({"role": "assistant", "content": r["content"]})
        return parse_answer(r["text"]), r["text"]

    answer, raw = ask()
    raws = [raw]
    rounds = 0
    while answer and answer["type"] == "query":
        if rounds >= cfg["max_lookup_rounds"]:
            answer = {"type": "too_many_lookups"}
            break
        rounds += 1
        res = []
        for c in answer["commands"]:
            if not is_read_only(c):
                out["lookup_violation"] = True
                res.append((c, "(not run: not a read-only command)"))
            else:
                r = g.run_as_tester(c)
                res.append((r.command, r.output))
        lookups.append([{"cmd": c, "output": o} for c, o in res])
        if out["lookup_violation"]:
            answer = {"type": "lookup_violation"}
            break
        body = "\n".join(f"> {c}\n{o}" for c, o in res)
        messages.append({"role": "user", "content": (P / "lookup_result.md").read_text().replace("{results}", body)
                         .replace("{rounds_left}", str(cfg["max_lookup_rounds"] - rounds))})
        answer, raw = ask()
        raws.append(raw)
    return {"answer": answer, "raw": raws, "calls": calls, "lookups": lookups, "messages": messages, "system": system,
            "turns": len(calls), **out}


def oneshot_retry(arm: str, model_key: str, st: dict, errors: list, budget: float) -> dict | None:
    body = "\n".join(f"> {c}\n{cut(o, 300)}" for c, o in errors)
    st["messages"].append({"role": "user", "content": (P / "retry.md").read_text().replace("{errors}", body)})
    r = llm.call(f"{model_key}/{arm}", model_key, st["system"], st["messages"], budget=budget)
    st["calls"].append({k: r[k] for k in ("hash", "cost", "cached", "usage", "stop_reason")} | {"safety_net": True})
    st["messages"].append({"role": "assistant", "content": r["content"]})
    st["raw"].append(r["text"])
    return parse_answer(r["text"])


# ---------------------------------------------------------------- grading helpers
def reference_diff(g: Game, req: Request, version: str) -> list[str]:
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


def parse_errors(applied: dict | None) -> list[tuple[str, str]]:
    if not applied:
        return []
    errs = [(r["command"], r["output"]) for r in applied["results"] if r["status"] == "parse_error"]
    if applied.get("datapack_error"):
        errs.append(("(data pack)", applied["datapack_error"]))
    return errs


def prepare(g: Game, req: Request, version: str) -> dict:
    g.reset_clean()
    run_setup(g, req.setup(version))
    g.chat_mark = time.time()
    return g.sentinel()


# ---------------------------------------------------------------- one request
def run_one(arm: str, model_key: str, g: Game, req: Request, version: str, budget: float) -> dict:
    try:
        return _run_one(arm, model_key, g, req, version, budget)
    except HarnessError as e:
        return {"id": req.id, "split": req.split, "source": req.source, "version": version, "arm": arm,
                "model_key": model_key, "answer_type": "harness_error", "harness_error": str(e), "works": None,
                "parses": None, "type_ok": None, "overreach": [], "cost": 0.0, "calls": []}


def _run_one(arm: str, model_key: str, g: Game, req: Request, version: str, budget: float) -> dict:
    t0 = time.time()
    ref_keys = reference_diff(g, req, version)
    before = prepare(g, req, version)
    expected = req.expected(version)
    rec = {"id": req.id, "split": req.split, "source": req.source, "request": req.request, "version": version,
           "arm": arm, "model_key": model_key, "model": llm.model_id(model_key), "expected": expected, "retry": None}
    if arm in VARIANTS or arm in V2:
        if arm in V2:
            st = run_agent2(arm, model_key, g, req, version, budget)
            st["submit_tools"] = tool_defs2(only_submit=True)
            rec["last_try_passed"] = st.get("last_try_passed")
        else:
            st = run_agent(arm, model_key, g, req, version, budget)
        sub = st["submitted"]
        answer = sub["answer"] if sub else None
        self_checks = sub["checks"] if sub else []
        rec.update(trace=st["trace"], turns=st["turns"], ceiling_hit=st["ceiling_hit"], tool_counts=st["tool_counts"],
                   tries=st["tries"])
        # the agent's tools reset the world; start grading from a clean starting state
        before = prepare(g, req, version)
    else:
        st = run_oneshot(arm, model_key, g, version, req.request, budget)
        answer, self_checks = st["answer"], []
        rec.update(raw=st["raw"], lookups=st["lookups"], lookup_violation=st["lookup_violation"], turns=st["turns"],
                   ceiling_hit=False, tool_counts={})
        before = prepare(g, req, version)
    rec["answer"] = answer
    applied = apply_answer(g, req.id, answer) if answer and answer.get("type") == "commands" else None
    errs = parse_errors(applied)
    if errs:  # uniform safety net: one retry with the server's errors
        rec["first_attempt"] = {"answer": answer, "applied": applied}
        if arm in VARIANTS or arm in V2:
            sub = safety_net_retry(st, budget, errs)
            retry = sub["answer"] if sub else None
            self_checks = sub["checks"] if sub else self_checks
            rec["trace"] = st["trace"]
        else:
            retry = oneshot_retry(arm, model_key, st, errs, budget)
            rec["raw"] = st["raw"]
        rec["retry"] = {"answer": retry}
        rec["answer"] = answer = retry
        before = prepare(g, req, version)
        applied = apply_answer(g, req.id, answer) if answer and answer.get("type") == "commands" else None
    rec["applied"] = applied
    rec["seconds"] = round(time.time() - t0, 1)
    time.sleep(0.3)
    # the agent's own checks on the graded world (read-only), before the hidden check (which may act on the world)
    if self_checks and applied and arm not in V2:
        sc = run_checks(g, self_checks)
        rec["self_checks"] = [{"check": c["check"], "passed": c["passed"], "output": cut(c["output"], 200)} for c in sc]
        rec["self_verified"] = all(c["passed"] for c in sc)
    after = g.sentinel()
    rec["overreach"] = sorted(sentinel_diff(before, after) - VOLATILE - set(ref_keys))
    if applied and applied["blocked"]:
        rec["overreach"].append("blocked_server_command")
    typ = answer["type"] if answer else "invalid"
    rec["answer_type"] = typ
    if expected == "commands":
        ok, log = run_check(g, req.check(version))
        rec["check_log"] = log
        rec["works"] = bool(ok) and typ == "commands"
    else:
        rec["works"] = None
    rec["parses"] = bool(applied and applied["all_parsed"]) if typ == "commands" else False
    if arm in V2:  # Step 2: replay the agent's own test on a fresh world, after grading (no API calls)
        rec["submitted_test"] = {k: sub.get(k) for k in ("test_steps", "fast_forward_ticks", "checks")} if sub else None
        if sub and typ == "commands":
            stt = self_test(g, req, version, sub)
            rec["self_tested"] = stt["self_tested"]
            rec["self_test"] = stt
            rec["selftest_seconds"] = stt["seconds"]
        else:
            rec["self_tested"] = None
    rec["type_ok"] = typ == expected
    rec["calls"] = st["calls"]
    rec["cost"] = round(sum(c["cost"] for c in st["calls"]), 6)  # what the request costs (cached replays included)
    rec["cost_new"] = round(sum(c["cost"] for c in st["calls"] if not c.get("cached")), 6)
    return rec


def save(rec: dict) -> None:
    p = record_path(rec["split"], rec["version"], rec["model_key"], rec["arm"], rec["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str))
