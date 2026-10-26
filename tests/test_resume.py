"""Kill-and-resume gives identical results with no repeated API calls (fake API client, live servers)."""
import json
import random
import types

import pytest

from harness import model, run, runner
from harness.requests import load_split


class FakeClient:
    """Answers with a random but valid reply, so only the cache can make reruns identical."""
    def __init__(self, counter):
        self.counter = counter
        self.messages = self
        self.models = types.SimpleNamespace(retrieve=lambda m: types.SimpleNamespace(id=m, display_name="fake"))

    def create(self, **kw):
        self.counter.append(kw["messages"][0]["content"][:40])
        n = random.randint(1, 64)
        text = json.dumps({"type": "commands", "commands": [f"give @s minecraft:diamond {n}"]})
        return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=text)],
                                     usage=types.SimpleNamespace(input_tokens=100, output_tokens=20),
                                     model="fake", stop_reason="end_turn", _request_id=None)


@pytest.mark.server
def test_kill_and_resume(tmp_path, monkeypatch):
    from tests.conftest import _up
    import os
    if os.environ.get("TEST_VERSIONS") or not (_up("26.1.2") and _up("1.20.4")):
        pytest.skip("needs the Phase 0 servers to itself (not run when TEST_VERSIONS limits the servers)")
    calls = []
    monkeypatch.setattr(model, "_client", lambda: FakeClient(calls))
    monkeypatch.setattr(model, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(model, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(runner, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(runner, "REF_DIFFS", tmp_path / "ref_diffs")
    monkeypatch.setattr(run, "all_jobs", lambda reqs: [(r, v, c) for v in ("26.1.2", "1.20.4") for r in reqs
                                                         for c in run.CONDITIONS_BY_VERSION(v)])
    dev = {r.id: r for r in load_split("dev")}
    reqs = [dev["d110"], dev["d112"], dev["d301"]]
    jobs = run.all_jobs(reqs)

    # first run "killed" after 5 records
    real_save, saved = runner.save, []
    def save_then_maybe_die(rec, req):
        real_save(rec, req)
        saved.append(rec)
        if len(saved) == 5:
            raise KeyboardInterrupt
    monkeypatch.setattr(run, "save", save_then_maybe_die)
    with pytest.raises(KeyboardInterrupt):
        run.run_jobs(jobs, budget=5.0)
    monkeypatch.setattr(run, "save", real_save)
    calls_after_kill = len(calls)

    run.run_jobs(jobs, budget=5.0)
    first = {p.relative_to(tmp_path): json.loads(p.read_text()) for p in (tmp_path / "runs").rglob("*.json")}
    assert len(first) == len(jobs)
    n_prompts = len(list((tmp_path / "cache").glob("*.json")))
    assert len(calls) == n_prompts, "a prompt was paid for twice"

    # full rerun from scratch records: same answers, zero new API calls
    for p in (tmp_path / "runs").rglob("*.json"):
        p.unlink()
    run.run_jobs(jobs, budget=5.0)
    second = {p.relative_to(tmp_path): json.loads(p.read_text()) for p in (tmp_path / "runs").rglob("*.json")}
    assert len(calls) == n_prompts
    strip = lambda r: {k: v for k, v in r.items() if k not in ("calls", "cost", "check_log")}
    diffs = {str(k): [f for f in strip(v) if strip(v)[f] != strip(second[k]).get(f)] for k, v in first.items()
             if strip(v) != strip(second[k])}
    assert not diffs, {k: (first[next(p for p in first if str(p) == k)]["overreach"], second[next(p for p in second if str(p) == k)]["overreach"]) for k in diffs}
    assert calls_after_kill <= n_prompts
