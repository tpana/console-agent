"""Arms E2 and E2-lean (Phase 1b).

E2: the Phase 1 loop with the v2 tools and prompt (8 turns; submit-only tool list on the last turn or past the
$0.07/$0.01 ceiling).
E2-lean: the same agent made cheaper: search returns at most 3 cards / 700 tokens, try returns at most 150
characters per command and 1,200 in total, the first message already holds the top 3 cards for the request
(at most 600 tokens), one short sentence between tool calls, at most 6 turns and a $0.04 ceiling, and the same
tool list on every turn so the prompt cache is never rebuilt: the last turn is announced in the tool result,
and only if the model calls another tool anyway does one extra turn offer only submit.
"""
import json

from harness.config import ROOT

from . import llm
from .loop import where
from .search import render, search
from .tools import cut
from .tools2 import Tools2

P = ROOT / "prompts/phase1b"
ENABLED = {"search", "query", "try", "submit"}


def system_prompt(variant: str, version: str) -> str:
    out = []
    for line in (P / "system_e2.md").read_text().splitlines():
        out.append(line[line.index("]") + 1:] if line.startswith("[") and "]" in line else line)
    s = "\n".join(out).replace("{version}", version)
    if variant == "E2-lean":
        s = s.replace("You have at most 8 turns. Keep your reasoning to a sentence or two between tool calls.",
                      "You have at most 6 turns. Between tool calls, write at most one short sentence.")
        s = s.replace("Returns up to 5 short cards.", "Returns up to 3 short cards.")
        s += ("\n- The first message already includes the top docs cards for the request; search only for what they don't cover.")
    return s


def tool_defs(only_submit: bool = False) -> list[dict]:
    tools = json.loads((P / "tools_e2.json").read_text())
    return [t for t in tools if not only_submit or t["name"] == "submit"]


def first_message(variant: str, version: str, request: str, g) -> str:
    msg = f"Minecraft Java Edition version: {version}\n{where(g)}Request from Tester: {request}"
    if variant == "E2-lean":
        lean = llm.p1cfg()["lean"]
        cards = search(version, request, lean["first_cards"], lean["first_tokens"])
        msg += "\n\nDocs cards for this request:\n" + render(cards)
    return msg


def _call(st, only_submit=False):
    r = llm.call(st["arm"], st["model_key"], st["system"], st["messages"], tool_defs(only_submit), budget=st["budget"])
    st["calls"].append({k: r[k] for k in ("hash", "cost", "cached", "usage", "stop_reason")})
    st["messages"].append({"role": "assistant", "content": r["content"]})
    return r


def _run_tools(st, r, step, allow_only_submit=False):
    results = []
    for u in [b for b in r["content"] if b.get("type") == "tool_use"]:
        if allow_only_submit and u["name"] != "submit":
            text, err = "Only submit is available now.", True
        else:
            text, err = st["tools"].run(u["name"], u.get("input") or {})
        results.append({"type": "tool_result", "tool_use_id": u["id"], "content": text, **({"is_error": True} if err else {})})
        step["tools"].append({"name": u["name"], "input": u.get("input"), "output": cut(text, 1500), "error": err})
    return results


def run_agent2(variant: str, model_key: str, g, req, version: str, budget: float) -> dict:
    cfg = llm.p1cfg()
    lean = variant == "E2-lean"
    arm = f"{model_key}/{variant}"
    max_turns = cfg["lean"]["max_turns"] if lean else cfg["max_turns"]
    ceiling = cfg["ceiling_usd"]["S-lean" if lean and model_key == "S" else model_key]
    if lean and model_key == "H":
        ceiling = cfg["ceiling_usd"]["H"]
    tools = Tools2(g, req, version, ENABLED, lean=cfg["lean"] if lean else None)
    st = {"arm": arm, "model_key": model_key, "variant": variant, "budget": budget, "calls": [], "trace": [],
          "system": system_prompt(variant, version), "tools": tools,
          "messages": [{"role": "user", "content": first_message(variant, version, req.request, g)}]}
    turns, ceiling_hit, last_announced = 0, False, False
    while turns < max_turns:
        turns += 1
        spent = sum(c["cost"] for c in st["calls"])
        if spent >= ceiling:
            ceiling_hit = True
        forced = (turns == max_turns or ceiling_hit) and not lean
        r = _call(st, only_submit=forced)
        step = {"turn": turns, "forced_submit": forced, "text": cut(r["text"], 400), "tools": []}
        uses = [b for b in r["content"] if b.get("type") == "tool_use"]
        if not uses:
            step["note"] = "no tool call"
            st["trace"].append(step)
            if turns >= max_turns:
                break
            st["messages"].append({"role": "user", "content": "Use the submit tool to give your answer."})
            continue
        results = _run_tools(st, r, step, allow_only_submit=forced)
        st["trace"].append(step)
        if not tools.submitted:
            left = max_turns - turns
            last_next = left == 1 or (lean and sum(c["cost"] for c in st["calls"]) >= ceiling)
            if lean and last_next:
                note = "[Last turn: call submit]"
                last_announced = True
            else:
                note = f"[{turns} of {max_turns} turns used; {left} left" + ("; the next turn must submit]" if left == 1 else "]")
            results.append({"type": "text", "text": note})
        st["messages"].append({"role": "user", "content": results})
        if tools.submitted:
            break
        if lean and last_announced and turns < max_turns:
            # the announced last turn: same tool list; one extra submit-only turn only if it calls another tool
            turns += 1
            r = _call(st)
            step = {"turn": turns, "forced_submit": False, "last_turn": True, "text": cut(r["text"], 400), "tools": []}
            results = _run_tools(st, r, step)
            st["trace"].append(step)
            if results:
                st["messages"].append({"role": "user", "content": results})
            if not tools.submitted:
                r = _call(st, only_submit=True)
                step = {"turn": "extra", "forced_submit": True, "text": cut(r["text"], 400), "tools": []}
                results = _run_tools(st, r, step, allow_only_submit=True)
                st["trace"].append(step)
                if results:
                    st["messages"].append({"role": "user", "content": results})
            break
    if lean and not tools.submitted and turns >= max_turns and not last_announced:
        pass
    return {"arm": arm, "variant": variant, "model_key": model_key, "system": st["system"], "messages": st["messages"],
            "tools_obj": tools, "trace": st["trace"], "calls": st["calls"], "turns": turns, "ceiling_hit": ceiling_hit,
            "submitted": tools.submitted, "tool_counts": dict(tools.counts), "tries": tools.tries,
            "last_try_passed": tools.last_try_passed}
