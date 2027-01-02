# Pokémon Horizon: World Champion

**Four regions. One team. 32 badges.** Start in Kanto or Johto and sail to Hoenn and Sinnoh with your first partner.<br>
Chase the world title and catch all **493 Pokémon** in one save in this English & German [GBA Public Beta](https://github.com/Auda29/pokemon-horizon-world-champion/releases/tag/beta-3.6.0).

## Play in 3 Steps

1. **Prepare four US Rev 0 ROMs.** Unzip your own legally obtained cartridge dumps of
   **Emerald** and **FireRed** (`.gba`) plus full, untrimmed **HeartGold** and **Platinum** (`.nds`).
   The exact same 4 US Rev 0 cartridges build both English and German ROMs.
2. **Patch on your device.** Select all four files in a desktop browser and download the verified 32 MiB `.gba`.
   - In the [Web Patcher](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html)
     ([Deutsch](https://auda29.github.io/pokemon-horizon-world-champion/patcher-de.html)), pick **English ROM** or **German ROM**, then choose **Build my GBA game** and **Download verified .gba**.
   - Offline, open [horizon-patcher.html for beta-3.6.0](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.6.0/horizon-patcher.html)
     with the English patch included. For the German ROM, also download [pokemon-horizon-world-champion-beta-3.6.0-de.hzmp](docs/patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp),
     open **Use a separate patch → Choose patch**, leave **Custom HZMP** unchecked, then choose **Build my GBA game** and **Download verified .gba**.
3. **Play in your emulator.** Open the `.gba` in **mGBA** (tested), **Delta** on iOS or
   **RetroArch** with the mGBA core. Choose **New Game** (or **NEUES SPIEL** in German) and save in-game.
   Returning to Horizon? [Back up and copy your save](#save-compatibility) before choosing **Continue** (or **WEITER** in German).

[Watch the 60-second trailer](https://auda29.github.io/pokemon-horizon-world-champion/#trailer) · [Player Guide](https://auda29.github.io/pokemon-horizon-world-champion/guide.html) · [Auf Deutsch](https://auda29.github.io/pokemon-horizon-world-champion/de.html) · [Troubleshooting](https://auda29.github.io/pokemon-horizon-world-champion/guide.html#faq) · [Report a bug](#report-a-bug)

### Known limitations

- **Four exact US Rev 0 dumps required.** European or German retail dumps are not supported for either language.
- **Offline standalone embeds English.** Building the German ROM offline requires also selecting the separate [DE `.hzmp` patch](docs/patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp).
- **Mobile browser memory.** Mobile browsers read files one at a time to save RAM; a desktop browser is recommended for fastest patching.
- **Backups, scope & open checks.** Back up your `.sav` before upgrading. Optional side minigames such as Pokéathlon and Sinnoh Underground are postponed ([regional system inventory](docs/regional-systems.md)). A full continuous human four-region playthrough, real GBA hardware testing and a subjective 168-track listening pass remain open external checks ([beta-3.6.0 verification report (gameplay spoilers)](docs/gba-beta-3-6-0-release-evidence.md)).

## Highlights

| The title screen at dusk | Your route across four regions |
| --- | --- |
| ![The Horizon logo over a coastline at sunset](docs/images/screenshots/00-horizon-title.png) | ![The World Map with Kanto, Johto, Hoenn and Sinnoh](docs/images/screenshots/01-world-map.png) |

- **Pick your next port.** After four badges, ask your home professor for the Travel Pass.
  Sail from Vermilion, Olivine, Slateport or Canalave with your party, Bag and PC boxes intact.
- **Train at your pace.** Opponents scale with your career. Catch-up experience helps
  new recruits, and 11 field actions leave move slots free. Press SELECT in START → OPTION
  to open Career Options and choose Story, Normal, Hard or Expert.
- **Complete both Pokédexes solo.** Reach **493/493 Gen I–IV** and **211/211 Hoenn**
  with any starters and either Dojo choice. All nine Mythicals have solo quests.
  [Track your progress](https://auda29.github.io/pokemon-horizon-world-champion/guide.html#mythicals) with clues hidden until you ask.
- **Hear 168 authentic regional tracks.** Across all 636 maps in Johto and Sinnoh,
  listen for 63 tracks in Johto and 105 in Sinnoh. Stay in Jubilife past dusk
  for the night arrangement. [Regional music](docs/player-guide.md#regional-music)
- **Plan a team across generations.** There are 36 adjusted prices (45 audited total).
  Standard stones cost ₽3,000 and a Linking Cord costs ₽6,000. The PC checks 27 families
  before release. Aerodactyl is a family of one, so you can release your only one as soon as you revive it.
  [Check the rules and prices](https://auda29.github.io/pokemon-horizon-world-champion/guide.html#pokedex)

### What’s new in beta-3.6.0

- **Four Platinum stories in Sinnoh** · After the League, take the ferry from Snowpoint City. Pick three Pokémon to team up with a familiar rival in a 2v2 battle.
- **A mountain mystery** · Join an old friend to stop a final scheme deep inside the volcano. If you already finished the earlier quest, you can still play the new ending.
- **Six repeatable battles** · Face your rival and five former partners as often as you like. Bring your full team.
- **Keep your team** · English and German battery saves remain 100% compatible. Back up your in-game save from any release from v1.0.0 through beta-3.5.0 before opening it in beta-3.6.0.
- **German edition** · The German edition now has 33,906 translated strings. Both versions add 0 B of static RAM.

### Returning features

- **Flight over four regions** · Fly across the mountains at sunset and watch the World Stadium light up on the coast. Press **A**, **B**, **START** or **SELECT** to skip straight to the title screen. Leave the title screen idle to replay the intro.
- **World Stadium Plaza** · Walk under either side of the arch when you arrive by ship. Stand in front of the central plaque and press **A** to read it.
- **Adventure Journal** · Press **START** on the World Map to see where you left off and what to do next in each region. Press **START** again to return.
- **Trainer Card** · Flip the card with **A** and press **SELECT** for **Seals & Guide**. The guide shows the redesigned Red Seal, Emerald Seal and Platinum Seal alongside their qualification goals.
- **Title-Screen Career Options** · Open **OPTION** and press **SELECT** before New Game or Continue to set your difficulty and follower. Save in-game to keep your choices.
- **Horizon Sunset** · A sunset over the water frames the main menu. Look for scenery on six routes.
- **Optional Short Intro** · Hold **R** when Oak introduces Pikachu. At your home lab you can also choose the short introduction before picking a partner.
- **Save recovery** · Continue and both save inspectors check the player name and gender in each slot. If the newest slot fails, they can recover an older valid save. Check the selected progress against your backup before saving again.
- **Native checks** · Player validation runs before slot selection. Static IWRAM use remains at 27,240 B, leaving 984 B under the ceiling and at least 2,196 B of untouched stack space across 48 probes.

### English and German

**Complete German in-game translation alongside English.** Build either the English or German ROM from the exact same four US Rev 0 cartridges — `33,906` translated strings across menus, battles, moves, items, abilities, map names, Pokédex entries and dialogue, plus `85` localized GBA UI graphics (`DRÜCKE START`, `WELTKARTE` / `STADION`, `KP`/`EP`, battle & summary sheets).

The German Pokédex sorts all **493 National** and **211 Hoenn** species in German A–Z order (`Aalabyss`, `Abra`, `Absol`, `Aerodactyl`…). Your `.sav` files are **100% shared between English and German**. Your team and badges carry over, and Pokémon without nicknames take their new species name on evolution (`EvolutionRenameMon`). Language swaps preserve custom nicknames, but evolution replaces an exact match for the other language’s species name (like “Endivie” for an English Chikorita) with the evolved species name in the active ROM’s language.

Earlier Public Beta highlights remain included: starter previews on the lab table, Running Shoes from Mom in Pallet Town or the Guide Gent in Cherrygrove City (hold **B** to run), guest starters up to Lv. 30, and save recovery warnings in both inspectors.

### Gym levels

First-clear Gyms scale more gradually at **20–24 badges**. On Normal with two
seals, the next Leader’s strongest Pokémon reaches Lv. 63, 65, 66, 67 and 68
as you earn each badge. [Level caps by difficulty](docs/progression-rules.md#difficulty) (contains late-game spoilers)

## In-game screenshots

Browse the [English gallery](https://auda29.github.io/pokemon-horizon-world-champion/#showcase) or the [German gallery](https://auda29.github.io/pokemon-horizon-world-champion/de.html#showcase) at 3× native resolution.
The beta-3.6.0 showcase keeps the beta-3.4.0 gallery, including two opening scenes, the main menu, Adventure Journal and Trainer Card in both languages.
Story scenes, Legendary locations and the finale stay hidden until you expand the gallery.

| World Stadium at dusk | Flight over four regions |
| --- | --- |
| ![Floodlights reflected in the water](docs/images/screenshots/50-intro-stadium-panorama.png) | ![A bird with green-tipped wings flying over the mountains at sunset](docs/images/screenshots/51-intro-four-regions-flight.png) |

| Horizon Sunset | Adventure Journal |
| --- | --- |
| ![Continue menu over the sea at sunset](docs/images/screenshots/43-sunset-main-menu.png) | ![Johto progress and next step on the World Map](docs/images/screenshots/44-world-map-journal.png) |
| [German main menu](docs/images/screenshots/46-de-sunset-main-menu.png) | [German Adventure Journal](docs/images/screenshots/47-de-world-map-journal.png) |

| German title screen (`DRÜCKE START`) | German World Map (`WELTKARTE`) |
| --- | --- |
| ![Horizon title screen above a dusk coastline with DRÜCKE START](docs/images/screenshots/39-de-title.png) | ![German WELTKARTE overview highlighting STADION](docs/images/screenshots/40-de-world-map.png) |

| German battle HUD (`KP`/`EP`) | German Pokédex A–Z (`Aalabyss`–`Aerodactyl`) |
| --- | --- |
| ![Endivie battles Fiffyen with KP and EP gauges](docs/images/screenshots/41-de-battle.png) | ![German National Pokédex in A–Z mode showing Aalabyss, Abra, Absol and Aerodactyl](docs/images/screenshots/42-de-pokedex-az.png) |

| Snow on Route 217 | Steelix follows you underground |
| --- | --- |
| ![Infernape battles Snover in the snow](docs/images/screenshots/30-battle-route217-snow.png) | ![Steelix follows the trainer through Maniac Tunnel](docs/images/screenshots/31-steelix-cave-follower.png) |

| Oran Berries in Floaroma Town | Career Options |
| --- | --- |
| ![A ripe Oran Berry tree beside the flower shop](docs/images/screenshots/32-floaroma-berry-plot.png) | ![Career Options showing Normal difficulty, Exp. Share locked and Follower on](docs/images/screenshots/33-career-options-difficulty.png) |

Press **START → OPTION → SELECT** to choose Story, Normal, Hard or Expert.
Toggle Exp. Share All after obtaining the item, or let your follower rest.

<details>
<summary>Show late-game screenshots, Mythical solutions and the final opponent (spoilers)</summary>

| Spear Pillar | Distortion World |
| --- | --- |
| ![Giratina and Cynthia at the summit](docs/images/screenshots/11-sinnoh-spear-pillar.png) | ![Lucario faces Giratina against the indigo rift](docs/images/screenshots/29-battle-distortion-world.png) |

| Flower Paradise | Newmoon Island |
| --- | --- |
| ![Shaymin on a round stone clearing among the flowers](docs/images/screenshots/36-flower-paradise-shaymin.png) | ![Darkrai at the lake](docs/images/screenshots/37-newmoon-island-darkrai.png) |

After defeating Cynthia, take the Egg at Canalave Harbor and hatch Manaphy.
Leave Manaphy with Ditto at Day Care and hatch their Egg to register Phione.
Until then the PC protects your only Manaphy, even if you have a Phione Egg.
[All nine Mythical quests](docs/player-guide.md#mythical-quests)

[The Trainer Card](docs/images/screenshots/13-trainer-card-32-badges.png) shows all 32 badges and three seals. [German Trainer Card](docs/images/screenshots/45-de-trainer-card-32-badges.png)

[Seals & Guide](docs/images/screenshots/48-seals-guide.png) · [Siegel & Hilfe](docs/images/screenshots/49-de-seals-guide.png)

Defeat Red at Mt. Silver, Wallace in Hoenn and Cynthia in Sinnoh in any order
to qualify for the Stadium. Red returns for the Grand Final.

| Grand Final | Hall of Origin |
| --- | --- |
| ![Red sends out Snorlax at sunset](docs/images/screenshots/34-grand-final-sunset-battle.png) | ![Arceus at the sky altar](docs/images/screenshots/35-hall-of-origin-arceus.png) |

| The path to the Hall | The new Champion |
| --- | --- |
| ![Red steps aside after the Grand Final](docs/images/screenshots/28-grand-final-red-aside.png) | ![Four professors gather for the coronation](docs/images/screenshots/27-world-coronation-professors.png) |

If your Bag is full, collect both gifts from the Lobby registrar later.

</details>

[Full capture index and notes](docs/images/screenshots/README.md) (contains late-game spoilers)

## Save compatibility

Upgrading from **v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0, alpha-1.4.0, alpha-1.5.0, alpha-2.0.0, alpha-2.1.0, alpha-2.2.0, beta-3.0.0, beta-3.1.0, beta-3.1.1, beta-3.2.0, beta-3.3.0, beta-3.4.0, beta-3.4.1, beta-3.4.2 or beta-3.5.0**?
Use **START → SAVE**, close the emulator and keep a separate backup of your `.sav` or `.srm`.
Use the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves)
or the offline inspector. It checks a 128 KiB FLASH1M battery save with or
without a 16-byte RTC footer locally on your device. If a newer save is damaged,
compare the selected older save with your backup before saving in-game.
The same `.sav` works seamlessly in both English and German ROMs.

Download the unchanged copy as `pokemon-horizon-world-champion-beta-3.6.0-en.sav` (or match your German ROM’s filename).
Match the save name your emulator creates for the ROM. For example, use
`Horizon.sav` in mGBA or `Horizon.srm` with RetroArch’s mGBA core for `Horizon.gba`.
Rename only the copy. In Delta, long-press the game and select
**Manage Save File → Import Save File**. Choose **Continue**
and check your party and badges before saving again. Keep the original for rollback.
[Emulator setup and save checklist](https://auda29.github.io/pokemon-horizon-world-champion/guide.html#emulator) · [Save troubleshooting](docs/save-compatibility.md)

## Report a bug

[Open a bug report](https://github.com/Auda29/pokemon-horizon-world-champion/issues/new?template=bug_report.yml) with your version, device, emulator or browser,
starting region, location and badge count. Include the steps, expected result,
actual result and any error text. Remove private paths. **Never upload ROMs or personal saves.**
For vulnerabilities, follow the [security policy](SECURITY.md).

## For Developers & Reproducible Builds

<details>
<summary>CLI, Docker, source builds and checksums</summary>

- The Python [Multi-ROM Patcher CLI](docs/multirom-patcher.md#command-line-patcher)
  verifies inputs, creates bundles from verified builds, inspects them and applies them.
  The checkout and tools archives use separate [EN](docs/patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp) and [DE](docs/patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp) HZMP1 bundles.
- Follow the [build and Docker guide](docs/build-and-release.md) to stage dependencies
  and run `make release-repro` from the beta-3.6.0 tag for two byte-identical source builds.
- Run `make check` for documentation, data and host-code checks.
  [Contributing](CONTRIBUTING.md) · [![Public Checks](https://github.com/Auda29/pokemon-horizon-world-champion/actions/workflows/check.yml/badge.svg)](https://github.com/Auda29/pokemon-horizon-world-champion/actions/workflows/check.yml)

The [beta-3.6.0 release manifest](config/release-beta-3.6.0.json) records **23,334,648 bytes**
of linked space for EN (**23,429,504 bytes** for DE, 27,240 bytes of static IWRAM and 224,534 bytes of EWRAM in both languages).
The 9,888,949-byte EN patch has SHA-256 `8f08e1b3eab931c676d06d16572217773c572bb5815b4f99c2c9d3213c360a4b`
(EN ROM SHA-256 `b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e`), and the
10,359,383-byte DE patch has SHA-256 `17126121305617f3096a008df23a44a6b7fbff9957e2b20cfc561ffb67d849b5`
(DE ROM SHA-256 `fbb2a6c0089239f98d28dc58377a4178bdebc3775a67d618063252635646be5f`).

The [four-ROM audit (gameplay spoilers)](docs/gba-beta-3-6-0-release-evidence.md#four-rom-hzmp1)
found zero retail matches of 16 bytes or more within individual inserts on both patches.
A full four-region human playthrough and a listening review of the soundtrack are still pending.

</details>

<details>
<summary>Design, history and verification (contains gameplay spoilers)</summary>

Public history starts with the curated **alpha-2.2.0** snapshot. Earlier
milestones are documented in the changelog and verification notes.

- [beta-3.6.0 release verification (gameplay spoilers)](docs/gba-beta-3-6-0-release-evidence.md)
- [beta-3.5.0 release verification (gameplay spoilers)](docs/gba-beta-3-5-0-release-evidence.md)
- [beta-3.4.2 release verification (gameplay spoilers)](docs/gba-beta-3-4-2-release-evidence.md)
- [beta-3.4.1 release verification (gameplay spoilers)](docs/gba-beta-3-4-1-release-evidence.md)
- [beta-3.4.0 release verification (gameplay spoilers)](docs/gba-beta-3-4-0-release-evidence.md)
- [beta-3.3.0 release verification (gameplay spoilers)](docs/gba-beta-3-3-0-release-evidence.md)
- [beta-3.2.0 release verification (gameplay spoilers)](docs/gba-beta-3-2-0-release-evidence.md)
- [beta-3.1.1 release verification (gameplay spoilers)](docs/gba-beta-3-1-1-release-evidence.md)
- [Items and Itemfinder](docs/gba-m15-donor-items-evidence.md), [Trainers and residents](docs/gba-m14-donor-parity-evidence.md) and [Playtest results](docs/gba-m13-playtest-polish-evidence.md)
- [Player guide](docs/player-guide.md) and [game design](docs/game-design.md)
- [Exact progression rules](docs/progression-rules.md) and [regional entry points](docs/regional-entry-points.md)
- [Development milestones and evidence](docs/milestones.md) and [GBA migration plan](docs/gba-migration-plan.md)
- [Changelog](CHANGELOG.md), [credits](CREDITS.md) and [license](LICENSE)

</details>

## Legal and asset policy

Pokémon Horizon: World Champion is an unofficial, non-commercial fan project.
Pokémon and related names belong to their respective owners. Use legally
obtained dumps of your own cartridges. Keep ROMs, local patches, saves and
extracted game assets out of Git and public CI. The tracked beta-3.6.0 HZMP1 bundles
use zlib to compress literal bytes (`TargetInsert`), donor references
(`SourceCopy`) and output references (`TargetCopy`). There is no XOR step.
The literals include compiled Horizon changes and adapted GBA maps and tilesets.
They are readable without the ROMs and may contain shorter retail matches.
See [upstream credits and notices](CREDITS.md).
Review redistribution rights before sharing a bundle or embedded copy.
[Build asset policy](docs/build-and-release.md#asset-policy)
