import os
from pathlib import Path

import yaml
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def save_config(cfg: dict) -> None:
    tmp = ROOT / "config.yaml.tmp"  # atomic: other processes read config.yaml on every call
    tmp.write_text(yaml.safe_dump(cfg, sort_keys=False))
    os.replace(tmp, ROOT / "config.yaml")


def env(name: str) -> str | None:
    """Read a setting from the environment first, then .env."""
    if os.environ.get(name):
        return os.environ[name]
    return dotenv_values(ROOT / ".env").get(name)
