# Console Agent — Pivot Plan (Minecraft first)

Oct 11, 2026 · @Theo

## Decision

Pivot from game settings to Minecraft Java commands, and build nothing beyond a one-week test until it shows a real accuracy gap. The settings spec stays as an archive.

- **What it is:** a player or admin types what they want; the agent proposes commands checked against the exact command tree of the game version in use; the player confirms and runs them; the agent checks the world to confirm it worked.
- **Why Minecraft first:** a large community that struggles with commands, open modding, and a machine-readable command tree for every version since 1.13.
- **Who it's for:** map makers, datapack authors and server admins, not casual players.
- **The gate:** if plain Claude already gets current-version commands right 90%+ of the time and grounding adds under 5 points, or if AI Command's existing approach comes within 5 points of grounding, stop.

## Which games have consoles

Consoles cluster in five kinds of games, and most of them can be reached without the studio's help. Minecraft Java is the only one that has all three of what this needs: a large player base that struggles with commands, open modding, and a machine-readable command tree.

| Kind | Games | How a third-party tool reaches it |
| --- | --- | --- |
| Sandbox command language | Minecraft Java and Bedrock | Java: Fabric or NeoForge mods, Paper plugins, RCON on servers. Bedrock: more limited add-ons |
| Single-player cheat consoles | Skyrim, Fallout 4, Starfield; Paradox strategy games; Valheim's dev commands | Bethesda games: SKSE/F4SE plugins in C++. Others: mostly copy and paste |
| Competitive and config consoles | CS2, Dota 2, TF2, Deadlock | A generated `.cfg` file the player runs with `exec`. Never inject into the game process: anti-cheat |
| Server admin consoles | Minecraft, Rust, ARK, Source-engine servers (CS, TF2, Garry's Mod, Left 4 Dead 2) | RCON, a standard remote-console protocol, with no mod needed ([supported servers](https://apps.apple.com/qa/app/rcon-game-server-admin-manager/id1216366394?l=ar&mt=12)) |
| Engine dev consoles | Godot and Unity games through plugins; Unreal games, where it's usually disabled in shipped builds | A dev-side plugin: the old route, and the lowest pain |

## Prior art and the delta

The basic version, a chat command that turns a request into console commands, exists many times over with little uptake. None of the projects found checks commands against the installed version's own command tree or reports accuracy by running commands on a real server. That is the delta, and Phase 0 measures whether it matters.

| Project | What it does | Traction and limits |
| --- | --- | --- |
| [AI Command](https://modrinth.com/mod/ai-command) (Fabric, Minecraft 26.1) | `/ai` turns a request into commands; confirms destructive ones; 9 cloud backends plus Ollama | 297 downloads in 3 months; singleplayer only; hand-written command reference for one version; a post-processor fixes outdated syntax |
| [MCChatGPT](https://github.com/Bawnorton/MCChatGPT) (Fabric, archived) | `/ask` answers questions in chat | Its README notes the model's knowledge stopped around Minecraft 1.17 |
| [AiGPT](https://www.boxtoplay.com/en-sg/minecraft-hosting/minecraft-server/plugins/spigot-aigpt-execute-commands-using-ai-no-more-complex-syntax-84415) (Spigot plugin) | Natural language to commands | About 46 downloads |
| [Sentic](https://modrinth.com/mod/sentic) (Fabric) | Operator-only admin assistant that sends world context with each request | No accuracy reported |
| [AI Minecraft Administrator](https://www.curseforge.com/minecraft/mc-mods/ai-admin-mod-and-chat-box) (Forge) | Admin interface with natural-language commands and server-side permission checks | Minecraft 1.20.1 only |
| [JaRCON](https://gitblind.noratr.app/mrelmida/JaRCON) (terminal RCON client) | A `/yolo` command turns prompts into RCON commands for Minecraft and Source servers | One feature of a larger client |
| [ReyxGPT](https://mcp.aibase.com/zh/server/1917154769887752194) (MCP server) | Runs Minecraft server commands over RCON from an MCP client | No grounding described |
| [SkyLink AI](https://www.nexusmods.com/skyrimspecialedition/mods/175682) (Skyrim SKSE plugin + MCP) | 74 tools, including console command execution with output capture | Skyrim only |
| [Talking-to-Build](https://arxiv.org/abs/2507.20300) (study, 30 players) | Compared an LLM interface with typing commands in Minecraft | The LLM interface improved performance, engagement and experience |

## What carries over from the settings spec

Most of the agent and evaluation design survives; the Godot framework doesn't. The biggest change is that nobody writes the manifest: the game exports it.

| From the settings spec | In the console plan |
| --- | --- |
| Hand-written JSON manifest | **Changed.** A command catalog generated from the game's data generator (`commands.json`) plus its item, enchantment and entity registries, for the exact version in use |
| Retrieve, propose, validate, preview, apply | **Kept, with changes.** Validate means parsing with the game's own command parser. Running is often irreversible, so destructive commands always ask first, and bulk edits take a backup. A new verify step queries the world afterwards |
| Three answer types: changes, one question, not supported | **Kept** |
| Grammar-constrained output | **Kept, and stronger:** the command tree is itself a grammar to constrain or reject against |
| Python eval harness | **Kept and upgraded:** it runs commands on a headless server over RCON, so the game is the grader |
| Gold, synthetic and cross-game test sets | **Kept** as gold, synthetic and cross-version sets: two Minecraft versions instead of three games |
| Model ladder: Claude, small local, fine-tuned, no LLM | **Kept, lower priority.** Servers can hold an API key, so a local model matters less |
| Claude Code workflow, CLAUDE.md rules, gold-set protection | **Kept** |
| Godot framework, auto menu, presets, demo game | **Dropped** |
| Converters for Luanti, OpenTTD and 0 A.D. | **Dropped** |
| Validation with Godot devs | **Replaced** by command communities: r/MinecraftCommands, r/admincraft, map and datapack makers |
| (none) | **New:** Docker test servers, an RCON client, a scripted bot player, world queries for verification, operator permission levels, a Fabric `/ask` command and an MCP server |

## Architecture

&#91;embedded content: console agent architecture · catalog, agent core, three shells\]

The catalog is extracted from the game, never written by hand. All three shells share one core, so the harness tests exactly what players use. In-game, Check uses the server's live command parser; outside the game it checks against the catalog, and the eval harness runs the command for real.

## Phase 0: the one-week test

One question decides the project: how often does a frontier model write wrong commands for the version being played, and how much does grounding in that version's command tree fix it? About 3 to 4 hours of your time; Claude Code does the rest.

**Setup**

- Two local servers in Docker: the latest 26.1.x release (the version AI Command targets) and 1.20.4, the last version before item components replaced NBT tags.
- RCON enabled on both, with the password kept in a git-ignored `.env`.
- A scripted bot player (Mineflayer, on a server in offline mode) joins each server, so commands that target a player have someone to act on.
- Each version's data generator dumps `commands.json` and the item, enchantment and entity registries.
- A flat test world with a fixed seed, reset between requests.

**Request set: 150 requests in five tiers of 30**

| Tier | Example | Why it's there |
| --- | --- | --- |
| Basics | "make it night and stop the rain" | Should be easy; a sanity floor |
| Item data | "give me an unbreakable netherite sword called Excalibur with Sharpness 5" | The syntax that changed in 1.20.5 |
| Selectors | "freeze every zombie within 20 blocks" | Selector arguments are easy to get subtly wrong |
| `/execute` chains | "give Speed to every player standing on a gold block" | Long, conditional, error-prone |
| Multi-step | "set up a kill counter shown on the sidebar" | Needs several commands in order |

Each request carries a **check**: a query command whose output proves the effect happened, such as `/data get entity` on the bot or an `/execute if` test. Claude drafts the requests and checks. Your own 12 are written; you review 30 of Claude's.

**Conditions**

1. **A: plain Claude.** The request and the version number only.
2. **B: grounded.** A, plus the relevant slices of that version's command tree and registries.
3. **C: grounded and checked.** B, plus one retry with the server's error message if a command fails to parse.
4. **D: AI Command's approach.** Its system prompt and hand-built 26.1 command reference, taken from its public-domain source, with the same Claude model as A to C. Run on the 26.1 server only, the version its reference covers.

All four conditions can also run up to two rounds of read-only lookups ("teleport me to the nearest woodland mansion" needs one), write a data pack ("stop endermen picking up blocks" needs one), or place command blocks. Results are split by which of these a request needed.

**Metrics**, reported by tier and version

- **Parses:** the server accepts the command.
- **Works:** the check passes. This is the headline number.
- **Over-reach:** extra commands that change things nobody asked for.

**Decision rules, fixed now**

- **Stop** if A scores 90%+ on Works for the current version and C adds under 5 points.
- **Stop** if D comes within 5 points of C: AI Command's approach already covers the need. Publish the write-up and offer the numbers to its author.
- **Build** if A scores 75% or lower on the item-data, selector and `/execute` tiers, and C beats both A and D by 15+ points.
- **In between:** publish the results as a write-up and stop.

The rules apply to all 150 requests. Your 12 are also reported on their own as a realism check: if a condition does more than 10 points worse on them than on Claude's drafts, the drafts are too easy, and the decision is stated both ways.

The output is a results table, the 10 worst failures with reasons, and a one-page write-up you could post either way.

## If it passes: the roadmap

&#91;embedded content: roadmap P0–P5 · order and done-when checks\]

P2 and P3 don't depend on each other, so Claude Code can build them in parallel. There are no dates: each phase ends when its check passes, and nothing after P0 starts unless P0 says build.

## Working with Claude Code

Phase 0 is almost all background work for Claude Code; your time goes into the requests you write, the checks you review, and the stop-or-build call.

**Repo layout**

```text
console-agent/
  CLAUDE.md          goal, rules, commands, definition of done
  docs/tasks/        one file per task: goal, checks, files to touch
  servers/           docker-compose for test servers + bot player
  catalog/           data-generator dump -> command tree + registries per version
  prompts/           prompt templates shared by every shell
  harness/           Python: RCON client, request sets, runner, scoring
  harness/data/gold/ the requests you wrote; never edited by Claude Code
  mcp/               MCP server shell (P2)
  mod/               upstream patch to AI Command, or our own /ask (P3)
```

**Rules in CLAUDE.md**

- Only connect to the local Docker servers this repo starts; never to a server you don't own.
- RCON passwords and API keys live in a git-ignored `.env`.
- You accept the Minecraft EULA for the private test servers by handing Claude Code the task file, which authorizes it to set EULA=TRUE and log that it did.
- Never edit `gold/`, and never tune prompts against gold results.
- A task is done when its checks pass: pytest for the harness, a smoke test that the servers answer over RCON.

**What Claude Code does**

| Task | How it runs |
| --- | --- |
| Docker servers, bot player, RCON client, smoke test | One session |
| Catalog extraction for both versions | One session |
| Drafting 150 requests with checks | One session; you review |
| Runs of conditions A, B and C on both versions | A background script that writes the results table and failure report |
| Write-up draft | One session; you edit |
| P2 MCP server and P3 upstream patch, if Phase 0 passes | A session per task file, in separate worktrees |

**What stays yours**

- Accepting the EULA and running the first `docker compose up`.
- Writing 20 requests and reviewing 30 of Claude's before any model output.
- Reading the failure report and making the stop-or-build call.
- Deciding what the agent may run without asking.

## Validation, risks and stop rules

The Phase 0 write-up is also the first demand test: if command-heavy players don't care how often AI gets their commands wrong, they won't install a tool that fixes it.

**Validation**

- Post the Phase 0 results on r/MinecraftCommands and r/admincraft, framed as "how often does AI get 26.x commands wrong?" Count replies, upvotes and people asking to try it.
- Talk to three people for 15 minutes each: a datapack author, a map maker and a server admin. Ask what they use today (ChatGPT, generator sites, the wiki) and where it fails them.

**Risks**

| Risk | Mitigation |
| --- | --- |
| Frontier models are already good enough | Phase 0's stop rule |
| Mojang changes command syntax again | That's the point: the catalog regenerates from each new version automatically |
| A destructive command wrecks a world | Confirm before destructive commands; back up before bulk edits; never run anything a player's operator level wouldn't allow |
| Fabric breaks with each Minecraft release | Keep the mod thin; prompts and catalog live in shared files |
| Misuse on servers | Server-side permission checks; the server owner switches the agent on |
| Naming and brand | Check Minecraft's usage guidelines before naming; mark it unofficial, as other mods do |
| Low demand after release | Stop rule below |

**Stop rules**

- After Phase 0: the decision rules above.
- Six weeks after the public release: fewer than 3 people using it regularly means stop, keeping the write-up and benchmark as the portfolio piece.

## Open decisions and the first week

Five decisions are open, and only the first matters before Phase 0 ends; the recommendation is the default unless you say otherwise.

| Decision | Recommendation |
| --- | --- |
| Edition | Java only; Bedrock's command set and modding are different |
| First in-game shell | Contribute grounding and parse-checking to AI Command first; build our own Fabric /ask only if its author declines. Paper later |
| First shell overall | The MCP server: nearly free once the harness speaks RCON |
| Licence | MIT |
| Name | Open; avoid "Minecraft" in it |

**First week**

- [ ] Prerequisites: Docker running, Python 3.11+, and an Anthropic API key saved as `CONSOLE_ANTHROPIC_API_KEY`
- [ ] Hand Claude Code `PHASE0_TASK.md`; it builds the servers, catalog and harness, then stops for the EULA
- [ ] Skim the Minecraft EULA; handing over the task file accepts it and lets Claude Code set `EULA=TRUE` in `.env`
- [ ] Your 12 requests are done; they ship as gold\_requests.yaml and land in `harness/data/gold/requests.yaml`
- [ ] Review the 30 sampled drafts Claude Code lists in `REVIEW.md`
- [ ] Claude Code runs a pilot, then conditions A to D, and writes `RESULTS.md`
- [ ] Read the report and make the stop-or-build call

## Sources

- [AI Command on Modrinth](https://modrinth.com/mod/ai-command)
- [MCChatGPT](https://github.com/Bawnorton/MCChatGPT)
- [AiGPT plugin listing](https://www.boxtoplay.com/en-sg/minecraft-hosting/minecraft-server/plugins/spigot-aigpt-execute-commands-using-ai-no-more-complex-syntax-84415)
- [Sentic](https://modrinth.com/mod/sentic)
- [AI Minecraft Administrator](https://www.curseforge.com/minecraft/mc-mods/ai-admin-mod-and-chat-box)
- [JaRCON](https://gitblind.noratr.app/mrelmida/JaRCON)
- [ReyxGPT](https://mcp.aibase.com/zh/server/1917154769887752194)
- [SkyLink AI](https://www.nexusmods.com/skyrimspecialedition/mods/175682)
- [Talking-to-Build](https://arxiv.org/abs/2507.20300)
- [The 1.20.5 component change](https://xgamingserver.com/tools/minecraft/give-command)
- [Data generators and the commands report](https://wiki.vg/Data_Generators)
- [mc-data-command-generator](https://github.com/Miro-Andrin/mc-data-command-generator)
- [RCON-supported game servers](https://apps.apple.com/qa/app/rcon-game-server-admin-manager/id1216366394?l=ar&mt=12)
- [Settings Agent spec (archived)](https://claude.ai/code/artifact/dcd60604-50a3-4417-b0a5-8d93705539bb)
