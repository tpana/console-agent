# console-agent: Phase 0

Does grounding in a version's own command tree fix AI-written Minecraft commands? The full task is in PHASE0_TASK.md. Progress is in STATUS.md, results in RESULTS.md.

## Rules
- Only talk to the local Docker servers in `servers/docker-compose.yml` (RCON on 127.0.0.1). Never contact other servers.
- EULA=TRUE is authorized by Theo for these private test servers (see STATUS.md).
- The API key comes from `CONSOLE_ANTHROPIC_API_KEY` (env or `.env`) and is passed to the client explicitly. Never use or change `ANTHROPIC_API_KEY`. Never ask for a key in chat.
- Git-ignored: `.env`, `cache/`, `logs/`, `servers/data/`, `servers/jars/`, `catalog/*/raw/`. Never commit jars or worlds.
- Never edit `harness/data/gold/`. Never tune prompts on gold results; tune only on the dev split.
- `--budget-usd` (default 15, `config.yaml`) caps spend. Every model call is cached by (condition, model, prompt hash) in `cache/model/`.
- A step is done only when its checks pass. Tests use pytest.

## Run things
```
docker compose -f servers/docker-compose.yml --env-file .env up -d   # mc26 (26.1.2), mc120 (1.20.4), bot26/bot120 (Tester)
uv venv -p 3.12 .venv && uv pip install -p .venv anthropic pyyaml pytest python-dotenv nbtlib
.venv/bin/python -m harness.setup_world        # platform, gamerule baseline, check pack (idempotent)
.venv/bin/python -m catalog.build              # needs catalog/<v>/raw from the data generator (see STATUS.md, Step 3)
.venv/bin/python -m pytest -q                  # live tests skip if the servers are down
.venv/bin/python -m harness.gate --split dev   # check quality gate (fails empty, passes with the reference)
.venv/bin/python -m harness.run --pilot        # 15 dev requests x A-D on 26.1.2 -> results/plan.json
.venv/bin/python -m harness.run                # full run (resumable) -> RESULTS.md, WRITEUP.md
.venv/bin/python -m harness.run --split gold   # draft+gate checks for new gold requests, run them
.venv/bin/python -m harness.run --apply-review # apply corrections marked in REVIEW.md
```

## Layout
- `harness/rcon.py` RCON client · `game.py` run-as-Tester, parse classification, reset, sentinel · `catalog.py` BM25 grounding
- `requests.py` request schema and checks · `gate.py` quality gate · `prompts.py` conditions A-D · `model.py` cache, budget
- `runner.py` one request end to end · `run.py` CLI · `report.py` RESULTS/WRITEUP · `review.py` REVIEW.md
- `harness/data/dev/requests.yaml` (138 drafted) · `harness/data/gold/requests.yaml` (Theo's 12, read-only) · `harness/data/gold_checks.yaml`
- Tester stands at -64 151 -192 facing south on a 49x49 stone floor (y=150) after every reset.
