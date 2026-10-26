"""Phase 1 model calls: disk cache, prompt caching, the $ ledger and the budget cap.

Every call is cached by (arm, model, full prompt hash), so reruns and resumes never pay twice and a killed
run restarts with identical records. The stable prefix (tools, then system) carries a cache breakpoint;
top-level automatic caching puts the second breakpoint on the newest message, so each agent turn re-reads
the earlier turns from cache without editing history.
"""
import hashlib
import json
import math
import os
import threading
from pathlib import Path

import anthropic

from harness.config import ROOT, env, load_config

CACHE = ROOT / "cache/phase1"
LEDGER = ROOT / ("results/phase1b/budget.json" if os.environ.get("CONSOLE_PHASE") == "1b" else "results/phase1/budget.json")
_lock = threading.Lock()


class BudgetExceeded(Exception):
    pass


class MissingKey(Exception):
    pass


class CacheMiss(Exception):
    pass


PHASE = os.environ.get("CONSOLE_PHASE", "1")  # "1b": separate ledger and the $8 cap


def p1cfg() -> dict:
    cfg = dict(load_config()["phase1"])
    p1b = load_config().get("phase1b", {})
    cfg["lean"] = p1b.get("lean")
    cfg["ceiling_usd"] = {**cfg["ceiling_usd"], **p1b.get("ceiling_usd", {})}
    if PHASE == "1b":  # budget cap and reserve (the ledger path is chosen above)
        cfg.update(budget_usd=p1b["budget_usd"], reserve_usd=p1b["reserve_usd"])
    return cfg


def model_id(key: str) -> str:
    return p1cfg()["models"][key]


_client_obj = None


def client() -> anthropic.Anthropic:
    global _client_obj
    if _client_obj is None:
        key = env("CONSOLE_ANTHROPIC_API_KEY")  # never ANTHROPIC_API_KEY
        if not key:
            raise MissingKey("CONSOLE_ANTHROPIC_API_KEY is not set (add it to .env)")
        _client_obj = anthropic.Anthropic(api_key=key, max_retries=6, timeout=300)
    return _client_obj


# ---------------------------------------------------------------- ledger
def ledger() -> dict:
    if LEDGER.exists():
        return json.loads(LEDGER.read_text())
    return {"usd": 0.0, "calls": 0, "by_purpose": {}, "by_model": {}, "budget_usd": p1cfg()["budget_usd"]}


def spent() -> float:
    return ledger()["usd"]


def _add(usd: float, purpose: str, model: str, usage: dict) -> None:
    led = ledger()
    led["usd"] = round(led["usd"] + usd, 6)
    led["calls"] += 1
    for k, name in (("by_purpose", purpose), ("by_model", model)):
        e = led[k].setdefault(name, {"usd": 0.0, "calls": 0, "input": 0, "output": 0, "cache_read": 0, "cache_write": 0})
        e["usd"] = round(e["usd"] + usd, 6)
        e["calls"] += 1
        e["input"] += usage.get("input_tokens", 0)
        e["output"] += usage.get("output_tokens", 0)
        e["cache_read"] += usage.get("cache_read_input_tokens", 0)
        e["cache_write"] += usage.get("cache_creation_input_tokens", 0)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    tmp = LEDGER.with_suffix(".tmp")
    tmp.write_text(json.dumps(led, indent=1))
    os.replace(tmp, LEDGER)


def cost(model: str, usage: dict) -> float:
    p = p1cfg()["prices"][model]
    total_in = usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
    mult = 5.0 if "haiku" in model and total_in > p1cfg()["haiku_prompt_token_limit"] else 1.0
    return mult * (usage.get("input_tokens", 0) * p["input"] + usage.get("output_tokens", 0) * p["output"]
                   + usage.get("cache_creation_input_tokens", 0) * p["cache_write"]
                   + usage.get("cache_read_input_tokens", 0) * p["cache_read"]) / 1e6


def est_tokens(obj) -> int:
    return math.ceil(len(json.dumps(obj, ensure_ascii=False)) / 3.0)


# ---------------------------------------------------------------- the call
def prompt_hash(arm: str, model: str, body: dict) -> str:
    blob = json.dumps({"arm": arm, "model": model, **body}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def call(arm: str, model_key: str, system: str, messages: list, tools: list | None = None,
         budget: float | None = None, purpose: str | None = None, max_tokens: int | None = None) -> dict:
    """One Messages call. Returns {content: [block dicts], text, usage, cost, cached, stop_reason, hash, model}."""
    cfg = p1cfg()
    model = model_id(model_key)
    budget = cfg["budget_usd"] if budget is None else budget
    body = {"system": system, "messages": messages, "tools": tools or [], "max_tokens": max_tokens or cfg["max_tokens"],
            "thinking": cfg["thinking"][model_key]}
    h = prompt_hash(arm, model, body)
    path = CACHE / f"{h}.json"
    if path.exists():
        return {**json.loads(path.read_text()), "cached": True}
    if os.environ.get("HARNESS_CACHE_ONLY") == "1":
        raise CacheMiss(f"{arm}/{model}: {h[:12]} not cached")
    est_in = est_tokens([system, tools, messages])
    if "haiku" in model:
        assert est_in < cfg["haiku_prompt_token_limit"], f"Haiku prompt ~{est_in} tokens exceeds the 100K price tier"
    with _lock:
        worst = cost(model, {"input_tokens": est_in, "output_tokens": body["max_tokens"]})
        if spent() + worst > budget:
            raise BudgetExceeded(f"spent ${spent():.2f}; next call could cost ${worst:.3f}; budget ${budget}")
    kwargs = dict(model=model, max_tokens=body["max_tokens"], thinking=body["thinking"],
                  system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                  messages=messages, cache_control={"type": "ephemeral"})
    if tools:
        kwargs["tools"] = tools
    try:
        resp = client().messages.create(**kwargs)
    except anthropic.AuthenticationError as e:
        raise MissingKey(f"CONSOLE_ANTHROPIC_API_KEY was rejected by the API ({e.status_code})") from e
    content = [b.to_dict() for b in resp.content]
    usage = {k: getattr(resp.usage, k, 0) or 0 for k in
             ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    if "haiku" in model:
        total_in = usage["input_tokens"] + usage["cache_read_input_tokens"] + usage["cache_creation_input_tokens"]
        assert total_in < cfg["haiku_prompt_token_limit"], f"Haiku prompt was {total_in} tokens"
    usd = cost(model, usage)
    rec = {"content": content, "text": "".join(b.get("text", "") for b in content if b.get("type") == "text"),
           "usage": usage, "cost": usd, "hash": h, "model": resp.model, "stop_reason": resp.stop_reason,
           "request_id": getattr(resp, "_request_id", None)}
    with _lock:
        _add(usd, purpose or arm, model, usage)
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False))
    return {**rec, "cached": False}


def verify_models() -> dict:
    """Check both ids against the models list on first use; record the exact ids."""
    from harness.config import save_config
    cfg = load_config()
    out = {}
    listed = {m.id for m in client().models.list(limit=100)}
    for k, mid in cfg["phase1"]["models"].items():
        if mid not in listed:
            m = client().models.retrieve(mid)  # raises NotFoundError if it doesn't exist
            out[k] = m.id
        else:
            out[k] = mid
    if not cfg["phase1"].get("models_verified"):
        cfg["phase1"]["models_verified"] = True
        cfg["phase1"]["models_verified_ids"] = out
        save_config(cfg)
    return out
