"""minecraft.wiki excerpts as doc cards.

    .venv/bin/python -m catalog.wiki fetch     # polite: one request at a time, 3 s apart, cached

Pages: every command in the 26.3 tree, the data pack / format pages, and each mob. Text is cached
under catalog/_wiki_cache/ (git-ignored; the wiki is CC BY-NC-SA) and chunked into cards marked
"describes the newest Java version; for formats, prefer schema cards".
"""
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "catalog/_wiki_cache"
API = "https://minecraft.wiki/api.php"
UA = "console-agent-phase1/0.1 (private research; docs index build; contact via repo owner)"
NOTE = "(minecraft.wiki excerpt: describes the newest Java version; for formats, prefer schema cards)"
FORMAT_PAGES = ["Data pack", "Tag (Java Edition)", "Loot table", "Predicate", "Item modifier", "Recipe",
                "Advancement definition", "Data component format", "Item format", "Entity format", "Text component format",
                "Function (Java Edition)", "Commands", "Target selectors", "Block states", "Scoreboard", "NBT format",
                "Pack format", "Game rule", "Attribute", "Effect", "Enchanting", "Trading"]


def page_list() -> list[str]:
    tree = json.loads((ROOT / "catalog/26.3/command_tree.json").read_text())
    pages = [f"Commands/{c}" for c in sorted(tree["children"])]
    from .mcdoc import dispatcher, symbols
    mc = symbols()["mcdoc"]
    ent = dispatcher("minecraft:entity")
    reg = json.loads((ROOT / "catalog/26.3/registries.json").read_text())["entity"]
    for eid in reg:
        t = ent.get(eid.split(":")[1]) or {}
        if "::mob::" in (t.get("path") or ""):
            pages.append(eid.split(":")[1].replace("_", " ").capitalize())
    return pages + FORMAT_PAGES


class _Text(HTMLParser):
    SKIP = {"table", "style", "script", "sup", "figure", "nav"}

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class", "") or ""
        if tag in self.SKIP or any(c in cls for c in ("navbox", "mw-editsection", "toc", "reference", "infobox", "hatnote", "msgbox")):
            self.skip += 1
            self._skipped_tag = getattr(self, "_skipped_tag", []) + [tag]
        elif tag in ("p", "li", "h2", "h3", "h4", "dd", "dt", "pre", "br"):
            self.out.append("\n")
            if tag in ("h2", "h3", "h4"):
                self.out.append("## ")
            if tag == "li":
                self.out.append("- ")

    def handle_endtag(self, tag):
        if self.skip and getattr(self, "_skipped_tag", []) and tag == self._skipped_tag[-1]:
            self._skipped_tag.pop()
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def to_text(h: str) -> str:
    p = _Text()
    p.feed(h)
    t = html.unescape("".join(p.out))
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    t = "\n".join(l for l in t.split("\n") if l.strip() not in ("-", "##", "## -", ""))
    return t.strip()


def fetch(pages: list[str], delay: float = 3.0) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    for i, title in enumerate(pages):
        f = CACHE / (re.sub(r"[^A-Za-z0-9_.-]+", "_", title) + ".json")
        if f.exists():
            continue
        q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json",
                                    "formatversion": 2, "redirects": 1, "disableeditsection": 1})
        try:
            req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": UA})
            data = json.loads(urllib.request.urlopen(req, timeout=30).read())
            if "error" in data:
                f.write_text(json.dumps({"title": title, "missing": True}))
            else:
                p = data["parse"]
                f.write_text(json.dumps({"title": p["title"], "text": to_text(p["text"]), "fetched": time.strftime("%Y-%m-%d")}))
        except Exception as e:  # keep going; a missing page just has no card
            print("wiki fetch failed:", title, e)
        print(f"{i + 1}/{len(pages)} {title}", flush=True)
        time.sleep(delay)


def wiki_cards(v: str) -> list[dict]:
    if not CACHE.exists():
        return []
    out, titles = [], set()
    for f in sorted(CACHE.glob("*.json")):
        d = json.loads(f.read_text())
        if d.get("missing") or not d.get("text") or d["title"] in titles:  # redirects land on the same page
            continue
        titles.add(d["title"])
        text = d["text"]
        # cut very long pages to their first ~6 chunks: history/trivia sections come last
        text = re.split(r"\n## (History|Trivia|Gallery|Videos|References|See also|Navigation)\b", text)[0]
        lines = [l for l in text.split("\n") if l.strip()]
        chunks, cur = [], []
        for l in lines:
            l = l[:900]
            if cur and sum(len(x) + 1 for x in cur) + len(l) > 850:
                chunks.append(cur)
                cur = []
            cur.append(l)
        if cur:
            chunks.append(cur)
        slug = re.sub(r"[^a-z0-9]+", "_", d["title"].lower()).strip("_")
        for i, ch in enumerate(chunks[:8], 1):
            out.append({"id": f"wiki:{slug}:{i}", "kind": "wiki", "title": f"Wiki: {d['title']} ({i})", "version": v,
                        "source": "minecraft.wiki", "text": f"# Wiki: {d['title']} ({i}) {NOTE}\n" + "\n".join(ch)})
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        pl = page_list()
        print(len(pl), "pages")
        fetch(pl)
