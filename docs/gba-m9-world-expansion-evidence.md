# M9 world expansion evidence

The M9 Gold Candidate uses the M5 world profile. The published v1.1.0 release and its patch remain unchanged. [M10](gba-m9-m11-world-expansion-plan.md) is the owner playtest, including an upgrade of a real save.

## Cartridge

The reproducibility run uses two sequential invocations of `python3 tools/gba_build.py build --profile m5 --clean`. The output ROM is padded to 32 MiB. The space budget applies to the linked bytes.

| Clean build | Local receipt |
| --- | --- |
| 1 | `.local/artifacts/gba/builds/0a0bdf5314364871b74951d36f592ffb/receipt.json` |
| 2 | `.local/artifacts/gba/builds/7b04ffc3dbab43bb95af11db5265d67c/receipt.json` |

Both files matched byte for byte with `cmp`. The two invocations and hash comparison are recorded in `.local/artifacts/m9_6/builds/clean-1.log`, `builds/clean-2.log` and `reproducibility.log` under the same evidence root.

| Measure | Result |
| --- | --- |
| Padded ROM SHA-256 | `1dfe46c0bc9bfe7b6b1eccd6c0f7519c84f2c27bfd1b95913bb3976dac0fb578` |
| ELF SHA-256 | `2f82fe35de78a003e45ddda4e00398f7597275c703d5a002253eb19fcd135fda` |
| Linked ROM | 21,526,696 bytes (20.53 MiB of 30 MiB) |
| SaveBlock1 | 14,144 bytes including the 1,024-byte HZSV v3 record, with 1,728 bytes free |
| Linked world | 1,331 map IDs, 3,807 warps, 7,108 script bindings |
| Hardware limits | Peak 14 of 16 OBJ palettes and 208 px per dialogue line |
| Integrity | Zero flag collisions, dangling expansion warps, solid non-animated door warps or retired placeholder bindings |

The M9.6 topology SHA-256 is `150497315852d34eee15b6a616db0d4255371e7c89285c9d3a32a5c6d52a3c4c`. Recomputing the previous fingerprint with only three Resort Area outdoor door records and four interior exits corrected produced exactly the linked result. Map numbers and map flag ownership stayed fixed. The local comparison is in `builds/topology.log`.

## What changed

| Phase | Playable changes |
| --- | --- |
| M9.1 | Mewtwo, Articuno, Zapdos, Moltres and the Power Plant Electrodes use scaled battles. The Seafoam puzzle and shared Victory Road remain traversable. |
| M9.2 | 27 Johto maps add Dark Cave, Mt. Mortar with Tyrogue, Slowpoke Well B2F, Union Cave with Lapras, Mt. Silver, Goldenrod services and the Ruins of Alph. |
| M9.3 | 19 maps add Bellchime Trail, Tin Tower and Whirl Islands, with Wing gates, Ho-Oh, Lugia and four Whirlpool approaches. The three Beasts have deterministic locations after awakening. |
| M9.4a | 16 Sinnoh maps add Snowpoint Temple, Turnback Cave and Fullmoon Island. The lake guardians, Spear Pillar encounters, Rotom, Regigigas, Giratina and Cresselia have story gates and return paths. |
| M9.4b | 40 maps add Route 224, the Battle Zone, Routes 225–230 and Stark Mountain. The Snowpoint ferry, Buck and Heatran connect the postgame. |
| M9.5 | Curated tracks cover 608 regional headers and Route 28. Hoenn and Giratina share the level floors, badge scaling and retry rules. Native roaming and Southern Island rewards remain intact. |
| M9.6 | The map review covers every M9 addition and affected legacy map. The final pass checks rendering, travel, interactions and legacy saves. |

## Visual review

Stage 2 inspected 251 live 720 × 480 PNGs covering 102 new maps and 42 distinct touched maps. Route 42 and Snowpoint City each occur in two phases. The count of distinct maps is 144. The capture matrix checks settled field state, fades, object visibility, dimensions, PNG integrity, brightness and color count. The visual review covers details that those tests cannot detect, including how foreground layers interact with sprites.

The local evidence root is `.local/artifacts/m9_6/`. Its `before_after/index.md` pairs the original and revised views. The original matrix is preserved separately from supplemental views of the west shelf, the house door and the closed Seabreak edge. The current manifest records the bundle, view coordinates, music, sprite bounds and PNG hashes.

| Priority | Findings | Resolution |
| --- | --- | --- |
| P0 | C2-01 | Route 228 uses General grass in the six connection cells that Route 229 draws with the Valor bank. Both directions have a border view. |
| P1 | C1-01 | The Resort Center opens at (9,10). Both exits return there. The two house lanes at (4,17) and (5,17) have corresponding returns. The heal record already targets the nurse's interior at (7,4). |
| P1 | A1-01, A1-02 | The Dark Cave shelf uses walkable floor. Goldenrod's item sits in the aisle and the Groomer's approach is clear. |
| P1 | A1-03, A2-02, A2-01 | Mt. Silver has complete crowns and signed exits in both directions. Mt. Mortar's Black Belt stands on the dry platform. |
| P1 | B2-01, B2-02 | Six Turnback rooms use shade. The Origin chamber has a continuous dotted void and matching border. |
| P2 | C2-02, C2-03, C2-04 | The Route 229 sign stands clear of the tree. The lower Stark galleries share one floor. The Snowpoint pier has a Champion Ferry notice. |
| P2 | C1-02, C1-03 | The Villa has a reading room, a standing host and dialogue about books. White Rock has a dedicated pale palette and retains both inscriptions. |
| P2 | C1-04, C1-05, C2-06, C2-07 | The Route 225, 226 and 228 residents and Roark stand off the chairs. |
| P2 | A1-04, A1-05, A1-06, A2-04, A2-05 | Moltres and the Bike Shop pair have more clearance. Mt. Silver has clearer cliff mouths and snowy exits. |
| P2 | A2-06, A2-07, A2-08 | Two Goldenrod residents stay on pavement. The Slowpoke Well ladder has both halves. |
| P2 | B1-01, B1-02, B1-03 | Bellchime has paired, capped sentry lanterns at the threshold (copying `0x2F5` onto exclusive `(8,38)` warp tile `0x397` while preserving `beh=0x63`), the Sage Office has dark edges and four upper ladder sections in Whirl Islands block walking into the rungs. |
| P2 | B1-05, B1-06, B1-07 | Eusine uses Juan's sprite at Cianwood. The Ecruteak resident stays clear of the lantern. Route 41 has four shaped landings that still require Whirlpool. |
| P2 | B2-03, B2-04, B2-05 | A visible rift opens the Distortion World offer. Giratina's two treasures flank the encounter. Eldritch's son has separate lines before and after the Lunar Wing is used. |
| P2 | B2-06, B2-07 | Three walkable stone platforms mark the lake encounters. Raikou's southern approach is clear. |

The harness identifies graphics ID 140 as S.S. Tidal, frames Regigigas from the south and moves the Dance Theater and Fight Area views clear of roofs. It directly covers Route 224's closed northern boundary. The Hoenn Regi sprites, Southern Island dock and Snowpoint B1F–B4F ice puzzles are unchanged.

The final live run passed **254 of 254** views (91 in batch A, 81 in B, 82 in C), with zero failed or blank captures. The 64 focused comparisons cover the single P0, all eight P1s, 28 individually labelled P2s and the framing changes. The full index also links the other reviewed views. From the local `before_after/` directory, `sha256sum -c SHA256SUMS` checks all 508 PNGs, including the three supplemental originals rendered with the pre-fix ROM.

## Travel and saves

The linked audits compare reachable destinations from each entrance, with the corresponding actor footprints and obstacle states. Counts overlap where the expansion touches an existing map.

| Scope | Entrances or cases | Directed pairs |
| --- | ---: | ---: |
| M8.4a Johto | 1,069 | 37,398 |
| M8.5a Sinnoh | 1,533 | 13,884 |
| M9.1 shared Victory Road | 11 | 60 |
| M9.2 Johto | 131 | 465 |
| M9.3 Johto dungeons | 102 | 407 |
| M9.4a Sinnoh | 119 | 366 |
| M9.4b Battle Zone | 249 | 2,797 |

All previously reachable entrance pairs remain available. Route 28 adds four readable sign interactions, bringing Johto to 599. Sinnoh retains 5,049 interactions across 1,586 obstacle states. The Whirl Islands audit also compares the routes before and after making the ladder tops solid. Surf alone fails at all four Route 41 barriers. Clearing each Whirlpool permits entry and return. The Battle Zone run used both house lanes and both Center exits in the Resort Area, including the exit following a native blackout.

The M9.5 live tests cold-booted native FLASH1M saves from both v1.0.0 and v1.1.0 with each of the four home regions. M9.1–M9.4a also exercised legacy saves for Kanto captures, Mt. Silver, Goldenrod, the Beasts and Wing recovery, Spear Pillar and Verity Cavern. The M9.4a quest test spoke with Eldritch's son both before and after the family used the Lunar Wing.

## Final regression results

The live suites ran sequentially against clean build 2. Counts use the recorded verification cases. Some cases drive many screens or individual controller checks. The local `.local/artifacts/m9_6/regressions/` directory holds each suite's log and output. M9.6 writes its manifest and verification file directly under `.local/artifacts/m9_6/`.

| Suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| M9.1 | 27 | 0 | 0 |
| M9.2 including save compatibility | 21 | 0 | 0 |
| M9.3 | 35 | 0 | 0 |
| M9.4a | 22 | 0 | 0 |
| M9.4b | 16 | 0 | 0 |
| M9.5 | 41 | 0 | 0 |
| M9.6 roster and live matrix | 2 | 0 | 0 |
| M8.4a | 36 | 0 | 0 |
| M8.4b | 68 | 0 | 0 |
| M8.5a | 46 | 0 | 0 |
| M8.5b | 99 | 0 | 0 |
| M8.6 | 50 | 0 | 0 |
| M9 unit discovery with `python3 -B -S` | 66 | 0 | 0 |
| Release site and archive | 15 | 0 | 0 |
| `python3 tools/gba_check.py` | 1 | 0 | 0 |
| `make check` (545 discovered) | 544 | 0 | 1 |

The host run selected clean build 2 for `HORIZON_M57_BUNDLE`, `HORIZON_M58_BUNDLE`, `HORIZON_M85_BUNDLE` and `HORIZON_M95_BUNDLE`. The historical M5.7 Phase 1 comparison requires a separate `HORIZON_M57_BASELINE` that was unavailable locally. All M8 and M9 live suites ran in full. M10 remains the owner's four-region playthrough, real-save upgrade and triage pass.
