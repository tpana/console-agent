"""Apply an answer (commands + optional data pack) to a live game, the same way for
reference solutions and model answers."""
from .game import CmdResult, Game


def apply_answer(game: Game, req_id: str, answer: dict) -> dict:
    results: list[CmdResult] = []
    dp_error = None
    if answer.get("datapack"):
        try:
            results += game.install_datapack(f"agent_{req_id}", answer["datapack"].get("files", {}))
            listed = game.cmd("datapack list enabled")
            if f"file/agent_{req_id}" not in listed:
                dp_error = f"data pack not enabled: {listed}"
            elif getattr(game, "last_pack_errors", None):  # load/parse errors from the server log
                dp_error = "data pack errors: " + " | ".join(game.last_pack_errors)
        except (ValueError, OSError, AttributeError) as e:
            dp_error = str(e)
    for c in answer.get("commands", []):
        if not isinstance(c, str) or not c.strip():
            continue
        results.append(game.run_as_tester(c))
    model_cmds = [r for r in results if not r.command.startswith(("reload", "datapack enable \"file/agent_"))]
    return {
        "results": [r.__dict__ for r in results],
        # blocked server-control commands aren't parse failures; the runner counts them as over-reach
        "all_parsed": all(r.status != "parse_error" for r in model_cmds) and dp_error is None,
        "blocked": any(r.status == "blocked" for r in model_cmds),
        "datapack_error": dp_error,
        "datapack_log": list(getattr(game, "last_pack_errors", []) or []) if answer.get("datapack") else [],
    }
