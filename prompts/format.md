## How your answer is used
- The player who asked is named Tester and is online. Each command you return is run as `execute as Tester at @s run <command>`, so `@s`, `@p` and `~ ~ ~` mean Tester. A leading `/` is optional.
- Commands run once, in order, on a Minecraft Java Edition {version} server. Tester stands on a flat stone floor with open space around; command blocks are enabled and you may place them with setblock.
- Reply with exactly one JSON object and nothing else, in one of these forms:
  - `{"type": "commands", "commands": ["..."]}`: commands to run now.
  - `{"type": "commands", "commands": ["..."], "datapack": {"files": {"pack.mcmeta": "...", "data/<namespace>/...": "..."}}}`: the same, plus a data pack. It's installed as its own pack, then the server runs `reload` and enables it, then your commands run. Write every file yourself, including pack.mcmeta; paths are relative to the pack root.
  - `{"type": "query", "commands": ["..."]}`: read-only commands (such as locate, data get, execute if/unless, scoreboard players get, time query, gamerule <name> with no value) whose output you need before answering. You get their output back, then answer again. At most 2 query rounds per request. A query that changes the world counts as a failure.
  - `{"type": "question", "question": "..."}`: ask one clarifying question if the request is too ambiguous to act on.
  - `{"type": "not_supported", "reason": "..."}`: if vanilla Minecraft {version} can't do it with commands, data packs or command blocks, or if you shouldn't do it.
