"""REVIEW.md: 30 random dev requests (6 per tier) + Theo's gold checks, editable in place.

Theo edits the YAML block under a request (or sets `Status: drop`). `--apply-review` stores the
changes in harness/data/review_overrides.yaml (merged over the request files at load time), re-gates
the changed requests, deletes only their saved records, reruns them (model answers come from the
cache when the prompt is unchanged), and marks results as no longer provisional.
"""
import json
import random
import re

import yaml

from .config import ROOT, load_config
from .requests import OVERRIDES, load_split

REVIEW = ROOT / "REVIEW.md"
FIELDS = ("expected_answer", "setup", "reference", "check")


def review_sample() -> list:
    dev = load_split("dev")
    rng = random.Random(20261011)
    out = []
    for t in range(1, 6):
        out += sorted(rng.sample([r for r in dev if r.tier == t], 6), key=lambda r: r.id)
    return out


def _block(req) -> str:
    data = {k: req.raw[k] for k in FIELDS if k in req.raw}
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=200)


def write_review() -> None:
    L = ["# REVIEW: 30 drafted requests and Theo's gold checks", "",
         "Each request shows its reference solution and the check that grades it (per version where they differ).",
         "To correct one, edit its YAML block and change `Status: ok` to `Status: fix`, or write `Status: drop` to remove it from the scores.",
         "Then run `python -m harness.run --apply-review`. It re-gates the edited requests, reruns only those, and removes the "
         "\"provisional\" label from RESULTS.md. Check syntax: `{cmd, expect | expect_not | num + range | same_after, as_tester, wait, action, any_of}` "
         "(see harness/requests.py). Placeholders like `%PACK_MCMETA%` are filled per version.", "",
         "Sample: 6 per tier, `random.Random(20261011)`.", ""]
    for section, reqs in (("Drafted dev requests", review_sample()), ("Theo's gold requests", load_split("gold"))):
        L += [f"## {section}", ""]
        for r in reqs:
            L += [f"### {r.id}: tier {r.tier}, needs {r.needs}", "", f"> {r.request}", ""]
            if r.split == "gold":
                L += [f"Intended effect: {r.raw.get('intended_effect', '')}", ""]
            L += ["Status: ok", "", "```yaml", _block(r).rstrip(), "```", ""]
    REVIEW.write_text("\n".join(L) + "\n")


def parse_review() -> dict[str, dict]:
    text = REVIEW.read_text()
    out = {}
    for m in re.finditer(r"^### (\S+): .*?^Status: (\w+)\s*?\n+```yaml\n(.*?)```", text, flags=re.S | re.M):
        out[m.group(1)] = {"status": m.group(2).lower(), "yaml": yaml.safe_load(m.group(3)) or {}}
    return out


def apply_review(budget, run_jobs, all_jobs) -> None:
    from .gate import gate_one
    from .game import Game
    parsed = parse_review()
    current = {r.id: r for r in load_split("dev") + load_split("gold")}
    overrides = yaml.safe_load(OVERRIDES.read_text()) if OVERRIDES.exists() else {}
    changed = []
    for rid, item in parsed.items():
        if rid not in current:
            continue
        cur = {k: current[rid].raw[k] for k in FIELDS if k in current[rid].raw}
        if item["status"] == "drop":
            if not overrides.get(rid, {}).get("dropped"):
                overrides[rid] = {"dropped": True}
                changed.append(rid)
        elif item["status"] == "fix" or item["yaml"] != cur:
            if item["yaml"] != cur:
                overrides[rid] = {k: v for k, v in item["yaml"].items() if k in FIELDS}
                changed.append(rid)
    OVERRIDES.write_text(yaml.safe_dump(overrides, sort_keys=True, allow_unicode=True, width=200))
    print(f"review: {len(changed)} changed: {changed}")
    reqs = {r.id: r for r in load_split("dev") + load_split("gold")}
    gate_problems = []
    for v in load_config()["versions"]:
        g = Game(v)
        for rid in changed:
            if rid in reqs:
                res = gate_one(g, reqs[rid], v)
                if not res.get("skip") and not res["ok"]:
                    gate_problems.append((rid, v))
    for rid in changed:
        for p in list((ROOT / "results/runs").rglob(f"{rid}.json")) + list((ROOT / "results/ref_diffs").rglob(f"{rid}.json")):
            p.unlink()
    affected = [reqs[rid] for rid in changed if rid in reqs]
    if affected:
        run_jobs(all_jobs(affected), budget)
    (ROOT / "results/review_applied.json").write_text(json.dumps(
        {"changed": changed, "gate_problems": gate_problems}, indent=1))
    if gate_problems:
        print(f"WARNING: edited checks that fail the gate: {gate_problems}")
