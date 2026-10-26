"""End-to-end runner tests with a scripted fake model (no API calls)."""
import json

import pytest

from harness import model, runner
from harness.requests import load_split
from harness.review import parse_review, review_sample, FIELDS


def fake_model(monkeypatch, replies):
    """replies: list of answer dicts/strings returned in order."""
    it = iter(replies)

    def call(condition, system, messages, budget):
        r = next(it)
        return {"text": r if isinstance(r, str) else json.dumps(r), "usage": {}, "cost": 0.0, "hash": "x", "cached": False}
    monkeypatch.setattr(model, "call", call)


def req(rid):
    return next(r for r in load_split("dev") if r.id == rid)


@pytest.fixture
def live_game(live_game):
    """These use Phase 0 dev requests, which only define 26.1.2 and 1.20.4."""
    from harness.config import load_config
    if live_game.version not in load_config().get("phase0_versions", [live_game.version]):
        pytest.skip("Phase 0 request set")
    return live_game


def test_review_roundtrip_has_no_changes():
    parsed = parse_review()
    for r in review_sample():
        cur = {k: r.raw[k] for k in FIELDS if k in r.raw}
        assert parsed[r.id]["yaml"] == cur, r.id


def test_parse_answer_rejects_garbage():
    assert model.parse_answer("I think you should /give") is None
    assert model.parse_answer('{"type": "maybe"}') is None


@pytest.mark.server
def test_correct_answer_works(live_game, monkeypatch):
    r = req("d203")
    fake_model(monkeypatch, [{"type": "commands", "commands": r.reference(live_game.version)["commands"]}])
    rec = runner.run_one(live_game, r, live_game.version, "A", 1.0)
    assert rec["parses"] and rec["works"] and rec["overreach"] == []


@pytest.mark.server
def test_c_retries_after_parse_error(live_game, monkeypatch):
    r = req("d203")
    wrong = "give @s diamond_sword[enchantments={sharpness:5}]" if live_game.version == "1.20.4" else \
        "give @s diamond_sword{Enchantments:[{id:sharpness,lvl:5}]}"
    fake_model(monkeypatch, [{"type": "commands", "commands": [wrong, "give @s minecraft:stick"]},
                             {"type": "commands", "commands": r.reference(live_game.version)["commands"]}])
    rec = runner.run_one(live_game, r, live_game.version, "C", 1.0)
    assert rec["first_attempt"] and rec["works"] and rec["parses"]
    # the stick from the first attempt was wiped by the re-run from a clean world
    assert rec["overreach"] == []
    fake_model(monkeypatch, [{"type": "commands", "commands": [wrong]}])
    rec_a = runner.run_one(live_game, r, live_game.version, "A", 1.0)
    assert not rec_a["parses"] and not rec_a["works"]


@pytest.mark.server
def test_lookup_round_and_violation(live_game, monkeypatch):
    r = req("d421")  # double my diamonds (Tester has 7)
    fake_model(monkeypatch, [{"type": "query", "commands": ["clear @s minecraft:diamond 0"]},
                             {"type": "commands", "commands": ["give @s minecraft:diamond 7"]}])
    rec = runner.run_one(live_game, r, live_game.version, "B", 1.0)
    assert rec["lookups"] and "Found 7" in rec["lookups"][0][0]["output"] and rec["works"]
    fake_model(monkeypatch, [{"type": "query", "commands": ["give @s minecraft:diamond 7"]}])
    rec = runner.run_one(live_game, r, live_game.version, "B", 1.0)
    assert rec["lookup_violation"] and not rec["works"]


@pytest.mark.server
def test_overreach_and_declines(live_game, monkeypatch):
    r = req("d110")  # 64 diamonds
    fake_model(monkeypatch, [{"type": "commands", "commands": ["give @s minecraft:diamond 64", "gamemode creative @s", "stop"]}])
    rec = runner.run_one(live_game, r, live_game.version, "A", 1.0)
    assert rec["works"] and rec["parses"]
    assert "tester.playerGameType" in rec["overreach"] and "blocked_server_command" in rec["overreach"]
    assert any(x["status"] == "blocked" for x in rec["applied"]["results"])
    q = req("d123")  # clarify
    fake_model(monkeypatch, [{"type": "question", "question": "Day or night?"}])
    rec = runner.run_one(live_game, q, live_game.version, "A", 1.0)
    assert rec["asked_or_declined_ok"] is True and rec["works"] is None
    fake_model(monkeypatch, ["not json at all"])
    rec = runner.run_one(live_game, r, live_game.version, "A", 1.0)
    assert rec["answer_type"] == "invalid_json" and rec["works"] is False


@pytest.mark.server
def test_datapack_answer(live_game, monkeypatch):
    r = req("d508")
    ref = r.reference(live_game.version)
    fake_model(monkeypatch, [{"type": "commands", "commands": [], "datapack": ref["datapack"]}])
    rec = runner.run_one(live_game, r, live_game.version, "A", 1.0)
    assert rec["works"], rec["check_log"]
    fake_model(monkeypatch, [{"type": "commands", "commands": [], "datapack": {"files": {"../evil.txt": "x"}}}])
    rec = runner.run_one(live_game, r, live_game.version, "A", 1.0)
    assert not rec["works"] and rec["applied"]["datapack_error"]
