# M10 playtest triage and polish

This is the engineering record for the M5 cartridge after the private
[alpha-1.1.0 playtest kit](gba-m11-release-evidence.md). The alpha manifest
and hosted patch still describe the [M9.7 build](gba-m9-7-consistency-evidence.md).
The owner’s full playthrough and decision to publish remain separate.

## M10.0 · Five maps

Johto and Sinnoh use their own GBA charts from the pinned HnS and Morti
sources. The conversion retains the native Kanto and Hoenn charts and
corrects Kanto destinations including Route 28, the Mt. Silver crossing
and Indigo Plateau. The regional audit checked all 1,680 cells, including
the shared Kanto and Johto destinations, plus PokéNav zoom, Town Map,
Fly and Pokédex overlays.

| Chart | Destinations | Occupied cells | Tiles of 256 | Colors of 48 |
| --- | ---: | ---: | ---: | ---: |
| Johto | 54 | 111 | 255 | 21 |
| Sinnoh | 79 | 124 | 228 | 19 |
| Kanto | 49 | 97 | 178 | 25 |
| Hoenn | 74 | 167 | 235 | 30 |

The final 240 × 160 World Map restores the Japanese archipelago. Its 30
coastline rings cover 2,739 land pixels. The six labeled destinations
include Indigo and World Stadium. Five callout lines keep the labels clear
of the markers. The map uses 265 of 512 tiles and one 16-color bank.
The original review covered 164 regional and world views, followed by
seven revised overview states and six player positions on the Japan map.

## M10.1–M10.5 · 42 regional audit batches

The regional numbering covers 13 Kanto, 10 Johto, 9 Sinnoh and 10 Hoenn
batches. The first 38 span the opening, interactions, progression and
dialogue passes. The last four cover character presentation.

| Audit range | M10.1 opening and canon | M10.2 field interactions | M10.3 access and progression | M10.4 residents and trainers |
| --- | --- | --- | --- | --- |
| K01–K12 | Oak’s ceremony, Silver’s counter-starter theft and Blue’s Route 22 mentorship | Pallet homes and lab, Gym statues, bins, gates, consoles and signs | Viridian’s seven-badge check and directions, Snorlax, ship access and Cerulean Cave | Three aides with four states each, Pallet residents, 119 other residents and 37 ordinary trainers |
| J01–J09 | Elm’s ceremony, starter choice and guest continuity | Elm’s lab, healing station and town and dungeon props | Four closed Gyms, Route 30, Victory Road guards and all four Cherrygrove rival approaches | 30 upstairs receptionists in ten Centers and 50 ordinary trainers |
| S01–S08 | Twinleaf guest room, lake, Barry and Rowan | Lab, Canalave Library, Mining Museum, Galactic HQ and dungeon exhibits | Routes, Galactic checkpoints and League gates | 20 service desks, three Oreburgh Machop and 56 ordinary trainers |
| H01–H09 | Littleroot guest arrival, Birch rescue and survey | Guest-house sign, misplaced signs and Walda’s conversation tile | Route 101, Cycling Road, Sootopolis Gym and Ever Grande guards | Birch’s aide, Safari workers and Mauville prize clerks |

A home-region theft happens once. The guest region remembers that choice.
Blue leaves Route 22 for Viridian Gym at seven local badges. The field pass
records 700 tile or actor assignments on 167 maps. Walking into a blocked
door and pressing A now share the same facing and input handling. The
38 held-input cases check 90 frames after dismissal. All 143 ordinary
trainers have distinct introductions, defeat lines and revisits, yielding
429 distinct dialogue blocks.

| M10.5 batch | What the player sees |
| --- | --- |
| K13 | Lance defends the Indigo title. Blue explains his former title and his role as Kanto’s eighth Leader. After the League and both badge sets, beating Red (893) atop Mt. Silver earns the Indigo qualification. Stadium spectators recall the summit. Red stays silent there and at the Stadium. |
| J10 | Eusine tracks Suicune at Burned Tower and Cianwood. The same nine poses come from HeartGold model 187 at both stops. At the Lake of Rage, Lance identifies himself and traces the radio signal behind the red Gyarados. |
| S09 | Cynthia introduces herself as Sinnoh Champion and a researcher of local myths in both Eterna gift branches. The elder ties her work to the Celestic mural. Looker identifies his International Police investigation after the Veilstone rescue. Buck’s Platinum sprite follows him from Stark Mountain to the Magma Stone and the Battleground. |
| H10 | Steven introduces himself as a former Hoenn Champion at Meteor Falls. Trainer 804 uses the Champion class and Steven portrait shared with Stadium trainer 2927. His original party and AI stay in place. Wallace (335) defends the Hoenn League title at Ever Grande. |

Two P3 fixes complete the pass. All eight Kanto Gym statue texts use
`Leader {leader} - {badge} Badge`, including Blaine’s pair at Seafoam.
`RemoveBagItem` owns SELECT cleanup. The native test retires two Old
Charms one at a time and checks that the first removal keeps SELECT
registered and the last clears it.

## Linked cartridge

Two sequential clean M5 builds produced byte-identical ROM and ELF
files. A direct byte comparison and the SHA-256 digests in both build
receipts agree. The M9.6 visual audit now pins Clean 2.

| Build or file | Identifier or SHA-256 |
| --- | --- |
| Clean 1 | `15821f4fde5c452a80e876b8f88f1df7` |
| Clean 2 | `63d6136e6d374e69b44b6350dc946a7b` |
| ROM, both builds | `f71788cf4dd0cdd24ace56e779bb7a98c604cbf4aa1ccfe9146b56b65e268dc2` |
| ELF, both builds | `3d1a7260a01d4cfc53cc957fce8877b0e17af0a3c1c23529ee1ac32e2d71a59e` |

| Measurement | Result |
| --- | --- |
| Linked ROM | 21,578,720 bytes (20.58 MiB), below 30 MiB. The padded cartridge is 32 MiB. |
| SaveBlock1 | 14,144 bytes, including 1,024 bytes of HZSV v3, with 1,728 bytes free |
| EWRAM / IWRAM | 223,766 / 28,376 bytes |
| Field OBJ palettes | Peak 14/16. Burned Tower and Cianwood use 10 and 11. Buck’s three maps use 9, 9 and 10. |
| Linked maps and warps | 1,331 maps, 3,807 warps, zero solid non-animated door warps |
| Flag audit | 140 pickup flags, zero collisions |
| Topology SHA-256 | `150497315852d34eee15b6a616db0d4255371e7c89285c9d3a32a5c6d52a3c4c` |
| Normal Latin font | M10.5 peaked at 207/208 px across 38 texts and 140 lines. The field fixture audit peaked at 208/208 px across 279 texts and 564 lines. |

Compared with M10.4, 34 of the 38 texts changed, accounting for 133
lines. The other four protect Red’s summit dialogue and qualification
and Eusine’s Cianwood scene. All 434 existing object graphics constants
kept their values. Of 5,112 object templates, only the five Eusine and
Buck placements changed graphics. Trainer 804’s six party records match
M10.4 byte for byte. All five map conversion reports match M10.0.

## M10.5 live review

The verifier ran 26 checks on Clean 2, including five trainer IDs and
the qualification bit after Red. All 54 distinct PNGs were reviewed
individually at 720 × 480, with exact 3× scaling from mGBA. No dialogue
was cut off. Eusine and Buck kept their colors and appearance across
locations. In Celestic, the mural elder and the adjacent Surf guide
retain their shared elder graphic and separate interactions.

| Scene | Frames | Observed |
| --- | ---: | --- |
| Viridian statue | 1 | “Leader Blue - Earth Badge” |
| K13 | 19 | Blue’s title and eighth badge, Red’s silent summit encounter and qualification, Lance at Indigo and two Stadium spectators |
| J10 | 8 | Eusine in the tower and beside Suicune in Cianwood, Lance investigating at the lake |
| S09 | 17 | Eterna, Looker at the Veilstone warehouse, Celestic and all three Buck encounters |
| H10 | 9 | Hoenn spectator, Steven’s cave introduction, Wallace’s League welcome and both Champion battle banners |

The local capture index is `captures.md`. The `m105/live.json` record
lists every PNG digest and the results of each interaction. The linked
audit in `m105/audit.json` also covers alternate greetings, Red’s
Stadium silence, the six trainer records and all eight statue texts.

## Sequential regression results

The focused Python suites overlap with `make check`. The table reports
them separately. The live M10 checks use Clean 2.

| Suite | Verified on 2026-12-13 | Failures |
| --- | --- | ---: |
| `gba_check.py` | 51 Markdown files, 487 local links, build budgets, rosters and release pins | 0 |
| `make check` | 579 tests, no skips | 0 |
| Python discovery, M9 / M10 / release site | 79 / 16 / 17 tests | 0 |
| `release_ci.py prepare --tag alpha-1.1.0` | Original alpha manifest and patch verified. Both archive formats include this evidence. | 0 |
| Native M5 staging | Five map reports and trainer control records checked | 0 |
| Native `TESTS=Horizon` / `TESTS=HZSV` | 205 / 9 tests | 0 |
| M10.1 | 9 live groups and 607 linked texts, 2,062 lines | 0 |
| M10.2 | 62 live interactions and 279 linked texts, 564 lines | 0 |
| M10.3 | 123 live interactions and 104 linked texts, 281 lines | 0 |
| M10.4 | 51 live interactions and 619 linked texts, 1,109 lines | 0 |
| M10.5 | 26 live checks and 38 linked texts, 140 lines | 0 |
| M9.7 with `--legacy` and `--alpha-bundle` | 82 pass records, including 15 cold Continues | 0 |
| M9.1 / M9.2 / M9.3 | 27 / 21 / 35 checks in the verification reports | 0 |
| M9.4a / M9.4b / M9.5 | 22 / 16 / 41 checks in the verification reports | 0 |
| M9.6 `--static-only` | 1 linked roster and placement audit | 0 |
| M8.4 / M8.4b | 36 / 68 checks | 0 |
| M8.5 / M8.5b / M8.6 | 46 / 99 / 50 checks | 0 |
| M5 release, Clean 1 `--compare` Clean 2 | 744 checks, including ROM and ELF equality | 0 |
| M5.6 four-region playtest | 229 checks, including the 16-scene showcase | 0 |

Two older M5 test setups needed the new progression prerequisites. The
sprite check visits Blue on Route 22 with six Kanto badges, then restores
the eight-badge state. The outdoor crossing check sets Barry’s battle and
Rowan’s debrief as complete before entering Sandgem and moving beyond it.
M10.1 separately checks that Blue leaves at seven badges and that the
roads stay blocked before those milestones. The M5 run checked all 106
actors on 93 maps and all 102 Sinnoh outdoor connections. The continuous
career earned 32 badges, all three qualifications and a World title, then
loaded the first title reward from a cold start.

### Cold Continue on Clean 2

| Save written by | Johto | Kanto | Hoenn | Sinnoh | Goldenrod | Total |
| --- | --- | --- | --- | --- | --- | ---: |
| v1.0.0 | Pass | Pass | Pass | Pass | Pass | 5/5 |
| v1.1.0 | Pass | Pass | Pass | Pass | Pass | 5/5 |
| alpha-1.1.0 | Pass | Pass | Pass | Pass | Pass | 5/5 |
| All versions | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 15/15 |

## Reproduction

Run `python3 tools/gba_build.py build --profile m5 --clean` twice, one
build at a time. Use the two output directories as the arguments to
`tools/gba_m5_verify.py --bundle CLEAN_1 --compare CLEAN_2`. The M10.5
verifier accepts `--bundle CLEAN_2` and an optional `--out` directory.
It reads the normal Latin glyph widths, trainer banks and event templates
from the cartridge. For the live cases it stages position, party and
progress, then uses controller input for dialogue and battles.

The legacy command is `python3 tools/gba_m97_verify.py --bundle CLEAN_2
--legacy --alpha-bundle ALPHA_BUILD`. It checks the source ROM hashes
before writing four regional saves and one Goldenrod save per version.
Each save is opened in a fresh emulator process on Clean 2.

Local logs and captures stay under `.local/artifacts/m10_5/`. ROMs,
ELFs, donor assets and save files remain private.
