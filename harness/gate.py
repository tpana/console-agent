"""Check quality gate: on a reset world each check must FAIL with nothing run and
PASS after the reference runs. Usage: python -m harness.gate [--split dev|gold] [--ids d001,d002] [--version V]"""
import argparse
import json

from .config import ROOT, load_config
from .execute import apply_answer
from .game import Game
from .requests import load_split, run_check, run_setup


def gate_one(g: Game, req, version: str) -> dict:
    import time
    if version not in getattr(req, "versions", [version]):
        return {"id": req.id, "version": version, "skip": "not for this version"}
    if req.expected(version) != "commands":
        return {"id": req.id, "version": version, "skip": req.expected(version)}
    chk = req.check(version)
    if not chk:
        return {"id": req.id, "version": version, "ok": False, "why": "no check"}
    g.reset_clean()
    run_setup(g, req.setup(version))
    g.chat_mark = time.time()
    before_ok, before_log = run_check(g, chk)
    g.reset_clean()
    run_setup(g, req.setup(version))
    g.chat_mark = time.time()
    applied = apply_answer(g, req.id, req.reference(version))
    after_ok, after_log = run_check(g, chk)
    ok = (not before_ok) and after_ok and applied["all_parsed"]
    return {"id": req.id, "version": version, "ok": ok, "fails_empty": not before_ok, "passes_ref": after_ok,
            "ref_parsed": applied["all_parsed"],
            "detail": None if ok else {"before": before_log, "applied": applied, "after": after_log}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--ids")
    ap.add_argument("--version")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    reqs = load_split(a.split)
    if a.ids:
        want = set(a.ids.split(","))
        reqs = [r for r in reqs if r.id in want]
    versions = [a.version] if a.version else (["26.3"] if a.split == "p1btest" else ["26.3", "26.1.2"] if a.split.startswith("p1") else
                                              load_config().get("phase0_versions") or list(load_config()["versions"]))
    results = []
    for v in versions:
        g = Game(v)
        for r in reqs:
            res = gate_one(g, r, v)
            results.append(res)
            if not res.get("skip") and not res["ok"] and not a.quiet:
                print(json.dumps(res, indent=1)[:2500])
        g.reset()
    bad = [r for r in results if not r.get("skip") and not r["ok"]]
    out = ROOT / f"results/gate_{a.split}.json"
    if not a.ids and not a.version:
        out.write_text(json.dumps(results, indent=1))
    print(f"gate: {len(results) - len(bad)}/{len(results)} ok; failing: {[(r['id'], r['version']) for r in bad]}")


if __name__ == "__main__":
    main()
