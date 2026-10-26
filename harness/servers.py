"""Start/stop the docker servers and wait for RCON."""
import subprocess
import time

from .config import ROOT, load_config
from .rcon import Rcon, RconError, client_for

COMPOSE = ["docker", "compose", "-f", str(ROOT / "servers/docker-compose.yml"), "--env-file", str(ROOT / ".env")]


def compose(*args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    import os
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(COMPOSE + list(args), check=check, capture_output=True, text=True, env=e)


def wait_for_rcon(version: str, timeout: float = 600) -> Rcon:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client_for(version)
        try:
            r.connect()
            r.command("list")
            return r
        except (OSError, RconError, ConnectionError):
            r.close()
            time.sleep(3)
    raise TimeoutError(f"RCON for {version} not ready after {timeout}s")


def services(versions=None) -> list[str]:
    cfg = load_config()
    vs = versions or list(cfg["versions"])
    return [cfg["versions"][v]["service"] for v in vs]


def up(versions=None, env: dict | None = None) -> dict[str, Rcon]:
    compose("up", "-d", *services(versions), env=env)
    vs = versions or list(load_config()["versions"])
    return {v: wait_for_rcon(v) for v in vs}


def down() -> None:
    compose("down", check=False)
