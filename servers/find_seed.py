"""Try seeds until `locate structure minecraft:mansion` succeeds from spawn on both versions.

Usage: .venv/bin/python servers/find_seed.py [seed ...]
Writes SEED to .env and config.yaml on success.
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import servers  # noqa: E402
from harness.config import ROOT, load_config, save_config  # noqa: E402

CANDIDATES = [int(s) for s in sys.argv[1:]] or [20261011, 42, 8675309, 123456789, 1337, 777, 31415926, 2718281828]


def set_env_seed(seed: int) -> None:
    p = ROOT / ".env"
    lines = [l for l in p.read_text().splitlines() if not l.startswith("SEED=")]
    lines.append(f"SEED={seed}")
    p.write_text("\n".join(lines) + "\n")


def main() -> None:
    cfg = load_config()
    for seed in CANDIDATES:
        servers.down()
        shutil.rmtree(ROOT / "servers/data", ignore_errors=True)
        rcons = servers.up(env={"SEED": str(seed)})
        results = {}
        for v, r in rcons.items():
            got = r.command("seed")
            out = r.command("locate structure minecraft:mansion")
            m = re.search(r"\(([\d,]+) blocks away\)", out)
            results[v] = (got, out, int(m.group(1).replace(",", "")) if m else None)
            print(seed, v, got, "|", out, flush=True)
        if all(d is not None for _, _, d in results.values()):
            set_env_seed(seed)
            cfg["seed"] = seed
            cfg["mansion"] = {v: o for v, (_, o, _) in results.items()}
            save_config(cfg)
            print("FOUND", seed)
            return
    print("no seed found")
    sys.exit(1)


if __name__ == "__main__":
    main()
