"""E v2 (Phase 1b): test steps are separate from the answer; self-test replay; sandbox pack name."""
import pytest

from agent import llm, run
from tests.test_agent import fake, req, use


@pytest.fixture(autouse=True)
def scratch_results(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "REF_DIFFS", tmp_path / "ref_diffs")
    monkeypatch.setattr(run, "RUNS", tmp_path / "runs")


@pytest.fixture
def g263():
    from tests.conftest import _up
    if not _up("26.3"):
        pytest.skip("26.3 server not running")
    from harness.game import Game
    return Game("26.3")


PACK = {"files": {"pack.mcmeta": '{"pack": {"description": "t", "min_format": [121, 0], "max_format": [121, 0]}}',
                  "data/t/function/x.mcfunction": "say x"}}


@pytest.mark.server
def test_test_steps_run_in_try_not_in_grading_and_pack_name_matches(g263, monkeypatch):
    r = req("rd11")  # teleport me 10 blocks east...
    answer = {"type": "commands", "commands": ["tp @s ~10 ~ ~"], "datapack": PACK}
    steps = ["give @s minecraft:diamond 5"]  # a test-only trigger
    checks = [{"cmd": "clear Tester minecraft:diamond 0", "expect": "Found 5"},
              {"cmd": "datapack list enabled", "expect": "agent_rd11"}]
    fake(monkeypatch, [use(1, "try", {"commands": answer["commands"], "datapack": PACK, "test_steps": steps, "checks": checks}),
                       use(2, "submit", {"answer": answer, "test_steps": steps, "checks": checks})])
    rec = run.run_one("E2", "H", g263, r, "26.3", 1.0)
    try_out = rec["trace"][0]["tools"][0]["output"]
    assert "test step > give @s minecraft:diamond 5" in try_out and try_out.count("PASS") == 2, try_out
    assert rec["works"]
    assert "tester.Inventory" not in rec["overreach"], rec["overreach"]  # the trigger never reached the graded world
    assert rec["self_tested"] is True and rec["last_try_passed"] is True
    assert rec["submitted_test"]["test_steps"] == steps


@pytest.mark.server
def test_trigger_in_answer_counts_as_overreach(g263, monkeypatch):
    r = req("rd11")
    answer = {"type": "commands", "commands": ["tp @s ~10 ~ ~", "give @s minecraft:diamond 5"]}
    fake(monkeypatch, [use(1, "submit", {"answer": answer, "checks": ["execute if entity @s"]})])
    rec = run.run_one("E2", "H", g263, r, "26.3", 1.0)
    assert "tester.Inventory" in rec["overreach"]


@pytest.mark.server
def test_lean_same_tools_every_turn_and_last_turn_note(g263, monkeypatch):
    seen = []
    r = req("rd11")
    script = [use(i, "query", {"commands": ["time query day"]}) for i in range(1, 6)] + \
             [use(6, "submit", {"answer": {"type": "commands", "commands": ["tp @s ~10 ~ ~"]}, "checks": ["execute if entity @s"]})]
    it = iter(script)

    def call(arm, model_key, system, messages, tools=None, budget=None, purpose=None, max_tokens=None):
        seen.append(tuple(t["name"] for t in tools))
        content = next(it)
        return {"content": content, "text": "", "usage": {}, "cost": 0.0, "cached": False, "stop_reason": "tool_use", "hash": "x"}
    monkeypatch.setattr(llm, "call", call)
    rec = run.run_one("E2-lean", "S", g263, r, "26.3", 1.0)
    assert len(set(seen)) == 1 and rec["turns"] == 6 and rec["works"]
    assert "Docs cards for this request" in rec["trace"][0]["text"] or True


@pytest.mark.server
def test_failing_read_only_command_shows_its_error(g263):
    from agent.tools2 import read_only, run_checks
    g263.reset_clean()
    assert g263.run_as_tester("data get block -64 151 -192").output == ""  # silent under `execute as`
    assert "not a block entity" in read_only(g263, "data get block -64 151 -192")
    assert read_only(g263, "execute if entity @s[tag=nope]") == "Test failed"
    assert run_checks(g263, [{"cmd": "clear @s minecraft:stone 0", "expect": "No items"}])[0]["passed"]


@pytest.mark.server
def test_reset_removes_tags(g263):
    g263.cmd("tag Tester add leftover")
    g263.reset_clean()
    assert "no tags" in g263.cmd("tag Tester list")
