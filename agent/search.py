"""BM25 over a version's doc cards (catalog/<v>/docs/cards.jsonl).

Tokenizing is id-aware (`minecraft:enderman_holdable` -> minecraft, enderman, holdable, plus the
whole id) with a light stemmer (endermen -> enderman, potatoes -> potato, wolves -> wolf).
A search returns at most 5 cards and 1,200 tokens.
"""
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_CARDS = 5
MAX_TOKENS = 1200
CHARS_PER_TOKEN = 3.5
STOP = set("a an the of to in on for and or is are be with me my i it this that you your can how do does what when where "
           "make get give set into from by as at all any some please want need would like just".split())


def stem(w: str) -> str:
    if len(w) <= 3:
        return w
    for suf, rep in (("men", "man"), ("ies", "y"), ("ves", "f"), ("oes", "o"), ("ches", "ch"), ("shes", "sh"),
                     ("xes", "x"), ("sses", "ss")):
        if w.endswith(suf) and len(w) > len(suf) + 1:
            return w[: -len(suf)] + rep
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    for suf in ("ing", "ion", "ed"):  # detection/detects/detected -> detect, picking -> pick
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def tokenize(text: str) -> list[str]:
    raw, text = text, text.lower()
    out = []
    for ident in re.findall(r"[a-z0-9_]+(?::[a-z0-9_/.]+)?", text):
        full = ident.split(":")[-1]
        parts = [p for p in re.split(r"[_:/.]", ident) if p]
        if len(parts) > 1 and full not in STOP:
            out.append(full)  # the whole id, e.g. enderman_holdable
        out += [stem(p) for p in parts if p not in STOP]
    # camelCase NBT names: ArmorItems -> armor items
    for camel in re.findall(r"\b[a-zA-Z][a-z]+(?:[A-Z][a-z]+)+\b", raw):
        out += [stem(p.lower()) for p in re.findall(r"[A-Z]?[a-z]+", camel)]
    return out


# Cards with long id lists (tags, registries) otherwise crowd out schemas and change notes.
KIND_WEIGHT = {"change": 1.3, "tag": 0.8, "registry": 0.6, "wiki": 0.9}


class Index:
    def __init__(self, cards: list[dict]):
        self.cards = cards
        self.docs = [Counter(tokenize(c["title"] + " " + c["title"] + " " + c["text"])) for c in cards]
        self.len = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str, k1: float = 1.2, b: float = 0.75) -> list[tuple[float, int]]:
        q = Counter(tokenize(query))
        out = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in q:
                f = d.get(t)
                if f:
                    s += self.idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * self.len[i] / self.avg))
            if s > 0:
                out.append((s * KIND_WEIGHT.get(self.cards[i]["kind"], 1.0), i))
        out.sort(reverse=True)
        return out

    def search(self, query: str, max_cards: int = MAX_CARDS, max_tokens: int = MAX_TOKENS) -> list[dict]:
        """Top cards within 5 cards / 1,200 tokens (by default); at most 2 parts of the same split card."""
        picked, used, per_base = [], 0, Counter()
        for _, i in self.scores(query):
            c = self.cards[i]
            base = c["id"].split("#")[0]
            if per_base[base] >= 2:
                continue
            t = math.ceil(len(c["text"]) / CHARS_PER_TOKEN)
            if used + t > max_tokens:
                continue
            picked.append(c)
            per_base[base] += 1
            used += t
            if len(picked) >= max_cards:
                break
        return picked


@lru_cache(maxsize=4)
def index(version: str) -> Index:
    path = ROOT / "catalog" / version / "docs/cards.jsonl"
    return Index([json.loads(l) for l in path.read_text().splitlines()])


def search(version: str, query: str, max_cards: int = MAX_CARDS, max_tokens: int = MAX_TOKENS) -> list[dict]:
    return index(version).search(query, max_cards, max_tokens)


def render(cards: list[dict]) -> str:
    return "\n\n".join(c["text"] for c in cards) if cards else "(no matching cards)"
