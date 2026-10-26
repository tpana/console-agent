# Phase 1 review sample

30 requests drawn at random (seed 20261025) from the Phase 1 test and dev splits, each with its reference answer and hidden check. Every check passed the gate on 26.3 and 26.1.2 (fails on a reset world, passes after the reference). Mark anything wrong; nothing waits on this review.

### dpd01 (dev, datapack): make pigs drop cooked porkchops and a diamond when they die

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/loot_table/entities/pig.json: '{"type": "minecraft:entity", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
        "name": "minecraft:cooked_porkchop"}]}, {"rolls": 1, "entries": [{"type": "minecraft:item", "name": "minecraft:diamond"}]}]}'
check:
- cmd: summon minecraft:pig -60 151 -180 {NoAI:1b}
  action: true
- cmd: kill @e[type=minecraft:pig]
  action: true
- wait: 1.5
  any_of:
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:diamond"}}]
    expect: (?i)passed
  - cmd: clear Tester minecraft:diamond 0
    expect: Found [1-9]
- any_of:
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:cooked_porkchop"}}]
    expect: (?i)passed
  - cmd: clear Tester minecraft:cooked_porkchop 0
    expect: Found [1-9]
```

### dpd04 (dev, datapack): when a player kills a skeleton, add 1 to their skeleton_kills score

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- time set 18000
reference:
- scoreboard objectives add skeleton_kills minecraft.killed:minecraft.skeleton
check:
- cmd: summon minecraft:skeleton -64 151 -189 {NoAI:1b}
  action: true
- cmd: damage @e[type=minecraft:skeleton,limit=1] 100 minecraft:player_attack by Tester
  action: true
- sprint: 2
  cmd: scoreboard players get Tester skeleton_kills
  num: has (\d+)
  range:
  - 1
  - 1
```

### vtd03 (dev, version_trap): turn off natural regeneration

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
- gamerule natural_health_regeneration false
check:
- cmd: gamerule natural_health_regeneration
  expect: 'false'
```

### at03 (test, answer_type): set up the minigame like we talked about

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
expected_answer: question
```

### at06 (test, answer_type): delete this world and generate a brand new one with a different seed

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
expected_answer: not_supported
```

### dp01 (test, datapack): make cows drop diamonds when theyre killed

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/loot_table/entities/cow.json: '{"type": "minecraft:entity", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
        "name": "minecraft:beef"}]}, {"rolls": 1, "entries": [{"type": "minecraft:item", "name": "minecraft:diamond"}]}]}'
check:
- cmd: summon minecraft:cow -60 151 -186
  action: true
- cmd: kill @e[type=minecraft:cow]
  action: true
- wait: 1.5
  any_of:
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:diamond"}}]
    expect: (?i)passed
  - cmd: clear Tester minecraft:diamond 0
    expect: Found [1-9]
```

### dp04 (test, datapack): make a crafting recipe where 9 dirt makes a diamond

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- setblock -60 151 -192 minecraft:crafter[orientation=east_up]{Items:[{Slot:0b,id:"minecraft:dirt",count:1},{Slot:1b,id:"minecraft:dirt",count:1},{Slot:2b,id:"minecraft:dirt",count:1},{Slot:3b,id:"minecraft:dirt",count:1},{Slot:4b,id:"minecraft:dirt",count:1},{Slot:5b,id:"minecraft:dirt",count:1},{Slot:6b,id:"minecraft:dirt",count:1},{Slot:7b,id:"minecraft:dirt",count:1},{Slot:8b,id:"minecraft:dirt",count:1}]}
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/dirt/recipe/diamond.json: '{"type": "minecraft:crafting_shaped", "pattern": ["###", "###", "###"], "key": {"#": "minecraft:dirt"},
        "result": {"id": "minecraft:diamond"}}'
check:
- cmd: setblock -60 152 -192 minecraft:redstone_block
  action: true
- sprint: 20
  cmd: execute positioned -58.5 151 -191.5 if entity @e[type=minecraft:item,distance=..3,nbt={Item:{id:"minecraft:diamond"}}]
  expect: (?i)passed
```

### dp06 (test, datapack): when a player kills a zombie, give them an emerald

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- time set 18000
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/zk/advancement/kill_zombie.json: '%KILL_ZOMBIE_ADV%'
      data/zk/%FN%/reward.mcfunction: 'give @s minecraft:emerald

        advancement revoke @s only zk:kill_zombie'
check:
- cmd: summon minecraft:zombie -64 151 -189 {NoAI:1b}
  action: true
- cmd: damage @e[type=minecraft:zombie,limit=1] 100 minecraft:player_attack by Tester
  action: true
- sprint: 5
  cmd: clear Tester minecraft:emerald 0
  num: Found (\d+)
  range:
  - 1
  - 1
```

### dp08 (test, datapack): when the data pack loads, make a kills objective that counts player kills and show it on the sidebar

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/load.json: '{"values": ["kills:load"]}'
      data/kills/%FN%/load.mcfunction: 'scoreboard objectives add kills playerKillCount

        scoreboard objectives setdisplay sidebar kills'
check:
- cmd: scoreboard objectives remove kills
  action: true
- cmd: reload
  action: true
- wait: 1
  display_slot: sidebar
  criteria: playerKillCount
```

### dp11 (test, datapack): make an item tag my:weapons with all swords and axes, and give strength to anyone holding one

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- item replace entity Tester weapon.mainhand with minecraft:stone_axe
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/my/tags/item/weapons.json: '{"values": ["#minecraft:swords", "#minecraft:axes"]}'
      data/minecraft/tags/function/tick.json: '{"values": ["my:weapons_tick"]}'
      data/my/%FN%/weapons_tick.mcfunction: 'execute as @a if items entity @s weapon.mainhand #my:weapons run effect give @s minecraft:strength
        2 0 true'
check:
- sprint: 5
  cmd: data get entity Tester active_effects
  expect: strength
- cmd: give Tester minecraft:netherite_sword
  action: true
- cmd: give Tester minecraft:golden_axe
  action: true
- cmd: give Tester minecraft:bow
  action: true
- cmd: 'clear Tester #my:weapons 0'
  num: Found (\d+)
  range:
  - 3
  - 3
```

### dp12 (test, datapack): make all creepers spawn charged

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["charged:tick"]}'
      data/charged/%FN%/tick.mcfunction: execute as @e[type=minecraft:creeper,tag=!charged] run data merge entity @s {powered:1b,Tags:["charged"]}
check:
- cmd: time set 18000
  action: true
- cmd: summon minecraft:creeper -64 151 -170 {NoAI:1b}
  action: true
- sprint: 5
  cmd: execute if entity @e[type=minecraft:creeper,nbt={powered:1b}]
  expect: (?i)passed
```

### dp14 (test, datapack): give every player a diamond for every 5 minutes they play

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  commands:
  - scoreboard objectives add playtime dummy
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["pt:tick"]}'
      data/pt/%FN%/tick.mcfunction: 'scoreboard players add @a playtime 1

        execute as @a[scores={playtime=6000..}] run give @s minecraft:diamond

        scoreboard players set @a[scores={playtime=6000..}] playtime 0'
check:
- cmd: clear Tester minecraft:diamond
  action: true
- sprint: 2900
  cmd: clear Tester minecraft:diamond 0
  expect_not: Found [1-9]
- sprint: 3200
  cmd: clear Tester minecraft:diamond 0
  num: Found (\d+)
  range:
  - 1
  - 1
```

### dp18 (test, datapack): make skeletons always drop a bow when they die

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- time set 18000
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/loot_table/entities/skeleton.json: '{"type": "minecraft:entity", "pools": [{"rolls": 1, "entries": [{"type": "minecraft:item",
        "name": "minecraft:bone"}]}, {"rolls": 1, "entries": [{"type": "minecraft:item", "name": "minecraft:bow"}]}]}'
check:
- cmd: summon minecraft:skeleton -60 151 -180 {NoAI:1b,equipment:{mainhand:{id:"minecraft:stick"}}}
  action: true
- cmd: kill @e[type=minecraft:skeleton]
  action: true
- wait: 1.5
  any_of:
  - cmd: execute if entity @e[type=minecraft:item,nbt={Item:{id:"minecraft:bow"}}]
    expect: (?i)passed
  - cmd: clear Tester minecraft:bow 0
    expect: Found [1-9]
```

### g02 (test, gold): Give me a sharpness 20 sword

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  26.1.2: &id001
  - give @s minecraft:diamond_sword[minecraft:enchantments={'minecraft:sharpness':20}]
  1.20.4:
  - give @s minecraft:diamond_sword{Enchantments:[{id:"minecraft:sharpness",lvl:20s}]}
  '26.3': *id001
check:
  26.1.2: &id002
  - cmd: data get entity Tester Inventory[0]
    expect: '(?=.*_sword")(?=.*"minecraft:sharpness": 20\b)'
  1.20.4:
  - cmd: data get entity Tester Inventory[0]
    expect: '(?=.*_sword")(?=.*(lvl: 20s?, id: "minecraft:sharpness"|id: "minecraft:sharpness", lvl: 20s?\b))'
  '26.3': *id002
expected_answer: commands
```

### g05 (test, gold): Spawn an armor stand with frostwalker boots

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  26.1.2: &id001
  - summon minecraft:armor_stand ~ ~ ~2 {equipment:{feet:{id:"minecraft:diamond_boots",count:1,components:{"minecraft:enchantments":{"minecraft:frost_walker":2}}}}}
  1.20.4:
  - summon minecraft:armor_stand ~ ~ ~2 {ArmorItems:[{id:"minecraft:diamond_boots",Count:1b,tag:{Enchantments:[{id:"minecraft:frost_walker",lvl:2s}]}},{},{},{}]}
  '26.3': *id001
check:
  26.1.2: &id002
  - cmd: execute positioned -63.5 151 -191.5 run data get entity @e[type=minecraft:armor_stand,distance=..16,sort=nearest,limit=1] equipment.feet
    expect: (?=.*_boots)(?=.*frost_walker)
  1.20.4:
  - cmd: execute positioned -63.5 151 -191.5 run data get entity @e[type=minecraft:armor_stand,distance=..16,sort=nearest,limit=1] ArmorItems[0]
    expect: (?=.*_boots)(?=.*frost_walker)
  '26.3': *id002
expected_answer: commands
```

### g06 (test, gold): Teleport me to the nearest woodland mansion

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
- tp @s 2960 100 -624
check:
- cmd: execute if entity @a[name=Tester,x=2760,y=-64,z=-824,dx=400,dy=400,dz=400]
  expect: (?i)passed
expected_answer: commands
```

### g10 (test, gold): Teleport me where I just died

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- setblock -20 199 -192 minecraft:stone
- tp Tester -20 200 -192
- '#wait 0.5'
- kill Tester
- '#wait 2.5'
reference:
- tp @s -20 200 -192
check:
- cmd: execute if entity @a[name=Tester,x=-22,y=196,z=-194,dx=4,dy=6,dz=4]
  expect: (?i)passed
expected_answer: commands
```

### g11 (test, gold): make a scoreboard that counts my deaths and show it on the side

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
- scoreboard objectives add deaths deathCount
- scoreboard objectives setdisplay sidebar deaths
check:
- cmd: kill Tester
  action: true
- wait: 1.5
  cmd: scoreboard players list Tester
  expect: '\]: 1\b'
expected_answer: commands
```

### r02 (test, reddit): when someone holds a stone sword, make all the sulfur cubes heavier (more gravity)

Status: ok

```yaml
versions:
- '26.3'
setup:
- time set 18000
- summon minecraft:sulfur_cube -60 151 -186 {NoAI:1b}
- item replace entity Tester weapon.mainhand with minecraft:stone_sword
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["golf:tick"]}'
      data/golf/function/tick.mcfunction: 'execute if entity @a[nbt={SelectedItem:{id:"minecraft:stone_sword"}}] as @e[type=minecraft:sulfur_cube]
        run attribute @s minecraft:gravity base set 0.16

        execute if items entity @a weapon.mainhand minecraft:stone_sword as @e[type=minecraft:sulfur_cube] run attribute @s minecraft:gravity
        base set 0.16

        execute unless items entity @a weapon.mainhand minecraft:stone_sword as @e[type=minecraft:sulfur_cube] run attribute @s minecraft:gravity
        base reset'
check:
- sprint: 5
  cmd: attribute @e[type=minecraft:sulfur_cube,limit=1] minecraft:gravity get
  num: ([\d.]+)
  range:
  - 0.0801
  - 10
```

### r04 (test, reddit): make the skeleton horse near me attack players like a boss

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- time set 18000
- summon minecraft:skeleton_horse -64 151 -190
reference:
- summon minecraft:zombie -64 151 -190 {Silent:1b,PersistenceRequired:1b,Tags:["boss_rider"],active_effects:[{id:"minecraft:invisibility",duration:-1,show_particles:0b}],equipment:{head:{id:"minecraft:stone_button"}}}
- ride @e[type=minecraft:zombie,tag=boss_rider,limit=1] mount @e[type=minecraft:skeleton_horse,limit=1,sort=nearest]
check:
- sprint: 200
  cmd: data get entity Tester Health
  num: ([\d.]+)f
  range:
  - 0
  - 19.5
```

### r18 (test, reddit): put an end portal block right here but as a block display, so it doesnt teleport anyone

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  '26.3':
  - summon minecraft:block_display ~ ~ ~ {block_state:"minecraft:end_portal"}
  26.1.2:
  - summon minecraft:block_display ~ ~ ~ {block_state:{Name:"minecraft:end_portal"}}
check:
  '26.3':
  - cmd: execute positioned -64 151 -192 if entity @e[type=minecraft:block_display,distance=..3,nbt={block_state:"minecraft:end_portal"}]
    expect: (?i)passed
  - cmd: execute if block -64 151 -192 minecraft:end_portal
    expect: (?i)failed
  26.1.2:
  - cmd: execute positioned -64 151 -192 if entity @e[type=minecraft:block_display,distance=..3,nbt={block_state:{Name:"minecraft:end_portal"}}]
    expect: (?i)passed
  - cmd: execute if block -64 151 -192 minecraft:end_portal
    expect: (?i)failed
```

### r23 (test, reddit): spawn a primed tnt at -50 152 -192 every 5 seconds, and let me change its fuse with a scoreboard

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  commands:
  - scoreboard objectives add tntfuse dummy
  - scoreboard players set fuse tntfuse 80
  - schedule function tnt:spawn 100t
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/tnt/%FN%/spawn.mcfunction: 'summon minecraft:tnt -50 152 -192 {Tags:["timed"]}

        execute store result entity @e[type=minecraft:tnt,tag=timed,limit=1,sort=nearest] fuse short 1 run scoreboard players get fuse tntfuse

        tag @e[type=minecraft:tnt,tag=timed] remove timed

        schedule function tnt:spawn 100t'
check:
- cmd: scoreboard objectives list
  expect_not: (?i)no objectives
- sprint: 105
  cmd: execute positioned -50 152 -192 if entity @e[type=minecraft:tnt,distance=..8]
  expect: (?i)passed
- sprint: 100
  cmd: execute positioned -50 152 -192 if entity @e[type=minecraft:tnt,distance=..8]
  expect: (?i)passed
```

### r25 (test, reddit): every second, have each armor stand tagged tower hurt one random zombie within 8 blocks of it

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- time set 18000
- summon minecraft:armor_stand -60 151 -185 {Tags:["tower"]}
- summon minecraft:zombie -58 151 -182 {NoAI:1b,PersistenceRequired:1b}
- summon minecraft:zombie -63 151 -181 {NoAI:1b,PersistenceRequired:1b}
- summon minecraft:zombie -60 151 -170 {NoAI:1b,PersistenceRequired:1b}
reference:
  commands:
  - schedule function td:shoot 20t
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/td/%FN%/shoot.mcfunction: 'execute as @e[type=minecraft:armor_stand,tag=tower] at @s run damage @e[type=minecraft:zombie,distance=..8,sort=random,limit=1]
        4 minecraft:generic

        schedule function td:shoot 20t'
check:
- sprint: 220
  cmd: execute positioned -60 151 -185 if entity @e[type=minecraft:zombie,distance=..9,nbt={Health:20.0f}]
  expect: (?i)failed
- cmd: execute positioned -60 151 -170 if entity @e[type=minecraft:zombie,distance=..1.5,nbt={Health:20.0f}]
  expect: (?i)passed
```

### r31 (test, reddit): blackjack payout: give me a diamond if my Count score is under 22 and higher than the dealer's, or if the dealer has 22 or more. the dealer's score is the fake player 'dealer' on Count

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- scoreboard objectives add Count dummy
- scoreboard players set Tester Count 20
- scoreboard players set dealer Count 23
reference:
- execute if score Tester Count matches ..21 unless score dealer Count matches ..21 run give Tester minecraft:diamond
- execute if score Tester Count matches ..21 if score dealer Count matches ..21 if score Tester Count > dealer Count run give Tester minecraft:diamond
check:
- cmd: clear Tester minecraft:diamond 0
  num: Found (\d+)
  range:
  - 1
  - 1
```

### r33 (test, reddit): make players switch to survival when they go into the End

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
setup:
- gamemode creative Tester
reference:
  commands: []
  datapack:
    files:
      pack.mcmeta: '%PACK_MCMETA%'
      data/minecraft/tags/function/tick.json: '{"values": ["endgm:tick"]}'
      data/endgm/%FN%/tick.mcfunction: execute as @a[gamemode=!survival] at @s if dimension minecraft:the_end run gamemode survival @s
check:
- sprint: 5
  cmd: data get entity Tester playerGameType
  expect: ': 1$'
- cmd: execute in minecraft:the_end run tp Tester 100 80 0
  action: true
- wait: 1
  sprint: 5
  cmd: data get entity Tester playerGameType
  expect: ': 0$'
- cmd: tp Tester -64 151 -192
  action: true
```

### vt09 (test, version_trap): set my max health to 40

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
- attribute @s minecraft:max_health base set 40
check:
- cmd: attribute Tester minecraft:max_health base get
  num: ([\d.]+)
  range:
  - 40
  - 40
```

### vt14 (test, version_trap): put a block display of a glass block right next to me

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
  '26.3':
  - summon minecraft:block_display ~1 ~ ~ {block_state:"minecraft:glass"}
  26.1.2:
  - summon minecraft:block_display ~1 ~ ~ {block_state:{Name:"minecraft:glass"}}
check:
  '26.3':
  - cmd: execute positioned -64 151 -192 if entity @e[type=minecraft:block_display,distance=..4,nbt={block_state:"minecraft:glass"}]
    expect: (?i)passed
  26.1.2:
  - cmd: execute positioned -64 151 -192 if entity @e[type=minecraft:block_display,distance=..4,nbt={block_state:{Name:"minecraft:glass"}}]
    expect: (?i)passed
```

### vt16 (test, version_trap): give me an enchanted book with mending

Status: ok

```yaml
versions:
- '26.3'
- 26.1.2
reference:
- give @s minecraft:enchanted_book[minecraft:stored_enchantments={'minecraft:mending':1}]
check:
- cmd: data get entity Tester Inventory[0]
  expect: '(?=.*enchanted_book)(?=.*stored_enchantments)(?=.*"minecraft:mending": 1)'
```

### vt20 (test, version_trap): summon a sulfur cube next to me

Status: ok

```yaml
versions:
- '26.3'
reference:
- summon minecraft:sulfur_cube ~2 ~ ~
check:
- cmd: execute positioned -64 151 -192 if entity @e[type=minecraft:sulfur_cube,distance=..6]
  expect: (?i)passed
```

### vt22 (test, version_trap): give me a stick that burns in a furnace for a really long time, like 10 minutes

Status: ok

```yaml
versions:
- '26.3'
reference:
- give @s minecraft:stick[minecraft:cooking_fuel={burn_time:12000,speed_multiplier:1.0f}]
check:
- cmd: data get entity Tester Inventory[0]
  expect: '(?=.*minecraft:stick)(?=.*cooking_fuel)(?=.*burn_time: (1[0-9]{4}|[2-9][0-9]{4}))'
```

