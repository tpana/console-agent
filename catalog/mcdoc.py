"""Render vanilla-mcdoc schemas (catalog/_mcdoc/out/symbols.json) for one exact game version.

Every field, union member, enum value or dispatcher entry whose #[since]/#[until] excludes the
version is dropped. Versions compare numerically: 1.x < 26.x, and 26.1 <= 26.1.2 < 26.3.
Output is compact mcdoc-like text a model can read, e.g.

    struct Zombie {
      IsBaby?: boolean  // Whether it is a baby.
      ...
    }
"""
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ROOT / "catalog/_mcdoc/out/symbols.json"


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)) + (0,) * (3 - len(re.findall(r"\d+", v)))


@lru_cache(maxsize=1)
def symbols() -> dict:
    return json.loads(SYMBOLS.read_text())


def _attr(t: dict, name: str):
    for a in t.get("attributes", []) or []:
        if a.get("name") == name:
            v = a.get("value") or {}
            return (v.get("value") or {}).get("value", True) if v.get("kind") == "literal" else True
    return None


def visible(t, version: str) -> bool:
    if not isinstance(t, dict):
        return True
    since, until = _attr(t, "since"), _attr(t, "until")
    if isinstance(since, str) and vkey(version) < vkey(since):
        return False
    if isinstance(until, str) and vkey(version) >= vkey(until):
        return False
    return True


def short(path: str) -> str:
    return path.rsplit("::", 1)[-1]


class Renderer:
    """Renders types for one version; collects the named types it refers to."""

    def __init__(self, version: str):
        self.v = version
        self.mc = symbols()["mcdoc"]
        self.refs: list[str] = []

    def resolve(self, t):
        """Follow references/concrete wrappers to the underlying type (for flattening spreads)."""
        seen = 0
        while isinstance(t, dict) and t.get("kind") in ("reference", "concrete") and seen < 20:
            seen += 1
            if t["kind"] == "concrete":
                t = t["child"]
            else:
                t = self.mc.get(t.get("path"), {"kind": "any"})
        return t

    def fields(self, struct: dict, _depth: int = 0) -> list[dict]:
        """Struct fields with spreads flattened (inherited fields from base structs included)."""
        out = []
        for f in struct.get("fields", []):
            if not visible(f, self.v):
                continue
            if f.get("kind") == "spread":
                base = self.resolve(f["type"])
                if isinstance(base, dict) and base.get("kind") == "struct" and _depth < 12:
                    out += self.fields(base, _depth + 1)
                else:
                    out.append({"kind": "pair", "key": "...", "type": f["type"]})
            else:
                out.append(f)
        return out

    def ty(self, t, depth: int = 1) -> str:
        if not isinstance(t, dict):
            return "?"
        k = t.get("kind")
        if k == "reference":
            p = t.get("path", "")
            target = self.mc.get(p)
            if depth > 0 and isinstance(target, dict) and target.get("kind") in ("enum", "union", "list") :
                return self.ty(target, depth - 1)
            if p and p not in self.refs:
                self.refs.append(p)
            return short(p)
        if k == "concrete":
            args = ", ".join(self.ty(a, depth) for a in t.get("typeArgs", []))
            return f"{self.ty(t['child'], depth)}<{args}>"
        if k == "struct":
            fs = self.fields(t)
            if depth <= 0 or len(fs) > 8:
                return "{ " + ", ".join(self._key(f) for f in fs[:12]) + (", ..." if len(fs) > 12 else "") + " }"
            return "{ " + ", ".join(f"{self._key(f)}: {self.ty(f.get('type'), depth - 1)}" for f in fs) + " }"
        if k == "list":
            return f"[{self.ty(t.get('item'), depth)}]" + self._range(t.get("lengthRange"), " len ")
        if k in ("byte_array", "int_array", "long_array"):
            return k.replace("_array", "[]")
        if k == "union":
            ms = [self.ty(m, depth) for m in t.get("members", []) if visible(m, self.v)]
            return " | ".join(dict.fromkeys(ms)) or "never"
        if k == "enum":
            vals = [f"{json.dumps(f.get('value'))}" for f in t.get("values", []) if visible(f, self.v)]
            more = f" | ...({len(vals) - 24} more)" if len(vals) > 24 else ""
            return " | ".join(vals[:24]) + more
        if k == "literal":
            return json.dumps((t.get("value") or {}).get("value"))
        if k in ("string", "boolean", "any"):
            ident = _attr(t, "id")
            if k == "string" and isinstance(ident, str):
                return f"#[id={ident}] string"
            return k
        if k in ("byte", "short", "int", "long", "float", "double"):
            return k + self._range(t.get("valueRange"), " ")
        if k == "dispatcher":
            return f"<depends on {t.get('registry', '?')} id>"
        if k == "tuple":
            return "[" + ", ".join(self.ty(i, depth) for i in t.get("items", [])) + "]"
        return k or "?"

    @staticmethod
    def _range(r, prefix):
        if not r:
            return ""
        lo, hi = r.get("min"), r.get("max")
        return f"{prefix}{'' if lo is None else lo}..{'' if hi is None else hi}"

    def _key(self, f: dict) -> str:
        key = f.get("key")
        if isinstance(key, dict):
            return f"[{self.ty(key, 0)}]"
        return f"{key}{'?' if f.get('optional') else ''}"

    def definition(self, name: str, t, max_fields: int = 200) -> list[str]:
        """Lines for one named definition: a struct with one field per line (with its doc), or `name = type`."""
        t2 = self.resolve(t) if isinstance(t, dict) and t.get("kind") in ("reference", "concrete") else t
        if isinstance(t2, dict) and t2.get("kind") == "struct":
            lines = [f"struct {name} {{"]
            for f in self.fields(t2)[:max_fields]:
                desc = (f.get("desc") or "").strip().split("\n")[0]
                desc = re.sub(r"\s+", " ", desc)[:90]
                lines.append(f"  {self._key(f)}: {self.ty(f.get('type'))}" + (f"  // {desc}" if desc else ""))
            lines.append("}")
            return lines
        return [f"{name} = {self.ty(t2)}"]


def dispatcher(name: str) -> dict:
    return symbols()["mcdoc/dispatcher"].get(name, {})
