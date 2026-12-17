# M9.7 four-region consistency evidence

This audit follows [M9.1–M9.6](gba-m9-world-expansion-evidence.md) and [D026](decisions.md#d026-complete-4-region-world-expansion-floor-protected-legendary-scaling-non-missable-respawn-and-100-m9-visual-sign-off-m9m11). Its scope is the M5 release profile. The historical M9.6 visual matrix belongs to its original ROM. The targeted captures below cover the changed views on the new candidate.

## Fix Round 2 builds and compatibility

The two sequential builds use `python3 tools/gba_build.py build --profile m5 --clean`. Local evidence lives in `.local/artifacts/m9_7/`. The comparison in `reproducibility.log` covers the full padded ROM and the complete ELF as well as each receipt's digests. No ROM, ELF, private save or extracted art belongs in the source archive.

Both receipts report the same linked budgets. The local bundle paths are relative to the project root.

| Build | Receipt | SHA-256 of receipt |
| --- | --- | --- |
| Clean 1 | `.local/artifacts/gba/builds/659f00914c6b4f78aa815a51aeffdbe3/receipt.json` | `3a19be00baf30f055cfde4194c3d52784979c04ae9626b713b306235a8923c88` |
| Clean 2 | `.local/artifacts/gba/builds/59bb7f855b9046618c9b4981986aba0a/receipt.json` | `7b17fbd8af59b9f1fb959031ec8c7930b29128607616c4ca78edcf2d5ab164ce` |

| Byte-identical artifact | File bytes | SHA-256 |
| --- | ---: | --- |
| `pokeemerald-release.gba` | 33,554,432 | `60a9413926c7a69a68aa52a312e84ef8342bccff2dd63f788485a1efbe9a4460` |
| `pokeemerald-release.elf` | 31,513,988 | `00bf3ecab2244dd534839e5d1431845f2b536acb8f8ac1aa128fa224bd893bbc` |

The receipts differ only in the linker map digest. Replacing the compiler's temporary LTO filename prefix in each text map produced identical reports. Both receipts match the current build runner, 12 patches, 31 engine inputs, 93 converter inputs and three M5 data inputs. The ROM and ELF comparisons used the original bytes throughout.

The linked ROM occupies **21,535,012 bytes** of the 30 MiB project budget, up 112 bytes from Fix Round 1 and 8,316 bytes from M9.6. EWRAM uses 223,762 bytes and IWRAM uses 28,384 bytes. SaveBlock1 stays at **14,144 bytes** with **1,728 bytes free** after the 1,024-byte HZSV v3 record. The changes add no fields or offsets. The OBJ palette peak is **14/16**. The longest checked dialogue line is **208 pixels** using the linked normal Latin font.

The M9.6 capture tool pins Clean 2. The historical M9.6 reference is `0a0bdf5314364871b74951d36f592ffb` (ROM `1dfe46c0bc9bfe7b6b1eccd6c0f7519c84f2c27bfd1b95913bb3976dac0fb578`). The M9.5 topology SHA-256 remains `150497315852d34eee15b6a616db0d4255371e7c89285c9d3a32a5c6d52a3c4c` on all three builds. All 1,331 map IDs, 3,807 warp records and object and hidden-item flag owners match. There are zero flag collisions, zero solid non-animated door warps and zero visible seams across 420 connections (406 cardinal and 14 Dive).

### SELECT after quest handoffs

The previous M5 build consumed the Ship Key at the Abandoned Ship storage door and left item 738 registered. The same mGBA check on Clean 2 observed an empty SELECT slot immediately after the door unlocked and again after walking into the storage room. The pre-fix control is recorded separately in `regressions/pre-fix-control.log`.

Patch 11 now clears a matching registration when `RemoveBagItem` successfully removes the last copy. The field script command `removeitem` calls this function. The only caller of `RemoveBagItemFromSlot` is the Bag’s Toss action. The Battle Pyramid uses a separate inventory. Neither path handles quest handoffs.

| Native check | Coverage |
| --- | --- |
| Direct consumption | Ship Key, Amphy Remedy, Mystery Egg, Machine Part, Duck Remedy, Old Charm and Lunar Wing. Failed removals and partial stacks keep SELECT. Removing a different item leaves the Old Rod registered. |
| Automatic retirement | Works Key, Duck Remedy, Old Charm, Depot Key, Galactic Key, Lift Key, Card Key and Basement Key. Each stays registered until its story condition is met. Retirement also preserves unrelated registered gear. |
| Bike exchange | The original remove, give and `SwapRegisteredBike` sequence and the M5 exchange both retain SELECT in either direction. A full pocket with two copies of the old bike forces the replacement to fail and checks rollback. Existing dual ownership is preserved. |

M5 routes Rydel through `HorizonM5_ExchangeBike`. The live test talks to him in Mauville, swaps the registered Mach Bike for the Acro Bike, then swaps back. It checks both the Bag and SELECT after each exchange. Both bike IDs are exempt from removal cleanup so that the swap can read the prior registration.

## Wave 2A

| Area | Resolution and check |
| --- | --- |
| Career progress | Battle badge effects, obedience, the Save and Continue displays, Trainer Card and stars use the career totals. Ace levels come from the trainer's actual party. Hoenn Route 110 Jasmine is independent from Olivine's Leader and her rematch. Out-of-range Johto story operands cannot alias lower bits. |
| Hall of Fame | Sinnoh grants Hall PC access independently of the Hoenn clear flag. The live test opens the PC on a cold Continue, then checks that Hoenn appends its team while retaining Sinnoh's first 144-byte entry in flash. |
| Field tools and inventory | Steven delivers Dive at 57 TMs plus seven HMs. When the PC accepts a TM stack, the disc goes into the Bag. With both stores full, Steven grants permanent Dive access and reports that HM08 is a field action. All 64 discs and 50 PC slots stay intact. Completed Hoenn, Kanto and Sinnoh keys retire on map transitions. Successful removal clears SELECT only if it points to that key. Active keys and unrelated registrations stay available. A full Key Items pocket leaves the Devon Scope, Magma Emblem, Powder Jar and Go-Goggles scenes retryable. |
| Bikes, train and healing | Bike exchange follows the registered bike, keeps both bikes on existing dual-owner saves and rolls back a failed swap. The Magnet Train saves the departure heal point and restores the destination's. A stale FRLG Indigo respawn resolves to Viridian. |
| Save upgrades | Continue bounds template restoration by the map's object count, preserves generated interiors and repairs displaced Goldenrod residents. Legacy Hoenn legendary defeats reopen once when catch data is absent. Existing Lati and capture history survive. Cold tests cover both published save families, the four staged regional banks and a Goldenrod checkpoint per release. |
| Field navigation | Escape Rope uses a dry direction-aware approach, handles old signed coordinates, validates map and warp indices and preserves Route 23 row 152 in a signed 16-bit field. Corrected cave, building and slope permissions cover Union Cave, Slowpoke Well, Mt. Mortar, Mt. Silver, Iron Island, Windworks and Fuego Ironworks. |
| Walkable approaches | Residents and story actors leave Windworks, Pastoria Gym, Burned Tower, Floaroma Meadow, Victory Road Gatehouse, Snowpoint and the S.S. Anne gangway clear. The live route checks include walking through the six audited passages. Eusine has his own visible sprite. |
| Connections | Fourteen metatiles use the common outdoor bank while retaining elevation and collision, including Route 228 row 89, Hearthome and both sides of the Sunyshore gate. The camera test propagates reachable cells and checks visible secondary graphics on 406 cardinal connections, with 14 Dive links included in the 420-link inventory. |
| Navigation and sound | PokéNav resolves Mt. Silver Summit, Artisan Cave and Stadium interiors. All 24 M9 popup sections have themes. The 813 non-Hoenn headers avoid the placeholder Littleroot and Route 101 tracks. Regional interior and Surf music use linked song IDs. |
| Wild encounters | Rod tables cover 22 maps. Route 28, Ruins of Alph and Slowpoke Well gain land and water encounters. Six dry maps lose Surf slots. Oreburgh B1F supports both cave floors, and missing fishing headers are safe. |

### Linked Sinnoh comparison

The original local M8.4b reference was unavailable. A separate export of `fb6a5390e2e2134cdf4a8a51736e64a985663d04` was built with the same M5 profile in a temporary directory. Its ROM (`f11d4382aee5d49560e502df7de50713bf01ef96d3d2a2f439a0db2d23c329d2`) and ELF (`71a5dd738705268dc4d85f4b3b6386138985adb032d3e57b27a892d5b6f68b29`) both match the historical release evidence. This build serves only as M8.5a's input for comparing the original 355 Sinnoh maps. The comparison checks the original entrances, interactions, object identities, warp records and flags. It allows only the specified relocations and six changed cells on Hearthome, Route 222 and Sunyshore among those maps.

| Passage | Directed entrance pairs before → after | Reachable interactions before → after |
| --- | ---: | ---: |
| Floaroma | 158 → 210 | 78 → 90 |
| Pastoria | 840 → 872 | 224 → 238 |
| Valley Windworks | 30 → 42 | 12 → 14 |
| Snowpoint | 42 → 42 | 35 → 35 |

The solver retained all prior destinations and interaction targets from each entrance across obstacle states. Moving the Keeper clears the second temple entrance. The live test walks up to the new position and collects the Ancient Key.

## Wave 2B

| Area | Resolution and check |
| --- | --- |
| S1-P1-07 | The 35 ordinary counters comprise nine Johto, Sandgem, 13 Kanto and 12 other Sinnoh counters including the Battle Zone. At career target levels 5, 9, 13, 21, 29 and 37 the cumulative lists hold 5, 9, 11, 14, 17 and 18 items. They cover balls through Ultra, potions through Max, individual cures, Full Heal, Escape Rope, three Repels and Revive. Hoenn, department specialties, Celadon's Doll, Goldenrod herbs and the Stadium's 23-item prep shop retain their own inventories. |
| S1-P1-06, S2-P2-05 | Blackthorn, Fallarbor, Cerulean House 4, Pastoria East House and World Stadium share the free level-up and Egg Move picker. The Blackthorn Swagger tutor remains on the ¥4,000 schedule. The old follow-up question fits the normal font. |
| S1-P2-05 | Route 34, Route 5 and Solaceon share Route 117's native deposits, Eggs and fees. The regional attendants skip the Hoenn-only walking animation. Goldenrod's outdoor resident, Lavender House 2 and Eterna Condominiums 1F use Slateport's Name Rater. Cerulean and Eterna share Goldenrod's bike clerk. No new rooms or map flags are required. |
| S1-P2-04 | All eight defeated Hoenn Leaders offer repeatable rematches immediately after outstanding reward checks. The linked audit verifies each TM check, prompt and rematch target in order. Norman still checks for a pending Enigma Berry first. Wattson offers Shock Wave in the Gym and gives the Basement Key and Thunderbolt in town. Declining a rematch after Thunderbolt shows his completed-quest dialogue. Live double battles cover consecutive Roxanne teams 770 and 771 and Wattson teams 778 and 779. |
| S1-P1-02, S1-P2-01 | Power Plant Electrodes retire on capture. Red Gyarados keeps its shiny override on a retry. Lake progress, the Route 36 and Route 11 roadblocks and the six Rocket HQ generators can advance on a win independently of capture. Return encounters stand clear of both roads. Johto bits 160–165 track disabled generators and old hide flags still count. Previously retired story objects keep their old flags because the old format cannot distinguish every KO from a capture. |
| S1-P1-03, S1-P2-02 | Model B uses zero offset and a 65 cap. Floors are 20 for Route 36, 25 for Lapras and New Mauville Voltorb, 30 for Gyarados, HQ and Aqua Electrodes and Kecleon, 40 for Frontier Sudowoodo and 50 for Snorlax. Ordinary Hoenn encounters retry on re-entry. Steven's Route 120 bridge demonstration still clears the crossing and gives the Scope. The [plan](gba-m9-m11-world-expansion-plan.md) distinguishes the roaming Lati from Southern Island's native level 50. |
| S1-P2-03 | Lake Verity Barry (864) and Route 22 Blue (889) use the rival ace target T + 2. Meteor Falls Steven (804) uses the Champion target T + 11. |
| S2-P1-01–04, S4-P3-08 | The map placeholder uses the current region, including a separate Stadium name. The linked scan counts 67 non-Hoenn wall maps. Birch registers Hoenn research and celebrates the completed survey while retaining story flags and Poké Balls. Spear Pillar residents 1 and 4 check 199 before 175. Mom, professors and guest hosts recognize Indigo, while the Travel Pass offer and World Champion greeting retain priority. Indigo records victory independently of Red's qualification and the Hall explains the save prompt. |
| S2-P2-01–06 | Goldenrod's Underground and Bike Shop signs and Route 31's Dark Cave sign show open destinations. Lance checks signal shutdown first. Oak and Elm distinguish the Mystery Egg, delivery, Zephyr Badge and Togepi handoff. Blue recognizes Indigo, Red and the World title. |
| S2-P2-07–15 | Hoenn treats the player as a visiting Trainer in Rustboro, both floors of the rival's house, Birch's lab and Route 103. The host recognizes the Stone Badge. Rustboro School, Route 118 and Slateport Harbor explain badge-based Cut, Surf and Dive. Lilycove's contest instructions and the credits use the current game context. |
| S2-P2-16–22 | Barry and the briefcase reflect Lake Verity progress. Rowan recognizes the Beacon Badge and League victory. The sage checks both Orbs and both captures. Turnback Cave describes the actual exits. The Frontier Gate, regional refusals and Stadium use World Championship and four-region wording. |
| S2-P3 and S1-P3 | Cynthia speaks in the first person. Eusine tracks Suicune and all three Beasts. The technician recognizes Zapdos. Tin Tower naming and the Silver Wing route agree with the signs and Whirlpool requirement. Kanto preserves the selected gift through the pocket message. For both Fly and Rock Climb the live checks verify the duplicate dialogue, one Rare Candy, the receipt and no second payout on revisit. Wallace can defend again. Regigigas guidance covers boxed Regis. Elder Li explains destination badges for Flash. The [design](game-design.md) specifies the shared border. Johto and Kanto are selectable homes, with all four banks staged for compatibility. |
| S4-P3-09 | Ship Key (738), Amphy Remedy (877), Duck Remedy (884) and Depot Key (886) have distinct names. The linked item table retains each numeric ID. The audit checks 12 handoff, reminder and lock messages, searches the entire linked ROM for obsolete names across line and page breaks, and measures the updated text and all eight expanded HM notices with the linked Latin font. |

## Targeted live visual review

The M9.7 run captured 15 views three times each at 3× nearest-neighbor scale (720 × 480). All 45 PNGs passed file integrity, dimensions, nonblank image and settled field checks. The final sample waits for the location banner to clear. The visual review covers Windworks, Pastoria Gym, Burned Tower 1F, B1F Eusine, Floaroma, the gatehouse approach and crossroads, S.S. Anne, Route 23, Spear Pillar, Route 208 toward Hearthome, the Route 222 and Sunyshore sides and both sides of Route 228/229 including row 89. Local files are in `regressions/m97/recaptures/`. The full M9.6 placement matrix ran in static mode.

The reward checks also captured both pages of each Kanto duplicate gift and Steven's full-PC message in `regressions/m97/`. The Fly and Rock Climb messages peak at 205 and 207 px. The field-only notice reads “Your TM Case and PC are full.” on the first line and “HM08 is now a field action!” on the second. The linked font measures those lines at 147 and 137 px for each HM number. The Ship Key unlock and Cynthia's Duck Remedy handoff both reach 208 px.

## Regression gate

The 21 suites recorded **2,202 passes, 0 failures and 0 skips**. Builds and emulator tests ran sequentially on the same four-core host. The logs, exit codes, reports and captures are under `.local/artifacts/m9_7/regressions/`. The local `results.json` contains both receipts' hashes, file sizes, budgets and suite counts. The comparison and suite totals are also in `reproducibility.log`.

The host run uses clean 2 for `HORIZON_M57_BUNDLE`, `HORIZON_M58_BUNDLE`, `HORIZON_M85_BUNDLE` and `HORIZON_M95_BUNDLE`. For `HORIZON_M57_BASELINE`, a separate M5 build from the exported tree at `136344e0cb6fe6533a81a93da5504d468b2d9cf9` reproduced the [M5.6 reference](gba-m5-6-playtest-evidence.md) used for the M5.7 Phase 1 audit. The ROM digest was `ea86c23ba645142ce295fdb3763235607ecc97d66815335ed343c8ab25bb08c1` and the ELF digest was `186a3acefbbb3346bbd1856205cf6efe45f0602d232fa254a9623d7c144ddf42`.

The Phase 1 comparison initially expected identical actor positions on every retained floor. Comparing the M5.6, M8.4b, M9.6 and M9.7 ROMs identified the exact changes in `phase1-actors.log`. M8.4b already had a resident at (6, 8) in each of ten Johto Cable Clubs and two residents at (12, 11) and (14, 9) on Indigo Plateau. M9.7 moved only the two gatehouse guards from (7, 7) and (14, 7) to (9, 6) and (12, 6). The linked test now requires those exact positions for the corresponding versions. It still checks every retained floor's dimensions, movement, triggers, warp positions and raw warp records against Phase 1.

The isolated native test tree used the M5 engine defines and `test/*.c` plus `test/horizon/*.c`. The test sources were present in `test/horizon` before conversion so the converter included the Johto, Barry and M9.2 fixtures in the native trainer table. Each filtered native run used a single emulator. The historical comparisons used the retained M5.6 and M8.4b reference bundles after checking both ROM and ELF digests. The rerun required no historical source exports. The temporary native tree was removed after both filters passed.

| Suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| `python3 tools/gba_check.py` | 1 | 0 | 0 |
| `make check` with linked bundles | 558 | 0 | 0 |
| `python3 -B -S -m unittest discover -s tests -p 'test_gba_m9*.py'` | 79 | 0 | 0 |
| `python3 -m unittest -v tests/test_gba_release_site.py` | 15 | 0 | 0 |
| Native GBA `TESTS=Horizon` | 203 | 0 | 0 |
| Native GBA `TESTS=HZSV` | 9 | 0 | 0 |
| `gba_m97_verify.py --legacy` with cold upgrades and live captures | 77 | 0 | 0 |
| `gba_m9_verify.py --phase m91` | 27 | 0 | 0 |
| `gba_m9_verify.py --phase m92` | 21 | 0 | 0 |
| `gba_m9_verify.py --phase m93` | 35 | 0 | 0 |
| `gba_m9_verify.py --phase m94a` | 22 | 0 | 0 |
| `gba_m9_verify.py --phase m94b` | 16 | 0 | 0 |
| `gba_m9_verify.py --phase m95` | 41 | 0 | 0 |
| `gba_m9_verify.py --phase m96 --static-only` | 1 | 0 | 0 |
| `gba_m84_verify.py` | 36 | 0 | 0 |
| `gba_m84b_verify.py` | 68 | 0 | 0 |
| `gba_m85_verify.py` | 46 | 0 | 0 |
| `gba_m85b_verify.py` | 99 | 0 | 0 |
| `gba_m86_verify.py` | 50 | 0 | 0 |
| `gba_m5_verify.py` on clean 1 with `--compare` clean 2 | 569 | 0 | 0 |
| `gba_m56_playtest.py` | 229 | 0 | 0 |

The table counts results per invocation. Several suites repeat the same checks. M9.7 counts each logged pass, including the ten cold save upgrades and both live SELECT checks. The pre-fix control is excluded from the gate. M9.6 counts its static report. The live visual samples are part of M9.7. The release archive and documentation validator were rerun with this evidence registered in `ARCHIVE_FILES`.
