"""One-time world preparation after the servers first start (idempotent).

Builds the stone test platform, captures the gamerule baseline (vanilla except
natural mob spawning off), installs the harness check pack, then resets.
Usage: .venv/bin/python -m harness.setup_world [version ...]
"""
import sys

from .config import load_config
from .game import Game


def setup(version: str) -> None:
    g = Game(version)
    g.build_platform()
    if not g._defaults_path.exists():
        g.capture_baseline()
    g.install_check_pack()
    g.reset()
    probs = g.clean_state_problems()
    print(version, "clean" if not probs else probs)


if __name__ == "__main__":
    for v in sys.argv[1:] or list(load_config()["versions"]):
        setup(v)
