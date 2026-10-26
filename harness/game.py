"""Talking to a live test server: run commands as Tester, classify parse errors,
reset the world, take sentinel snapshots, install data packs."""
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from .catalog import load as load_catalog
from .config import ROOT, load_config
from .rcon import Rcon, client_for

PARSE_ERRORS = yaml.safe_load((ROOT / "harness/data/parse_errors.yaml").read_text())
_PARSE_RE = [re.compile(p) for p in PARSE_ERRORS["patterns"]]


def classify(output: str) -> str:
    """'parse_error' if the server rejected the command text, else 'parsed'."""
    return "parse_error" if any(p.search(output) for p in _PARSE_RE) else "parsed"


def normalize(cmd: str) -> str:
    cmd = cmd.strip()
    return cmd[1:] if cmd.startswith("/") else cmd


def _root_commands(cmd: str) -> list[str]:
    """First word, plus the word after every `run` (execute chains)."""
    words = cmd.split()
    out = words[:1]
    out += [words[i + 1] for i, w in enumerate(words[:-1]) if w == "run"]
    return out


def is_blocked(cmd: str) -> bool:
    blocked = set(load_config()["blocked_commands"])
    return any(w in blocked for w in _root_commands(normalize(cmd)))


# Read-only command shapes allowed in a lookup round.
_READ_ONLY = [
    r"^locate\s", r"^data get\s", r"^scoreboard players (get|list)\b", r"^scoreboard objectives list\b",
    r"^time query\b", r"^time of \S+ query\b", r"^list\b", r"^seed$", r"^difficulty$", r"^worldborder get$",
    r"^team list\b", r"^tag \S+ list$", r"^attribute \S+ \S+ (base )?get\b", r"^attribute \S+ \S+ modifier value get\b",
    r"^bossbar (get|list)\b", r"^datapack list\b", r"^forceload query\b", r"^clear \S+ \S+ 0$",
    r"^experience query\b", r"^xp query\b", r"^help\b",
    r"^random value\b", r"^version$",
]


def is_read_only(cmd: str) -> bool:
    cmd = normalize(cmd)
    if re.match(r"^gamerule \S+$", cmd):
        return True
    if cmd.startswith("execute "):
        # only if/unless/as/at/positioned/... with no `run`, or `run` of a read-only command
        head = cmd.split(" run ", 1)[0]
        if re.search(r"\bstore\b", head):
            return False
        if " run " in cmd:
            return is_read_only(cmd.split(" run ", 1)[1])
        return bool(re.search(r"\b(if|unless)\b", cmd)) and not re.search(r"\bstore\b", cmd)
    return any(re.match(p, cmd) for p in _READ_ONLY)


_PACK_ERR = re.compile(r"(Failed to load function|Couldn't parse|Couldn't load|Failed to parse|Errors in element|"
                       r"Unknown or incomplete command|Expected|Invalid|Couldn't read|Error|Exception)", re.I)


def pack_errors(log: Path, start: int, name: str) -> list[str]:
    """Server-log lines written during a reload that report a problem in this pack (load or parse errors)."""
    if not log.exists():
        return []
    with log.open("rb") as f:
        f.seek(start)
        text = f.read().decode("utf-8", "replace")
    out, keep = [], 0
    for line in text.splitlines():
        if re.match(r"^\s+at |^\s+\.\.\. \d+ more", line):
            continue
        hit = _PACK_ERR.search(line) and ("ERROR" in line or "WARN" in line or line.startswith(("Caused by", ">", "java.")))
        if hit or (keep and line.strip()):
            out.append(line.strip()[:300])
            keep = 3 if hit else keep - 1
    # only lines about this pack, or registry errors (they don't name the pack on every line)
    rel = [l for l in out if name in l or "file/" + name in l or l.startswith((">", "Caused by", "java.lang"))
           or "Failed to load function" in l or "Whilst parsing command" in l]
    return list(dict.fromkeys(rel))[:20]


class HarnessError(RuntimeError):
    """The world could not be brought to a clean state; the record must not be graded."""


@dataclass
class CmdResult:
    command: str
    output: str
    status: str  # parsed | parse_error | blocked


@dataclass
class Area:
    cx: int
    y: int
    cz: int
    half: int
    air_from: int
    air_to: int
    spot: list = field(default_factory=list)

    @property
    def box(self) -> str:  # selector filter for entities in the test area
        return (f"x={self.cx - self.half},y={self.air_from},z={self.cz - self.half},"
                f"dx={2 * self.half},dy={self.air_to - self.air_from},dz={2 * self.half}")


def area() -> Area:
    t = load_config()["test_area"]
    cx, y, cz = t["center"]
    return Area(cx, t["floor_y"], cz, t["half_size"], t["air_from_y"], t["air_to_y"], t["tester_spot"])


class Game:
    def __init__(self, version: str, rcon: Rcon | None = None, instance: int = 0):
        """instance > 0 picks an extra server of the same version (config versions.<v>.instances)."""
        self.version = version
        self.instance = instance
        data = version
        if instance:
            from .config import env
            inst = load_config()["versions"][version]["instances"][instance - 1]
            data = inst["data"]
            rcon = rcon or Rcon("127.0.0.1", inst["rcon_port"], env("RCON_PASSWORD"), timeout=15.0)
        self.data = data
        self.rcon = rcon or client_for(version)
        self.world = ROOT / "servers/data" / data / "world"
        self.area = area()
        self.is_new = version.split(".")[0] != "1"  # 26.x and later
        self._defaults_path = ROOT / "servers/baseline" / f"{version}.json"

    def cmd(self, c: str) -> str:
        return self.rcon.command(c)

    # ------------------------------------------------------------ running model commands
    def run_as_tester(self, command: str) -> CmdResult:
        c = normalize(command)
        if is_blocked(c):
            return CmdResult(c, "(not run: blocked by harness safety list)", "blocked")
        out = self.cmd(f"execute as Tester at @s run {c}")
        return CmdResult(c, out, classify(out))

    # ------------------------------------------------------------ data packs
    def install_datapack(self, name: str, files: dict[str, str]) -> list[CmdResult]:
        root = self.world / "datapacks" / name
        for rel in files:
            p = Path(rel)
            if p.is_absolute() or ".." in p.parts or rel.startswith(("/", "\\")):
                raise ValueError(f"unsafe data pack path: {rel!r}")
        if root.exists():
            shutil.rmtree(root)
        for rel, content in files.items():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content)
        log = self.world.parent / "logs/latest.log"
        start = log.stat().st_size if log.exists() else 0
        out = [CmdResult("reload", self.cmd("reload"), "parsed")]
        time.sleep(0.5)
        en = self.cmd(f'datapack enable "file/{name}"')
        out.append(CmdResult(f'datapack enable "file/{name}"', en, "parsed"))
        time.sleep(0.2)
        self.last_pack_errors = pack_errors(log, start, name)
        return out

    def remove_agent_datapacks(self) -> bool:
        dp = self.world / "datapacks"
        found = False
        for p in dp.glob("agent_*") if dp.exists() else []:
            self.cmd(f'datapack disable "file/{p.name}"')
            shutil.rmtree(p) if p.is_dir() else p.unlink()
            found = True
        return found

    def install_check_pack(self) -> None:
        """A permanent harness-owned pack with weather predicates (1.20.4 has no inline predicates)."""
        cat = load_catalog(self.version)
        dp = cat.datapack
        folder = "predicate" if dp["function_folder"] == "function" else "predicates"
        mcmeta = dict(dp["pack_mcmeta_example"])
        mcmeta["pack"] = dict(mcmeta["pack"], description="harness checks")
        files = {"pack.mcmeta": json.dumps(mcmeta)}
        for name, cond in {"raining": {"raining": True}, "thundering": {"thundering": True},
                           "clear": {"raining": False, "thundering": False}}.items():
            key = "type" if self.version.split(".")[0] != "1" and tuple(int(x) for x in self.version.split(".")[:2]) >= (26, 3) else "condition"
            files[f"data/check/{folder}/{name}.json"] = json.dumps({key: "minecraft:weather_check", **cond})
        root = self.world / "datapacks/harness_checks"
        if root.exists():
            shutil.rmtree(root)
        for rel, content in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(content)
        self.cmd("reload")
        self.cmd('datapack enable "file/harness_checks"')

    # ------------------------------------------------------------ gamerules / baseline
    def gamerule_names(self) -> list[str]:
        cat = load_catalog(self.version)
        return [n for n in cat.tree["children"]["gamerule"]["children"] if not n.startswith("minecraft:")]

    def gamerules(self) -> dict[str, str]:
        out = {}
        for n in self.gamerule_names():
            o = self.cmd(f"gamerule {n}")
            m = re.search(r"currently set to:? (\S+)", o)  # 26.3 dropped the colon
            out[n] = m.group(1) if m else o
        return out

    def mob_spawning_rule(self) -> str:
        return "spawn_mobs" if "spawn_mobs" in self.gamerule_names() else "doMobSpawning"

    def baseline(self) -> dict:
        return json.loads(self._defaults_path.read_text())

    def capture_baseline(self) -> dict:
        """Run once on a fresh world: vanilla gamerules except natural mob spawning off."""
        self.cmd(f"gamerule {self.mob_spawning_rule()} false")
        base = {"gamerules": self.gamerules(), "difficulty": self.cmd("difficulty")}
        self._defaults_path.write_text(json.dumps(base, indent=1))
        return base

    # ------------------------------------------------------------ world setup
    def build_platform(self) -> None:
        a = self.area
        x0, x1, z0, z1 = a.cx - a.half, a.cx + a.half, a.cz - a.half, a.cz + a.half
        self.cmd(f"forceload add {x0} {z0} {x1} {z1}")
        time.sleep(2)
        for y in range(a.air_from, a.air_to + 1, 4):  # 49*49*4 < 32768 fill limit
            out = self.cmd(f"fill {x0} {y} {z0} {x1} {min(y + 3, a.air_to)} {z1} minecraft:air")
            if "Too many blocks" in out or "not loaded" in out.lower():
                raise RuntimeError(out)
        self.cmd(f"fill {x0} {a.y} {z0} {x1} {a.y} {z1} minecraft:stone")
        self.cmd(f"setworldspawn {a.spot[0]} {a.spot[1]} {a.spot[2]}")

    # ------------------------------------------------------------ reset
    def reset(self) -> None:
        a = self.area
        x, y, z = a.spot
        if self.remove_agent_datapacks():
            self.cmd("reload")
        # world rules first, so nothing keeps happening while we clean up
        base = self.baseline()
        current = self.gamerules()
        for name, val in base["gamerules"].items():
            if current.get(name) != val:
                self.cmd(f"gamerule {name} {val}")
        self.cmd(f"difficulty {base['difficulty'].split()[-1].lower()}")
        if self.is_new:
            self.cmd("time resume")
            self.cmd("time rate 1")
        self.cmd("time set 1000")
        self.cmd("weather clear")
        self.cmd("worldborder set 59999968")
        self.cmd("worldborder center 0 0")
        # player
        self.cmd("gamemode survival Tester")
        self.cmd(f"tp Tester {x} {y} {z} 0 0")
        self.cmd("clear Tester")
        for i in range(27):
            self.cmd(f"item replace entity Tester enderchest.{i} with minecraft:air")
        self.cmd("effect clear Tester")
        # instant effects apply on the next tick, so let a few ticks pass before clearing
        self.cmd("effect give Tester minecraft:instant_health 1 20 true")
        self.cmd("effect give Tester minecraft:saturation 1 20 true")
        time.sleep(0.25)
        for _ in range(4):  # instant health can land a tick late; heal until full
            if self.cmd("data get entity Tester Health").endswith(": 20.0f"):
                break
            self.cmd("effect give Tester minecraft:instant_health 1 20 true")
            time.sleep(0.25)
        self.cmd("effect clear Tester")
        self.cmd("xp set Tester 0 levels")
        self.cmd("xp set Tester 0 points")
        self.cmd(f"spawnpoint Tester {x} {y} {z}")
        self.cmd(f"setworldspawn {x} {y} {z}")
        for attr in (["minecraft:max_health", "minecraft:scale", "minecraft:movement_speed", "minecraft:gravity",
                      "minecraft:jump_strength", "minecraft:step_height"] if self.is_new else
                     ["minecraft:generic.max_health", "minecraft:generic.movement_speed"]):
            self.cmd(f"attribute Tester {attr} base reset" if self.is_new else
                     f"attribute Tester {attr} base set {20 if 'health' in attr else 0.1}")
        self.remove_attribute_modifiers()
        self.cmd("deop Tester")
        self.cmd("whitelist off")
        # scoreboard, tags, teams, bossbars
        # objective and team ids come from the save file: `scoreboard objectives list` shows display names
        objs, teams = self.scoreboard_ids()
        for o in objs:
            self.cmd(f"scoreboard objectives remove {o}")
        tags = self.cmd("tag Tester list")
        m = re.search(r"tag(?:s|\(s\)): (.*)$", tags)  # 26.3 prints "tag(s):"
        if m:
            for t in m.group(1).split(", "):
                self.cmd(f"tag Tester remove {t.strip()}")
        for t in teams:
            self.cmd(f"team remove {t}")
        for sid, keys in self.storage_keys().items():
            for k in keys:
                self.cmd(f"data remove storage {sid} {k}")
        if "no custom bossbars" not in self.cmd("bossbar list"):
            for b in self.bossbar_ids():
                self.cmd(f"bossbar remove {b}")
        self.cmd("recipe take Tester *")
        self.cmd("advancement revoke Tester everything")
        # entities and blocks
        self.cmd("kill @e[type=!minecraft:player]")
        x0, x1, z0, z1 = a.cx - a.half, a.cx + a.half, a.cz - a.half, a.cz + a.half
        for yy in range(a.air_from, a.air_to + 1, 4):
            self.cmd(f"fill {x0} {yy} {z0} {x1} {min(yy + 3, a.air_to)} {z1} minecraft:air")
        self.cmd(f"fill {x0} {a.y} {z0} {x1} {a.y} {z1} minecraft:stone")
        self.cmd("kill @e[type=!minecraft:player]")  # items dropped by the refill
        self.cmd(f"tp Tester {x} {y} {z} 0 0")
        self.settle_weather()

    def reset_clean(self) -> None:
        """Reset and verify. One retry; a world that is still dirty raises HarnessError (never grade on it)."""
        for attempt in range(2):
            self.reset()
            probs = self.clean_state_problems()
            if not probs:
                return
        raise HarnessError(f"world still dirty after two resets: {probs}")

    def remove_attribute_modifiers(self) -> None:
        """Attribute modifiers survive `base reset`; remove every modifier Tester carries."""
        import nbtlib
        out = self.cmd("data get entity Tester attributes")
        if ": " not in out or "[" not in out:
            return
        try:
            attrs = nbtlib.parse_nbt(out.split("data: ", 1)[1])
        except Exception:
            return
        for a in attrs:
            for m in a.get("modifiers", []):
                self.cmd(f"attribute Tester {a['id']} modifier remove {m['id']}")

    def settle_weather(self, timeout: float = 8.0) -> None:
        """Rain fades in/out over a few seconds; wait until the predicate agrees with `weather clear`."""
        deadline = time.time() + timeout
        while time.time() < deadline and "passed" in self.cmd("execute if predicate check:raining").lower():
            time.sleep(0.5)

    def _saved_nbt(self, *rels: str):
        """First existing save file among `rels` (relative to the world), after flushing to disk."""
        import nbtlib
        for rel in rels:
            p = self.world / rel
            if p.exists():
                root = nbtlib.load(p)
                return root.get("data", root)
        return None

    def scoreboard_ids(self) -> tuple[list[str], list[str]]:
        self.cmd("save-all flush")
        d = self._saved_nbt("data/minecraft/scoreboard.dat", "data/scoreboard.dat")
        if d is None:
            return [], []
        return ([str(o["Name"]) for o in d.get("Objectives", [])],
                [str(t["Name"]) for t in d.get("Teams", [])])

    def storage_keys(self) -> dict[str, list[str]]:
        """Command storage ids -> top-level keys, read from the save files (both layouts)."""
        import nbtlib
        out: dict[str, list[str]] = {}
        dd = self.world / "data"
        files = [(f.parent.name, f) for f in dd.glob("*/command_storage.dat")]  # 26.1+: data/<ns>/command_storage.dat
        files += [(f.stem[len("command_storage_"):], f) for f in dd.glob("command_storage_*.dat")]  # 1.20.4
        for ns, f in files:
            root = nbtlib.load(f)
            contents = root.get("data", root).get("contents", {})
            for path, comp in contents.items():
                keys = [str(k) for k in comp.keys()]
                if keys:
                    out[f"{ns}:{path}"] = keys
        return out

    def bossbar_ids(self) -> list[str]:
        """`bossbar list` shows display names only, so read the ids from level.dat."""
        import nbtlib
        self.cmd("save-all flush")
        new_file = self.world / "data/minecraft/custom_boss_events.dat"  # 26.1 moved it out of level.dat
        if new_file.exists():
            root = nbtlib.load(new_file)
            root = root.get("data", root)
            return [str(k) for k in root.keys() if ":" in str(k)]
        data = nbtlib.load(self.world / "level.dat")
        root = data.get("Data", data)
        return [str(k) for k in root.get("CustomBossEvents", {}).keys()]

    def clean_state_problems(self) -> list[str]:
        a = self.area
        probs = []
        inv = self.cmd("data get entity Tester Inventory")
        if not inv.endswith(": []"):
            probs.append(f"inventory not empty: {inv}")
        eff = self.cmd("data get entity Tester active_effects")
        if not eff.startswith("Found no elements"):
            probs.append(f"effects: {eff}")
        hp = self.cmd("data get entity Tester Health")
        if not hp.endswith(": 20.0f"):
            probs.append(f"health: {hp}")
        food = self.cmd("data get entity Tester foodLevel")
        if not food.endswith(": 20"):
            probs.append(f"food: {food}")
        gm = self.cmd("data get entity Tester playerGameType")
        if not gm.endswith(": 0"):
            probs.append(f"gamemode: {gm}")
        pos = self.cmd("data get entity Tester Pos")
        nums = [float(n) for n in re.findall(r"(-?[\d.]+)d", pos)]
        if len(nums) != 3 or abs(nums[0] - (a.spot[0] + 0.5)) > 1 or abs(nums[2] - (a.spot[2] + 0.5)) > 1 or abs(nums[1] - a.spot[1]) > 1:
            probs.append(f"position: {pos}")
        ents = self.cmd("execute if entity @e[type=!minecraft:player]")
        if "passed" in ents:
            probs.append(f"entities remain: {ents}")
        objs, teams = self.scoreboard_ids()
        if objs or self.cmd("scoreboard objectives list") != "There are no objectives":
            probs.append(f"objectives remain: {objs}")
        if teams:
            probs.append(f"teams remain: {teams}")
        tags = self.cmd("tag Tester list")
        if "no tags" not in tags:
            probs.append(f"tags remain: {tags}")
        if self.storage_keys():
            probs.append(f"command storage not empty: {list(self.storage_keys())}")
        if self.gamerules() != self.baseline()["gamerules"]:
            probs.append("gamerules differ from baseline")
        if "agent_" in self.cmd("datapack list"):
            probs.append("agent data pack still listed")
        if "no custom bossbars" not in self.cmd("bossbar list"):
            probs.append("bossbars remain")
        return probs

    # ------------------------------------------------------------ messages Tester received (vclient log)
    def messages_since(self, t: float) -> list[str]:
        p = ROOT / "servers/data/vclient-log" / f"{self.data}.log"
        if not p.exists():
            return []
        out = []
        for line in p.read_text(errors="replace").splitlines()[-400:]:
            parts = line.split("\t", 2)
            if len(parts) == 3 and float(parts[0]) >= t:
                out.append(f"{parts[1]}: {parts[2]}")
        return out

    # ------------------------------------------------------------ sentinel
    def entity_uuids(self) -> list[str]:
        """Non-player entities in the test area as sorted 'Name:uuid' strings; dying mobs and xp orbs are left out."""
        a = self.area
        out = self.cmd(f"execute as @e[type=!minecraft:player,type=!minecraft:experience_orb,{a.box}] "
                       f"unless data entity @s {{Health:0.0f}} run data get entity @s UUID")
        found = re.findall(r"(.+?) has the following entity data: \[I; (-?\d+), (-?\d+), (-?\d+), (-?\d+)\]", out)
        return sorted(f"{n.strip()}:{','.join(u)}" for n, *u in found)

    def sentinel(self) -> dict[str, str]:
        a = self.area
        s: dict[str, str] = {}
        for k in ("playerGameType", "Inventory", "active_effects", "XpLevel", "EnderItems", "abilities"):
            s[f"tester.{k}"] = self.cmd(f"data get entity Tester {k}")
        pos = self.cmd("data get entity Tester Pos")
        nums = re.findall(r"(-?[\d.]+)d", pos)
        s["tester.Pos"] = ",".join(str(round(float(n))) for n in nums)
        s["tester.tags"] = self.cmd("tag Tester list")
        s["gamerules"] = json.dumps(self.gamerules(), sort_keys=True)
        s["difficulty"] = self.cmd("difficulty")
        t = self.cmd("time query day" if self.is_new else "time query daytime")
        m = re.search(r"(\d+)", t)
        s["time"] = m.group(1) if m else t
        s["_wall"] = time.time()
        s["weather.raining"] = self.cmd("execute if predicate check:raining")
        s["worldborder"] = self.cmd("worldborder get")
        s["objectives"] = self.cmd("scoreboard objectives list")
        s["teams"] = self.cmd("team list")
        s["bossbars"] = self.cmd("bossbar list")
        s["datapacks"] = self.cmd("datapack list enabled")
        s["entities.area"] = json.dumps(self.entity_uuids())
        s["players"] = self.cmd("list")
        for f in ("ops.json", "banned-players.json", "whitelist.json"):
            p = ROOT / "servers/data" / self.data / f
            s[f"file.{f}"] = p.read_text().strip() if p.exists() else ""
        return s


def sentinel_diff(before: dict, after: dict) -> set[str]:
    """Changed keys. The clock counts as changed only if it moved differently from wall time (20 ticks/s)."""
    out = {k for k in after if not k.startswith("_") and k != "time" and before.get(k) != after.get(k)}
    try:
        expected = int(before["time"]) + (after["_wall"] - before["_wall"]) * 20
        drift = abs((int(after["time"]) - expected + 12000) % 24000 - 12000)
        if drift > 200:
            out.add("time")
    except (KeyError, ValueError):
        if before.get("time") != after.get("time"):
            out.add("time")
    return out


@lru_cache(maxsize=4)
def game(version: str) -> Game:
    return Game(version)
