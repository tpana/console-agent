"""Model calls with a disk cache, a spend ledger and a hard budget."""
import hashlib
import json
import re
import threading
from pathlib import Path

import anthropic

from .config import ROOT, env, load_config

CACHE = ROOT / "cache/model"
LEDGER = ROOT / "cache/ledger.json"
_lock = threading.Lock()


class BudgetExceeded(Exception):
    pass


class MissingKey(Exception):
    pass


class CacheMiss(Exception):
    """HARNESS_CACHE_ONLY=1 and the prompt isn't cached: a re-grade that would need a new call skips it."""


def _client() -> anthropic.Anthropic:
    key = env("CONSOLE_ANTHROPIC_API_KEY")
    if not key:
        raise MissingKey("CONSOLE_ANTHROPIC_API_KEY is not set (add it to .env)")
    return anthropic.Anthropic(api_key=key, max_retries=4, timeout=180)  # never ANTHROPIC_API_KEY


def prompt_hash(condition: str, model: str, system: str, messages: list[dict]) -> str:
    blob = json.dumps({"condition": condition, "model": model, "system": system, "messages": messages},
                      sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def spent() -> float:
    return json.loads(LEDGER.read_text())["usd"] if LEDGER.exists() else 0.0


def _add_spend(usd: float, usage: dict) -> None:
    led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"usd": 0.0, "calls": 0, "input": 0, "output": 0}
    led["usd"] += usd
    led["calls"] += 1
    led["input"] += usage.get("input_tokens", 0)
    led["output"] += usage.get("output_tokens", 0)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(led, indent=1))


def cost(model: str, usage: dict) -> float:
    p = load_config()["prices"][model]
    return (usage.get("input_tokens", 0) * p["input"] + usage.get("output_tokens", 0) * p["output"]
            + usage.get("cache_creation_input_tokens", 0) * p["cache_write"]
            + usage.get("cache_read_input_tokens", 0) * p["cache_read"]) / 1e6


def call(condition: str, system: str, messages: list[dict], budget_usd: float) -> dict:
    """Return {"text", "usage", "cost", "cached", "hash"}; never pays twice for the same prompt."""
    cfg = load_config()
    model = cfg["model"]
    h = prompt_hash(condition, model, system, messages)
    path = CACHE / f"{h}.json"
    if path.exists():
        rec = json.loads(path.read_text())
        return {**rec, "cached": True}
    import os
    if os.environ.get("HARNESS_CACHE_ONLY") == "1":
        raise CacheMiss(f"{condition}: prompt {h[:12]} not cached")
    with _lock:
        # worst case: every prompt token uncached plus a full max_tokens reply
        est_in = (len(system) + sum(len(m["content"]) for m in messages)) / 2.5
        worst = cost(model, {"input_tokens": est_in, "output_tokens": cfg["max_tokens"]})
        if spent() + worst > budget_usd:
            raise BudgetExceeded(f"spent ${spent():.2f}; next call could cost ${worst:.3f}; budget ${budget_usd}")
    try:
        resp = _client().messages.create(
            model=model, max_tokens=cfg["max_tokens"],
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
        )
    except anthropic.AuthenticationError as e:
        raise MissingKey(f"CONSOLE_ANTHROPIC_API_KEY was rejected by the API ({e.status_code}); put a valid key in .env") from e
    text = "".join(b.text for b in resp.content if b.type == "text")
    usage = {k: getattr(resp.usage, k, 0) or 0 for k in
             ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    usd = cost(model, usage)
    rec = {"text": text, "usage": usage, "cost": usd, "hash": h, "model": resp.model,
           "stop_reason": resp.stop_reason, "request_id": getattr(resp, "_request_id", None)}
    with _lock:
        _add_spend(usd, usage)
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    return {**rec, "cached": False}


def parse_answer(text: str) -> dict | None:
    """The first JSON object in the reply (code fences tolerated); None if there isn't a valid one."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    dec = json.JSONDecoder()
    for i, ch in enumerate(t):
        if ch == "{":
            try:
                obj, _ = dec.raw_decode(t[i:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return normalize_answer(obj)
    return None


def normalize_answer(obj: dict) -> dict | None:
    typ = obj.get("type")
    if typ is None and "commands" in obj:  # AI Command style {"commands": [...]} without a type
        typ = "commands"
    if typ not in ("commands", "query", "question", "not_supported"):
        return None
    out = {"type": typ}
    if typ in ("commands", "query"):
        cmds = obj.get("commands") or []
        if not isinstance(cmds, list) or not all(isinstance(c, str) for c in cmds):
            return None
        out["commands"] = cmds
        dp = obj.get("datapack")
        if typ == "commands" and isinstance(dp, dict) and isinstance(dp.get("files"), dict):
            out["datapack"] = {"files": {str(k): v if isinstance(v, str) else json.dumps(v)
                                         for k, v in dp["files"].items()}}
    else:
        out["text"] = obj.get("question") or obj.get("reason") or ""
    return out


def check_key_and_model() -> str:
    """Fail fast on a missing/rejected key; confirm the configured model id exists and record it."""
    from .config import save_config
    cfg = load_config()
    try:
        m = _client().models.retrieve(cfg["model"])
    except anthropic.AuthenticationError as e:
        raise MissingKey(f"CONSOLE_ANTHROPIC_API_KEY was rejected by the API ({e.status_code}); put a valid key in .env") from e
    if not cfg.get("model_verified"):
        cfg["model_verified"] = True
        save_config(cfg)
    return m.id
