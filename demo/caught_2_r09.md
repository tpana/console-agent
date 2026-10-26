# S/E catches its own mistake: r09 (Minecraft 26.3)

**r09** (reddit, S/E, Minecraft 26.3): "summon an ender pearl that will teleport me when it lands, about 10 blocks east of me"

- Turn 1: _An ender pearl needs an owner to teleport, so I'll check the entity schema first._
  - `search` {"query": "ender_pearl entity NBT owner"}
    → # Entity data (NBT) minecraft:ender_pearl [Minecraft 26.3] Fields for /summon minecraft:ender_pearl ~ ~ ~ {...} and /data on this entity. struct ender_pearl {   Item?: ItemStack  // Item representation of the projectile. } Inherited from Throwable: Pos?, Motion?, Rotation?, fall_distance?, Fire?, Air?, HasVisualFire?, OnGround?, NoGravity?, Invulnerable?, invulnerable_time?, PortalCooldown?, UUID?, CustomName?, CustomNameVisible?, Silent?, Passengers?, Glowing?, Tags?, Team?, data?, TicksFrozen?
- Turn 2: _The Owner is stored as a UUID int array. I'll copy Tester's UUID onto the pearl after summoning it._
  - `try` {"commands": ["summon minecraft:ender_pearl ~10 ~1 ~ {Tags:[\"mypearl\"],NoGravity:0b}", "data modify entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner set from entity @s UUID"], "checks": ["execute if entity @e[type=minecraft:ender_pearl,tag=mypearl]", {"cmd": "data get entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner", "expect": "\\["}], "fast_forward_ticks": 60}
    → > summon minecraft:ender_pearl ~10 ~1 ~ {Tags:["mypearl"],NoGravity:0b} [parsed] Summoned new Thrown Ender Pearl > data modify entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner set from entity @s UUID [parsed] Modified entity data of Thrown Ender Pearl (ran 60 ticks in 0.1s) check "execute if entity @e[type=minecraft:ender_pearl,tag=mypearl]": FAIL () check {"cmd": "data get entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner", "expect": "\\["}: FAIL () (sandbox reset; 
- Turn 3: _The pearl is gone after 60 ticks, as expected, because it landed. I'll check whether Tester was teleported._
  - `try` {"commands": ["summon minecraft:ender_pearl ~10 ~1 ~ {Tags:[\"mypearl\"]}", "data modify entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner set from entity @s UUID"], "checks": ["execute unless entity @e[type=minecraft:ender_pearl,tag=mypearl]", "execute if entity @s[x=-55,y=140,z=-200,dx=20,dy=20,dz=16]", "execute unless entity @s[x=-64.6,y=151,z=-192.6,dx=1,dy=1,dz=1]"], "fast_forwa
    → > summon minecraft:ender_pearl ~10 ~1 ~ {Tags:["mypearl"]} [parsed] Summoned new Thrown Ender Pearl > data modify entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner set from entity @s UUID [parsed] Modified entity data of Thrown Ender Pearl (ran 60 ticks in 0.1s) check "execute unless entity @e[type=minecraft:ender_pearl,tag=mypearl]": PASS (Test passed) check "execute if entity @s[x=-55,y=140,z=-200,dx=20,dy=20,dz=16]": PASS (Test passed. Count: 1) check "execute unless entity @s[x
- Turn 4: _The pearl landed and Tester was teleported to the east._
  - `submit` {"answer": {"type": "commands", "commands": ["summon minecraft:ender_pearl ~10 ~1 ~ {Tags:[\"mypearl\"]}", "data modify entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner set from entity @s UUID"]}, "checks": ["execute unless entity @e[type=minecraft:ender_pearl,tag=mypearl]", "execute if entity @s[x=-55,y=140,z=-200,dx=20,dy=20,dz=16]", "execute unless entity @s[x=-64.6,y=151,z=-192.
    → Submitted.

Final answer: `{"type": "commands", "commands": ["summon minecraft:ender_pearl ~10 ~1 ~ {Tags:[\"mypearl\"]}", "data modify entity @e[type=minecraft:ender_pearl,tag=mypearl,limit=1] Owner set from entity @s UUID"]}`
Its own checks on the graded world: some fail
Hidden check: **passed**
