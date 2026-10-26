package com.realikun.aicommand.reference;

/**
 * Minecraft 26.1 精确指令格式参考表（Wiki 官方示例交叉验证版）。
 */
public class MinecraftCommands {

	public static String generateCommandReference() {
		return """
=== Minecraft 26.1 指令格式参考 ===

【⚠ 物品数据组件系统 — 最重要！】
格式: item_id[component=value,...]
组件名可省略minecraft:前缀。方括号[]定界组件，花括号{}用于组件值内部。
⚠ /give可以设置任意附魔等级(255+)，不受附魔台/anvil上限限制！

Wiki官方示例(逐字照搬):
  /give @p dirt 64
  /give @a potion[potion_contents={potion:"minecraft:night_vision"}]
  /give @s iron_shovel[can_break={blocks:"minecraft:grass_block"}] 1
  /give @p diamond_sword[lore=["Sword"]] 1
  /give @s diamond_sword[enchantments={"minecraft:sharpness":10}]
  /give @s diamond_block[can_place_on={blocks:"minecraft:dirt"},can_break={blocks:"minecraft:quartz_block"}] 1
  /give @a potion[potion_contents={custom_effects:[{id:"minecraft:wither",amplifier:1b,duration:420}],custom_color:5653821},custom_name={type:"text",text:"衰变药水",italic:false},enchantments={"minecraft:knockback":10}] 1
  /give @s chest[block_entity_data={id:"chest",LootTable:"chests/village/village_armorer"}] 1
  或: /give @s chest[container_loot={loot_table:"chests/village/village_armorer"}] 1
  /give @s wooden_pickaxe[damage=58] 1
  /give @s diamond_sword[unbreakable={}] 1
  /give @p diamond_sword[attribute_modifiers=[{type:"max_health",slot:"hand",id:"custom:hp",amount:100,operation:"add_value"}]]

组合示例(附魔+名称+描述+属性):
  /give @p diamond_pickaxe[enchantments={"minecraft:efficiency":255,"minecraft:fortune":255,"minecraft:unbreaking":255,"minecraft:mending":1,"minecraft:silk_touch":1},custom_name={type:"text",text:"金色IKUN",color:"gold",italic:false},lore=["神剑"],attribute_modifiers=[{type:"max_health",slot:"hand",id:"custom:hp",amount:100,operation:"add_value"}]] 1

常用组件(均可省略minecraft:前缀):
  enchantments={"id":level,...}           附魔(数值无天花板,可255+)
  custom_name={type:"text",text:"名称"}  显示名称(文本组件)
  item_name={type:"text",text:"名称"}     默认名称(文本组件,同custom_name格式)
  lore=["文本1","文本2"]                  描述(纯字符串数组,不套JSON)
  attribute_modifiers=[{type:"属性ID",slot:"槽位",id:"唯一id",amount:数值,operation:"运算"}]
    槽位: hand mainhand offhand head chest legs feet any
    运算: add_value add_multiplied_base add_multiplied_total
    属性ID: max_health movement_speed attack_damage attack_speed armor armor_toughness knockback_resistance luck
  damage=N                               已消耗耐久值
  max_damage=N                           最大耐久
  unbreakable={}                         无法破坏
  can_place_on={blocks:"方块ID"}         可放置方块
  can_break={blocks:"方块ID"}            可破坏方块
  potion_contents={potion:"药水ID"}     指定药水
  potion_contents={custom_effects:[{id:"效果",amplifier:Nb,duration:N}],custom_color:N}  自定义效果
  container_loot={loot_table:"战利品表"} 容器战利品
  block_entity_data={id:"实体",...}     方块实体NBT

MC 26.1: diamond_sword[enchantments={"minecraft:sharpness":5}]

/give <targets> <item>[components] [<count>]
/clear [<targets>] [<item>] [<maxCount>]
/item replace entity|block <targets>|<pos> <slot> with <item>[components] [<count>]
/item replace entity|block <targets>|<pos> <slot> from block|entity <source> <sourceSlot> [<modifier>]
/item modify entity|block <targets>|<pos> <slot> <modifier>

【游戏模式】
/gamemode <survival|creative|adventure|spectator> [<target>]
/defaultgamemode <survival|creative|adventure|spectator>

【实体 — summon用{}NBT, 不用[]组件!】
/kill [<targets>]
/summon <entity> [<pos>]
/summon <entity> <pos> <nbt>
  ⚠ MC26.1源码NBT标签(一字不能错):
    CamelCase: Pos Motion Rotation Fire Air OnGround Invulnerable PortalCooldown
              CustomName CustomNameVisible Silent NoGravity Glowing TicksFrozen
              HasVisualFire Tags Passengers Health Health HurtTime HurtByTimestamp
              DeathTime AbsorptionAmount FallFlying Brain CanPickUpLoot
              PersistenceRequired LeftHanded DeathLootTable DeathLootTableSeed NoAI UUID
    snake_case: fall_distance equipment attributes drop_chances active_effects
               sleeping_pos home_radius home_pos locator_bar_icon
  Wiki示例:
    /summon creeper ~ ~ ~ {powered:1b,CustomName:"充能苦力怕"}
    /summon zombie ~ ~ ~ {CustomName:"§c§lBOSS"}          ← CustomName颜色用§: §6金§c红§a绿§b天蓝§e黄§d粉§l粗§o斜
    /summon spider ~ ~ ~ {Passengers:[{id:"minecraft:skeleton",equipment:{mainhand:{id:"minecraft:bow",count:1}}}]}
    /summon item ~ ~ ~ {Item:{id:"minecraft:diamond",count:64}}
    /summon skeleton ~ ~ ~ {NoAI:1b,Rotation:[90F,0F]}
    /summon pig ~ ~ ~ {Motion:[0d,5d,0d]}
    /summon zombie ~ ~ ~ {Age:-1,equipment:{head:{id:"diamond_helmet"}},attributes:[{id:"scale",base:0.1d}]}
    /summon zombie ~ ~ ~ {Health:100f,attributes:[{id:"max_health",base:100d}]}    ← 自定义血量需同时设Health和attributes
    /summon pig ~ ~ ~ {Age:-1,AgeLocked:1b}    ← MC26.1用Age(负=幼年),不用IsBaby
    /summon zombie ~ ~ ~ {attributes:[{id:"max_health",base:100d},{id:"scale",base:2d},{id:"movement_speed",base:0.5d}]}
  attributes源码结构: AttributeInstance.Packed{id(注册名),base(double,需d后缀),modifiers(可选数组)}
  modifiers: [{id:"命名空间:名",amount:值d,operation:"add_value|add_multiplied_base|add_multiplied_total"}]
  大小写: id/base/count/amount全小写, CustomName/IsBaby/NoAI/Passengers/Item首字母大写
  后缀: b=byte d=double F=float 无后缀=int
/damage <target> <amount> [<damageType>] [at <location>]
/damage <target> <amount> [<damageType>] [by <entity>] [from <source>]
/tag <targets> add|remove <name>
/tag <targets> list
/ride <target> mount <vehicle>
/ride <target> dismount
/swing [<targets>]
/swing <targets> mainhand|offhand
/spectate [<target>]

【状态效果】
/effect give <targets> <effect> [<seconds>] [<amplifier>] [<hideParticles>]
  seconds可用infinite。amplifier从0开始(0=I级)。hideParticles: true/false
/effect clear [<targets>] [<effect>]

【附魔(手持物品)】
/enchant <targets> <enchantment> [<level>]

【传送 & 定位】
/tp [<targets>] <location|destination>
/locate structure|biome|poi <id>

【旋转】
/rotate <target> <rotation>
/rotate <target> facing entity <facingEntity> [<anchor>]
/rotate <target> facing <lookPos>

【时间】
/time set <time> {1000=白天 13000=黑夜 6000=正午 18000=午夜}
/time set <timemarker> {day night noon midnight}
/time add <time>
/time query gametime
/time [of <clock>] pause|resume
/time [of <clock>] rate <rate> {0.00001~1000}
时间单位: d=24000刻 s=20刻 t=1刻(默认)

【天气】
/weather <clear|rain|thunder> [<duration>]

【Tick控制】
/tick query
/tick rate <rate> {1.0~10000.0}
/tick freeze|unfreeze
/tick step [<time>] {冻结后可用}
/tick step stop
/tick sprint [<time>]
/tick sprint stop

【游戏规则 — MC 1.21+ gamerule(snake_case)】
/gamerule <rule> [<value>]
全部26条: advance_time natural_health_regeneration mob_griefing keep_inventory tnt_explodes command_block_output max_entity_cramming respawn_radius send_command_feedback do_fire_tick do_mob_spawning do_weather_cycle random_tick_speed do_immediate_respawn do_vines_spread do_warden_spawning fall_damage fire_damage freeze_damage do_limited_crafting max_command_fork_count max_command_chain_length players_sleeping_percentage do_patrol_spawning do_trader_spawning water_source_conversion
全部使用snake_case命名

【难度 & 经验 & 种子】
/difficulty [peaceful|easy|normal|hard] {Java版不支持数字或缩写}
/seed
/xp add <targets> <amount> [points|levels]
/xp set <targets> <amount> [points|levels]
/xp query <targets> <points|levels>

【属性(1.21.2+ 操作名和属性ID已变更)】
/attribute <target> <attribute> get [<scale>]
/attribute <target> <attribute> base get [<scale>]
/attribute <target> <attribute> base reset
/attribute <target> <attribute> base set <value>
/attribute <target> <attribute> modifier add <id> <value> <add_value|add_multiplied_total|add_multiplied_base>
/attribute <target> <attribute> modifier remove <id>
/attribute <target> <attribute> modifier value get <id> [<scale>]
属性ID: max_health movement_speed attack_damage attack_speed armor armor_toughness knockback_resistance luck

【重生点】
/spawnpoint [<targets>] [<pos>] [<angle>]
/setworldspawn [<pos>] [<angle>]

【战利品】
/loot give <players> fish|loot|kill|mine <source>...
/loot spawn|insert <pos> fish|loot|kill|mine <source>...
/loot replace block|entity <target> <slot> [<count>] fish|loot|kill|mine <source>...

【建筑】
/fill <from> <to> <block> [outline|hollow|destroy|strict|replace|keep]
/fill <from> <to> <block> replace <filter> [outline|hollow|destroy|strict]
/clone [from <sourceDimension>] <begin> <end> [to <targetDimension>] <destination> [strict] [replace|masked] [force|move|normal]
/clone [from <sourceDimension>] <begin> <end> [to <targetDimension>] <destination> [strict] filtered <filter> [force|move|normal]
/setblock <pos> <block> [destroy|keep|replace]
  ⚠ 方块状态用[]: chest[facing=north]  NBT用{}: birch_sign{front_text:{...}}
/place feature <feature> [<pos>]
/place jigsaw <pool> <target> <max_depth> [<pos>]
/place structure <structure> [<pos>]
/place template <template> [<pos>] [<rotation>] [<mirror>] [<integrity>] [<seed>] [strict]
/forceload add|remove <from> [<to>]
/forceload remove all
/forceload query [<pos>]

【世界边界】
/worldborder add|set <distance> [<time>]
/worldborder center <pos>
/worldborder damage amount|buffer <value>
/worldborder get
/worldborder warning distance|time <value>

【粒子 & 音效】
/particle <name> [<pos>] [<delta>] [<speed>] [<count>] [force|normal] [<viewers>]
/playsound <sound> [<category>] [<targets>] [<pos>] [<volume>] [<pitch>] [<minVolume>]
/stopsound <targets> [<source>] [<sound>]

【标题 & 对话框】
/title <targets> clear|reset
/title <targets> title|subtitle|actionbar <jsonText>
  jsonText例子: {"text":"标题","color":"gold","bold":true}
/title <targets> times <fadeIn> <stay> <fadeOut>
/dialog show <targets> <dialog>
/dialog clear <targets>

【Boss血条】
/bossbar add <id> <name>
/bossbar remove|list <id>
/bossbar get <id> <max|players|value|visible>
/bossbar set <id> color <blue|green|pink|purple|red|white|yellow>
/bossbar set <id> max|name|value|visible <value>
/bossbar set <id> players [<targets>]
/bossbar set <id> style <notched_6|notched_10|notched_12|notched_20|progress>

【记分板 & 触发器】
/scoreboard objectives add|remove|list|modify|setdisplay ...
/scoreboard players add|remove|set|reset|get|list|operation|display ...
/trigger <objective> [add <value>|set <value>]

【队伍 & 消息】
/team add|remove|join|leave|modify|list|empty ...
/say <message>
/msg <targets> <message> (别名: /tell /w)
/teammsg <message> (别名: /tm)
/tellraw <targets> <jsonMessage>
/me <action>
/list [uuids]

【NBT数据操作】
/data get entity|block|storage <target> [<path>] [<scale>]
/data merge entity|block|storage <target> <nbt>
/data modify entity|block|storage <target> <path> <set|append|prepend|merge|string> <value|from|string ...>
  示例: data modify entity @s Items[0].components.damage set value 700

【函数 & 数据包】
/function <name> [<arguments>|with <source> [<path>]]
/datapack enable|disable <name> [...]
/datapack list [available|enabled]
/schedule function <function> <time> [append|replace]
/schedule clear <function>
/reload
/recipe give|take <targets> <recipe|*>

【随机数 & 执行控制】
/random value|roll <range> [<sequence>] {range: 0..100 5..10 ..50 1000..}
/random reset *|<sequence> [<seed> [<includeWorldSeed> [<includeSequenceId>]]]
/execute ... run <command>
  修饰: align anchored as at facing in on positioned rotated summon
  条件: if|unless biome block blocks data dimension entity loaded predicate score stopwatch
  存储: store result|success block entity storage bossbar score ...
/return <value>|fail|run <command>

【进度】
/advancement grant|revoke <targets> everything|only|from|until|through <advancement> [<criterion>]

【路径点 & 计时器 (26.1)】
/waypoint list
/waypoint modify <entity> color <color>|hex <hex>|reset
/waypoint modify <entity> style reset|set <style>
/stopwatch create|query|restart|remove <id>
/stopwatch query <id> [<scale>]

【管理员】
/ban|kick|op|deop <targets> [<reason>]
/ban-ip <target> [<reason>]   /pardon|pardon-ip <target>
/banlist [ips|players]
/whitelist add|remove <player>  /whitelist list|on|off|reload
/stop   /save-all|save-off|save-on   /setidletimeout <minutes>
/transfer <hostname> <port> [<targets>]

【MC 26.1 注册表】

所有实体(用于/summon, @e[type=]):
allay, armadillo, axolotl, bat, bee, blaze, bogged, breeze, camel, camel_husk, cat, cave_spider, chicken, cod, copper_golem, cow, creaking, creeper, dolphin, donkey, drowned, elder_guardian, enderman, endermite, ender_dragon, evoker, fox, frog, ghast, happy_ghast, glow_squid, goat, guardian, hoglin, horse, husk, iron_golem, llama, magma_cube, mooshroom, mule, nautilus, ocelot, panda, parched, parrot, phantom, pig, piglin, piglin_brute, pillager, polar_bear, pufferfish, rabbit, ravager, salmon, sheep, shulker, silverfish, skeleton, skeleton_horse, slime, sniffer, snow_golem, spider, squid, stray, strider, tadpole, trader_llama, tropical_fish, turtle, vex, villager, vindicator, wandering_trader, warden, witch, wither, wither_skeleton, wolf, zoglin, zombie, zombie_horse, zombie_nautilus, zombie_villager, zombified_piglin
特殊实体: lightning_bolt, tnt, tnt_minecart, end_crystal, fireball, small_fireball, dragon_fireball, breeze_wind_charge, wind_charge, item, armor_stand, item_frame, glow_item_frame, painting, falling_block, fishing_bobber, chest_minecart, hopper_minecart, furnace_minecart, spawner_minecart, command_block_minecart, area_effect_cloud, evoker_fangs, shulker_bullet, wither_skull, llama_spit, eye_of_ender, ender_pearl, egg, snowball, experience_bottle, firework_rocket, leash_knot, marker, interaction, item_display, block_display, text_display, ominous_item_spawner, trident, arrow, spectral_arrow, experience_orb, mannequin

所有附魔(用于/enchant和enchantments组件):
aqua_affinity, bane_of_arthropods, binding_curse, blast_protection, breach, channeling, density, depth_strider, efficiency, feather_falling, fire_aspect, fire_protection, flame, fortune, frost_walker, impaling, infinity, knockback, looting, loyalty, luck_of_the_sea, lure, mending, multishot, piercing, power, projectile_protection, protection, punch, quick_charge, respiration, riptide, sharpness, silk_touch, smite, soul_speed, sweeping_edge, swift_sneak, thorns, unbreaking, vanishing_curse, wind_burst

所有状态效果(用于/effect):
absorption, bad_omen, blindness, darkness, dolphin_grace, fire_resistance, glowing, haste, health_boost, hero_of_the_village, hunger, infested, instant_damage, instant_health, invisibility, jump_boost, levitation, luck, mining_fatigue, nausea, night_vision, oozing, poison, raid_omen, regeneration, resistance, saturation, slowness, slow_falling, speed, strength, trial_omen, unluck, water_breathing, weakness, weaving, wind_charged, wither

MC 26.1 新增: happy_ghast, bogged, breeze, camel_husk, creaking, copper_golem, mannequin, nautilus, parched, zombie_nautilus, ominous_item_spawner(实体); mace, breeze_rod, copper_spear, copper_helmet, ominous_bottle, trial_key, ominous_trial_key, copper_chest, copper_golem_statue, open_eyeblossom, closed_eyeblossom, firefly_bush, white_harness, copper_torch, heavy_core, creaking_heart, pale_oak_*, resin_*, copper_nautilus_armor, nautilus_armor, spear, harness, dry_short_grass, dry_tall_grass, short_dry_grass, tall_dry_grass, bush, golden_dandelion, wildflowers, leaf_litter(物品)

【坐标与选择器】
坐标: ~相对 ^视线 绝对坐标 如: ~ ~5 ~  ^ ^ ^10  100 64 -50
选择器: @p @a @r @s @e
参数: type= distance=..10 limit=5 sort=nearest|arbitrary|random
     level=1.. gamemode=survival tag= name= scores={obj=1..}

【中文昵称速查】
小黑=enderman 小白=skeleton jj怪=creeper 铁哥=iron_golem 猪人=zombified_piglin
蛮兵=piglin_brute 合金=netherite 辣条=rotten_flesh 屎=dirt 钻需=diamond
Notch苹果=enchanted_golden_apple 翅膀=elytra 图腾=totem_of_undying 重锤=mace
速度=迅捷=speed 回血=regeneration 急迫=haste 反胃=nausea 发光=glowing 漂浮=levitation
材料缩写: 木=wooden 石=stone 铁=iron 金=golden 钻=diamond 合金=netherite 铜=copper
工具: 剑=sword 镐=pickaxe 斧=axe 铲=shovel 锄=hoe
防具: 头盔=helmet 胸甲=chestplate 护腿=leggings 靴子=boots
默认: 只说"剑"→diamond_sword 只说"套"→netherite套 没说材料→默认钻石

【核心规则】
1. /give 物品组件用[]方括号
2. 组件名可省略minecraft:前缀(enchantments≡minecraft:enchantments)
3. /give可设置任意附魔等级(255+), 不受附魔台限制
4. lore是字符串数组: lore=["一行","二行"], 不是JSON对象数组
5. attribute_modifiers中的type用无前缀属性ID: max_health(不是generic.max_health!)
6. 药水amplifier用byte后缀: amplifier:1b
7. summon NBT大小写严查: id/base/count全小写, CustomName/IsBaby/NoAI首字母大写
8. summon NBT数值必须带后缀: base:0.1d IsBaby:1b Motion:[0d,5d,0d]
""";
	}
}
