"""results/phase1/REVIEW.md: 30 Phase 1 requests chosen at random (seed 20261025) with reference and hidden check."""
import random

import yaml

from .config import ROOT
from .requests import load_split

OUT = ROOT / "results/phase1/REVIEW.md"


def write() -> None:
    reqs = load_split("p1test") + load_split("p1dev")
    pick = sorted(random.Random(20261025).sample(reqs, 30), key=lambda r: (r.split, r.id))
    L = ["# Phase 1 review sample", "",
         "30 requests drawn at random (seed 20261025) from the Phase 1 test and dev splits, each with its reference answer "
         "and hidden check. Every check passed the gate on 26.3 and 26.1.2 (fails on a reset world, passes after the reference). "
         "Mark anything wrong; nothing waits on this review.", ""]
    for r in pick:
        raw = {k: r.raw[k] for k in ("versions", "setup", "reference", "check", "expected_answer") if k in r.raw}
        L += [f"### {r.id} ({r.split[2:]}, {r.source}): {r.request}", "", "Status: ok", "", "```yaml",
              yaml.safe_dump(raw, sort_keys=False, allow_unicode=True, width=140).rstrip(), "```", ""]
    OUT.write_text("\n".join(L) + "\n")
    print(f"wrote {OUT} ({len(pick)} requests)")


if __name__ == "__main__":
    write()
