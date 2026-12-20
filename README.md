# Pokémon Horizon: World Champion

[Start](#getting-started) · [Guide](https://auda29.github.io/pokemon-horizon-world-champion/guide.html) · [Deutsch](https://auda29.github.io/pokemon-horizon-world-champion/de.html) · [Report a Bug](#report-a-bug)

[![Public Checks](https://github.com/Auda29/pokemon-horizon-world-champion/actions/workflows/check.yml/badge.svg)](https://github.com/Auda29/pokemon-horizon-world-champion/actions/workflows/check.yml)

**Four regions. One team. 32 badges.** Start in Kanto or Johto, catch a
ferry to Hoenn and follow Team Galactic into Sinnoh’s Distortion World.
Your first partner can walk beside you all the way to **Horizon World Stadium**
to challenge Red for the world title.

**[Build my GBA game](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html)** · [Web-Patcher auf Deutsch](https://auda29.github.io/pokemon-horizon-world-champion/patcher-de.html)

You need **4 original US Rev 0 dumps** of Emerald, FireRed, HeartGold and Platinum.
Your files stay on your device.

**[beta-3.0.0 · Public Beta](https://github.com/Auda29/pokemon-horizon-world-champion/releases/tag/beta-3.0.0)** · English game text ·
[How to play](#getting-started) · [Bring your save from v1.0.0 or later](#save-compatibility)

| The animated title screen at dusk | Four regions and the Stadium island |
| --- | --- |
| ![Coastline from the animated Horizon title sequence](docs/images/screenshots/00-horizon-title.png) | ![The four-region World Map](docs/images/screenshots/01-world-map.png) |

**Take your own route.** After four badges, pick a destination. Opponents scale
with your career and catch-up experience helps new recruits join the team.
Collect **493/493 Gen I–IV** and **211/211 Hoenn** entries in one save, whichever
starters you choose. [See how to complete the Pokédex](docs/player-guide.md#completing-the-pokédex)

## In-game screenshots

Gameplay screenshots, shown at 3× native resolution.
[Explore all 38 screenshots and capture notes](docs/images/screenshots/README.md)

| A battle in the Distortion World | Snow on Route 217 |
| --- | --- |
| ![A battle in the Distortion World](docs/images/screenshots/29-battle-distortion-world.png) | ![Snow on Route 217](docs/images/screenshots/30-battle-route217-snow.png) |

| Steelix in Maniac Tunnel | Oran Berries in Floaroma Town |
| --- | --- |
| ![Steelix in Maniac Tunnel](docs/images/screenshots/31-steelix-cave-follower.png) | ![Oran Berries in Floaroma Town](docs/images/screenshots/32-floaroma-berry-plot.png) |

**Career Options** · Press SELECT in START → OPTION to switch between Story, Normal, Hard and Expert. Toggle Exp. Share All after obtaining the item, or let your follower rest.

![Career Options](docs/images/screenshots/33-career-options-difficulty.png)

<details>
<summary>Show Mythical quests and finale screenshots (spoilers)</summary>

| Flower Paradise | Newmoon Island |
| --- | --- |
| ![Shaymin in Flower Paradise](docs/images/screenshots/36-flower-paradise-shaymin.png) | ![Darkrai on Newmoon Island](docs/images/screenshots/37-newmoon-island-darkrai.png) |

| Grand Final | Hall of Origin |
| --- | --- |
| ![Sunset at the World Stadium](docs/images/screenshots/34-grand-final-sunset-battle.png) | ![Arceus at the sky altar](docs/images/screenshots/35-hall-of-origin-arceus.png) |

| Red steps aside after the Grand Final | Four professors welcome the new Champion |
| --- | --- |
| ![Red steps aside after the Grand Final](docs/images/screenshots/28-grand-final-red-aside.png) | ![Four professors welcome the new Champion](docs/images/screenshots/27-world-coronation-professors.png) |

</details>

## Four regions

| Region | What you will find |
| --- | --- |
| **Johto** | Choose a starter from Professor Elm. Explore Heart & Soul’s native GBA routes, visit Ecruteak and ride the Magnet Train from Goldenrod. Your ferry departs from Olivine. |
| **Kanto** | Choose a starter from Professor Oak. Explore FireRed’s towns, restore the Power Plant and climb Mt. Silver to challenge Red. Your ferry departs from Vermilion. |
| **Hoenn** | Explore Emerald’s native GBA routes, reach Wallace at the League and sail from Slateport Harbor. |
| **Sinnoh** | Follow the Platinum story through Valley Windworks, Spear Pillar and the 2D Distortion World. Challenge Cynthia and sail from Canalave Harbor. |

## Key features

- **One save, one party.** After four total badges, collect a Travel Pass from
  your home professor. Keep your badges, party, Bag and PC boxes as you travel.
- **Build a team across Generations I–IV.** Use the physical/special split, reusable
  TMs, a toggleable party Exp. Share, Move Reminders and repeatable tutors.
- **11 field actions without using a move slot.** An item unlocks each action
  across your career. Regional badges authorize it where you are.
- **Shared Target Level (T).** Trainers scale with your career and catch-up
  experience helps new team members train. The Trainer Card tracks all 32 badges.
- **A championship across regions.** Defeat Red, Wallace and Cynthia to
  qualify. Charter to the Stadium island and register for the tournament.

## New in the Public Beta

- **All nine Mythicals in one save.** Follow [solo quest clues](docs/player-guide.md#mythical-quests) to seven wild encounters, hatch Manaphy and breed Phione with Ditto. All 81 starter combinations and either Dojo choice can complete the National Dex.
- **31 authentic Johto and Sinnoh signature tracks.** Hear New Bark Town as you step outside, then listen for familiar battle themes when you face Lance, Red and Cynthia. [Explore the soundtrack](docs/player-guide.md#regional-music).
- **Shopping and PC storage.** Standard stones cost ₽3,000 and a Linking Cord costs ₽6,000. The PC protects the last member of the 12 starter families, seven fossil families and the Porygon, Riolu, Togepi, Tyrogue, Beldum, Drifloon and Eevee lines. Register every member as caught or keep a spare Pokémon or Egg from that family. Keep Manaphy until you hatch Phione. A Phione Egg alone won’t lift the restriction.
- **The last eight badges.** After badge 24, first-clear Gym aces can reach Lv. 72 on Normal. Look for an indigo rift in the Distortion World and a gold sunset in the Grand Final. A full Bag no longer holds up the coronation. Collect both gifts from the Lobby registrar later.
- **Verification.** The [four-ROM audit](docs/gba-beta-3-0-0-release-evidence.md#four-rom-hzmp1) found zero retail matches of 16 bytes or more within individual inserts. A full four-region human playthrough remains pending.

## Getting started

1. **Patch locally.** Supply your own legally obtained **US Rev 0** dumps of
   Emerald, FireRed, HeartGold and Platinum. The
   [web patcher](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html)
   reads one ROM at a time during assembly to reduce memory use on phones. Check that it displays **beta-3.0.0**.
   The [standalone HTML download](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.0.0/horizon-patcher.html) includes the patch.
   A desktop browser is recommended. Mobile assembly depends on available tab memory.
2. **Build and download.** Select **Build my GBA game** online or **Assemble ROM** offline.
   The patcher verifies the output before offering the 32 MiB `.gba` download.
3. **Open the game in an emulator.** Use mGBA (tested), Delta on iOS or RetroArch with the mGBA core.
   In mGBA, use RTC and FLASH1M (128 KiB). Choose **New Game** and save in-game.
   Returning players should [back up their save](#save-compatibility) before choosing **Continue**.

### Optional verification and developer tools

The [beta-3.0.0 release manifest](config/release-beta-3.0.0.json) records **22,392,128 bytes**
of linked space. The padded ROM’s SHA-256 is
`ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a`.

- From a checkout, open the [offline patcher](patcher/horizon-patcher.html)
  and select the [beta HZMP1 bundle](docs/patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp).
- The Python [Multi-ROM Patcher CLI](docs/multirom-patcher.md#command-line-patcher)
  can verify inputs, create a bundle from a verified build, inspect it and apply it.
- Follow the [build and Docker guide](docs/build-and-release.md) to stage dependencies
  and run `make release-repro` for two byte-identical source builds.

## Save compatibility

Back up your **v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0, alpha-1.4.0, alpha-1.5.0, alpha-2.0.0, alpha-2.1.0 or alpha-2.2.0** in-game save. The [.sav/.srm inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves)
checks 128 KiB FLASH1M saves with or without a 16-byte RTC footer. Download an
unchanged copy named `pokemon-horizon-world-champion-beta-3.0.0.sav` and pair
it with the new ROM. Choose **Continue**.
[Save compatibility guide](docs/save-compatibility.md)

## Report a bug

[Open a bug report](https://github.com/Auda29/pokemon-horizon-world-champion/issues/new?template=bug_report.yml) with your version, device, emulator or browser,
starting region, location and badge count. Include the steps, expected result,
actual result and any error text. **Never upload ROMs or personal saves.**

## Documentation

Public history starts with the curated **alpha-2.2.0** snapshot. Earlier
milestones are documented in the changelog and verification notes.
See [Contributing](CONTRIBUTING.md) for development checks.

- [beta-3.0.0 release verification](docs/gba-beta-3-0-0-release-evidence.md)
- [M15 items and Itemfinder](docs/gba-m15-donor-items-evidence.md), [M14 trainers and residents](docs/gba-m14-donor-parity-evidence.md) and [M13 playtest polish evidence](docs/gba-m13-playtest-polish-evidence.md)
- [Player guide](docs/player-guide.md) and [game design](docs/game-design.md)
- [Offline and command-line patching](docs/multirom-patcher.md) and [build and release](docs/build-and-release.md)
- [Exact progression rules](docs/progression-rules.md) and [regional entry points](docs/regional-entry-points.md)
- [Development milestones and evidence](docs/milestones.md) and [GBA migration plan](docs/gba-migration-plan.md)
- [Changelog](CHANGELOG.md), [credits](CREDITS.md) and [license](LICENSE)

Run `make check` for the public documentation, data and host-code checks.

## Legal and asset policy

Pokémon Horizon: World Champion is an unofficial, non-commercial fan project.
Pokémon and related names belong to their respective owners. Use legally
obtained dumps of your own cartridges. Keep ROMs, local patches, saves and
extracted game assets out of Git and public CI. The tracked beta-3.0.0 HZMP1 bundle
uses zlib to compress literal bytes (`TargetInsert`), donor references
(`SourceCopy`) and output references (`TargetCopy`). There is no XOR step.
The literals include compiled Horizon changes and adapted GBA maps and tilesets.
They are readable without the ROMs and may contain shorter retail matches.
See [upstream credits and notices](CREDITS.md).
Review redistribution rights before sharing a bundle or embedded copy.
[Build asset policy](docs/build-and-release.md#asset-policy)
