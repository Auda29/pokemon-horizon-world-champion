# Changelog

## beta-3.6.0 (2027-01-02) · Public Beta

- **Four Platinum stories in Sinnoh** · After the League, take the ferry from Snowpoint City. Pick three Pokémon to team up with a familiar rival in a 2v2 battle.
- **A mountain mystery** · Join an old friend to stop a final scheme deep inside the volcano. If you already finished the earlier quest, you can still play the new ending.
- **Six repeatable battles** · Face your rival and five former partners as often as you like. Bring your full team.
- **Keep your team** · English and German battery saves remain 100% compatible. Back up your in-game save from any release from v1.0.0 through beta-3.5.0 before opening it in beta-3.6.0.
- **German edition** · The German edition now has 33,906 translated strings. Both versions add 0 B of static RAM. [Technical verification (late-game spoilers)](docs/gba-beta-3-6-0-release-evidence.md)

## beta-3.5.0 (2027-01-01) · Public Beta

- **Five HGSS stories in Johto** · Return after the League for a 2v2 battle alongside an old rival. Win together to unlock repeatable rematches against his full team.
- **Two visits to the forest shrine** · Travel into the past to interrupt a familiar plot, then return to meet a new companion with a distinctive ear.
- **A temple in the snow** · Explore two new maps and choose one of three Lv. 1 Pokémon to raise. If your party and PC are full, make room and come back.
- **Keep your team** · English and German battery saves remain 100% compatible. Back up your in-game save from any release from v1.0.0 through beta-3.4.2 before opening it in beta-3.5.0.
- **German edition** · The German edition now has 33,849 translated strings. Both versions add 0 B of static RAM. [Technical verification (late-game spoilers)](docs/gba-beta-3-5-0-release-evidence.md)

## beta-3.4.2 (2027-01-01) · Public Beta

- **Stadium journal** · At zero seals, the journal shows **A → SELECT**. Flip your Trainer Card with **A**, then press **SELECT** to open **Seals & Guide**.
- **Patch checks** · Both web and offline patchers now flag truncated HZMP files as soon as you select them.
- **Language switching** · Use **Clear selected ROMs** and **Clear save** in the Web Patcher. Clear any custom patch too, then switch languages without a warning.
- **Nicknames** · The guide explains when evolution replaces a nickname that exactly matches the species name in the other language.
- **Trailer** · The site identifies the footage as beta-3.4.0 and offers a text summary of the scenes.
- **Save recovery** · All 48 ferry departures worked in testing, including 24 after recovery from a damaged save slot. Back up your save before upgrading. [Technical verification (late-game spoilers)](docs/gba-beta-3-4-2-release-evidence.md)

## beta-3.4.1 (2026-12-31) · Public Beta

- **Stadium goals** · With zero seals, the Adventure Journal now lists all three goals and shows how to open the Trainer Card guide with **SELECT**.
- **Patcher feedback** · The web and offline patchers keep file status and build controls in sync. Clear your selections to switch page language without a warning. German save reports now say **WEITER (Continue)**.
- **Privacy** · The site counts only the origin of external referrals, leaving out paths and search terms. The Web Patcher explains what it counts and keeps your files on your device.
- **Save checks** · We tested advanced careers across all four regions in both languages, including recovery from a damaged newer save. Back up your battery save before upgrading. [Technical verification (late-game spoilers)](docs/gba-beta-3-4-1-release-evidence.md)

## beta-3.4.0 (2026-12-28) · Public Beta

- **Flight over four regions** · Fly across the mountains at sunset and watch the World Stadium light up on the coast. Press **A**, **B**, **START** or **SELECT** to skip straight to the title screen. Leave the title screen idle to replay the intro.
- **World Stadium Plaza** · Walk under either side of the arch when you arrive by ship. Stand in front of the central plaque and press **A** to read it.
- **Save compatibility** · Keep your existing battery save in either language. Back it up before upgrading. [Technical verification (late-game spoilers)](docs/gba-beta-3-4-0-release-evidence.md)

## beta-3.3.0 (2026-12-22) · Public Beta

- **Adventure Journal** · Press **START** on the World Map to see where you left off and what to do next in each region. Press **START** again to return.
- **Trainer Card** · Flip the card with **A** and press **SELECT** for **Seals & Guide**. The guide shows the redesigned Red Seal, Emerald Seal and Platinum Seal alongside their qualification goals.
- **Title-Screen Career Options** · Open **OPTION** and press **SELECT** before New Game or Continue to set your difficulty and follower. Save in-game to keep your choices.
- **Horizon Sunset** · A sunset over the water frames the main menu. Look for new scenery on six routes.
- **Optional Short Intro** · Hold **R** when Oak introduces Pikachu. At your home lab you can also choose the short introduction before picking a partner.
- **Save recovery** · Continue and both save inspectors now check the player name and gender in each slot. If the newest slot fails, they can recover an older valid save. Check the selected progress against your backup before saving again.
- **Native checks** · Player validation runs before slot selection. Static IWRAM use fell by 756 B, leaving 984 B under the ceiling and at least 2,196 B of untouched stack space across 48 probes. [Technical verification (late-game spoilers)](docs/gba-beta-3-3-0-release-evidence.md)

## beta-3.2.0 (2026-12-22) · Public Beta

- **German in-game translation alongside English** · Play the complete four-region campaign in German (`33,488 / 33,488` translated strings across menus, battles, items, moves, abilities, map names, Pokédex entries and dialogue) with `85` localized GBA UI graphics (`DRÜCKE START`, `WELTKARTE` / `STADION`, `KP`/`EP`, battle HUD, summary sheets and menus), with `0 B` static IWRAM/EWRAM growth.
- **German Pokédex A–Z & cross-language saves** · The German ROM sorts all `493` National and `211` Hoenn entries in German alphabetical order (`Aalabyss`, `Abra`, `Absol`, `Aerodactyl`…). Battery `.sav` files are 100% shared between English and German ROMs; custom nicknames are preserved and un-nicknamed Pokémon update automatically to the active ROM’s species name on evolution (`EvolutionRenameMon`).
- **Dual-language patching & bilingual site** · Build either the English or German ROM from the exact same four US Rev 0 cartridges in the Web Patcher, standalone offline patcher or Python CLI. Added four live `720×480` German screenshots to the gallery (`39-de-title.png` through `42-de-pokedex-az.png`).
- **Verification** · Both EN and DE builds passed 3-way byte-identical reproduction (Local A == Local B == Offline Docker `horizon-release:v1.1.0`), `254/254` native ARM tests, `0` matches >= 16 bytes in both HZMP1 literal audits, `16/16` ROM reconstructions, `8/8` legacy cold Continues and bidirectional EN↔DE save swaps. [Technical verification (late-game spoilers)](docs/gba-beta-3-2-0-release-evidence.md)

## beta-3.1.1 (2026-12-21) · Public Beta

- **First steps** · Preview your partner and confirm your choice at Oak’s lab, Elm’s lab or Lake Verity. Pick up Running Shoes from Mom in Pallet Town or the Guide Gent in Cherrygrove City. Older saves keep their shoes.
- **Supplies and gifts** · Oak’s aide offers five Poké Balls. Lab staff hold missed supplies if your Bag is full. Doorway reminders survive Continue. Birch explains when to return for Exp. Share. Mr. Pokémon offers a rest, and the Eterna gate explains when the road reopens. Gifts and guest starters now tell you when a Pokémon goes to the PC.
- **Partners and battles** · Starters outside your home region join at Lv. 5–30 based on badges and seals. The three Johto Beasts scale from Lv. 28 to 50. Early Legendary catches and wild Mythicals use your base progress on every difficulty. League opponents use tailored moves and held items. Two finalists change tactics during title defenses.
- **Scenes and sound** · Oak’s greeting clears the entire region menu. New details distinguish Sinnoh landmarks and the Stadium. System and Career Options, battle prompts and map controls are easier to read. Busy passages prioritize melody, bass and rhythm across six sample channels.
- **Save upgrades** · Both inspectors identify recovered saves and show both counters. Keep a backup of your original battery save. Continue still uses HZSV v3.
- **Patching and guides** · The English and German patchers protect loaded files during language changes. The offline patcher flags custom patches and both save pickers wait until the inspector is ready. The guides include emulator steps and individual quest hints. The gallery has 12 new captures.
- **Verification** · Release builds reserve 4 KiB below the initial stack pointer. Both tools archives carry the verification summary. [Technical verification (late-game spoilers)](docs/gba-beta-3-1-1-release-evidence.md)

## beta-3.1.0 (2026-12-21) · Public Beta

- **Music** · 168 authentic tracks cover all 634 maps in Johto and Sinnoh. Listen for Sinnoh Gym Leaders, Giratina, the Distortion World, daytime themes in Sandgem and Pastoria, and music that changes during the occupation. The arrangements use existing GBA instruments with no new WAV files.
- **Progression** · First-clear Gym levels rise more gradually at 20–24 badges. The Birth Island warning gives the exact Deoxys level for your difficulty. Career Options still offers Story, Normal, Hard and Expert. All 493 National and 211 Hoenn entries remain obtainable solo, with 27 PC family checks and 36 adjusted prices (45 audited total).
- **Continue** · The game and both save inspectors check the map and layout together, player position, four warp destinations and party size. Continue restores the map theme in memory for invalid music IDs. Back up your in-game save before upgrading from beta-3.0.0 or earlier.
- **Release** · The bilingual offline patcher includes the four-ROM bundle. Static IWRAM falls by 392 bytes. CI uses Node 24 actions and follows the original draft ID through release verification. [Technical verification (late-game spoilers)](docs/gba-beta-3-1-0-release-evidence.md)

## beta-3.0.0 (2026-12-18) · Public Beta

- **M18.1–M18.2** · Updated onboarding, CI, patch verification and bounded downloads. Continue checks save locations and party sizes before restoring a career.
- **M18.3** · Press SELECT in START → OPTION for Career Options. Choose Story, Normal, Hard or Expert and toggle Exp. Share All and follower visibility. Saves through alpha-2.2.0 start on Normal with the follower on.
- **M18.4** · Rebalanced evolution items and TM prices. PC release checks protect the last specimen in incomplete starter, fossil and other rare families.
- **M18.5** · First-clear Gym battles scale beyond badge 24. Added new late-game battle art, and a full Bag no longer delays post-Championship rewards.
- **M18.6** · Complete 493/493 Gen I–IV National and 211/211 Hoenn entries solo, including all nine Mythicals. [Quest guide](docs/player-guide.md#mythical-quests) · [Technical verification (late-game spoilers)](docs/gba-beta-3-0-0-release-evidence.md)
- **M18.9** · Hear 31 authentic Johto and Sinnoh signature tracks arranged for the native GBA soundfont, from Goldenrod and Jubilife to late-game Legendary encounters. The music uses no extra RAM or save space.
- **M18.10** · Rebuilt the beta candidate, refreshed the four-ROM HZMP1 patch and bundled it in the offline patcher.

<details>
<summary>Late-game story, quest and Championship spoilers</summary>

- **M18.5 details** · New battle art frames the Distortion World and Grand Final. A full Bag no longer delays coronation or the Hall save; the Lobby registrar holds both gifts.
- **M18.6 details** · Seven wild encounters, the Manaphy Egg and breeding Phione account for all nine Mythicals.
- **M18.9 details** · Includes signature battle arrangements for Lugia and Arceus.

</details>

## alpha-2.2.0 (2026-12-17) · Public Alpha

- **M17.3** · All seven fossils and the Odd Keystone are protected from sale and disposal. If an older save is missing a previously collected Root or Claw Fossil, visit the Fossil Maniac on Route 114. Replacement checks now include items held by Pokémon in PC boxes and Day Care.
- **M17.4** · The four-ROM HZMP1 encoder uses a denser index for `SourceCopy`. The retail audit found zero matches of 16 bytes or longer within any individual `TargetInsert`. Shorter matches and adapted assets remain possible.
- **Public Alpha kit** · [Release verification](docs/gba-alpha-2-2-0-release-evidence.md) covers two local controls, offline Docker, both Platinum editions, four decoders and cold Continue from alpha-2.1.0. English and German guides link to the matching patcher. Stable v2.0.0 still awaits a full human playthrough.

## alpha-2.1.0 (2026-12-16) · M17 playtest pre-release

- **Patcher and release tools** · Both browser patchers now read one ROM at a time during assembly to reduce memory use on phones. They detect ZIP files early, explain trimmed NDS dumps and accept .sav and .srm battery saves. Release CI requires the exact manifest tag. Both archives include LICENSE and expanded credits.
- **M17.1** · Closed Trainer Hill safely, corrected Johto and Sinnoh dialogue and protected the 484/484 Pokédex route. Replace lost gift fossils and the Odd Keystone, buy more Incenses and Ice Stones, and evolve Eevee at the Moss Rock or Ice Rock even at maximum friendship.
- **M17.2** · Smoothed the late-game level curve across all four regions. Gym rematches now reach Lv. 76 and regional Champions reach Lv. 85. As in HeartGold, Ho-Oh starts at Lv. 45 after the Radio Tower and Lugia at Lv. 70 after the additional Indigo League win. Guest professors give Exp. Share hints. Barry and Silver use scaled counterstarters, Mars and Jupiter each keep one signature ace, and Silver’s late battles use revised AI.
- **Release kit** · [Build and patch verification](docs/gba-alpha-2-1-0-release-evidence.md) covers offline Docker, both Platinum editions, tamper rejection and cold Continue. The full four-region human playtest is still pending.

## alpha-2.0.0 (2026-12-16) · M16 feature-complete playtest pre-release

- **M16.1** · Added five outdoor Fly stops, updated both save inspectors and fixed the clock, Running Shoes, Summary text, Kanto rematches and regional equipment.
- **M16.2** · Revised boss movesets and signature aces across 32 Gyms, Leagues and story battles. Updated Sinnoh partners, music and fanfares.
- **M16.3** · Opened Goldenrod Department Store 2F–6F, B1F and its elevator. Updated League Marts, Linking Cord availability, rest stops, friendship checks, Move Deleters and 42 distinct tutor moves.
- **M16.4** · Made 484/484 National and 209/209 Hoenn entries obtainable in one save across all 81 starter combinations and either Dojo choice. Added starter adoption, gifts, Eggs, fossils, in-game trades, encounters and evolution paths.
- **M16.5** · Added battle backdrops for snow, caves and the Distortion World. Updated Gym puzzles, dungeon traversal, Flash, Defog, weather and entrance banners.
- **M16.6** · Added 16 interiors, bringing the world to 1,354 maps. Fixed map seams and follower movement. Restored 38 Berry plots in Sinnoh and seven Apricorn Ball recipes from Kurt.
- **M16.7–M16.8** · Polished post-Championship finale scenes, follower pathing and title-defense reactions. Verified matching clean builds, 35 historical Continues and 745 career and release checks. [Engineering evidence](docs/gba-m16-parity-evidence.md)

<details>
<summary>Late-game story, quest and Championship spoilers</summary>

- **M16.7** · Red steps aside after the Grand Final. Oak, Elm, Birch and Rowan attend the coronation. Added title defense reactions and recognition back home.
- **M16.8** · Cleared Red’s path when loading a save with a follower on his destination tile.

</details>
- **Release kit** · Offline Docker reproduction, a four-ROM HZMP1 patch (9,501,580 bytes, SHA-256 `f4ada916…`), a standalone download with the patch embedded, six new screenshots and updated English and German guides. [Release verification](docs/gba-alpha-2-0-0-release-evidence.md)
- **Next** · Stable v2.0.0 awaits the full four-region human playtest. Nine Mythical Island quests remain on the [v2.1 backlog](docs/milestones.md).

## alpha-1.5.0 (2026-12-15) · Playtest alpha pre-release

- **M14.1–M14.3 · Trainers, residents and PT4-05.** Restored 767 trainer objects from FireRed (229 Kanto), HnS (179 Johto) and Morti (359 Sinnoh), including 21 double-battle pairs. Teams scale with Target Level T. Patrols and sightlines follow the original games with adjustments for accessible paths. The 581 civilian placements include 171 in Kanto (138 donor conversations and 33 Horizon responses), 128 in Johto and 282 in Sinnoh. Six clerks now serve Veilstone Department Store. [M14 evidence](docs/gba-m14-donor-parity-evidence.md)
- **M15.1–M15.3 · Ground items and Itemfinder.** Restored 878 pickups across Kanto, Johto and Sinnoh. The 492 visible balls and 386 hidden items split into 77/99, 150/66 and 265/221 respectively. Hoenn retains all 112 hidden items for a total of 498. Obtain one shared Itemfinder in any region. Virtual item flags occupy 152 reserved HZSV v3 bytes with no SaveBlock1 growth. Cold Continue passed across all six prior releases through alpha-1.4.0. [M15 evidence](docs/gba-m15-donor-items-evidence.md)
- **Full `alpha-1.5.0` pre-release kit.** Offline Docker reproduction matched M15.3 byte for byte (`2013f106…` / `29dc5488…`, `22,054,868 B` linked, `1,728 B` SaveBlock1 headroom). Both Platinum editions reconstructed the exact ROM with the official four-ROM HZMP1 bundle (`9,460,296 B`, SHA-256 `1aa50bca…`) in Python, the standalone patcher and the hosted patcher. [Release verification](docs/gba-alpha-1-5-0-release-evidence.md)

## alpha-1.4.0 (2026-12-15) · Playtest alpha pre-release

- **M13.1 · 4-region reward dialogue ordering, branching logic & counter NPC facing.** Reordered all 15 early-`giveitem` HM/field-guide NPC handoffs (all 7 Kanto HM NPCs and 8 Johto NPCs) so introductions and duplicate Rare Candy acknowledgments precede item delivery, added the 5 missing Kanto Candy texts, full-bag feedback, all 8 Johto Gym TM introductions, and Hoenn duplicate/retry polish; fixed 5 P2 and 6 P3 dialogue/sequencing bugs (Hoenn Amulet Coin reachability, all 8 Hoenn double-rematch party checks, Kanto/Johto border ferry directions, Mahogany interception state-awareness, Sinnoh Valor/Rowan debrief, plus Lavender Snorlax, Vermilion breaker, Eusine beasts, Bike Clerk 0/1/2 bikes, Clair/Rocket `closemessage`, and Canalave Library); fixed all 27 counter/clerk facing directions across Kanto, Johto (upgrading all 9 Mart clerks to `MART_EMPLOYEE`), and Sinnoh.
- **M13.2 · 4-region stair warps, PC flicker, lifts, Whirlpool & event animations.** Restored directional stair animations on all 32 bilateral side-stair pairs (Pallet starting houses, 23 Johto pairs including repaired Radio Tower 5F art, 4 Veilstone Dept Store pairs with corrected directions, and 3 Hoenn ship pairs); fixed the P1 Kanto PC out-of-bounds metatile bug and restored clean on/off screen flicker across all 79 imported PCs (24 Kanto, 17 Johto, 38 Sinnoh); added elevator camera shake/sound across all 8 selectable lifts (35 floors), 8-frame animated Johto Whirlpools with splash effects, Magnet Train and ferry departure effects, 9 missing story encounter cries, smoother Sinnoh Gym/Distortion puzzles, and Elm's Lab healing machine effect.
- **M13.3 · 4-region animated building doors, Kanto Center escalators & full M13 gate.** Registered all 507/507 animated `0x69` door warps (103 Kanto, 55 Johto, 153 Sinnoh, 195 Hoenn, 1 Championship; 132 imported registrations / 52 sheets) with a collision-free per-bank VRAM scratch allocator protecting Goldenrod, Mahogany, and the Valley Windworks rotors; restored animated escalator treads across all 11 Kanto Pokémon Centers (22 rides); passed all 32 sequential verification suites (`608/608` `make check`, `217/217` native, `25` cold Continues across all five release families). [M13 engineering evidence](docs/gba-m13-playtest-polish-evidence.md)
- **Full `alpha-1.4.0` pre-release kit.** Offline Docker reproduction matched the dual clean builds byte-for-byte (`97cebb3d…` / `188fa700…`, `21,649,836 B` linked, `1,728 B` SaveBlock1 headroom). Official four-ROM HZMP1 bundle (`9,318,915 B`, SHA-256 `bbef1c42…`) verified across Python CLI, standalone offline patcher, and hosted web patcher for both Platinum editions. [alpha-1.4.0 release verification](docs/gba-alpha-1-4-0-release-evidence.md)

## alpha-1.3.0 (2026-12-14) · Playtest alpha pre-release

- **M12.1 · Progression gates, softlocks, Indigo cleanup & Kanto Cut trees.** Gated the Indigo Reception Gate west exit to Route 28 behind Mt. Silver eligibility, closed six further progression loopholes (Diglett's Cave north, Route 218 Surf, Eterna Forest exterior, northern Mt. Coronet, Dark Cave → Blackthorn, Route 224) plus Turnback Cave interior behind Cynthia, fixed S.S. Aqua and Pastoria Observatory 2F softlocks, cleaned Indigo floor arrows and 7 Lost Tower ascending warps, restored pre-Surf Slowpoke Well access to Proton, and restored all 32 missing physical Kanto Cut trees (including Route 2 & Celadon Gym).
- **M12.2 · Active guard-intercept & story/rival walk-through triggers.** Added active `!` guard-intercept choreography with held-input debounce across all four directions of the Indigo Reception Gate, closed the Spear Pillar grunt bypass and Sinnoh League lobby bypass, and restored 15+ Johto and Sinnoh checkpoint and rival approach triggers.
- **M12.3 · Johto/Sinnoh field obstacles, Sinnoh Rock Climb & full M12 gate.** Repaired/appended 248 obstacle placements across 52 Johto and Sinnoh maps (including Eterna City Cut barrier, Oreburgh Gate, Ilex/Route 41 temporary flags, and 16-live-object-safe Turnback Cave), restored 49 Sinnoh `MB_ROCK_CLIMB` climb runs (209 tiles across 23 maps), and passed all 29 sequential verification suites with 20 legacy cold Continues plus 8 overlap saves across all four release families. [M12 engineering evidence](docs/gba-m12-playtest-polish-evidence.md)
- **Full `alpha-1.3.0` pre-release kit.** Offline Docker reproduction matched the dual clean builds byte-for-byte (`c5800f3a…` / `97fe9e33…`, `21,593,732 B` linked, `1,728 B` SaveBlock1 headroom). Official four-ROM HZMP1 bundle (`9,295,160 B`, SHA-256 `015d52cd…`) verified across Python CLI, standalone offline patcher, and hosted web patcher for both Platinum editions. [alpha-1.3.0 release verification](docs/gba-alpha-1-3-0-release-evidence.md)

## alpha-1.2.0 (2026-12-14) · Playtest alpha pre-release

- **M10.0 · Five-map overhaul.** Replaced the Johto (`54` destinations) and Sinnoh (`79` destinations) region charts with authentic GBA Emerald-style charts from the pinned donors, audited Kanto (`49`) and Hoenn (`74`), and restored the Natural-Earth Japanese archipelago on the World Map with crisp callout labels for all six regions and hubs.
- **M10.1–M10.4 · Four-region playtest polish (38 batches).** Expanded Oak and Elm starter ceremonies under Option A canon (Blue as former Champion / 8th Kanto Leader mentor, single Silver theft, Barry rival class), wired **700** field/lab/library/museum/dungeon prop interactions across 167 maps, unified shared door-facing and held-input progression blockers across all four regions, fixed all 30 Johto Center 2F receptionists, and wrote **429** unique intro/defeat/revisit dialogues across all 143 ordinary trainers.
- **M10.5 · Character presentation & final gate.** Clarified regional Champion presentation (`804` Champion class + portrait), added custom overworld sprites for two returning characters, refined late-game intros and SELECT key retirement, and passed all 29 verification suites (`0` failures) including 15/15 cold Continues from `v1.0.0`, `v1.1.0`, and `alpha-1.1.0`. [M10 engineering evidence](docs/gba-m10-playtest-evidence.md)

<details>
<summary>Late-game story, quest and Championship spoilers</summary>

- **M10.5 details** · Clarified Champion roles for Lance, Blue, Red, Steven (`804` Champion class + portrait), and Wallace; added custom overworld sprites for **Eusine** and **Buck**; refined Cynthia/Looker intros.

</details>
- **Full `alpha-1.2.0` pre-release kit.** Offline Docker reproduction matched the dual clean builds byte-for-byte (`f71788cf…` / `3d1a7260…`, `21,578,720 B` linked, `1,728 B` SaveBlock1 headroom). Official four-ROM HZMP1 bundle (`9,289,818 B`, SHA-256 `8ed8b24a…`) verified across Python CLI, standalone offline patcher, and hosted web patcher for both Platinum editions. [alpha-1.2.0 release verification](docs/gba-alpha-1-2-0-release-evidence.md)

## alpha-1.1.0 (2026-12-12) · Private playtest pre-release

- M9.1–M9.4 add 102 dungeon and postgame maps, bringing the four-region world to 1,331. Catch regional Legendaries with Model B scaling and retry after a KO, escape or Teleport.
- M9.5–M9.7 update regional music, Hoenn encounters, route connections, dialogue and services. The frozen M9.7 build accepts HZSV v3 saves from v1.0.0 and v1.1.0.
- M11 packages the offline-reproduced build as a four-ROM HZMP1 patch. The English and German site adds eight captures, a walkthrough, encounter guide and FAQ. The hosted and standalone patchers diagnose dumps, inspect saves locally and download byte-identical renamed copies. [Private release verification](docs/gba-m11-release-evidence.md)

## v1.1.0 (2026-12-11)

- **M8.1–M8.2.** Added the animated Horizon title screen and Professor Oak and Pikachu intro. Smoothed the bedroom arrivals, rebuilt the Kanto starting house and expanded the opening scenes and starter ceremonies across all four regions.
- **M8.3–M8.5.** Populated Kanto, Johto and Sinnoh with new conversations, signs, roaming townsfolk, route trainers and pickups. Reworked the regional stories with expanded rival, Gym, Team Rocket and Team Galactic scenes and cutscenes.
- **M8.6.** Updated Hoenn guest and Gym dialogue, added the Littleroot host Match Call and refined the World Stadium Envoy, contender and Hall of Champions scenes. Verified five v1.0.0 battery-save upgrades across the four regions and Stadium.
- Reproduced the frozen ROM and ELF in a clean, offline Docker build. The official four-ROM HZMP1 patch works with both supported Platinum editions in the Python CLI, standalone offline patcher and bilingual web patcher. [Release verification](docs/gba-m8-6-cohesion-signoff-evidence.md#phase-2-release-verification)

## [1.0.1] - 2026-12-09

- Added the M7 Multi-ROM Patcher with a Python `HZMP1` CLI and an offline HTML5 patcher (`patcher/horizon-patcher.html`).
- Launched the public English-default bilingual GitHub Pages website (`index.html`/`de.html`, `guide.html`/`guide-de.html`, `patcher.html`/`patcher-de.html`) with 14 curated 3× live GBA screenshots and an integrated **4-ROM Web Patcher**.
- Generated and verified the official `v1.0.0` Multi-ROM bundle (`docs/patches/pokemon-horizon-world-champion-v1.0.0.hzmp`, `9,071,437` bytes / `8.65 MiB`, SHA-256 `339d66b9f26b3a85d16db34ce50edc6e079240504163eab68b96886cf00b10c9`) against all four pinned US Rev 0 retail ROMs (Emerald, FireRed, HeartGold, and Platinum — accepting both standard NTR decrypted and DSi-signed No-Intro NDS dumps) in both Python CLI (`1.72 s`) and the browser codec, auto-loaded and SHA-256-verified directly by the Web Patcher over same-origin `connect-src 'self'`.
- Reworked the README around getting started, web patching, and save compatibility. Added Release CI (`.github/workflows/release.yml`) to verify and publish the source-only tools and checksum manifests (`v1.0.1` Latest Release).
- The v1.0.0 Gold-Master ROM remains byte-identical with SHA-256 `61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509`.

## v1.0.0 (2026-12-09)

- Choose a Johto or Kanto start and carry one team and save across four full regional campaigns. Explore Johto's Rocket story and the shared Indigo League, Kanto's Power Plant and Mt. Silver, Hoenn's land-and-sea routes and Wallace's League, and Sinnoh's Galactic campaign, Distortion World, and Cynthia's League.
- Earn four badges to get the Travel Pass. Visit the four regional harbors and ride the Magnet Train between Goldenrod and Saffron after unlocking it.
- Track all 32 badges, the shared Target Level (`T`), regional qualifications, and World Titles on the Trainer Card. Open the four-region World Map from Start or switch to it with Select from the region map. Fly destinations stay local to the current region.
- Unlock 11 field actions globally and use them with the relevant regional badges. The team keeps all four move slots free for battle moves.
- Challenge the Horizon World Stadium after earning all three regional qualifications. The island has a World Championship bracket, preparation services, and a Hall of Champions.

<details>
<summary>Late-game story, quest and Championship spoilers</summary>

- World Stadium qualification requires defeating Red, Hoenn Champion Wallace, and Sinnoh Champion Cynthia.

</details>
- Explore native GBA Johto and Sinnoh maps alongside Kanto and Hoenn, with source-accurate trainer portraits and overworld sprites staged from the pinned donors. The National Pokédex spans the original 493 species.
- The Gold-Master audit covered 1,229 linked maps, all 421 map sections, live blackout recovery in all four regions and the Stadium, two corrupted-slot recovery cases, and 67 historical save fixtures. The release tooling verifies the same ROM and ELF hashes across independent clean builds and supports local BPS generation and application.

[Player guide](docs/player-guide.md) · [Save compatibility](docs/save-compatibility.md) · [Build and patch guide](docs/build-and-release.md) · [Gold-Master audit](docs/gba-m5-9-gold-master-evidence.md) · [Release verification](docs/gba-m6-release-evidence.md) · [Credits](CREDITS.md)
