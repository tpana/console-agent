"""Agent loop and arms with a scripted fake model (no API calls)."""
import json

import pytest

from agent import llm, loop, run
from harness.requests import load_split


def fake(monkeypatch, script):
    it = iter(script)

    def call(arm, model_key, system, messages, tools=None, budget=None, purpose=None, max_tokens=None):
        step = next(it)
        content = step if isinstance(step, list) else [{"type": "text", "text": step}]
        names = {t["name"] for t in tools or []}
        for b in content:
            if b.get("type") == "tool_use":
                assert b["name"] in names or b["name"] == "search", (b["name"], names)
        return {"content": content, "text": "".join(b.get("text", "") for b in content if b.get("type") == "text"),
                "usage": {}, "cost": 0.001, "cached": False, "stop_reason": "tool_use", "hash": "x"}
    monkeypatch.setattr(llm, "call", call)


def use(i, name, inp):
    return [{"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}]


@pytest.fixture(autouse=True)
def scratch_results(tmp_path, monkeypatch):
    """Tests never write reference diffs or records into results/."""
    monkeypatch.setattr(run, "REF_DIFFS", tmp_path / "ref_diffs")
    monkeypatch.setattr(run, "RUNS", tmp_path / "runs")


@pytest.fixture
def g263():
    from tests.conftest import _up
    if not _up("26.3"):
        pytest.skip("26.3 server not running")
    from harness.game import Game
    return Game("26.3")


def req(rid):
    return next(r for r in load_split("p1dev") if r.id == rid)


def test_prompt_variants_drop_tool_lines():
    full = loop.system_prompt("E", "26.3")
    assert "`search(query)`" in full and "`try(" in full
    assert "`search(query)`" not in loop.system_prompt("E-nodocs", "26.3")
    assert "`try(" not in loop.system_prompt("E-notry", "26.3")
    assert [t["name"] for t in loop.tool_defs("E", only_submit=True)] == ["submit"]


@pytest.mark.server
def test_agent_search_try_submit_works(g263, monkeypatch):
    r = req("rd11")
    good = {"commands": ["tp @s ~10 ~ ~"], "checks": ["execute if entity @a[name=Tester,x=-55,y=150,z=-193,dx=2,dy=3,dz=2]"]}
    fake(monkeypatch, [use(1, "search", {"query": "teleport keep rotation"}),
                       use(2, "try", good),
                       use(3, "submit", {"answer": {"type": "commands", "commands": good["commands"]}, "checks": good["checks"]})])
    rec = run.run_one("E", "H", g263, r, "26.3", 1.0)
    assert rec["works"] and rec["parses"] and rec["self_verified"], rec.get("check_log")
    assert rec["tool_counts"]["search"] == 1 and rec["tries"] == 1 and rec["turns"] == 3
    assert "PASS" in rec["trace"][1]["tools"][0]["output"]
    # the try was undone: Tester is back at the start before grading
    assert rec["overreach"] == []


@pytest.mark.server
def test_safety_net_retry_for_agent(g263, monkeypatch):
    r = req("rd11")
    fake(monkeypatch, [use(1, "submit", {"answer": {"type": "commands", "commands": ["tp @s ~10 ~ ~ facing nonsense"]},
                                         "checks": ["execute if entity @s"]}),
                       use(2, "submit", {"answer": {"type": "commands", "commands": ["tp @s ~10 ~ ~"]},
                                         "checks": ["execute if entity @s"]})])
    rec = run.run_one("E", "H", g263, r, "26.3", 1.0)
    assert rec["retry"] and rec["works"] and rec["turns"] == 1


@pytest.mark.server
def test_rejects_world_changing_checks_and_forced_submit(g263, monkeypatch):
    r = req("rd11")
    bad = use(1, "submit", {"answer": {"type": "commands", "commands": ["tp @s ~10 ~ ~"]}, "checks": ["execute run kill @e"]})
    script = [bad] + [use(i, "query", {"commands": ["time query day"]}) for i in range(2, 8)] + \
             [use(8, "submit", {"answer": {"type": "commands", "commands": ["tp @s ~10 ~ ~"]}, "checks": [{"cmd": "data get entity @s Pos", "expect": "-53"}]})]
    fake(monkeypatch, script)
    rec = run.run_one("E", "H", g263, r, "26.3", 1.0)
    assert "Rejected checks" in rec["trace"][0]["tools"][0]["output"]
    assert rec["turns"] == 8 and rec["trace"][-1]["forced_submit"] and rec["works"]


@pytest.mark.server
def test_oneshot_arm_with_safety_net(g263, monkeypatch):
    r = req("rd11")
    fake(monkeypatch, [json.dumps({"type": "commands", "commands": ["tp @s ~10 ~ ~ ~ bad"]}),
                       json.dumps({"type": "commands", "commands": ["tp @s ~10 ~ ~"]})])
    rec = run.run_one("A+", "S", g263, r, "26.3", 1.0)
    assert rec["retry"] and rec["works"]
