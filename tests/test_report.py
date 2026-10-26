"""Write-up claims must follow the measured differences."""
from harness.report import Rate, fmt, what_helped, wilson


def test_retry_gets_credit_not_catalog():
    s = what_helped({"A": 74, "B": 73, "C": 86, "D": 83})
    assert "command list for that version made no clear difference" in s
    assert "raised it by 13 points" in s
    assert "the gain came from the retry, not the command list" in s


def test_catalog_gets_credit_when_it_helps():
    s = what_helped({"A": 60, "B": 80, "C": 81, "D": None})
    assert "the gain came from the command list, not the retry" in s


def test_both_and_neither():
    assert "Both helped; the retry helped more" in what_helped({"A": 50, "B": 55, "C": 75})
    assert "Neither made a clear difference" in what_helped({"A": 50, "B": 51, "C": 49})
    assert "lowered it by 10 points" in what_helped({"A": 60, "B": 50, "C": 52})


def test_wilson_interval():
    lo, hi = wilson(92, 124)
    assert 65 < lo < 67 and 81 < hi < 82
    assert fmt(Rate(92, 124), 124) == "74% [66–81] (124)"
    assert wilson(0, 10)[0] == 0 and wilson(10, 10)[1] == 100


def test_mcnemar_and_decision():
    from agent.report import decide, mcnemar_exact, paired_bootstrap
    a = {str(i): i < 30 for i in range(50)}   # 60%
    b = {str(i): i < 10 for i in range(50)}   # 20%
    n10, n01, p = mcnemar_exact(a, b)
    assert (n10, n01) == (20, 0) and p < 1e-5
    pt, lo, hi = paired_bootstrap(a, b)
    assert pt == 40 and lo < 40 < hi
    def rec(arm, i, works, sv=True):
        return {"armname": arm, "id": str(i), "version": "26.3", "expected": "commands", "works": works,
                "answer_type": "commands", "self_verified": sv}
    recs = [rec("S/E", i, v) for i, v in a.items()] + [rec("S/D+", i, v) for i, v in b.items()]
    d = decide(recs)
    assert d["decision"] == "INCONCLUSIVE" and "precision" in d["why"]  # self-verified 50, 30 pass -> 60% precision
    recs = [rec("S/E", i, v, sv=v) for i, v in a.items()] + [rec("S/D+", i, v) for i, v in b.items()]
    assert decide(recs)["decision"] == "BUILD"
    recs = [rec("S/E", i, v) for i, v in b.items()] + [rec("S/D+", i, v) for i, v in b.items()]
    assert decide(recs)["decision"] == "STOP"
