"""Tester as a Carpet fake player (Phase 1: Mineflayer has no 26.3 data).

A Carpet fake player is disconnected when it dies instead of respawning, and its saved data loses
the death location. The respawner thread notices Tester is gone, edits the saved player file the
way vanilla respawn would (LastDeathLocation set, back at the respawn point with full health,
no effects, XP gone unless keep_inventory), then spawns Tester again with `/player Tester spawn`.
"""
import math
import threading
import time
from pathlib import Path

from .rcon import Rcon

GAMEMODES = {0: "survival", 1: "creative", 2: "adventure", 3: "spectator"}


def online(rcon: Rcon) -> bool:
    out = rcon.command("list")
    return ": " in out and "Tester" in out.split(": ", 1)[1].replace(",", " ").split()


def player_file(world: Path) -> Path | None:
    files = sorted((world / "players/data").glob("*.dat")) if (world / "players/data").exists() else []
    files += sorted((world / "playerdata").glob("*.dat")) if (world / "playerdata").exists() else []
    return files[0] if files else None


def prepare_respawn(world: Path, default_spot: list, keep_inventory: bool) -> dict:
    """Rewrite the saved file after a death; return where and how to spawn."""
    import nbtlib
    f = player_file(world)
    spot = {"pos": [default_spot[0] + 0.5, default_spot[1], default_spot[2] + 0.5], "dim": "minecraft:overworld",
            "yaw": 0.0, "pitch": 0.0, "mode": "survival"}
    if f is None:
        return spot
    d = nbtlib.load(f)
    pos = [float(x) for x in d["Pos"]]
    dim = str(d.get("Dimension", "minecraft:overworld"))
    d["LastDeathLocation"] = nbtlib.Compound({
        "pos": nbtlib.IntArray([math.floor(pos[0]), math.floor(pos[1]), math.floor(pos[2])]),
        "dimension": nbtlib.String(dim)})
    rs = d.get("respawn")
    if rs is not None and "pos" in rs:
        p = [int(x) for x in rs["pos"]]
        spot.update(pos=[p[0] + 0.5, p[1], p[2] + 0.5], dim=str(rs.get("dimension", "minecraft:overworld")),
                    yaw=float(rs.get("yaw", 0.0)), pitch=float(rs.get("pitch", 0.0)))
    spot["mode"] = GAMEMODES.get(int(d.get("playerGameType", 0)), "survival")
    d["Health"] = nbtlib.Float(20.0)
    d["foodLevel"] = nbtlib.Int(20)
    d["foodSaturationLevel"] = nbtlib.Float(5.0)
    d["fall_distance"] = nbtlib.Double(0.0)
    d["Fire"] = nbtlib.Short(-20)
    d["DeathTime"] = nbtlib.Short(0)
    d["Motion"] = nbtlib.List[nbtlib.Double]([0.0, 0.0, 0.0])
    for k in ("active_effects", "ActiveEffects"):
        d.pop(k, None)
    if not keep_inventory:
        d["XpLevel"], d["XpTotal"], d["XpP"] = nbtlib.Int(0), nbtlib.Int(0), nbtlib.Float(0.0)
    d.save(f)
    return spot


def spawn_command(spot: dict) -> str:
    x, y, z = spot["pos"]
    return (f"player Tester spawn at {x} {y} {z} facing {spot['yaw']} {spot['pitch']} "
            f"in {spot['dim']} in {spot['mode']}")


class Respawner(threading.Thread):
    """One per Carpet server per process. Polls `list`; respawns Tester within about half a second."""

    def __init__(self, rcon: Rcon, world: Path, default_spot: list, keep_inventory_rule: str):
        super().__init__(daemon=True, name=f"respawner-{world}")
        self.rcon, self.world, self.spot, self.rule = rcon, world, default_spot, keep_inventory_rule
        self.respawns = 0
        self._paused = threading.Event()

    def ensure(self) -> None:
        if online(self.rcon):
            return
        time.sleep(0.3)  # let the server finish writing the player file
        keep = "true" in self.rcon.command(f"gamerule {self.rule}")
        spot = prepare_respawn(self.world, self.spot, keep)
        self.rcon.command(spawn_command(spot))
        for _ in range(20):
            if online(self.rcon):
                break
            time.sleep(0.1)
        self.respawns += 1

    def run(self) -> None:
        while True:
            try:
                if not self._paused.is_set():
                    self.ensure()
            except Exception:  # server restarting etc.; keep polling
                time.sleep(2)
            time.sleep(0.25)
