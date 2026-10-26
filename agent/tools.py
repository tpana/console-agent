"""The E agent's tools on a live test world: search, query, try, submit (plus check validation/running).

The world the agent sees is the request's starting state (reset + setup). `try` changes it, so after every
try the world is reset and the setup replayed. Hidden checks never reach these tools.
"""
import json
import re
import time

from harness.config import load_config
from harness.execute import apply_answer
from harness.game import Game, is_read_only, normalize
from harness.requests import run_setup, sprint

from .search import render, search


def cfg() -> dict:
    return load_config()["phase1"]


def cut(s: str, n: int | None = None) -> str:
    n = n or cfg()["output_limit_chars"]
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[: n - 3] + "..."


# ---------------------------------------------------------------- checks
def as_check(c):
    """A check written as a JSON object inside a string becomes the object."""
    if isinstance(c, str) and c.strip().startswith("{"):
        try:
            d = json.loads(c)
            if isinstance(d, dict):
                return d
        except ValueError:
            pass
    return c


def validate_check(c) -> str | None:
    """None if the check is acceptable, else why not. Checks may never change the world."""
    c = as_check(c)
    if isinstance(c, str):
        s = normalize(c)
        if not re.match(r"^execute\s", s) or not re.search(r"\b(if|unless)\b", s):
            return ('a string check must be `execute if|unless ...`; for any other read-only command use '
                    '{"cmd": "...", "expect": "<regex>"}')
        if " run " in f" {s} " or re.search(r"\b(store)\b", s):
            return "a string check may not use `run` or `store`"
        return None if is_read_only(s) else "not a read-only check"
    if isinstance(c, dict) and isinstance(c.get("cmd"), str) and isinstance(c.get("expect"), str):
        try:
            re.compile(c["expect"])
        except re.error as e:
            return f"bad regex: {e}"
        return None if is_read_only(c["cmd"]) else f"`{c['cmd'][:60]}` is not an allowed read-only command"
    return "a check is a string or {cmd, expect}"


def run_check_item(g: Game, c) -> tuple[bool, str]:
    c = as_check(c)
    if isinstance(c, str):
        out = g.run_as_tester(c).output
        return "test passed" in out.lower(), out
    out = g.run_as_tester(c["cmd"]).output
    return bool(re.search(c["expect"], out)), out


def run_checks(g: Game, checks: list) -> list[dict]:
    res = []
    for c in checks:
        why = validate_check(c)
        if why:
            res.append({"check": c, "passed": False, "output": f"rejected: {why}"})
            continue
        ok, out = run_check_item(g, c)
        res.append({"check": c, "passed": ok, "output": out})
    return res


# ---------------------------------------------------------------- tool state per request
class Tools:
    def __init__(self, g: Game, req, version: str, enabled: set[str]):
        self.g, self.req, self.version, self.enabled = g, req, version, enabled
        self.tries = 0
        self.counts = {"search": 0, "query": 0, "try": 0, "submit": 0}
        self.submitted = None  # {"answer", "checks"}

    def restore(self) -> None:
        """Back to the request's starting state (used after every try)."""
        self.g.reset_clean()
        run_setup(self.g, self.req.setup(self.version))

    def run(self, name: str, args: dict) -> tuple[str, bool]:
        """Returns (tool_result text, is_error)."""
        if name not in self.enabled:
            return f"Tool {name} is not available.", True
        self.counts[name] = self.counts.get(name, 0) + 1
        try:
            return getattr(self, f"t_{name}")(args or {})
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            return f"Bad arguments for {name}: {e}", True

    def t_search(self, a: dict) -> tuple[str, bool]:
        q = str(a.get("query", "")).strip()
        if not q:
            return "Empty query.", True
        return render(search(self.version, q)), False

    def t_query(self, a: dict) -> tuple[str, bool]:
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
            out.append(f"> {normalize(c)}\n{cut(self.g.run_as_tester(c).output)}")
        if len(cmds) > cfg()["max_query_cmds"]:
            out.append(f"(only the first {cfg()['max_query_cmds']} commands were run)")
        return "\n".join(out), False

    def t_try(self, a: dict) -> tuple[str, bool]:
        if self.tries >= cfg()["max_tries"]:
            return f"No tries left (limit {cfg()['max_tries']}).", True
        self.tries += 1
        cmds = [c for c in (a.get("commands") or []) if isinstance(c, str)]
        dp = a.get("datapack") if isinstance(a.get("datapack"), dict) else None
        checks = [as_check(c) for c in (a.get("checks") or [])]
        ticks = max(0, min(int(a.get("fast_forward_ticks") or 0), cfg()["max_fast_forward_ticks"]))
        answer = {"commands": cmds}
        if dp and isinstance(dp.get("files"), dict):
            answer["datapack"] = {"files": {str(k): v if isinstance(v, str) else json.dumps(v) for k, v in dp["files"].items()}}
        lines, total = [], 0
        try:
            applied = apply_answer(self.g, "try", answer)
            if answer.get("datapack"):
                errs = applied.get("datapack_log") or []
                lines.append("data pack: " + ("loaded" if not applied.get("datapack_error") else
                                              "LOAD ERRORS: " + cut(" | ".join(errs) or applied["datapack_error"], 900)))
            for r in applied["results"]:
                if r["command"].startswith(("reload", 'datapack enable "file/agent_')):
                    continue
                lines.append(f"> {r['command'][:120]}\n[{r['status']}] {cut(r['output'])}")
            if ticks:
                t0 = time.time()
                sprint(self.g, ticks, timeout=cfg()["fast_forward_wall_s"])
                lines.append(f"(ran {ticks} ticks in {time.time() - t0:.1f}s)")
            for res in run_checks(self.g, checks):
                lines.append(f"check {json.dumps(res['check'])[:150]}: {'PASS' if res['passed'] else 'FAIL'} ({cut(res['output'], 200)})")
        finally:
            self.restore()
        out = []
        for l in lines:  # 2,500 characters in total
            if total + len(l) > cfg()["try_output_total_chars"]:
                out.append("(output truncated)")
                break
            out.append(l)
            total += len(l) + 1
        out.append(f"(sandbox reset; {cfg()['max_tries'] - self.tries} tries left)")
        return "\n".join(out), False

    def t_submit(self, a: dict) -> tuple[str, bool]:
        from harness.model import normalize_answer
        ans = a.get("answer")
        if isinstance(ans, str):  # a stringified answer, sometimes with the checks folded in
            parsed = None
            for text in (ans, '{"answer": ' + ans):
                try:
                    parsed = json.loads(text)
                    break
                except ValueError:
                    continue
            if not isinstance(parsed, dict):
                return "answer must be a JSON object (not a string).", True
            if "answer" in parsed:
                a = {"checks": parsed.get("checks", a.get("checks")), **{k: v for k, v in a.items() if k != "answer"}}
                if not a.get("checks"):
                    a["checks"] = parsed.get("checks")
                parsed = parsed["answer"]
            ans = parsed
        ans = normalize_answer(ans) if isinstance(ans, dict) else None
        if not ans or ans["type"] == "query":
            return 'answer must be {"type": "commands" | "question" | "not_supported", ...}.', True
        checks = [as_check(c) for c in (a.get("checks") or [])]
        if ans["type"] == "commands":
            if not checks or len(checks) > cfg()["max_submit_checks"]:
                return f"A commands answer needs 1 to {cfg()['max_submit_checks']} checks.", True
            bad = [(c, validate_check(c)) for c in checks if validate_check(c)]
            if bad:
                return "Rejected checks: " + "; ".join(f"{json.dumps(c)[:80]}: {w}" for c, w in bad), True
        self.submitted = {"answer": ans, "checks": checks if ans["type"] == "commands" else []}
        return "Submitted.", False
