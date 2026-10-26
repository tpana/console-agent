"""E v2 tools (Phase 1b): test steps are separate from the answer.

- try(commands, datapack?, test_steps?, fast_forward_ticks?, checks): apply the candidate, run the test steps,
  fast-forward, run the checks; then reset and replay the setup.
- submit(answer, test_steps, fast_forward_ticks, checks): only `answer` is graded; the rest is the agent's own
  test and is replayed after grading (self_test) on a fresh world, never on the graded one.
- The sandbox data pack is named agent_<request id>, the name it gets when graded.
"""
import json
import re
import time

from harness.execute import apply_answer
from harness.game import is_blocked, is_read_only, normalize
from harness.requests import run_setup, sprint

from .search import render, search
from .tools import Tools, as_check, cfg, cut, validate_check

SILENT = "(no output: under `execute as` a failing command reports nothing; check the result another way)"


def read_only(g, c: str) -> str:
    """Run a read-only command as Tester. A command that fails under `execute as Tester` reports nothing to the console
    (a player would see the error in chat), so a blank result is run again at Tester's position and rotation without
    the entity fork, which returns the error text. Read-only, so running it twice is safe."""
    out = g.run_as_tester(c).output
    if out.strip():
        return out
    c = normalize(c)
    if not is_read_only(c) or (" as " in c and "@s" in c):
        return SILENT
    c = c.replace("@s[", "@a[name=Tester,").replace("@s", "@a[name=Tester,limit=1]")  # nothing switches the executor
    pos = [float(x) for x in re.findall(r"(-?[\d.]+)d", g.cmd("data get entity Tester Pos"))]
    rot = [float(x) for x in re.findall(r"(-?[\d.]+)f", g.cmd("data get entity Tester Rotation"))]
    if len(pos) != 3 or len(rot) != 2:
        return SILENT
    return g.cmd(f"execute positioned {pos[0]} {pos[1]} {pos[2]} rotated {rot[0]} {rot[1]} run {c}") or "(no output)"


def run_checks(g, checks: list) -> list[dict]:
    out = []
    for c in checks:
        c = as_check(c)
        cmd = c if isinstance(c, str) else c["cmd"]
        res = read_only(g, cmd)
        ok = "test passed" in res.lower() if isinstance(c, str) else bool(re.search(c["expect"], res))
        out.append({"check": c, "passed": ok, "output": res})
    return out


def clean_steps(steps) -> list[str]:
    return [s for s in (steps or []) if isinstance(s, str) and s.strip()]


def run_test(g, req, answer: dict, steps: list[str], ticks: int, checks: list,
             cmd_chars: int | None = None) -> tuple[list[str], list[dict], dict]:
    """Apply answer -> test steps -> fast-forward -> checks, on whatever world `g` is in now."""
    lines = []
    applied = apply_answer(g, req.id, answer)
    if answer.get("datapack"):
        errs = applied.get("datapack_log") or []
        lines.append("data pack: " + ("loaded" if not applied.get("datapack_error") else
                                      "LOAD ERRORS: " + cut(" | ".join(errs) or applied["datapack_error"], 900)))
    for r in applied["results"]:
        if r["command"].startswith(("reload", 'datapack enable "file/agent_')):
            continue
        lines.append(f"> {r['command'][:120]}\n[{r['status']}] {cut(r['output'] or SILENT, cmd_chars)}")
    for s in steps:
        if is_blocked(s):
            lines.append(f"test step > {s[:120]}\n(not run: blocked)")
            continue
        r = g.run_as_tester(s)
        lines.append(f"test step > {r.command[:120]}\n[{r.status}] {cut(r.output or SILENT, cmd_chars)}")
    if ticks:
        t0 = time.time()
        sprint(g, ticks, timeout=cfg()["fast_forward_wall_s"])
        lines.append(f"(ran {ticks} ticks in {time.time() - t0:.1f}s)")
    results = run_checks(g, checks)
    for res in results:
        lines.append(f"check {json.dumps(res['check'])[:150]}: {'PASS' if res['passed'] else 'FAIL'} ({cut(res['output'], 200)})")
    return lines, results, applied


class Tools2(Tools):
    def __init__(self, g, req, version, enabled, lean: dict | None = None):
        super().__init__(g, req, version, enabled)
        self.lean = lean
        self.last_try_passed = None

    def t_search(self, a: dict):
        q = str(a.get("query", "")).strip()
        if not q:
            return "Empty query.", True
        if self.lean:
            return render(search(self.version, q, self.lean["search_cards"], self.lean["search_tokens"])), False
        return render(search(self.version, q)), False

    def t_query(self, a: dict):
        cmds = a.get("commands") or []
        if not isinstance(cmds, list) or not cmds:
            return "Give 1 to 5 commands.", True
        out = []
        for c in cmds[: cfg()["max_query_cmds"]]:
            if not isinstance(c, str):
                continue
            if not is_read_only(c):
                out.append(f"> {c}\n(not run: not a read-only command)")
                continue
            out.append(f"> {normalize(c)}\n{cut(read_only(self.g, c))}")
        if len(cmds) > cfg()["max_query_cmds"]:
            out.append(f"(only the first {cfg()['max_query_cmds']} commands were run)")
        return "\n".join(out), False

    def t_try(self, a: dict):
        if self.tries >= cfg()["max_tries"]:
            return f"No tries left (limit {cfg()['max_tries']}).", True
        self.tries += 1
        answer = {"commands": [c for c in (a.get("commands") or []) if isinstance(c, str)]}
        dp = a.get("datapack") if isinstance(a.get("datapack"), dict) else None
        if dp and isinstance(dp.get("files"), dict):
            answer["datapack"] = {"files": {str(k): v if isinstance(v, str) else json.dumps(v) for k, v in dp["files"].items()}}
        steps = clean_steps(a.get("test_steps"))
        ticks = max(0, min(int(a.get("fast_forward_ticks") or 0), cfg()["max_fast_forward_ticks"]))
        checks = [as_check(c) for c in (a.get("checks") or [])]
        cmd_chars = self.lean["try_cmd_chars"] if self.lean else None
        total_cap = self.lean["try_total_chars"] if self.lean else cfg()["try_output_total_chars"]
        try:
            lines, results, _ = run_test(self.g, self.req, answer, steps, ticks, checks, cmd_chars)
            self.last_try_passed = bool(results) and all(r["passed"] for r in results)
        finally:
            self.restore()
        out, total = [], 0
        for l in lines:
            if total + len(l) > total_cap:
                out.append("(output truncated)")
                break
            out.append(l)
            total += len(l) + 1
        out.append(f"(sandbox reset; {cfg()['max_tries'] - self.tries} tries left)")
        return "\n".join(out), False

    def t_submit(self, a: dict):
        text, err = super().t_submit(a)
        if not err and self.submitted:
            self.submitted["test_steps"] = clean_steps(a.get("test_steps"))
            self.submitted["fast_forward_ticks"] = max(0, min(int(a.get("fast_forward_ticks") or 0),
                                                              cfg()["max_fast_forward_ticks"]))
        return text, err


def self_test(g, req, version: str, sub: dict) -> dict:
    """Step 2: after grading, on a fresh world: setup, answer, test steps, fast-forward, checks. No API calls."""
    t0 = time.time()
    g.reset_clean()
    run_setup(g, req.setup(version))
    lines, results, _ = run_test(g, req, sub["answer"], sub.get("test_steps") or [], sub.get("fast_forward_ticks") or 0,
                                 sub.get("checks") or [])
    return {"self_tested": bool(results) and all(r["passed"] for r in results), "seconds": round(time.time() - t0, 1),
            "checks": [{"check": r["check"], "passed": r["passed"], "output": cut(r["output"], 200)} for r in results],
            "log": [cut(l, 300) for l in lines[-12:]]}
