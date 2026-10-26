"""Draft reference + check for gold requests that don't have one yet (for Theo's later additions).

The draft comes from the model, is run through the quality gate on both versions, and is appended to
harness/data/gold_checks.yaml with `drafted_by_model: true` and the gate result. Review it in REVIEW.md.
"""
import json

import yaml

from . import model
from .config import ROOT, load_config
from .game import Game
from .gate import gate_one
from .requests import GOLD_CHECKS, GOLD_REQUESTS, load_split

PROMPT = """You write test fixtures for a Minecraft command benchmark. For the request below, write JSON with keys
"setup", "reference" and "check", each an object keyed by version ({versions}). setup: console commands run after a reset
(may be []). reference: a known-correct list of commands run as the player Tester (or {{"commands": [...], "datapack": {{"files": {{...}}}}}}).
check: a list of items {{"cmd": ..., "expect": regex}} (also "expect_not", "num"+"range", "wait", "action": true) that FAIL on a clean
world and PASS after the reference. Tester stands at -64 151 -192 facing south on a stone floor at y=150.
Examples of finished entries:
{examples}

Request entry:
{entry}

Reply with the JSON object only."""


def draft_missing(budget: float) -> None:
    gold = yaml.safe_load(GOLD_REQUESTS.read_text())
    checks = yaml.safe_load(GOLD_CHECKS.read_text()) if GOLD_CHECKS.exists() else {}
    missing = [g for g in gold if str(g["id"]) not in checks and g.get("expected_answer", "commands") == "commands"]
    if not missing:
        return
    versions = list(load_config()["versions"])
    examples = yaml.safe_dump({k: checks[k] for k in list(checks)[:2]}, sort_keys=False, width=200)
    for g in missing:
        prompt = PROMPT.format(versions=", ".join(versions), examples=examples, entry=yaml.safe_dump(g, sort_keys=False))
        r = model.call("gold_checks", "You write precise Minecraft test fixtures.", [{"role": "user", "content": prompt}], budget)
        try:
            draft = json.loads(r["text"][r["text"].index("{"): r["text"].rindex("}") + 1])
        except ValueError:
            print(f"{g['id']}: could not parse drafted check; write it by hand in gold_checks.yaml")
            continue
        draft["drafted_by_model"] = True
        checks[str(g["id"])] = draft
        GOLD_CHECKS.write_text(yaml.safe_dump(checks, sort_keys=False, allow_unicode=True, width=200))
        req = next(x for x in load_split("gold") if str(x.id) == str(g["id"]))
        draft["gate_ok"] = all(gate_one(Game(v), req, v).get("ok", True) for v in versions)
        checks[str(g["id"])] = draft
        GOLD_CHECKS.write_text(yaml.safe_dump(checks, sort_keys=False, allow_unicode=True, width=200))
        print(f"{g['id']}: drafted check, gate {'ok' if draft['gate_ok'] else 'FAILED - fix by hand'}")
