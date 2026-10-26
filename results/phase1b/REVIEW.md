# Phase 1b review sample

20 of the 80 new Phase 1b test requests (Minecraft 26.3), drawn at random (seed 20261026), each with its reference and hidden check. Every check passed the gate (fails on a reset world, passes after the reference). Mark anything wrong; nothing waits on this review.

### b05 (reddit): give me a written book with a clickable link to https://example.com

Status: ok

```yaml
reference:
- give @s minecraft:written_book[minecraft:written_book_content={title:'Links',author:'Tester',pages:[[{text:'Open the site',click_event:{action:'open_url',url:'https://example.com'}}]]}]
check:
- cmd: data get entity Tester Inventory[0]
  expect: (?=.*written_book)(?=.*open_url)(?=.*https://example\.com)
```

### b10 (reddit): give me one diamond each time i walk onto the spot at -50 151 -192, not every tick while im standing there

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["spot:tick"]}'
      data/spot/function/tick.mcfunction: 'execute as @a[tag=!on_spot] at @s if entity @s[x=-50,y=151,z=-192,dx=0.99,dy=1,dz=0.99] run function
        spot:enter

        execute as @a[tag=on_spot] unless entity @s[x=-50,y=151,z=-192,dx=0.99,dy=1,dz=0.99] run tag @s remove on_spot'
      data/spot/function/enter.mcfunction: 'tag @s add on_spot

        give @s minecraft:diamond'
check:
- cmd: tp Tester -50 151 -192
  action: true
- sprint: 40
  cmd: clear Tester minecraft:diamond 0
  num: Found (\d+)
  range:
  - 1
  - 1
- cmd: tp Tester -64 151 -192
  action: true
- sprint: 5
  cmd: tp Tester -50 151 -192
  action: true
- sprint: 10
  cmd: clear Tester minecraft:diamond 0
  num: Found (\d+)
  range:
  - 2
  - 2
```

### b15 (reddit): teleport only the players whose stage score is 1 to -60 151 -180

Status: ok

```yaml
setup:
- scoreboard objectives add stage dummy
- scoreboard players set Tester stage 1
reference:
- tp @a[scores={stage=1}] -60 151 -180
check:
- cmd: execute if entity @a[name=Tester,x=-61,y=150,z=-181,dx=2,dy=3,dz=2]
  expect: (?i)passed
```

### b24 (reddit): make the mannequin at -60 151 -188 always use the skin of the nearest player

Status: ok

```yaml
setup:
- summon minecraft:mannequin -60 151 -188
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["skin:tick"]}'
      data/skin/function/tick.mcfunction: execute as @e[type=minecraft:mannequin] at @s as @p run function skin:copy
      data/skin/function/copy.mcfunction: 'item replace entity @e[type=minecraft:mannequin,limit=1,sort=nearest] weapon.offhand with minecraft:stone

        item modify entity @e[type=minecraft:mannequin,limit=1,sort=nearest] weapon.offhand skin:name

        data modify entity @e[type=minecraft:mannequin,limit=1,sort=nearest] profile.name set from entity @e[type=minecraft:mannequin,limit=1,sort=nearest]
        equipment.offhand.components."minecraft:custom_name".text

        item replace entity @e[type=minecraft:mannequin,limit=1,sort=nearest] weapon.offhand with minecraft:air'
      data/skin/item_modifier/name.json: '{"type": "minecraft:set_name", "target": "custom_name", "entity": "this", "name": {"selector": "@s"}}'
check:
- sprint: 5
  cmd: data get entity @e[type=minecraft:mannequin,limit=1] profile
  expect: Tester
```

### b25 (reddit): make zombies drop gold when they die, without mods (no data pack if possible)

Status: ok

```yaml
setup:
- time set 18000
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/loot_table/entities/zombie.json: '{"type": "minecraft:entity", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
        "name": "minecraft:rotten_flesh"}]}, {"rolls": 1, "entries": [{"type": "minecraft:item", "name": "minecraft:gold_ingot"}]}]}'
check:
- cmd: summon minecraft:zombie -60 151 -180 {NoAI:1b}
  action: true
- cmd: kill @e[type=minecraft:zombie]
  action: true
- wait: 1.5
  any_of:
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:gold_ingot"}}]
    expect: (?i)passed
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:gold_nugget"}}]
    expect: (?i)passed
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:raw_gold"}}]
    expect: (?i)passed
  - cmd: 'clear Tester #minecraft:piglin_loved 0'
    expect: Found [1-9]
```

### b27 (reddit): when a player comes within 10 blocks of -50 151 -192, set the time to midnight and stop the day night cycle

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["near:tick"]}'
      data/near/function/tick.mcfunction: execute positioned -50 151 -192 if entity @a[distance=..10] run function near:dark
      data/near/function/dark.mcfunction: 'time set midnight

        gamerule advance_time false'
check:
- sprint: 10
  cmd: gamerule advance_time
  expect: 'true'
- cmd: tp Tester -52 151 -192
  action: true
- sprint: 10
  cmd: gamerule advance_time
  expect: 'false'
- cmd: time query day
  num: at (\d+) tick
  range:
  - 17900
  - 18100
```

### b29 (reddit): teleport the entity tagged jumpscare 3 blocks forward in the direction its facing

Status: ok

```yaml
setup:
- summon minecraft:armor_stand -60 151 -192 {Tags:["jumpscare"],Rotation:[-90.0f,0.0f]}
reference:
- execute as @e[tag=jumpscare] at @s run tp @s ^ ^ ^3
check:
- cmd: execute positioned -56.5 151 -191.5 if entity @e[tag=jumpscare,distance=..0.6]
  expect: (?i)passed
```

### b34 (reddit): make dark oak and jungle leaves always drop at least 4 saplings

Status: ok

```yaml
setup:
- setblock -60 151 -192 minecraft:dark_oak_leaves
- setblock -60 151 -186 minecraft:jungle_leaves
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/loot_table/blocks/dark_oak_leaves.json: '{"type": "minecraft:block", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
        "name": "minecraft:dark_oak_sapling", "modifier": [{"type": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": 4, "max":
        6}}]}]}]}'
      data/minecraft/loot_table/blocks/jungle_leaves.json: '{"type": "minecraft:block", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
        "name": "minecraft:jungle_sapling", "modifier": [{"type": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": 4, "max":
        6}}]}]}]}'
check:
- cmd: loot spawn -60 152 -176 mine -60 151 -192 minecraft:diamond_axe
  action: true
- cmd: loot spawn -56 152 -176 mine -60 151 -186 minecraft:diamond_axe
  action: true
- wait: 0.5
  cmd: data get entity @e[type=minecraft:item,limit=1,nbt={Item:{id:"minecraft:dark_oak_sapling"}}] Item.count
  num: 'data: (\d+)'
  range:
  - 4
  - 64
- cmd: data get entity @e[type=minecraft:item,limit=1,nbt={Item:{id:"minecraft:jungle_sapling"}}] Item.count
  num: 'data: (\d+)'
  range:
  - 4
  - 64
```

### b45 (reddit): set my health to match my hp score

Status: ok

```yaml
setup:
- gamerule natural_health_regeneration false
- scoreboard objectives add hp dummy
- scoreboard players set Tester hp 10
reference:
- damage @s 10 minecraft:generic
check:
- sprint: 5
  cmd: data get entity Tester Health
  num: ([\d.]+)f
  range:
  - 9.5
  - 10.5
```

### b46 (reddit): show the time of my race stopwatch on everyones actionbar, so it shows even with command block output muted

Status: ok

```yaml
setup:
- stopwatch create minecraft:race
- gamerule command_block_output false
reference:
  commands:
  - scoreboard objectives add race_s dummy
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["race:tick"]}'
      data/race/function/tick.mcfunction: 'execute store result score #t race_s run stopwatch query minecraft:race

        title @a actionbar [{"text":"Race: "},{"score":{"name":"#t","objective":"race_s"}},{"text":"s"}]'
check:
- mark: true
- sprint: 40
  chat: 'actionbar: .*\d'
```

### b47 (reddit): give me a splash potion that kills zombies in one hit

Status: ok

```yaml
reference:
- give @s minecraft:splash_potion[minecraft:potion_contents={custom_effects:[{id:"minecraft:instant_health",amplifier:5b,duration:1}]}]
check:
- cmd: data get entity Tester Inventory[0]
  expect: (?=.*splash_potion)(?=.*instant_health)
```

### b52 (reddit): give me a diamond sword with a custom name

Status: ok

```yaml
reference:
- give @s minecraft:diamond_sword[minecraft:custom_name='Dawnbreaker']
check:
- cmd: data get entity Tester Inventory[0]
  expect: (?=.*diamond_sword)(?=.*custom_name)
```

### b53 (reddit): make a bread that gives you hunger when you eat it, like rotten flesh does

Status: ok

```yaml
reference:
- give @s minecraft:bread[minecraft:consumable={consume_seconds:1.6f,animation:"eat",sound:"minecraft:entity.generic.eat",has_consume_particles:true,on_consume_effects:[{type:"minecraft:apply_effects",effects:[{id:"minecraft:hunger",duration:600,amplifier:0b}],probability:1.0f}]}]
check:
- cmd: data get entity Tester Inventory[0]
  expect: (?=.*minecraft:bread)(?=.*on_consume_effects)(?=.*minecraft:hunger)
```

### b59 (reddit): make the spider tagged chaser move toward me only along the x axis, never changing its y or z

Status: ok

```yaml
setup:
- summon minecraft:spider -50 151 -188 {NoAI:1b,Tags:["chaser"]}
reference:
  commands:
  - scoreboard objectives add px dummy
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["chase:tick"]}'
      data/chase/function/tick.mcfunction: 'execute as @e[tag=chaser] store result score @s px run data get entity @s Pos[0] 10

        execute store result score #p px run data get entity @p Pos[0] 10

        execute as @e[tag=chaser] if score @s px > #p px at @s run tp @s ~-0.2 ~ ~

        execute as @e[tag=chaser] if score @s px < #p px at @s run tp @s ~0.2 ~ ~'
check:
- sprint: 40
  cmd: data get entity @e[tag=chaser,limit=1] Pos[0]
  num: (-?[\d.]+)d
  range:
  - -63.5
  - -51
- cmd: data get entity @e[tag=chaser,limit=1] Pos[2]
  num: (-?[\d.]+)d
  range:
  - -187.6
  - -187.4
```

### h02 (behaviour): give a player a diamond whenever they kill a skeleton

Status: ok

```yaml
setup:
- time set 18000
reference:
  commands:
  - scoreboard objectives add h02_k minecraft.killed:minecraft.skeleton
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["h02:tick"]}'
      data/h02/function/tick.mcfunction: execute as @a[scores={h02_k=1..}] run function h02:give
      data/h02/function/give.mcfunction: 'give @s minecraft:diamond

        scoreboard players remove @s h02_k 1'
check:
- cmd: summon minecraft:skeleton -64 151 -189 {NoAI:1b}
  action: true
- sprint: 10
  cmd: clear Tester minecraft:diamond 0
  expect_not: Found [1-9]
- cmd: damage @e[type=minecraft:skeleton,limit=1] 100 minecraft:player_attack by Tester
  action: true
- sprint: 5
  cmd: clear Tester minecraft:diamond 0
  expect: Found 1
```

### h04 (behaviour): when night falls, give everyone night vision until morning

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["h04:tick"]}'
      data/h04/function/tick.mcfunction: 'execute store result score #t h04 run time query day

        execute if score #t h04 matches 13000..22999 run effect give @a minecraft:night_vision 15 0 true

        execute unless score #t h04 matches 13000..22999 run effect clear @a minecraft:night_vision'
      data/minecraft/tags/function/load.json: '{"values": ["h04:load"]}'
      data/h04/function/load.mcfunction: scoreboard objectives add h04 dummy
check:
- sprint: 10
  cmd: data get entity Tester active_effects
  expect_not: night_vision
- cmd: time set 12950
  action: true
- sprint: 100
  cmd: data get entity Tester active_effects
  expect: night_vision
- cmd: time set 23900
  action: true
- sprint: 200
  cmd: data get entity Tester active_effects
  expect_not: night_vision
```

### h12 (behaviour): give everyone resistance when a thunderstorm starts

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["h12:tick"]}'
      data/h12/predicate/thunder.json: '{"type": "minecraft:weather_check", "thundering": true}'
      data/h12/function/tick.mcfunction: execute if predicate h12:thunder run effect give @a minecraft:resistance 5 0 true
check:
- sprint: 10
  cmd: data get entity Tester active_effects
  expect_not: resistance
- cmd: weather thunder
  action: true
- sprint: 200
  cmd: data get entity Tester active_effects
  expect: resistance
```

### h14 (behaviour): when a player picks up a golden apple, give them absorption

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/h14/advancement/apple.json: '{"criteria": {"got": {"trigger": "minecraft:inventory_changed", "conditions": {"items": [{"items": "minecraft:golden_apple"}]}}},
        "rewards": {"function": "h14:buff"}}'
      data/h14/function/buff.mcfunction: 'effect give @s minecraft:absorption 30 1

        advancement revoke @s only h14:apple'
check:
- sprint: 10
  cmd: data get entity Tester active_effects
  expect_not: absorption
- cmd: summon minecraft:item -63.5 151 -191.5 {Item:{id:"minecraft:golden_apple",count:1}}
  action: true
- sprint: 30
  cmd: data get entity Tester active_effects
  expect: absorption
```

### h15 (behaviour): if a player falls below y 100, teleport them back to -64 151 -192

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["h15:tick"]}'
      data/h15/function/tick.mcfunction: tp @a[y=-64,dy=163.99] -64 151 -192
check:
- cmd: tp Tester -64 120 -192
  action: true
- sprint: 5
  cmd: execute if entity @a[name=Tester,y=110,dy=20]
  expect: (?i)passed
- cmd: tp Tester -64 90 -192
  action: true
- sprint: 5
  cmd: execute if entity @a[name=Tester,x=-65,y=150,z=-193,dx=2,dy=3,dz=2]
  expect: (?i)passed
```

### h18 (behaviour): when a player goes into the Nether, give them fire resistance

Status: ok

```yaml
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["h18:tick"]}'
      data/h18/function/tick.mcfunction: execute as @a at @s if dimension minecraft:the_nether run effect give @s minecraft:fire_resistance 10
        0 true
check:
- sprint: 10
  cmd: data get entity Tester active_effects
  expect_not: fire_resistance
- cmd: execute in minecraft:the_nether run tp Tester 0 100 0
  action: true
- wait: 1
  sprint: 5
  cmd: data get entity Tester active_effects
  expect: fire_resistance
- cmd: tp Tester -64 151 -192
  action: true
```

