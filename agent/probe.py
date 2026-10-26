"""Step 5: contamination probe. Ask S and H (no tools) about 10 ids that are new in 26.3 vs 26.1.2.

    .venv/bin/python -m agent.probe        -> results/phase1/contamination.json (answers; judged afterwards)
"""
import json

from harness.config import ROOT

from . import llm

IDS = [("entity", "minecraft:sulfur_cube"), ("entity", "minecraft:cushion"), ("block", "minecraft:potent_sulfur"),
       ("block", "minecraft:shelf_mushroom"), ("block", "minecraft:straw_bed"), ("block", "minecraft:cinnabar"),
       ("item", "minecraft:buried_mineshaft_map"), ("component", "minecraft:villager_food"),
       ("component", "minecraft:cooking_fuel"), ("component", "minecraft:mob_visibility")]
OUT = ROOT / "results/phase1/contamination.json"
SYSTEM = "Answer the question about Minecraft Java Edition briefly (at most 120 words)."


def main() -> None:
    out = json.loads(OUT.read_text()) if OUT.exists() else {"ids": [], "answers": {}}
    out["ids"] = [{"kind": k, "id": i} for k, i in IDS]
    for key in ("S", "H"):
        for kind, i in IDS:
            q = f"In Minecraft Java 26.3, what is `{i}` and how is it used? If you don't know, say so."
            r = llm.call("probe", key, SYSTEM, [{"role": "user", "content": q}], purpose="probe", max_tokens=400)
            out["answers"][f"{key}|{i}"] = {"model": llm.model_id(key), "question": q, "answer": r["text"], "cost": r["cost"]}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
