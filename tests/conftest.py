import pytest

from harness.config import load_config
from harness.rcon import RconError, client_for

import os

# TEST_VERSIONS=26.3 limits live tests to some servers (e.g. while another run uses the others)
VERSIONS = os.environ.get("TEST_VERSIONS", "").split(",") if os.environ.get("TEST_VERSIONS") else list(load_config()["versions"])


def _up(v):
    try:
        client_for(v, timeout=3).command("list", retries=1)
        return True
    except (RconError, OSError):
        return False


@pytest.fixture(params=VERSIONS)
def version(request):
    return request.param


@pytest.fixture
def live_game(version):
    if not _up(version):
        pytest.skip(f"server {version} not running")
    from harness.game import Game
    return Game(version)
