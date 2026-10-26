"""Load a version's catalog and retrieve grounding for a request (BM25)."""
import json
import math
import re
from collections import Counter
from functools import lru_cache

from .config import ROOT

_STOP = set("a an the me my i to of in on for and or with it is be can you please some get make "
            "all that this at by from up so do want".split())
# Registry hits imply commands that use them (generic, applies to every request).
_REGISTRY_COMMANDS = {"item": "give clear item", "entity": "summon kill", "effect": "effect",
                      "enchantment": "enchant give", "block": "setblock fill", "structure": "locate structure",
                      "biome": "locate biome", "attribute": "attribute", "data_component": "give item"}
_SYNONYMS = {  # light player-speak expansion; applied identically for every request
    "sharp": "sharpness", "fire": "fire", "fast": "speed", "speedy": "speed", "invisible": "invisibility",
    "unbreakable": "unbreakable", "name": "custom_name", "named": "custom_name", "rename": "custom_name",
    "night": "time", "day": "time", "rain": "weather", "storm": "thunder", "creative": "gamemode",
    "survival": "gamemode", "spectator": "gamemode", "tp": "teleport", "teleport": "tp",
    "score": "scoreboard", "scores": "scoreboard", "kill": "kill", "nearest": "locate", "find": "locate",
    "spawn": "summon", "mob": "entity", "mobs": "entity", "potion": "effect", "enchanted": "enchantments",
    "enchant": "enchantment", "datapack": "datapack", "function": "function", "repeat": "repeating_command_block",
    "command": "command_block", "lore": "lore",
}


def tokenize(text: str) -> list[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)  # doMobSpawning -> do Mob Spawning
    toks = re.findall(r"[a-z0-9]+", text.lower().replace("minecraft:", " "))
    return [_stem(t) for t in toks if t not in _STOP and len(t) > 1]


def _stem(t: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.2, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.N = len(docs)
        self.avgdl = sum(map(len, docs)) / max(self.N, 1)
        df = Counter(t for d in docs for t in set(d))
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(d) for d in docs]

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for d, tf in zip(self.docs, self.tf):
            s, dl = 0.0, len(d)
            for t in query:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            out.append(s)
        return out


class Catalog:
    def __init__(self, version: str):
        self.version = version
        d = ROOT / "catalog" / version
        self.tree = json.loads((d / "command_tree.json").read_text())
        self.usage = (d / "usage.txt").read_text().splitlines()
        self.registries = json.loads((d / "registries.json").read_text())
        self.tags = json.loads((d / "tags.json").read_text())
        self.datapack = json.loads((d / "datapack.json").read_text())
        self.notes = json.loads((d / "syntax_notes.json").read_text())
        self.docs = json.loads((d / "index.json").read_text())
        self.bm25 = BM25([tokenize(doc["text"]) for doc in self.docs])

    def search(self, query: str, kinds: tuple[str, ...] | None = None, k: int = 20) -> list[dict]:
        q = tokenize(query)
        q += [_stem(_SYNONYMS[t]) for t in q if t in _SYNONYMS]
        scores = self.bm25.scores(q)
        ranked = sorted(range(len(self.docs)), key=lambda i: -scores[i])
        out = []
        for i in ranked:
            if scores[i] <= 0:
                break
            doc = self.docs[i]
            if kinds is None or doc["kind"] in kinds or (doc["kind"].startswith("tag/") and "tag" in kinds):
                out.append(doc)
                if len(out) >= k:
                    break
        return out

    def usage_for(self, request: str, ids: list[dict], n_commands: int = 6, per_command: int = 10) -> list[dict]:
        """Rank root commands by their best-matching usage line; return their usage lines."""
        extra = " ".join(_REGISTRY_COMMANDS.get(d["kind"], "") for d in ids[:8])
        hits = self.search(request + " " + extra, kinds=("usage",), k=400)
        roots: list[str] = []
        for h in hits:
            r = h["text"].split()[0]
            if r not in roots:
                roots.append(r)
            if len(roots) >= n_commands:
                break
        out = []
        for r in roots:
            lines = [d for d in hits if d["text"].split()[0] == r][:per_command]
            out += lines
        return out

    def grounding(self, request: str, token_budget: int) -> str:
        """Condition B's catalog block: usage lines, registry ids and notes, capped at ~token_budget."""
        char_budget = token_budget * 4  # rough chars-per-token estimate
        ids = self.search(request, kinds=tuple(k for k in self.registries if k != "advancement") + ("tag",), k=40)
        usage = self.usage_for(request, ids)
        dp = self.datapack
        header = [f"# Command catalog for Minecraft Java {self.version} (generated from the game itself)",
                  "## Syntax notes", *("- " + n for n in self.notes),
                  f"- Data packs: pack.mcmeta = {json.dumps(dp['pack_mcmeta_example'])}; layout {dp['layout']}"]
        body_usage, body_ids = ["## Matching command usage lines"], ["## Matching registry ids and tags"]
        text = "\n".join(header)
        # interleave so both sections get room under the budget
        for u, r in zip(usage + [None] * len(ids), ids + [None] * len(usage)):
            for item, sink, fmt in ((u, body_usage, lambda d: d["text"]),
                                    (r, body_ids, lambda d: f"{d['kind']}: {d['text']}" +
                                     (f" = {', '.join(d['values'][:12])}" if d.get("values") else ""))):
                if item is None:
                    continue
                line = fmt(item)
                if len(text) + sum(len(x) + 1 for x in body_usage + body_ids) + len(line) > char_budget:
                    continue
                sink.append(line)
        return "\n".join([text, *body_usage, *body_ids])


@lru_cache(maxsize=4)
def load(version: str) -> Catalog:
    return Catalog(version)
