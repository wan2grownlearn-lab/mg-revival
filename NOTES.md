# Monster Galaxy local revival: research notes

Personal, offline use only. Goal: run the original client against a stand-in server on this PC.

## What's here
- `monster galaxy complete assets/completo/`: original client. `Main.swf` (Flex 4, built 12 Nov 2012) plus about 16k assets.
- `tools/`: portable Java 21 (Temurin JRE) and JPEXS FFDec 26.6.0.
- `decompiled/Main/scripts/`: decompiled ActionScript for Main.swf (1142 classes).
- `decompiled/map_01/`: decompiled world map 1.

## How the client starts (gaia/moga/app/controller/ConfigureCommand.as)
- Flashvars: `v` (cache version) and `appVars` (a JSON string). The main keys are `user_id`, `gsi_url`, `picture`, `new_user` and `permissions.data[0]`.
- The asset host is the folder Main.swf is loaded from, so serving the `completo` folder over HTTP makes assets load relative to it.
- Server URL is `gsi_url + ".gaiaonline.com/chat/gsi/index.php"` (gaia/lib/gsi/GSIGateway.as, useNonEncodedURL=true).
  Set gsi_url to something like `http://localhost:8000/x` and the local server catches that path. No hosts-file edit needed.

## Wire protocol
- POST form fields: `m` = JSON `[[methodId, [args...]], ...]`, `v` = "json", `X` = timestamp. Optional `?v_publisher=`.
- Response: JSON `[[methodId, success(bool), data], ...]`.
- Method IDs (com/gaiaonline/monster/service/GSIDataService.as):
  - 6800 GET_USER_DATA, 6801 GET_WORLD_DATA, 6802 TRAVEL_TO_LOCATION, 6803 GET_STORE, 6804 GET_MONSTER_DEX_DATA
  - 6805 HANDLE_MONSTER_ACTION, 6806 GET_FRIEND_DATA, 6808 GET_USER_PREFS, 6809 HANDLE_DECORATIONS
  - 6810 HANDLE_BATTLE (sub-commands: 1 start, 2 attack, 4 run, 5 item, 6 tap out, 7 tame, 8 whistle, 9 status, 10 status update)
  - 6811 RELEASE_MOGA, 6812 HANDLE_QUEST, 6815 HANDLE_USER_ACTION, 6816 INIT_USER (1 get zodiacs, 2 set zodiac/create user)
  - 6818 NODE_MASTERY, 6819 DAILY_REWARD, 6820 MAKE_PURCHASE, 6830 FUSE_MOGA, 6840-6842 UGC events, 6846 COLLECTIONS
  - 6850 TRACK_SESSION, 6852 PVP, 107 GET_GAIA_INFO
- Response parsers are the `*Process.as` classes (`parse()` shows the fields each one expects).

## Data: what the client has and what's missing
- Client has: names and descriptions of 406 Moga, quest text, attack names and animations (data/attacks.txt), music for each location, story dialogue, zodiac list, items text.
- Map SWFs hold the location graph as `path_A_B` symbols, for example map_01: 2-3, 2-4, 3-4, 4-5, 4-6 ...
- MISSING (server-side only): monster base stats and growth, which attacks each Moga learns, damage formulas, catch rates,
  wild encounter tables, NPC trainer teams, quest requirements and rewards, location names in world data, shop prices.
  These must be reconstructed or invented. The server computes battles; the client only plays back results.

## Progress (2026-12-09)
Working with Ruffle (web, nightly 2026-12-09) and the local server in `server/`:
- Splash, zodiac picker, starter choice and naming, account creation, story intro, scripted tutorial battle, daily reward, home ranch.
- Start: double-click `Play Monster Galaxy.bat`, or run `py -I server\server.py` and open http://127.0.0.1:8000/play.html
- Save file: `server/save.json` (delete it to start over). Request log: `server/gsi.log`.

### Server layout
- `server/server.py`: HTTP server. Serves `server/static/` first, then the game folder. Reloads game-logic modules when they change.
- `server/handlers.py`: one function per GSI method.
- `server/gamedata.py`: user data, zodiacs, starters, save format.
- `server/moga.py`: species, stats, owned-Moga JSON (GUESSED formulas).
- `server/attacks.py`: move catalog parsed from data/attacks.txt and buffs.xml (move assignment GUESSED).
- `server/world.py` + `server/data/world_graph.json`: real map graph; names, levels and unlock rules GUESSED.
- `server/static/play.html`: Ruffle page plus stubs for the old Facebook `MOGA.*` JavaScript functions.

### Client patch
Ruffle's regex engine lacks `\R` and possessive quantifiers, which broke every text data file.
`patches/fix_regex.py` rewrites ParseData and StoryModel; JPEXS `-replace` builds `server/static/Main.swf`.
The original Main.swf is untouched. Rebuild:
  tools\jre\jdk-21.0.13.1+2-jre\bin\java.exe -jar tools\ffdec\ffdec-cli.jar -replace "monster galaxy complete assets\completo\Main.swf" server\static\Main.swf gaia.moga.data.parser.ParseData patches\src\ParseData.as gaia.moga.story.model.StoryModel patches\src\StoryModel.as

### Learned facts
- Every request's first argument is a JSON `{gaia_id}` blob (GSIDataService.queue).
- New users: the original server pre-granted the tutorial Huey (28) as the 2nd Moga.
- Starters: ids 2-72 in triples, Aries first then the other signs alphabetically (Aries 2/4/6, Aquarius 8/10/12 ... Gemini 26/28/30 = Gogh/Huey/Tigon). Confirmed from the wiki.
- Tutorials: client sends bit flags 16 (nap) / 32 (whistle) but reads back names tut_2 / tut_3.
- Zone gates (WorldModel.as): 26 = Spiral Cave entrance, 128 = Citadel entrance.
- Zone id >> 1 = map file number (zone 2 -> map_01). Location background art = assets/locations/<id>BG.swf.
- Ruffle prints AS3 exceptions with stack traces in the browser console; that's the main debugging tool.

### Fan wiki data (2026-12-09)
Source: MediaWiki API at https://monstergalaxy.fandom.com/api.php (primary source for game facts).
- `wiki/fetch.py` downloads all 308 articles to `wiki/pages.json`; `wiki/build_data.py` builds:
  - `server/data/species.json`: 174 Moga with zodiac (161), rarity (99), class (71), attack/defense stars.
  - `server/data/locations.json`: names for all map nodes (wiki list order, matched to real node ids),
    wild Moga lists for 89 locations, and wiki levels for 7 (e.g. Old Dusty Trail 20, Cortex Shell 35).
- Checks: the order puts Spiral Cave at 26 and Citadel Entrance at 128, matching the client's gate ids.
- Still invented: Citadel rooms beyond the 5 named ones, Spiral Cave stops past Mushroom Alley,
  "Citadel Hall"/"Cave Mouth", levels between wiki anchors, stats for Moga missing from the wiki.
- Wild Moga lists are not used yet (needs battles).

### Blog data (2026-12-09)
Source: Monster Galaxy Database blog feed https://monstergalaxydatabase.blogspot.com/feeds/posts/default?alt=json
(857 posts, 2011). `blog/fetch.py` -> `blog/posts.json`.
- `blog/build_moga.py` -> `server/data/blog_moga.json`: 312 Moga with sign, rarity, class, attack/defense,
  move names (physical + upgraded, zodiac + upgraded, special, other) and locations. Blog Attack/Defense
  numbers equal the client's Archetype table (class x rarity), which confirms the stat formula.
  moga.py: blog first, then wiki, then hash fallback. attacks.py: real move names; upgraded moves
  from level 15 (GUESS); specials matched to buffs for 220 of 222.
- `blog/build_quests.py` -> `server/data/quests.json`: 230 of the client's 327 quests typed
  (visit / capture / defeat N / battle at location), 88 with blog requirements, 39 with blog rewards.
  Quest names and texts come from the client. 4 story quests have hand-set locations (MANUAL, GUESSES).
- `server/quests.py`: main story chain (41 quests, ids < 100) ordered by map distance from home (GUESS).
  One active quest; visit quests complete on arrival and grant the reward. 6812 and travel replies carry
  the quest entries ({props:{id, quest_type, reward_bundle, detail_bundle}, accepted, is_complete, progress_bundle}).
  Verified in game: Find Nova offered -> travel to West Summer Road -> Quest Complete -> Capture Beefee offered.
- Capture / defeat / battle quests wait for battles. Black Gold side series (75 quests) and event quests not offered.

### Not done yet
- Travel works (2026-12-09): globe -> taxi screen (Home / Sunshire / Pueblonia / Spiral Cave / Tower) -> zone map -> stop popup with wiki name -> GO.
  6802 replies {success:{location:{id}, route:[...], events:{}}} with no battle. 6812 replies {quests: []}.
  TEMPORARY: a visit counts as a win in battle_log so the next stops unlock; remove once battles exist.
  Automation note: menu buttons animate on hover; a click without hovering first does nothing (real mouse is fine).
  Ruffle logs a harmless "Unable to instantiate display node id 25" on the map.
Real battles (6810: start, attack, capture, run), quests (6812), dex (6804),
shop and items, whistle tree, napping, XP and levelling, real base stats and move lists per Moga.

## Battle protocol (6810), read from the client (2026-12-09)
- Wild encounter starts from the travel reply: `success.battle = {battle_state:{id, battle_type, battle_start,
  battle_end:null, catch_threshold, rarity, catch_percentage}, npc_monster_roster:[moga instance...], npc:null}`
  (+ optional `success.estimates`). npc null -> wild Moga (NpcVO id -1). BattleModel.init reads this.
- Requests: 6810 args `[battle_id, command, {json}]`. Commands: 1 start {monster_id}, 2 attack {monster_id, equip_id},
  4 run {monster_id}, 5 item {applies_to, item_id, monster_id}, 6 tap out, 7 tame {monster_id, item_id:6}, 8 whistle,
  9 status, 10 status update.
- Reply data is a LIST of responses: `[{battle_state:{battle_state:{inner as above}, npc_monster_roster:[...],
  user_monster_roster:[...]}, battle_result:{...}, quests?, events?}]` (BattleResponsesModel, HandleOneBattleResponseCommand).
  Rosters are full Moga instances (factory.update) so hp/xp changes go there.
- Start (1): battle_result {success, user_monster:{id}}; if battle_result.npc_monster present the wild Moga attacks first.
- Attack (2): battle_result.user_monster / npc_monster = {attack: equip id, damage, critical 0/1, attack_miss 0/1,
  won_round, won_battle, round_start_hp, round_start_opponent_hp, mod_applied, mod_result};
  on win: battle_result.rewards = {userMogaId: {leveled_up, level, level_up_grants}} (XP shown from roster xp change).
- Run (4): battle_result.user_monster.ran_away = 1 (escaped) or 0.
- Tame (7): battle_result.user_monster.caught = 1/0; when 1, user_monster.monster_tamed = new Moga instance.
  On a miss the reply is processed like an attack (AttemptToCaptureProcess).
- Error: battle_result.error.

## Battle fixes (2026-12-09, after first hands-on test)
- Star Seed greyed out: the client (DisplayCaptureCommand_v2) disables the seed when the wild Moga's level
  is above your Moga's. Wild levels are now capped at your best Moga's level unless the stop is 3+ levels above you.
- Capture button = `battle_status.can_tame: 1` on the wild roster entry. Instance `catch_threshold` is the
  ARCHETYPE id (Archetype.getById), never overwrite it.
- Moga Cash capture (`{"master_seed":1}`) must always succeed: BuyMogaProcess has no failure path.
  It doesn't hide the HP bar (client behaviour); Star Seed success does (captureSuccess -> hideStatus).
  Cost GUESS 5+10*rarity Moga Cash, free when you have none.
- Buff/debuff moves: `user_monster.mod_applied = {"<1 player|2 npc>": {mod_type 1 buff/2 debuff, id (buffs.xml id),
  name "Clumsy 1", duration, chance, on_action, result_type, icon_id, zodiac_id}}`; icons + rounds left via
  roster `battle_status = {buffs:{id:n}, debuffs:{id:n}, props:{id:{...}}}`. Effects are GUESSED stat changes (battle.EFFECTS).
- Wins AND captures add the stop to battle_log; the client re-reads 6800 after a battle and unlocks via hasWon.
- gsi.log now keeps full 6810 replies.

## Battle backgrounds (open problem)
- Preview = images/location_thumb/<background_id>_BG.jpg, battle = assets/locations/<background_id>BG/MG/FG.swf,
  background_id from world data (server sends the node id). Same id for both.
- Pueblonia, Citadel and Spiral Cave nodes all have files under their own number.
- Sunshire nodes 26-40 and 60-94 have NO files; unused files exist for odd ids 1-23, 43-59, even 42-58 and named
  sets (beach_, field_, forest_, riverside_, underwater_, ...). The real Sunshire node -> background table is lost.
- Thumbnails and battle art for the same id can differ (2: town thumb, beach-ish battle art).
- Dev tool: /bgview.html?ids=1,2,3 (layers render off-crop; needs work).
- battle_status buff counts are rounds USED (client shows duration - count; count == duration removes the icon).
- Buff/debuff moves need `mod_function_bundle {f, i, v, m}` when result_type is 3, or applyNPCBuff crashes.
- Every Moga in the fight (team + wild 900000) needs an `estimates` entry, or hovering a Moga throws.
- Turns strictly alternate, buff moves included (the wiki says Time Warp gives a chance at an extra turn).
- Items in battle (6810 cmd 5 {item_id, applies_to}) do NOT use the turn: reply user_monster {applied_to, hp_increase},
  no npc_monster. Coffee 4 = full HP + attacks (works on fainted), HP potions 54/58/60/62 = 40/100/250/500
  (conscious only), Fizzy Cola 64 = attacks back. Out of battle the same items come as 6805 type 1 {item_id}.
- Switch (cmd 6, monster_id = Moga coming in): voluntary -> user_monster.tap_in = {id}, enemy then attacks;
  after a faint -> tap_in = "id" (plain string), no enemy turn (ChoiceResponseCommand vs SwapResponseCommand).
- Going home (travel 0) heals the whole team (GUESS). Wild level cap compares with the lead Moga (team[0]).
- Team max is 3 (ApplicationModel.MAX_TEAM_SIZE). A 4th on_team slot crashes loading (MonsterRanchModel.updateMogas). Captures beyond 3 go to the ranch.

## Team screen, XP, backgrounds (2026-12-09)
- Team screen waits on 6804 (Moga Dex): `{speciesId: {position, rarity, zodiac, catch_threshold (archetype id),
  mogas: {ownedUid: 1}}}`. `position` is the Dex PAGE (series): must start at 0, no gaps, else DexUI.set data
  crashes and "loading" never closes. All on page 0. Only OWNED species are sent (the full 373 stalled loading).
  A list arg = partial Dex for those ids. Team changes = 6815 {"2": [ids]}.
- Console tip: the browser-pane console filter does not support regex lookahead; read errors unfiltered.
- House rule XP: the Moga that defeats the enemy gets full XP, the rest of the team half; a capture gives the
  whole team half (battle._share_xp).
- Backgrounds: Sunshire pictures are shared THEMES (ids 0-24, 42-59), not per-stop. world.BACKGROUND maps each
  Sunshire stop to a theme by name (hand-matched GUESS; West Summer Road 2 confirmed by the user). Other zones
  use their own stop number (pictures match names). 39b/39c unusable (background_id is uint).
- Dev tools: /thumbs.html?from=0&to=59 (or ?ids=), /bgview.html?ids=.
- Not done: free seed button (top bar).

## Release and evolution (Team screen)
- 6811 release: [uid] -> {success: true}; client then reloads user data. Empty reply = crash error 749.
- 6830 fusion: ["1"] -> {recipes: {id: {detail_bundle: {i: {fromSpecies: copies}, p: {1576: potions}, r: {id: toSpecies}}}}};
  [2, {"recipe_id", "monsters": [uids]}] -> {success: {reward: <monster instance>}}. Recipe id = from-species id.
  Item 1576 = Evolution Potion. Evolved Moga keeps the highest level of the ones used.
- Recipes: server/data/evolutions.json, built by `py -I wiki/build_evolutions.py -v` from wiki + blog "evolves from/into"
  lines (90 found). Copy counts are known for 14; the rest default to 3 copies + 1 potion.
- monsters.xml puts `name` before `id` on some entries: always parse attributes in any order.

## Shop, free seed, performance
- Get Seed = free Starseed every 8 h: 6815 {"8": ["6","15"]} -> {"success": {"6": {"quantity": 1}}}; timer in
  save["recurring"]["6"] {last_granted_on, next_grant_time, interval}, sent as user data `recurring_grants`.
- Sky Shop: 6803 -> {group: {storeId: {id, item_id, item_type 2, premium_cost, is_purchasable, props{quantity}}}};
  the client passes it through the page's MOGA.addPayDescription. One unit per listing (UI has a quantity picker,
  doesn't show bundle sizes). Buy: 6820 [{"id", "type", "quantity"}] -> {success: {quantity, cost}}. Prices are guesses.
- Main.swf is built for 27 fps. Forcing more in Ruffle speeds the game up rather than smoothing it.
- server.py: HTTP/1.1 keep-alive; /assets /images /data cached a week (they never change); Main.swf and /ruffle
  revalidate (no-cache); everything else no-store. Ruffle logLevel "error", no splash. server.py changes need a restart.

## Backgrounds (checked by eye)
- /bgstack.html?ids=... shows all three battle layers (static/bgexp/<id>{BG,MG,FG}.png, exported with
  `java -jar tools/ffdec/ffdec-cli.jar -format frame:png -select 1 -export frame <dir> <swf>`) next to the
  preview. Every number's battle matches its preview except 2, 5, 14 (never used now). Other zones all match
  (156 Dungeness Dock's front layers export blank, unverified).
- Sunshire mapping evidence: quest-giver story scenes (data/en/story/*.txt [BACKGROUND] numbers) pin Lyle=East Summer
  Road 3, Pierce=Darkwood Vault 15, Nova=Shadowmire Edge 46, Mia=Lighthouse 19, Sheepguy=Northside 11, Poe=9,
  Frederic=Cydonia 7, Leonard=Gates 17, Lombard 44. Rest are guesses. /sunshire.html shows every stop's current
  preview + battle scene (live) and all usable pictures, for the user to correct.
- Sunshire stop NAMES were on the wrong nodes (2026-12-09). The wiki lists stops in walking order along the map
  paths, not id order. wiki/build_data.py SUNSHIRE_WALK now assigns names that way (6->10->8; after Spiral Cave 26
  the beach 34-40, dock 42-46, peninsula 48-54, then 28-32 up to Heavenly Greens 56). Checked against map_01.swf art
  (/mapnodes.html, ?names=1 for labels): 14 sand swirl = Mega Hole, 40 lighthouse, 46 pier, 36 mangroves.
  Pictures moved with their names; quests.json rebuilt. Windhym part (80-94) unchanged: 94 sits inside town, so
  Lombard's Rafting there is doubtful.

### monstergalaxy.cc check (2026-12-13)
Source: https://monstergalaxy.cc/wiki, a fan REWORK. It has the original quests (same ids as the client's quests.xml)
plus its own new content (Chaos Realm, Gathering Isles, World Dragon, Stardust, Chaos Tonic, quest ids 7000+),
which is ignored. `wiki/fetch_mgcc.py` saves its regions, quests and main-story order to `wiki/mgcc/`.
- Locations (`wiki/build_data.py`): Sunshire 82-94 were off by one: 82 Windhym Southshire, 84 Southshire Bridge,
  86 Madbeetch River, 88 Rapids, 90 Lombard's Rafting Inc. (river end, links to Pueblonia 96), 94 Gertrude's House
  (in town). Pueblonia 96 is the Cat Taxi stop (client quest 22 text); the invented "Trance" stop is gone, so
  98-126 moved down one. Tower floors 190-208 all named; cave 220-230 named (220 = way back to Sunshire).
  Stop levels now come from the site (originals never published). Empty Moga lists filled from the site, client Moga only.
- Quests (`blog/build_quests.py` overlay): type, goal, places and rewards from the site for 175 client quests
  (its items match the blog; adds Moga Cash as reward "c", which now goes to premium_currency).
  Collect-item quests keep the "defeat the Moga that drops it" stand-in: the client has no ids for quest items.
  Quests at stops missing from our map files (late Spiral Cave: Blackglow, Firenook, The Core) are skipped.
- Chain (`server/quests.py`): site main-story order (`server/data/main_story.json`), 51 playable quests.
  Save moved from index 3 to 4 to stay on Defeat Owlreed (Get Gertrude's Chocolates now comes before it).
- Pictures (2026-12-13): monstergalaxy.cc's region pages show each stop's location_thumb number. Pueblonia, Cave and
  Citadel match ours (own numbers). Sunshire differed at 32 stops; the site agrees with 8 of 9 story-scene pins
  (only my Northside = 11 inference differs) and avoids the broken 2/5/14, so world.BACKGROUND now uses its list.

### Team screen series + lag (2026-12-13)
- Team screen buttons (assets/dex/tokens.swf): 0 Basic, 1 Advanced, 2 Premium and Event, 3 Evolution, 4 Series 5.
  The Dex reply's `position` picks the button. `wiki/build_series.py` -> `server/data/series.json`: fan wiki
  "Mogas List" + zodiac pages (235), wiki page categories + evolution results (76), event-quest Moga (16),
  starters; the last 77 are GUESSES (by map zone / not wild). Checked in the pane: all four tabs open.
- Lag that builds up: the server replies in <50 ms and is called a few times a minute, so it's Ruffle. play.html
  now defaults to Ruffle quality "medium" (?quality=high / low to change). F5 resets it; the save is on the server.

### Desktop player + lag patch (2026-12-13)
- `Play Monster Galaxy (Desktop).bat` starts the server and the official Ruffle desktop player
  (`tools/ruffle-desktop/ruffle.exe`, nightly 2026-12-13) through `tools/play_desktop.py`.
  It uses 4x anti-aliasing, a 1140x990 window, the dedicated GPU, and forces show-all scaling
  (the game asks for no-scale and would otherwise draw in the top-left corner).
  It uses about 250 ms CPU/s on the Sunshire map, against about 300 ms/s for the browser's main thread alone.
- Client patches (built into server/static/Main.swf; the previous build is kept as patches/Main.before-2026-12-13.swf):
  - `patches/src/AbstractAssetLoader.as`: Ruffle's `Loader.unloadAndStop()` is a stub. Disposed scenes and
    animations are now stopped and removed by hand, so they no longer keep running off-screen.
  - `patches/src/SetupStoreData.as`: the shop reads its item list directly instead of going through the page's
    `MOGA.addPayDescription`. This is needed by the desktop player, which has no page; the browser works too.
  Rebuild = the earlier -replace command plus
  `alecmce.ui.AbstractAssetLoader patches\src\AbstractAssetLoader.noprobe.as gaia.moga.shop.service.SetupStoreData patches\src\SetupStoreData.as`.
  plus (2026-12-13, 10-spin prizes) `gaia.moga.shop.service.PurchaseShopRIGProcess patches\src\PurchaseShopRIGProcess.as
  gaia.moga.shop.view.PurchaseShopRigPrizeMediator patches\src\PurchaseShopRigPrizeMediator.as`. Previous build:
  patches/Main.before-10spin.swf.
  Build with AbstractAssetLoader.noprobe.as: AbstractAssetLoader.as also carries a temporary diagnostic probe
  (posts the whole display list to /clientlog every few seconds), which makes the game hang.
- Slowdown after a few battles (2026-12-14). Ruffle never frees weak-keyed `Dictionary(true)` entries
  (a test with 200 throwaway sprites kept all 200), so anything stored in one stays alive for good.
  - AbstractAssetLoader.noprobe.as: the pause-off-screen logic kept every paused asset in a static
    dictionary, which kept old screens alive. Each paused asset now carries its own resume listener, and the
    waiting list only holds items for a few frames. Content that loads while off-screen (the battle
    "Share Highlight" overlay, the capture dialog) is also paused once it has stayed off-screen for 48 frames.
    Before, it kept animating forever, about 20 more clips per battle.
  - `patches/src/Injector.as` (SwiftSuspenders, MIT): removed the "already injected" guard. It remembered
    every command, mediator and view ever injected in a weak dictionary.
  Rebuild adds `org.swiftsuspenders.Injector patches\src\Injector.as`. Previous build: patches/Main.before-leakfix.swf.
  Test-browser frame rate: before, 6 fps dropping to 3 by battle 2 (measured with a heavier probe); after,
  27 fps in battle 1 and 25-26 in battle 2, then around 20 (that browser pane is a noisy, throttled test).

## House damage rules (2026-12-13, replaces the old guessed formula)
No source has the original formula, so these are our own rules. All numbers sit at the top of
the damage section in `server/battle.py` (POWER_SCALE, STAT_EXP, ...), so they're easy to tune.
- damage = (30 + 7 x attacker level) x move power / 30 x stat ratio x buffs x element x crit x random(85-100%)
- Move power: physical 7 / 8 / 9 and zodiac 10 / 12 / 14 for tiers 1-3 (tier = 1 + level / 10, max 3). `server/attacks.py`.
- Stat ratio = (attack / defense) ^ 0.35, kept between 0.6 and 1.7. It uses the client's Archetype x rarity stats,
  so rarity and class matter, but no matchup is hopeless.
- Buffs and debuffs multiply attack and defense directly (battle.EFFECTS, unchanged).
- Element (zodiac moves only): x1.5 when strong, x0.67 when weak. Water > Fire > Air > Earth > Water.
- Crit 10% (x1.5). Hit chance = the move's accuracy (95% physical, 85% zodiac) plus buffs, between 20% and 99%.
- Result at equal level: about 4-5 basic hits to knock out an equal Balance Moga early on and about 3.5 from level 20
  (zodiac moves about 1 hit fewer). Striker vs Striker is about 2-3 hits; Tank vs Tank about 6.
  5 levels up = about 2.7 hits vs 6. Check: scratch scripts sim_damage.py / sim_battle.py (not kept).
- The battle preview (estimates) uses the same function (`_damage_base`), so the numbers it shows match.

## House buff rules (2026-12-13, replaces the old stat-only guesses)
What each effect does comes from the game's own text (data/en/buffs.xml <status>); the numbers are ours.
Code: the "buffs and debuffs" section of `server/battle.py`. L = effect level 1-6. Effects last 3 rounds;
recasting refreshes, and a new level replaces the old one. Debuff moves hit 80% (plus accuracy/dodge effects).
- Stats: Strength/Weakness (physical attack), Zodiac Strength/Weakness, Armor/Vulnerability (physical defense),
  Zodiac Armor/Vulnerability: +/-(10+5L)% = 15-40%.
- Fast Feet/Clumsy (dodge), Deadeye/Blind (accuracy), Precision/Deaden (crit chance): +/-(4+2L)% = 6-16 points.
- Swiftness: +(5+5L)% to run away. Slow on the wild Moga: same bonus for you ("can't chase").
- Poison: loses (3+1.5L)% max HP at the end of each turn. Regenerate: heals the same.
- Disease / Regrowth: (30+5L)% chance each turn to lose / heal (6+2L)% max HP.
- Confuse: (10+4L)% chance to lose the turn. Time Warp: same chance of an extra turn (the foe's next turn is skipped;
  for the wild Moga, your next attack is lost).
- Vampire Embrace: heals (10+5L)% of damage dealt. Life Tap: (30+5L)% chance to steal (6+2L)% of the foe's max HP.
- Shield of Thorns / Healing Shield: (30+5L)% chance, when hit, to hit back / heal (20+5L)% of the damage taken.
- Poison Trap: (30+5L)% chance, when hit, to poison the attacker (Poison of the same level).
- Stoneskin: heals (5+3L)% max HP when cast (the client can't show HP above max). Cripple: HP limit lowered by the same.
- Sent to the client as `mod_result` entries (BuffResultVO: on_action 1 hit / 2 attack / 4 turn / 5 round end,
  result_type 1 damage / 2 heal / 4 apply buff / 5 turn, applies_to = whose HP or turn, recipient 1 = own effect),
  so the game shows the real animations (damage/heal numbers, "lose turn", "gain turn").
- Checked by simulation only (every effect fires, 500 random battles, no errors). Not yet watched in the game window.

## Zone entrances (2026-12-13)
- Clicking Spiral Cave (26) moves the client straight into the cave map at 220 without fighting the battle the
  server offered at 26 (gsi.log: travel 26 then 220 three seconds later, no 6810). Every stop requires a win at its
  parent, so 220 (parent 26) and the rest of the cave stayed locked.
- Fix: entrance pairs 26<->220 and 128<->190 (world.GATE_PAIRS) count as won in the user data's battle_log once
  BOTH ends are in location_log (walked through). A taxi ride to one end alone doesn't count, so the Citadel
  doesn't open early. Nothing is written to the save; wild battles at those stops still happen if fought.

## Summons, Bonus Attacks, Nova, Moga Spins (2026-12-13)
- Summons (client "purrcenaries"): Claus (item 110) heals your Moga, Dexter (112) burns the wild Moga but never
  below 1 HP. 15% of the target's full HP, once per round, after the wild Moga's move (FightMediator.processSummons).
  Full summon 10 battles, trials 204/206 2 battles (house numbers). One summon at a time.
  Use from the bag: 6815 {"9":[item]} -> {success:{success:"Summon <id> added <n> battles to <id>"}}
  (UsePurrcenaryProcess regex). In battle: 6810 cmd 5 -> user_monster {purrcenary_used, rounds_added}.
  Each round: battle_result.summon {type, effect {target_id, old_hp, new_hp}}. Battles left: save active_mods,
  sent as user.active_mods {summonId: battles}; counted down when a battle ends. Shop: 20 Moga Cash each.
- Neighbour: Nova (client FriendsModel.NOVA_ID 100001591722543), server/neighbours.py. 6806 lists her; visiting her
  ranch is 6802 [0, friendId] -> {success:{friend_detail:{ranch, user, decorations}}} (TravelToFriend). Her Moga
  (Ninetails, Kraken, Seraph, Lainedeer, Yoake, Creamaranian) are a house choice; ids 990001+.
- Bonus Attack (whistle, 6810 cmd 8; needs a neighbour, so it was greyed out before): one of Nova's Moga, at your
  Moga's level, hits once with its first move. Uses a whistle, not your turn; once per turn (whistle_lock).
  Never knocks the wild Moga out: the client plays no win screen after a friend's hit (FightMediator.friendHelp).
  Reply: user_monster {friend_id, friend_monster, attack (one of YOUR Moga's move ids: the client looks it up there),
  damage, critical, attack_miss, round_start_hp, round_start_opponent_hp}.
- Moga Spins, server/spins.py: the shop's Spin tab lists the 16 themed spin sets (items 10003-10033, artwork
  assets/items/rig1-16.swf), 15 Moga Cash each. Prizes per set = the 5 Moga in misc.txt RIG_PROMO_n, matched by name
  in monsters.xml, first one = the set's Galactic. Odds 0.1 / 1.5 / 4 / 7.5 / 10%, rest a random Common-Rare Moga;
  Galactic guaranteed on the 75th spin without one, counter per set (save spin_counts), reset on a Galactic.
  Odds and the guarantee follow a recording of the original Spin tab (youtube 9ZL3A5inzVE, 1:54).
  The big Spin / Super Spin buttons (1578 / 1582, 15 / 50 MC, the client's own prices) spin Claws of Rage; Super Spin
  gives only its 5 named Moga (5 / 15 / 25 / 25 / 30%). The super_rig feature flag (appvars) shows that button.
  Flow: 6820 buy (server keeps the paid spin in save spins) -> 6815 {"6":[item]} -> {success:{uid: Moga}};
  the new Moga comes at your best Moga's level and joins the team if there's room.
  Descriptions with odds and "Your spins: n/75" are written into data/en/items.txt as the server sends it (not
  cached); the client reads it once at start, so the counter updates when the game is reloaded.
  1578 / 1582 get item entries there too (the original items.txt lacks them).
- Checked by simulation (copy of the save): shop, buying, spins and odds, guarantee, summons in and out of battle,
  whistles, Nova list and visit, 500 buff battles. Not yet tried in the game window.

## Storage, whistle tree, 10 spins (2026-12-13)
- Storage: moga.instance used to send storage_state 0 for every Moga, so stored Moga came back out on each load.
  It now sends the saved state. handlers.AUTO_STORE (on): every user-data load (game start, return home after a
  prize) puts every non-team Moga in storage and keeps the team at home. The client never stores a team Moga
  and takes a Moga out of storage when it joins the team (MonsterModel.onTeam).
- Whistle tree: watering (6815 {"3":[]}) must reply {success:{whistle_tree_count, whistle_tree_withers_on}}; the
  old "ok" made the client show error 128. Harvest (6815 {"1":[]} or {"1":[friendId]}) replies
  {success:["Harvested N whistles"]} (HarvestWhistleTree regex). House rules (gamedata.TREE_*): watering keeps the
  tree healthy 24 h; a healthy tree holds 5 whistles every 4 h after the last harvest. Nova's tree (always healthy
  in the client): 3 whistles once a day. Save: tree {last_watered, withers_on, last_harvested}, nova_harvested.
- 10 spins: every set has a second shop tile, same item with quantity 10, 150 Moga Cash. Opening a spin opens all
  paid spins of that item; all prizes go to the ranch, the prize screen shows the best (Galactic, then rarest);
  the full list is kept in save spin_history. Each 10-spin counts 10 toward the 75-spin guarantee.
- The big Spin / Super Spin buttons asked for assets/ui/storeRIGPrize_-1.swf (StoreRIGEnum has no number for
  1578/1582); server.py serves storeRIGPrize_15.swf (Claws of Rage) for it.
- 10-spin prizes one by one (client patch): the server answers a 10-spin open with {success: {list: [Moga, ...]}},
  best first (a single spin keeps the client's own {uid: Moga}). Patched PurchaseShopRIGProcess reads the list:
  the first prize is shown and named as before (and the home refresh brings all new Moga in); the others queue in
  PurchaseShopRIGProcess.queue, each headed "Name  (n/10)". Patched PurchaseShopRigPrizeMediator shows the next one
  when a prize screen closes; while prizes are left, the "spin again" buttons also just show the next one.
  Only the first prize gets a naming prompt; the rest keep their species names.
- Live pity count (2026-12-13): every spin open now replies {success: {list, pity, descriptions}} (single spins
  too). The patched client adds the pity line ("Galactic pity: n/75", or that it reset on a Galactic) under each
  prize's message, and writes the fresh shop texts into its item list (descriptions: {itemId: text}), so the shop
  tiles show the current count without reloading. Previous build: patches/Main.before-pity.swf.

### Summons stuck on "loading" with some Moga (2026-12-13)
- Cause: data/attacks.txt moves whose TEXT name has no entry in data/en/attacks.txt (10 of them, e.g. Archaeon's
  Petrifying Reach 4832) are dropped by the client's AttackData. A Moga with one crashes the battle screen while it
  labels its attack buttons (AttackButton.set attack, null data) - no move buttons, and every queued battle action
  after that (summon activation, etc.) waits forever. Old bug, not from the client patches.
- Fix: server/movetext.py; server.py serves /data/en/attacks.txt with plain generated entries for the missing
  names, uncached. Needs a server restart (new route). play.html's data version tag is now "local2" so browsers
  drop their week-long cached copy of the old file (the desktop player has no such cache).
- Testing: MG_SAVE / MG_LOG / MG_PORT env vars run a second server on a save copy without touching the real one.
