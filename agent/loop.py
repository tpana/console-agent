"""Arm E (and E-nodocs, E-notry): one native tool-use loop per request.

At most 8 model turns (the safety-net retry doesn't count). On the last turn, or once the request's cost
ceiling is reached, only `submit` is offered. Every call goes through agent.llm (cached, budgeted).
"""
import json
from pathlib import Path

from harness.config import ROOT

from . import llm
from .tools import Tools, cut

P = ROOT / "prompts/phase1"
VARIANTS = {"E": {"search", "query", "try", "submit"}, "E-nodocs": {"query", "try", "submit"},
            "E-notry": {"search", "query", "submit"}}


def system_prompt(variant: str, version: str) -> str:
    """The E prompt with the missing tool's lines removed for the ablations."""
    enabled = VARIANTS[variant]
    out = []
    for line in (P / "system_e.md").read_text().splitlines():
        tag = line[1:line.index("]")] if line.startswith("[") and "]" in line else None
        if tag and tag not in enabled:
            continue
        out.append(line[line.index("]") + 1:] if tag else line)
    return "\n".join(out).replace("{version}", version)


def tool_defs(variant: str, only_submit: bool = False) -> list[dict]:
    tools = json.loads((P / "tools_e.json").read_text())
    keep = {"submit"} if only_submit else VARIANTS[variant]
    return [t for t in tools if t["name"] in keep]


def where(g) -> str:
    """Tester's block position and facing, as an in-game assistant would know them."""
    import re
    pos = [float(x) for x in re.findall(r"(-?[\d.]+)d", g.cmd("data get entity Tester Pos"))]
    rot = [float(x) for x in re.findall(r"(-?[\d.]+)f", g.cmd("data get entity Tester Rotation"))]
    if len(pos) != 3 or not rot:
        return ""
    yaw = rot[0] % 360
    facing = ["south (+z)", "west (-x)", "north (-z)", "east (+x)"][int(((yaw + 45) % 360) // 90)]
    return f"Tester is at {int(pos[0] // 1)} {int(pos[1] // 1)} {int(pos[2] // 1)}, facing {facing}.\n"


def first_message(version: str, request: str, g=None) -> str:
    return f"Minecraft Java Edition version: {version}\n{where(g) if g else ''}Request from Tester: {request}"


def run_agent(variant: str, model_key: str, g, req, version: str, budget: float) -> dict:
    cfg = llm.p1cfg()
    arm = f"{model_key}/{variant}"
    system = system_prompt(variant, version)
    tools = Tools(g, req, version, VARIANTS[variant])
    messages = [{"role": "user", "content": first_message(version, req.request, g)}]
    trace, calls, ceiling_hit, turns = [], [], False, 0
    ceiling = cfg["ceiling_usd"][model_key]
    while turns < cfg["max_turns"]:
        turns += 1
        spent = sum(c["cost"] for c in calls)
        forced = turns == cfg["max_turns"] or spent >= ceiling
        if spent >= ceiling:
            ceiling_hit = True
        r = llm.call(arm, model_key, system, messages, tool_defs(variant, only_submit=forced), budget=budget)
        calls.append({k: r[k] for k in ("hash", "cost", "cached", "usage", "stop_reason")})
        messages.append({"role": "assistant", "content": r["content"]})
        uses = [b for b in r["content"] if b.get("type") == "tool_use"]
        step = {"turn": turns, "forced_submit": forced, "text": cut(r["text"], 400), "tools": []}
        if not uses:
            step["note"] = "no tool call"
            trace.append(step)
            if turns >= cfg["max_turns"]:
                break
            messages.append({"role": "user", "content": "Use the submit tool to give your answer."})
            continue
        results = []
        for u in uses:
            if forced and u["name"] != "submit":
                text, err = "Only submit is available now.", True
            else:
                text, err = tools.run(u["name"], u.get("input") or {})
            results.append({"type": "tool_result", "tool_use_id": u["id"], "content": text, **({"is_error": True} if err else {})})
            step["tools"].append({"name": u["name"], "input": u.get("input"), "output": cut(text, 1500), "error": err})
        trace.append(step)
        if not tools.submitted:
            left = cfg["max_turns"] - turns
            results.append({"type": "text", "text": f"[{turns} of {cfg['max_turns']} turns used; {left} left"
                            + ("; the next turn must submit]" if left == 1 else "]")})
        messages.append({"role": "user", "content": results})
        if tools.submitted:
            break
    return {"arm": arm, "variant": variant, "model_key": model_key, "system": system, "messages": messages,
            "tools_obj": tools, "trace": trace, "calls": calls, "turns": turns, "ceiling_hit": ceiling_hit,
            "submitted": tools.submitted, "tool_counts": dict(tools.counts), "tries": tools.tries}


def safety_net_retry(agent: dict, budget: float, errors: list[tuple[str, str]]) -> dict | None:
    """The uniform safety net: the server's parse errors go back once; only submit is offered. Not a counted turn."""
    msgs = agent["messages"]
    body = "\n".join(f"> {c}\n{cut(o, 300)}" for c, o in errors)
    note = f"The server rejected part of your submitted answer when it was applied:\n{body}\nSubmit a corrected answer."
    last = msgs[-1]
    if last["role"] == "user" and isinstance(last["content"], list):
        msgs[-1] = {"role": "user", "content": last["content"] + [{"type": "text", "text": note}]}
    else:
        msgs.append({"role": "user", "content": note})
    tools = agent["tools_obj"]
    tools.submitted = None
    submit_only = agent.get("submit_tools") or tool_defs(agent["variant"], only_submit=True)
    r = llm.call(agent["arm"], agent["model_key"], agent["system"], msgs, submit_only, budget=budget)
    agent["calls"].append({k: r[k] for k in ("hash", "cost", "cached", "usage", "stop_reason")} | {"safety_net": True})
    msgs.append({"role": "assistant", "content": r["content"]})
    step = {"turn": "retry", "text": cut(r["text"], 400), "tools": []}
    results = []
    for u in [b for b in r["content"] if b.get("type") == "tool_use"]:
        text, err = tools.run(u["name"], u.get("input") or {}) if u["name"] == "submit" else ("Only submit.", True)
        results.append({"type": "tool_result", "tool_use_id": u["id"], "content": text})
        step["tools"].append({"name": u["name"], "input": u.get("input"), "output": cut(text, 600), "error": err})
    if results:
        msgs.append({"role": "user", "content": results})
    agent["trace"].append(step)
    return tools.submitted
