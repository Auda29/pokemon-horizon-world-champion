# M4.2d-2b — Final review corrections

The lighthouse's sixth-floor glass now follows its solid north wall and the enclosed Amphy bay. Earlier floors place full glass pairs only where both cells are solid. The shrine places both pairs of pedestals on its solid side walls, opening the west and east aisles. The same interior guard covers whole native assemblies and individual foreground metatiles. It preserves explicit floor features such as the Lance carpet, directional bridge markers and Cianwood switch. Portal art can use the actual warp threshold.

The audit also moved foreground pieces onto solid cells in Goldenrod Gym, Blackthorn Gym, Rocket HQ, the League rooms, the Hall of Fame and the Flower Shop. Goldenrod's Radio Tower uses an original three-element rooftop aerial and copper crown. Olivine's two lighthouse views retain a cool shaft with an amber lantern. Both treatments preserve the native shell, corners and entrance footprint.

The corrected release, conversion metadata, logs, and 1× and 3× captures are retained privately under `.local/evidence/m42d2b-final-review/`. The canonical release is in `bundle/` and `SHA256SUMS` verifies its files and the supporting evidence. The previous native rollout bundle and DS references remain in their original evidence directories.

| Corrected release measurement | Result |
| --- | --- |
| ROM SHA-256 | `3566bb75253b91e2e6ca479c446da5e1c42a7c1cf75d5576cb7aba3962b8c06b` |
| ELF SHA-256 | `6fe7357f9cd50630bd0b7ad6ad665f126979a24301ceea1c05e8a5dc2a5d0f5c` |
| Linked / padded cartridge | 17,797,468 / 33,554,432 B |
| EWRAM / IWRAM | 223,770 / 28,292 B |
| SaveBlock1 / headroom | 14,144 / 1,728 B |
| HZSV | v3, 1,024 B |
| Johto primary tile / metatile / palette maxima | 512 / 414 / 6 |
| Johto secondary tile / metatile / palette maxima | 504 / 204 / 7 |

The release used a fresh pinned-source conversion and compilation. The first process stopped during linking. The linker was rerun in the same build tree and the receipt was reconstructed from that tree's emitted budget and actor JSON. `linked-geometry.json` verifies identical collision, elevation and metatile behavior arrays in all 149 linked maps. Map IDs, dimensions, origins, terrain semantics, warps, connections and both actor manifests also match the preceding release.

| Verification | Corrected release evidence |
| --- | --- |
| Host tests and patch applicability | 98 passed, including the new foreground regression and a two-tree conversion comparison. All nine ordered patches applied. |
| Native Horizon and HZSV | 102 Horizon and 6 HZSV tests passed. The native test ELF and release ELF contain 512 byte-identical art arrays and 298 byte-identical map and border arrays. |
| Release mGBA | 16 Johto and 4 Hoenn cases passed, including League battles, Save and cold Continue, the ice slide, waterfall switch and Aqua hull. |
| Movement and warps | 12 controller steps passed through the lighthouse north aisle and both shrine aisles. Controller input entered the Radio Tower, Olivine Lighthouse 1F and the 3F door from the separate lighthouse exterior. |
| Story interactions | The controller reached Lighthouse Jasmine, Amphy, the Elder and the florist from their approach checkpoints. Dialogue, the Amphy flag, eighth badge and SquirtBottle flag passed. |
| Native animation | Exterior water, flowers, waterfalls and currents closed their 8, 3, 4 and 8-state DMA cycles. Cianwood waterfall and Blackthorn lava each looped through four visible states beside a fixed control. |
| Captures | 56 interior-pass and 64 exterior-pass checkpoints, 12 movement frames and 29 unique real-DS comparisons. The corrected landmark and walkway frames are grouped in `corrected-scenes-1x.png` and `corrected-scenes-3x.png`. |
| Donor checkouts | All four clean at their locked commits. |

The movement checks use emulator button input after a checkpoint warp. Legacy Route 36 and viewport cases still use synthetic old-template saves because the pre-M4.2c cartridge is unavailable. The earlier M2a, M2b and M3 hashes carry forward from the archived clean receipts. Their effective build inputs match and the two edited converter modules enter only through M4.

Independent Astra review passed the corrected cartridge at `fa257525`. The reviewer reproduced all twelve aisle steps, all three landmark entrances, the foreground guard, all four release verifiers and the 149-map geometry comparison. The 56 interior and 64 exterior checkpoints reproduced the archived images byte for byte. The independent verifier wrapper exited successfully with all 16 Johto and four Hoenn cases passing. This also resolves the contradictory assertion in the earlier archived wrapper log. All 1,032 archived evidence hashes verified.

The capture helper now places the player beside Electrode 5 at `(41,14)` in Rocket HQ B2F and beside the Waterfall item at `(47,9)` in Ice Path 1F. These two supplemental views previously placed the player on the actor or item tile. The correction changes only capture setup. All capture and movement checks passed again on the canonical cartridge. These corrected captures are in `.local/evidence/m42d2b-capture-corrections/`, and the independent review evidence is retained in `.local/evidence/m42d2b-astra-signoff/`. The Radio Tower aerial is original pixel art added above the native building shell.

The coordinator independently rebuilt the corrected source. Tool execution limits interrupted compilation, so all release objects were rebuilt through `gba_build.run_make` before the final comparison. ROM and ELF match the canonical cartridge byte for byte, all audited budgets match, and linker maps match after normalizing temporary compiler filenames. `.local/evidence/m42d2b-independent-build.json` records both hashes, measurements and the published bundle. The standard `.local/artifacts/gba/latest.json` now selects this verified build. M4.2d has passed its final gate.

---

# M4.2d-2b — Native Johto interior rollout before final review

This M4-only revision replaces the procedural renderer in **all 45 themed interiors**, including every Johto Gym, all six Indigo rooms, Radio Tower 1F–5F and Observation Deck, lighthouse 1F–6F, Rocket HQ B1F–B3F, Burned Tower, shrine, Slowpoke Well B1F, Ice Path 1F–B3F, Victory Road 1F–3F and gatehouse, and Flower Shop `0x4E17`. It also completes the Park fountain and replaces the theater's Ball frontage. Native rooms import original Emerald/FRLG metatiles with their layers, flips and palette references; no `Canvas.rect`/`Canvas.oval` room painting is reached.

## Native materials and adaptations

| Scenes | Native assemblies |
| --- | --- |
| Burned Tower B1F / 1F | Cave stepped ledges, barriers and boulders; charcoal palette; clear three-beast approach |
| Dragon shrine | Pokemon Tower timber borders, Petalburg timber, League ceremonial trim, crimson aisle, guardian dragons and paired native statuary |
| Lance | Intact FRLG Lance room selections, gilded dragon-column courses, gold center emblem, deep crimson carpet and complete violet double door |
| Will / Koga / Bruno / Karen / Hall | Saffron, Fuchsia, Pewter/Cave and native League/HoF floor, wall, statue and equipment assemblies; extended room lengths retained |
| Goldenrod / Azalea / Violet / Ecruteak / Olivine Gyms | Celadon floral beds, Petalburg entry jambs/wood, Fortree posts, Saffron and Pewter materials |
| Mahogany / Ice Path | Seafoam ice cliffs, boulders and icicles, Sootopolis ice and stairs; existing sliding roles and dry landings retained |
| Cianwood | Terraced Cave ledges, live General waterfall, Petalburg wood, Dewford statuary, native wet/dry channel and lever cells |
| Blackthorn | Live Lavaridge lava, basalt-tinted Cave platforms and native Mossdeep direction markers |
| Radio / lighthouse | Silph office materials, whole mirrored glass panes, Pokemon Tower borders and native consoles; violet/slate beacon floor |
| Rocket HQ | Complete Power Plant machinery/monitor selections and Silph hideout floor beside both three-Electrode banks and Petrel's office |
| Flower Shop | Route 104 Pretty Petal wall/display selections and intact pots on existing solid counters; florist `(3,5)` and approach `(3,6)` remain uncovered |
| Exterior fixes | Complete Celadon fountain `(12,18,3,4)` over animated water; wide blue-roof Saffron dojo with an intact plain Lavaridge doorway and warm timber base |

Donor IDs are interpreted through their declared source layout, rather than treated as universal graphics IDs. Silph Co shares Condominiums pixels/palettes but declares separate metatiles and attributes; the loader now resolves these declarations independently. Its uninterrupted glass pane is `343`; `2E8`/`2F0` are trim courses. Emerald Elite Four `346`/`347` supply the open arch/backing; the full closed double door uses the original first 16×32 frame of `graphics/door_anims/gym.png`, recolored violet and packed without scaling. The complete door frame and destination are recorded in `native_assembly.object_assemblies`. Source rectangles, original and assembled donor previews, and any retained source rows/columns remain in `native_assembly.assemblies`. The 213 current source/selection previews and original door frames are retained under `$EVIDENCE_DIR/m42d2b-captures/donors/`, indexed by `native-assemblies.json`.

General's complete 60 primary DMA destinations remain reserved. Blackthorn additionally reserves secondary lava slots 672–675 and both unused steam ranges 800–807 before using `InitTilesetAnim_Lavaridge`. Palette harmonization can pin the native door palette without changing the default exterior palette selection. Mahogany's narrow established lanes, the single-column waterfall channel and the glass rooms' GBA bay shapes reflect the frozen movement geometry; these are native GBA adaptations, not claims of DS-identical room proportions or curvature.

## Preserved contracts

`geometry-and-actors-final.json` compares all **149 maps** with the approved M4.2d-2a manifest: IDs, dimensions, origins, complete terrain semantics and collision/elevation arrays, reciprocal warps and connections are identical. The entire canonical actor manifest is identical as well. Per-room before/after high-word hashes add a render-time check. Route 36's bottleneck, all leader/legendary positions, real Mahogany `MB_ICE`, Cianwood switch/ON_LOAD/cold Continue, Aqua hull collision, both save-facing map groups and the viewport guard remain intact.

The native test ROM and release ROM also contain **512 byte-identical linked art arrays and 298 byte-identical linked block/border arrays** across all 149 maps (`native-release-bank-identity.json`). This verifies the actual linked data exercised by the tests, independently of source filenames and staging paths.

## Final release measurements

| Measure | Result |
| --- | --- |
| ROM SHA-256 | `8d7de80083ffd90513d49a9ecc1c98c3e49235fa4ce08f7d6b37a87560778363` |
| ELF SHA-256 | `dd553448f82c9b7f1e515bfa5373ec9f1815c3262d659a2f371ba273351bc616` |
| Linked ROM | 17,797,368 B (16.97 MiB), strictly below 30 MiB |
| Padded cartridge | 33,554,432 B |
| EWRAM / IWRAM | 223,770 / 28,292 B |
| SaveBlock1 / headroom | 14,144 / 1,728 B |
| HZSV | v3, 1,024 B |
| Johto primary maxima: tiles / metatiles / palettes | 512 / 414 / 6 (limits 512 / 512 / 6) |
| Johto secondary maxima: tiles / metatiles / palettes | 504 / 198 / 7 (limits 512 / 512 / 7) |

The canonical ROM/ELF/receipt are retained in `$EVIDENCE_DIR/m42d2b-captures/bundle/`. Both clean M4 build receipts and the three fresh legacy receipts are retained under `receipts/`. Intermediate build trees are removed after verification; final evidence and the canonical release remain available.

## Verification

| Check | Result |
| --- | --- |
| `make check` | 97 host tests passed, including shared-graphics declarations, native interior coverage, all bank ceilings and florist visibility |
| Ordered patch applicability | All nine patches passed |
| Native Horizon / HZSV | 102 / 6 passed |
| Two independent clean M4 trees | ROM and ELF bytes identical; frozen converter inputs matched |
| Clean M2a / M2b / M3 | All exact pinned ROM hashes matched |
| Johto / Hoenn release mGBA | All 16 / 4 cases passed |
| Ice, waterfall and ship | Real slide round trip, wet/dry switch, cold Continue and Surf hull blocking passed |
| Indigo | Consecutive League battles, Hall, native Center Save prompt and cold Continue passed |
| General / interior animations | Water 8, flowers 3, waterfall 4, currents 8; Cianwood waterfall and Blackthorn lava each show four visible states with a closed cycle and fixed adjacent control |
| Donor repositories | All four spotless at their locked commits |

The pre-M4.2c cartridge bundle was no longer present, so the verifier's existing synthetic old-template fixtures exercise the two Route 36 legacy cases and stale viewport cases. This does not claim a newly generated save from that unavailable cartridge. All ordinary movement, battle, switch, Surf, Save and cold-Continue checks run against the final release ROM.

## Real DS comparisons and visual review

`capture-index.json` records 53 fresh mGBA scene checkpoints at **240×160 and 720×480**, including every upgraded interior, both exterior fixes, the dry waterfall, the other Electrode bank, a platform crossing, full Lance door and full theater/ruin views. Checkpoints are validated against the actual player position; visible-player supplemental views must stand on real floor. The Hall capture dismisses its unfinished-League dialogue to expose the room; the separate release case verifies the actual award/Save flow. Capture fixtures are not substituted for traversal tests.

All twelve DS pairs were critically inspected at native and 3× size, together with every indexed native scene in five contact sheets. `visual-inspection-final.json` records the observations and pixel identity of original DS/native panels in individual and grouped sheets. The recorded refinements include a clear charcoal cavern, balanced pink/mint floor, complete gold/crimson/purple Lance ensemble, an emblem-free theater entry, symmetric fountain and unobscured florist. The independent **29-pair Astra sign-off remains the next gate**.

| Sheet | Panels | Files under `$EVIDENCE_DIR/m42d2b-captures/` |
| --- | --- | --- |
| 01 | Burned Tower B1F, shrine, Lance | `compare_01_1x.png`, `compare_01_3x.png` |
| 02 | Goldenrod, Mahogany, Cianwood Gyms | `compare_02_1x.png`, `compare_02_3x.png` |
| 03 | Blackthorn Gym, Observation Deck, Rocket HQ | `compare_03_1x.png`, `compare_03_3x.png` |
| 04 | Lighthouse 6F, Park fountain, theater | `compare_04_1x.png`, `compare_04_3x.png` |

The original DS scratch directory became unavailable during work. Its 29 original real-DS PNGs were recovered losslessly from archived 1× left panels; four previously recorded original PNG SHA-256 values match exactly. `ds-reference-backup/` and `$EVIDENCE_DIR/ds-vs-gba-johto/recovery-provenance.json` retain the recovery trail. The restored report is explicitly a recovery index, not a claim to reproduce the original audit prose verbatim.

Reproduction uses `tools/gba_build.py` for clean builds and native tests, the existing Johto/Hoenn release verifiers, `tools/gba_m42d2a_verify.py` for retained exterior animations and `tools/gba_m42d2b_verify.py --bundle <bundle> --metadata <m4-johto-conversion-maps.json>` for the new gameplay comparisons.

---

The following measurements document earlier releases.

# M4.2d-2a — Native Johto exterior rollout

This M4-only rollout extends the approved `1e57cfcee7bf89bcffb3f14686843ef5be661480` native slice to all **36 outdoor maps**. Interiors retain their previous renderer for M4.2d-2b. Every visible exterior building comes from a shipped Emerald/FRLG layout through `native_assembly.py`; the retired procedural exterior renderer is unreachable. Geometry preparation now records silhouette masks without drawing facade pixels. Its six-row ferry collision mask is frozen to the approved version.

## Native architecture and regional banks

The compiler records 157 intact source selections, including the approved city slice. Source rectangles, retained rows/columns, destination coordinates and unmodified source previews are archived in `$EVIDENCE_DIR/m42d2a-captures/native-assemblies.json` and `donors/`. Symmetric omission of repeated middle modules retains outer corners, complete roof courses, walls and doors. Placement rejects clipping, building overlaps and architectural cells over walkable floor, except the actual warp entrance. Connection reconciliation also rejects any cut through a native building.

| Region | Maps and native sources |
| --- | --- |
| Traditional towns | New Bark, Cherrygrove, Violet, Azalea and their connecting routes; complete Petalburg/Pallet/Lavaridge dwellings, Rustboro Centers/Marts, native Gym, school and Sprout landmark selections |
| Ecruteak Traditional | Darkened Cinnabar mansion frontage, blue Celadon traditional frontage, native Center/Mart/Gym and dwellings; native terrace stairs and autumn tree palettes |
| Blackthorn Highland | Blackthorn, Mahogany and Routes 42/44/45/46; Lavaridge Gym, Fortree dwellings, native cave mouths, sand paths and grass-topped brown rock ledges |
| Indigo Ceremonial | Genuine `LAYOUT_INDIGO_PLATEAU_EXTERIOR` frontage `(6,0,12,7)`, retaining both entrance halves and outside edges; General stairs and flanking native planting |
| Park/Lake Rural | National Park, Lake of Rage and remaining rural routes; native Celadon fountain and scalloped fencing, Rustboro brick promenade, live General flowers/water, and native farm/day-care buildings |
| Coastal | Cianwood and Routes 40–41; native shores, western cliff edges, dwellings, Gym and pharmacy; four native current/foam vortices |
| Approved civic/maritime slice | Goldenrod and Olivine banks retained; Olivine's intact beacon assembly receives a blue/white coastal palette distinct from the Radio Tower |

The Park fountain's intact upper assembly is composed over General's animated water lower layer, eliminating the old square island and its internal shoreline. Garden encounter grass keeps its original behavior. Native green seating preserves the fan-club donor's armrests/back/feet while replacing its carpet with the promenade; the repeated middle cushions are omitted symmetrically. Route 36 uses native overhanging tree edges around the unchanged bottleneck, with nearby decorative flowers cleared. Lake of Rage uses `WEATHER_RAIN` and genuine General water. The three Route 45 cascades retain General's native waterfall/foam family. Route 41's four vortices and Route 27's two additional currents combine complete native Route 134 directional courses around impact foam. Their original `InitTilesetAnim_Pacifidlog` callback retains its eight current states; both secondary DMA ranges (976–1005 and 1008–1015) are reserved, including the unused log-bridge uploads. Violet's two bridges copy complete two-row Route 120 caps and spans, with controller traversal proof. The Route 26 checkpoint uses a complete two-door native gatehouse frontage.

All outdoor pairs share the same complete primary terrain prefix, including behavior variants of native tree, cliff, shore and stair courses. Every prefix cell is compared across every pair in host tests. This keeps tree and shore silhouettes continuous between regional banks. Maps whose architecture reaches a connection margin share a regional bank, rather than losing a building edge to seam translation.

Every primary stores 512 tiles, including 60 reserved animation destinations, and uses six palettes. Outdoor secondary budgets are below; the 504-slot banks include all 38 Pacifidlog DMA destinations, even when a map has no currents. Secondary palette counts exclude palettes reused directly from the primary.

| Secondary bank | Tiles including reservations | Metatiles | Palettes |
| --- | ---: | ---: | ---: |
| Traditional towns | 504 | 150 | 4 |
| Coastal | 504 | 74 | 3 |
| Park/Lake Rural | 182 | 98 | 4 |
| Blackthorn Highland | 128 | 83 | 5 |
| Ecruteak Traditional | 177 | 117 | 5 |
| Indigo Ceremonial | 58 | 27 | 4 |
| Goldenrod civic | 318 | 198 | 6 |
| Olivine city | 145 | 94 | 6 |
| Lighthouse exterior | 54 | 34 | 4 |
| Olivine harbor | 172 | 63 | 4 |
| Hardware ceiling | 512 | 512 | 7 |

## Preserved contracts and evidence

`geometry-proof.json` compares the final conversion against the approved native staging baseline for **all 149 maps**. Every collision/elevation word, object event, reciprocal warp and connection is identical. Map IDs, Route 36 `(63,22)` / Rock Smash `(74,22)`, Gyarados `(45,39)`, Lance `(48,51)`, SaveBlock1 headroom, HZSV v3 and the cold-Continue viewport guard retain their existing contracts. The compressed complete conversion manifest and actor manifest are archived with the captures.

The final emulator capture index records setup checkpoints and hidden-player views. These are landmark comparisons, not registered camera overlays or substitutes for traversal tests. Real HeartGold DS screenshots remain under `$EVIDENCE_DIR/ds-vs-gba-johto/ds/`. Individual and grouped `compare_d2a_*_1x.png` / `*_3x.png` sheets cover all 19 exterior DS pairs, including all nine refreshed approved panels. Additional native views cover the other towns, cave mouths, farm, day care, routes, all four eddies and all three waterfalls. Full release verifiers separately exercise normal movement, interactions, battle outcomes, Surf, transitions, saves and cold Continue.

`visual-inspection.json` records all 19 pairs at both scales, with pixel identity checks between individual panels and their inspected grouped sheets. Six additional contact sheets cover 51 native views. Full-roof views confirm the theater, mansion and terrace dwelling assemblies beyond the entrance-camera framing. The native current rings retain a square 3×3 outline and bright foam center from their stock directional courses; this visual tradeoff is recorded for the planned Astra sign-off.

Every capture asserts its actual player coordinate. The southern Route 32 viewpoint uses a valid native WARP checkpoint `(17,126)` followed by 28 controller steps to `(14,143)`, avoiding the native command's signed-byte coordinate limit. All fourteen benchmark sheets remained byte-identical after this fixture correction.

## M4.2d-2a release verification

The two clean M4 builds use the same frozen converter inputs and produce identical ROM and ELF bytes. The canonical release bundle is `$RAM_WORK_DIR/m42d-work/artifacts/gba/builds/51739fe985934c16a62fd96fc06b7cbd`. Its receipt and the other four full build receipts are retained under `$EVIDENCE_DIR/m42d2a-captures/receipts/`. Duplicate M4 and legacy images were discarded after their byte/hash checks to stay within the build computer's temporary-storage budget. Engine scratch trees and artifacts were redirected to `$RAM_WORK_DIR/m42d-work/` through `$EVIDENCE_DIR/m42d2a-build.py`, which invokes the unchanged `gba_build.py`; all four `.local/` repositories remained read only.

| Measure | Final result |
| --- | --- |
| ROM SHA-256 | `072a961805ce3d95d4ddd36e5196adff846c3d20532cd645b711b490454744ca` |
| ELF SHA-256 | `7a02f6d13faffef03587ceec52db93028fc6182ef06e41639b0c3cbcbc4c0db9` |
| Linked ROM | 17,707,028 B (16.89 MiB), below 30 MiB |
| Padded cartridge | 33,554,432 B |
| EWRAM / IWRAM | 223,770 B / 28,292 B |
| SaveBlock1 / headroom | 14,144 B / 1,728 B |
| HZSV | v3, 1,024 B |
| Maximum primary / secondary tile slots | 512 (including 60 General reservations) / 504 (including 38 Pacifidlog reservations) |
| Maximum primary / secondary palettes | 6 / 6, within the 6 / 7 hardware limits |
| Maximum primary / secondary metatiles | 414 / 198 |

| Verification | Result |
| --- | --- |
| `make check` / patch applicability | 94 host tests / all nine ordered patches passed |
| Native Horizon / HZSV suites | 102 / 6 passed; 9,263 post-conversion source/header/data files matched the clean release conversion |
| M4 clean builds | Two byte-identical ROMs and ELFs |
| Legacy clean builds | M2a, M2b and M3 match all exact pinned ROM hashes below |
| Johto / Hoenn release mGBA cases | All 16 / 4 passed |
| Geometry, actors, warps and connections | All 149 maps identical to the approved baseline |
| Water / flowers / waterfalls / currents | 8 / 3 / 4 / 8 native DMA states; closed cycles |
| Visible effect loops | 17 frames across 256 ticks at ten checkpoints, including each of the three Route 45 waterfalls and all four Route 41 vortices |
| Lake of Rage weather | Native `WEATHER_RAIN`, runtime value 3 |
| Violet bridge controller checks | North `(39,11)` → `(39,15)`; south `(39,22)` → `(39,26)` |
| Captures and review | 64 indexed scenes, six bridge traversal frames, all 19 DS pairs at 1×/3× and six extra contact sheets inspected |
| Donor hygiene | All four repositories spotless at their locked commits |

Fresh clean legacy receipts:

- M2A: `3eb4615666744bf8a6bfbbefb84012cc` — `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e`
- M2B: `cbadfeda7d944dccb5f1c88a377e0e05` — `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc`
- M3: `a5e18fc367ac4c9ab6a2fbe1500c64c5` — `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98`

Grouped comparison sheets under `$EVIDENCE_DIR/m42d2a-captures/`:

| Sheet | Exterior panels | Files |
| --- | --- | --- |
| 01 | Sudowoodo, Park fountain and Park entrance | `compare_d2a_01_1x.png`, `compare_d2a_01_3x.png` |
| 02 | Burned Tower, Dance Theater and Blackthorn Gym | `compare_d2a_02_1x.png`, `compare_d2a_02_3x.png` |
| 03 | Blackthorn terraces, Indigo palace and Red Gyarados | `compare_d2a_03_1x.png`, `compare_d2a_03_3x.png` |
| 04 | Lake shore, Goldenrod Center and Department Store | `compare_d2a_04_1x.png`, `compare_d2a_04_3x.png` |
| 05 | Radio Tower, Train Station and Flower Shop | `compare_d2a_05_1x.png`, `compare_d2a_05_3x.png` |
| 06 | Game Corner, coastal lighthouse and quay | `compare_d2a_06_1x.png`, `compare_d2a_06_3x.png` |
| 07 | S.S. Aqua | `compare_d2a_07_1x.png`, `compare_d2a_07_3x.png` |

`geometry-proof.json`, `native-input-proof.json`, `native-test-proof.json`, `host-test-proof.json`, `reproducibility-proof.json`, `release-verifier-proof.json`, `effects.json`, `bridge-proof.json`, `visual-inspection.json`, donor manifests/previews and compressed logs retain the detailed evidence. `tools/gba_m42d2a_verify.py --bundle <canonical-bundle> --out "$EVIDENCE_DIR/m42d2a-captures`" reproduces the exterior captures, effects and real-DS sheets. The planned M4.2d-2b interiors and independent Astra sign-off follow this local implementation commit.


## M4.2d-1 — Approved vertical-slice evidence

## Architecture and source provenance

This rebuild supersedes the visual claims for `8ce4fe7`. Its comparison review exposed procedural landmark decorations, stretched/spliced donor buildings, missing neighboring city blocks, and incorrect quay materials. `accent()`, its indexed-image importer, authored flower pots, facade stretching and individual-door replacement have been removed.

Every building now comes from a decoded shipped Emerald/FRLG layout. Source PNGs, cleaned assembly PNGs, source rectangles, selected rows/columns and destination coordinates are recorded before compilation. The source previews and manifest are retained under `$EVIDENCE_DIR/m42d1-captures/donors/` and `native-assemblies.json`. Where a DS solid footprint is smaller than its GBA donor, repeating middle bays/story rows are omitted under the coordinator's explicit architectural ruling. Both outside edges, roof caps and complete entrances are retained. There is no pixel scaling, repeated sign stamping, facade clipping or architectural overlay drawing.

| Landmark | Native source rectangle `(x,y,w,h)` | Destination modules |
| --- | --- | --- |
| Goldenrod Center | Rustboro `(15,35,4,4)` | Entire 4×4 Center; no repeated or omitted cells |
| Department Store | Celadon `(9,5,9,10)` | 7×6, retaining both wings, both door bays and roof cap |
| Radio Tower | Saffron Silph Co. `(29,16,9,15)` | 5×8; complete three-column glazed crown, outside walls and entrance |
| Magnet Train Station | Rustboro civic school `(31,15,5,5)` | Entire 5×5 facade, distinct from store and tower |
| Flower Shop | Route 104 Pretty Petal `(3,15,6,4)` | 4×4; native roof, awning, both entrance halves and flower beds |
| Game Corner | Celadon `(31,17,7,5)` | Entire 7×5 Game Corner with its actual purple marquee; not Celadon's Gym |
| Goldenrod Gym | Rustboro `(24,15,6,5)` | Entire 6×5 Gym and single native sign |
| Neighboring city blocks | Saffron `(18,35,4,4)` and `(19,25,5,6)` | Complete urban houses and apartment building; every closed door remains solid |
| Glitter Lighthouse | Saffron Silph Co. `(29,16,9,15)` | Native glazed coastal tower modules, 5×10 / 5×11 on grass plateau |
| Olivine quay terminal | Slateport shipyard `(24,32,8,7)` | 5×4, native roof edges, paired roof fixtures, masonry and intact centered entrance |
| Harbor gate buildings | Rustboro `(31,15,5,5)` | 5×4 native civic modules |
| S.S. Aqua | FRLG `ss_anne.png` plus `SSAnne_Exterior_Frlg` gangway | Approved complete native ship retained |

The compiler rejects out-of-map assemblies, overlapping buildings, and roofs/walls over walkable cells. Existing warp tiles are the only walkable exception, for the donor's actual entrance. Background replacement changes donor ground layers to the city's real ground, retaining native architectural layers and flips. The cleaned ground reuses the exact primary material palette, preventing secondary palette approximation from turning sidewalk pixels green. Host checks verify the Center's exposed roof-corner background against the compiled sidewalk.

Goldenrod's DS house props and solid block masks now supply neighboring buildings around the landmarks. Its street borders use Saffron's native nine-piece paving edging, with its grass background changed to sidewalk color. Its coast uses Slateport's continuous white stone retaining walls, not clipped posts. Olivine's quay uses actual Slateport stone paving and directional retaining-wall corners; no walkable quay receives a cave/cliff wall. The two sailboats were removed because the fixed footprints could not fit their complete assemblies. The lighthouse's procedural trapezoid and flanking cave walls are gone.

## Preserved runtime contracts

Rendering replaces only the low ten metatile-ID bits. All 149 collision/elevation arrays, canonical actors, map IDs (`0x4B00..0x4B7C`, `0x4E00..0x4E17`), reciprocal warps, Route 36 bottleneck and cold-Continue guard retain their M4.2c definitions. Each slice map already has an independent tileset pair, so Goldenrod and Olivine do not compete for one secondary bank.

All outdoor primaries retain `InitTilesetAnim_General` and its 60 reserved DMA slots. Static art cannot allocate into those slots. Native water and flowers preserve source pixel indices. The shared primary prefix and seven-cell map-connection margins retain the earlier seam contract. Profile selection continues to isolate all changes to M4.

## Release verification

The rebuild is based on `8ce4fe703c055b67bff04cd73614b6927ab3ef4c`. Temporary engine builds were redirected to `$RAM_WORK_DIR/m42d-work/`; donor repositories were read only. Both clean M4 builds produce the same ROM and ELF bytes. Receipts and review bundles are archived under `$EVIDENCE_DIR/m42d1-builds/620c1d023d9b4ec48394993c0d444922/` and `$EVIDENCE_DIR/m42d1-builds/93afe33fb2af44328a4f2d479ea15d4a/`. Each receipt's converter hashes match the frozen source.

| Measure | Result |
| --- | --- |
| ROM SHA-256 | `3bfa9f948388cff241ffa8963ffe11af23d673d6402cc14bf64fd7929655f126` |
| ELF SHA-256 | `b907750ba8a6c560cf403d64a6523321f90464e2294f0a5d3a5be4940f1cd3a0` |
| Linked ROM | 17,584,760 B (16.77 MiB), below 30 MiB |
| Padded cartridge | 33,554,432 B |
| SaveBlock1 | 14,144 B used; 1,728 B headroom (minimum 512 B) |
| HZSV | v3, 1,024 B |
| EWRAM / IWRAM | 223,770 B / 28,292 B |
| Pokémon storage / BoxPokemon | 34,144 B / 80 B |

Every primary stores 512 slots, including all 60 reserved animation destinations. Native material palettes may be reused from the primary bank by secondary cells. Counts apply separately to each bank.

| Pair | Primary tiles / static / reserved | Primary metatiles / palettes | Secondary tiles / metatiles / palettes |
| --- | --- | --- | --- |
| Shared exterior | 512 / 302 / 60 | 164 / 6 | 181 / 67 / 5 |
| Goldenrod City | 512 / 44 / 60 | 43 / 6 | 318 / 198 / 6 |
| Olivine City | 512 / 31 / 60 | 39 / 6 | 145 / 94 / 6 |
| Lighthouse exterior | 512 / 26 / 60 | 29 / 6 | 54 / 34 / 4 |
| Olivine Harbor | 512 / 30 / 60 | 35 / 6 | 172 / 63 / 4 |
| Hardware ceiling | 512 total slots | 512 / 6 (slots 0–5) | 512 / 512 / 7 (slots 6–12) |

| Verification | Result |
| --- | --- |
| `make check` | 92 host tests passed |
| Ordered patch check | All nine patches apply cleanly |
| Native Horizon / HZSV suites | 102 / 6 passed against refreshed native inputs |
| Clean M4 reproducibility | ROM and ELF byte-identical across both builds |
| Fresh M2a / M2b / M3 builds | All three freshly rebuilt ROM hashes match their exact pins |
| Full Johto / Hoenn release verifiers | 16 / 4 cases passed |
| Linked geometry and canonical actors | 149 collision/elevation arrays match baseline; actor manifests and Route 36 unchanged |
| Live water / flowers | 8 / 3 states, static controls unchanged, closed cycles |
| Native connection movement | Goldenrod north/south and Olivine north passed |
| Goldenrod density | 26 neighboring native buildings plus seven landmarks, 33 total; complete assemblies stay outside shared connection margins |
| Visual review | All nine individual frames and all six 1×/3× comparison sheets inspected; detailed observations in `visual-inspection.json` |
| Donor status | All four repositories spotless at their locked commits |

Fresh legacy receipts and exact pinned ROM SHA-256 values:

- M2A: `eab5a997d66f44e3a64e3447b79f1201` — `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e`
- M2B: `0d0e1b74ba324ed6aa91c1b467539c2a` — `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc`
- M3: `1b35c12fefc24a6eb212dd8362f2484e` — `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98`



## Live comparison evidence

All nine real DS / rebuilt GBA comparisons are captured from the release ROM with nearest-neighbor 1× and 3× output:

| Sheet | Scenes | Paths under `$EVIDENCE_DIR/m42d1-captures/` |
| --- | --- | --- |
| 01 | Pokémon Center, Department Store, Radio Tower | `compare_d1_01_1x.png`, `compare_d1_01_3x.png` |
| 02 | Train Station, Flower Shop, Game Corner | `compare_d1_02_1x.png`, `compare_d1_02_3x.png` |
| 03 | Lighthouse, quay, S.S. Aqua | `compare_d1_03_1x.png`, `compare_d1_03_3x.png` |

Individual comparison PNGs, native 240×160 frames in `1x/`, full-size donor previews, and the additional upper lighthouse view accompany those sheets. `OlivineHarbor_terminal_frame.png` shows both clean harbor gate buildings; `GoldenrodCity_neighbor_blocks.png` shows a native neighboring row and apartment roof. `visual-inspection.json` records the nine-panel critique. Viewport cropping of a tall tower is distinguished from clipping its underlying assembly; source and assembly previews retain the complete tower.

`animation-proof.json` samples 17 frames over 256 ticks with water and static control hashes. `flower-proof.json` checks the native General flowers beside the Flower Shop against an adjacent sidewalk control, without any authored pot graphic. `seam-proof.json` records controller movement across Goldenrod north/south and Olivine north. `geometry-proof.json`, `legacy-profile-proof.json`, `donor-status.json`, `build-proof.json`, `reproducibility-proof.json` and `logs/` retain the technical evidence.

```sh
TMPDIR=/dev/shm make check
python3 tools/gba_build.py --check-patches
python3 tools/gba_build.py build --profile m4 --clean
python3 tools/gba_build.py test --profile m4 --filter Horizon
python3 tools/gba_build.py test --profile m4 --filter HZSV
python3 tools/gba_build.py build --profile m4 --clean
python3 tools/gba_m4_johto_verify.py --bundle <M4-bundle> --captures "$EVIDENCE_DIR/m42d1-release-captures"
python3 tools/gba_m4_hoenn_verify.py --bundle <M4-bundle>
python3 tools/gba_m42d1_verify.py --bundle <M4-bundle> --out "$EVIDENCE_DIR/m42d1-captures" --ds "$EVIDENCE_DIR/ds-vs-gba-johto/ds"
python3 tools/gba_build.py build --profile m2a --clean
python3 tools/gba_build.py build --profile m2b --clean
python3 tools/gba_build.py build --profile m3 --clean
```

This is a local review commit. Coordinator/user visual acceptance precedes any push or M4.2d-2 rollout.

## Native compiler foundation verification (69060502)

`tools/ds_to_gba/native_assembly.py` reads a source layout and its declared tilesets, and packs selected cells into an Emerald-format pair. The host fixtures cover both layout versions, both metatile layers, visible colors after palette remapping, flipped tile reuse, collision and elevation preservation, and both banks' tile, metatile, and palette ceilings.

The engine's General callback writes 60 primary tiles. The compiler can reserve these inclusive ranges and disallows static allocation into them. A bound animated tile keeps its source palette indices and the source sheet supplies its initial pixels.

| Effect | Primary tile slots |
| --- | --- |
| Water | 432–461 |
| Sand-water edge | 464–473 |
| Land-water edge | 480–489 |
| Waterfall | 496–501 |
| Flowers | 508–511 |

With those reservations, the primary bank has 452 static slots including the transparent tile. The host fixtures fill both banks to their individual limits and check that the next allocation fails. The compiler is available to callers as a standalone tool. The hashes and runtime results below describe the M4.2c-2 release.

`make check` passed all 87 host tests, including the six assembly compiler tests. The compiler also opened the pinned Emerald and FRLG layout manifests and decoded their source bank metadata in read-only checks. All nine patches applied in temporary staging. All four donor worktrees were clean at their pinned commits.

Rechecking the archived artifacts reproduced the ROM and ELF hashes from both M4.2c-2 build receipts and the pinned M2a, M2b, and M3 ROM hashes. The archived native test ELF passed 102 Horizon and 6 HZSV cases. The archived M4.2c-2 release passed 16 Johto and 4 Hoenn cases, and the four legacy cold-Continue cases passed against saves generated from the archived `6ec83cd` release.

## Round 2 cold Continue

The M4 Continue path clears the saved viewport on both Johto map groups. The field engine keeps the ROM-authored metatiles and collision, then runs the map's on-load script. Hoenn, Kanto and Sinnoh continue to restore their saved viewports.

The audit covered all 149 generated Johto map scripts and block arrays. Cianwood's waterfall channel and lever are the scripted terrain edits, and its on-load script reads story flag 218 to restore their state. Sudowoodo, the Waterfall item ball, the beasts, Gyarados, lighthouse Jasmine and the six Electrode generators persist through object flags and story receipts. The Ilex Cut tree uses ordinary flagless object respawn behavior. The Route 36 Rock Smash tutor records the field action receipt. The Cut-grass audit found zero authored cells matching both a native Cut-grass replacement metatile ID and a cuttable behavior.

- Mahogany Gym loads a FLASH1M save at `(5, 19)` from `6ec83cd`. A single Up press slides over the old stop at `(5, 18)` and reaches `(5, 16)`.
- Olivine Harbor loads a surfing FLASH1M save at `(30, 24)` from the same ROM. The west hull metatiles match the new ROM layout, and holding Right leaves the player surfing outside the hull.
- Cianwood Gym saves at `(13, 11)` after operating the switch, with the running-waterfall metatiles and lever restored to the viewport before Save. Cold Continue clears the saved viewport, redraws the dry channel and lever through the on-load script, and lets the player defeat Chuck for the Storm Badge.

Each case runs Save and Continue in separate mGBA processes and compares FLASH1M and HZSV across Continue. Without a legacy bundle, the two upgraded-ROM cases inject dry floor or open water into the live grid before the native Save menu serializes it. Reproduce the legacy checks and live frames with `tools/gba_m4_johto_verify.py --bundle <fixed-M4-bundle> --legacy-bundle <6ec83cd-M4-bundle> --captures "$EVIDENCE_DIR/m42c2-captures`."

| Round 2 release measure | Result |
| --- | --- |
| ROM SHA-256 | `8592a06392c82f6091e51c91c78441304adb48bb10734b2b54fe109bfabb7ec7` |
| ELF SHA-256 | `c512c8994efa37a4e8b270ed93274c1a7985908c298a3d112decda9bada8f0cd` |
| Linked ROM | 17,553,400 B (16.74 MiB) out of 30 MiB |
| Padded cartridge | 33,554,432 B |
| SaveBlock1 | 14,144 B used, 1,728 B free |
| HZSV v3 | 1,024 B |
| EWRAM / IWRAM | 223,770 B / 28,292 B |
| Primary tiles / metatiles / palettes | 357 / 202 / 6 out of 512 / 512 / 6 |
| Secondary tiles / metatiles / palettes | 327 / 120 / 6 out of 512 / 512 / 7 |

| Round 2 verification | Result |
| --- | --- |
| `make check` | All 81 host tests passed |
| `python3 tools/gba_build.py --check-patches` | All nine ordered patches passed |
| Native mGBA Horizon / HZSV | 102 / 6 tests passed |
| Two clean `--profile m4` builds | ROM and ELF byte-identical |
| Full Johto release verifier | All 16 cases passed, including both legacy viewport saves and both legacy Route 36 saves |
| Full Hoenn release verifier | All four cases passed |
| Injected viewport cases | Mahogany and Olivine both passed with no legacy bundle |
| Pre-fix release controls | The Mahogany slide and Aqua hull checks failed on the reported stale tiles |
| Fresh M2a, M2b and M3 clean builds | All three matched the pinned ROM hashes below |
| Donor worktrees | All four clean at their pinned commits |
| Cold Continue captures | Seven 720×480 PNGs indexed under `$EVIDENCE_DIR/m42c2-captures/` and visually inspected |

The clean M4 build receipts are `656e07d299d3460181038d1a474c3ab4` and `3f74d87a8977433ea7893e65fd45e0ca`. The fresh legacy receipts are `0bc1ff921b2147e59998a59258993ba6` (M2a), `ef5afaaa78e546bb8e3ed9b9b4717f21` (M2b) and `976cee0d1bd1492ea7232adedc4b9308` (M3).

The Aqua frames `OlivineHarbor_aqua_before_cold_continue.png`, `OlivineHarbor_aqua_after_cold_continue.png` and `OlivineHarbor_aqua_cold_continue_blocked.png` show the same west-edge coordinate with the legacy water, the restored hull and the blocked Surf approach. The Cianwood frame shows the stopped center channel in front of Chuck after Continue.

## M4.2c-2 review fixes

The review fixes build on `6c55f0cef0cbd3f52905ebb10263514c5a007905`. All canonical actor coordinates and map IDs are retained.

- Mahogany's three rooms use Emerald `MB_ICE` between dry stopping pads. A single Up press from `(5, 19)` reaches `(5, 16)` below the blocker at `(5, 15)`. The release case walks through both internal doors, battles Pryce at `(7, 4)`, and returns to town using the controller. Ice Path's 68 ice tiles in 1F, B1F and B2F also slide. B3F has dry floor, and the host movement graph checks the Waterfall ball and every stair landing.
- Cianwood's switch at `(12, 4)` is reached by the west stairs. Johto story flag 218 stores its position. The game redraws the lever and waterfall when activated and restores the dry channel at map load. The release case checks Chuck's refusal, operates the switch, earns the Storm Badge and cold-continues in the stopped gym.
- The S.S. Aqua's 43 occupied cells block Surf. The surrounding water and wake remain surfable. The release case starts Surf at the pier and checks the west, east and south approaches.
- Cold Continue on Route 36 refreshes both saved templates and live actors at their canonical placements before any map transition. The release case uses uncleared and cleared Flash saves written by the M4 release corresponding to `6ec83cd`, ROM SHA-256 `20e438bd85c532fb1c58363c02c9943dbca2ed468ef8da4c42eea4c94598a3dd`.
- Exterior footprints are generated as a unit. The Route 39 barn and Goldenrod department store have continuous roof and wall courses. The Olivine Lighthouse's stepped shoulder uses stone trim, and Goldenrod and Blackthorn use consistent water tiles around the facades.

| Review release measure | Result |
| --- | --- |
| ROM SHA-256 | `0e02c485c98574652f6945c6e536939eb43a72a90549367c0ce3300caf012661` |
| ELF SHA-256 | `9611508e9e32913a5da7d0ab5ddb8fbe4d192e5c4fe109bbae6a4d202a8ea709` |
| Linked ROM | 17,553,376 B (16.74 MiB) out of 30 MiB |
| Padded cartridge | 33,554,432 B |
| SaveBlock1 | 14,144 B used, 1,728 B free |
| HZSV v3 | 1,024 B |
| EWRAM / IWRAM | 223,770 B / 28,292 B |
| Primary tiles / metatiles / palettes | 357 / 202 / 6 out of 512 / 512 / 6 |
| Secondary tiles / metatiles / palettes | 327 / 120 / 6 out of 512 / 512 / 7 |

| Verification | Result |
| --- | --- |
| `make check` | 81 host tests passed |
| `python3 tools/gba_build.py --check-patches` | All nine ordered patches passed |
| Native mGBA Horizon / HZSV | 99 / 6 tests passed |
| Two clean `--profile m4` builds | ROM and ELF byte-identical |
| Full Johto release verifier | All 14 cases passed, including the two legacy Route 36 saves |
| Full Hoenn release verifier | All four cases passed |
| Fresh M2a, M2b and M3 clean builds | All three ROM SHA-256 values match the pins below |
| Donor worktrees | All four clean at their pinned commits |
| Capture dimensions and inspection | 140 indexed PNGs at 720×480, with all 28 changed views and nine new live frames visually inspected |

The two clean M4 build receipts are `675cdadd75164491b042b44670d745e1` and `285d4da22197443f96600f7b1feeeeb6`. The fresh legacy build receipts are `706ff5bcd31941f3818b0525592eee96` (M2a), `083a93a98c1143f288cc718825f6a44d` (M2b) and `bef97937fb4b4d889f52a5c44c672e7f` (M3).

The refreshed gallery is in `$EVIDENCE_DIR/m42c2-captures/`, with positions and capture sources in `index.json`. The gameplay frames show Mahogany mid-slide and stopped, Pryce's approach, Cianwood before and after switching off the waterfall, the upper lever, and the three blocked Surf approaches. To reproduce those frames, run `tools/gba_m4_johto_verify.py --bundle <M4-bundle> --legacy-bundle <6ec83cd-M4-bundle> --captures "$EVIDENCE_DIR/m42c2-captures`." The legacy option starts each save in the old ROM and compares the FLASH1M and HZSV data after Continue in the new ROM.

## Original M4.2c-2 scenery acceptance

The 149 authored map arrays match their block data in the linked release. Their collision and elevation bits match M4.2c-1. The generated actor manifest matches the linked baseline receipt, including all coordinates, approach tiles and interaction paths. Host tests validate compiled metatile art, wall faces, Goldenrod paving, the timber shrine and the Route 36 barrier. The native checks also inspect linked tile banks and the Goldenrod and shrine layouts.

Land-cell material inventory and prop transform references come from HeartGold `708163e10169173d2bbab252538231721d983155`. Field art uses original indexed patterns with native Emerald components where retained. The audit sources are under `$EVIDENCE_DIR/johto-fidelity/`. Projected material roles and prop model counts are recorded in the generated `m4-johto-conversion-maps.json`.

| Scene | Donor references used by the scenery compiler |
| --- | --- |
| Goldenrod downtown | `ko_road` and `ko_foot` materials, 19 `ko_light`, eight `ko_flag` and two `ko_funsui` transforms |
| Coastal towns and harbor | `beach` and `as_hato` materials, `aqua_go` ship transform |
| National Park | `d22_fence` materials, `d22_funsui` and 13 lamps |
| Routes 41 and 45 | Four `uzushio` transforms and three `fall03_01` transforms |
| Dragon's Den | Existing cave water and the nine-cell whirlpool terrain mask leading toward the timber shrine |

## M4.2c-2 linked release

Clean bundles `ab39a8aa1322497d8639d5b5486b94ec` and `7279393c4bca4423b572d723b75d1afc` produce identical ROM and ELF bytes.

| Measure | Result |
| --- | --- |
| ROM SHA-256 | `3908153288b814c909079da4b68bcc2ddbd1a20b74775776d5e9d15111110b98` |
| ELF SHA-256 | `c393a0838e91906e04364502793fb4d2d69e2d0e57097c29dfca611133a30fec` |
| Linked ROM size | 17,552,392 B (16.74 MiB) out of 30 MiB |
| Padded cartridge image | 33,554,432 B |
| SaveBlock1 | 14,144 B used, 1,728 B free |
| HZSV v3 | 1,024 B |
| EWRAM / IWRAM | 223,770 B / 28,292 B |
| Primary tiles / metatiles / palettes | 357 / 202 / 6 of 512 / 512 / 6 |
| Secondary tiles / metatiles / palettes | 323 / 119 / 6 of 512 / 512 / 7 |

| Verification | Result |
| --- | --- |
| `make check` | Passed 77 host tests |
| `python3 tools/gba_build.py --check-patches` | Passed all nine ordered patches |
| Native Horizon and HZSV | Passed 96 and 6 tests |
| Two clean M4 builds | ROM and ELF hashes matched |
| Clean M2a, M2b and M3 rebuilds | Matched the three pinned hashes below |
| Full release verifiers | Passed all nine Johto and four Hoenn cases |
| Donor worktrees | All four clean at their pinned commits |

## M4.2c-2 capture coverage

The 131 visually inspected mGBA frames and their map/coordinate index are in `$EVIDENCE_DIR/m42c2-captures/`. Every field PNG is 720×480 at 3× nearest-neighbor scale. Frames cover the city frontages, shores, cave mouths, eight Gyms, Rocket HQ, Radio Tower, lighthouse, caves and six League rooms. The views include all four Route 41 whirlpools, all three Route 45 waterfalls and the two Lake of Rage story positions. The index records staged camera positions and the views where the avatar was hidden for clarity. The release verifier separately exercises ordinary scene approach movement, battle and obstacle outcomes, map transitions, Hall of Fame and cold Continue.

## M4.2c-1 placement and progression evidence

This revision preserves the existing win/capture-only encounter fixes and restores the donor actor coordinates from HeartGold `708163e10169173d2bbab252538231721d983155`. All generation and native runtime additions remain M4-only. Existing map IDs and HZSV v3 are unchanged; Observation Deck and Flower Shop append at `0x4E16` and `0x4E17`.

## What is checked

The donor manifest covers Section A of the fidelity audit, including unchanged Elm, Falkner, Li, tower Silver and champion Lance. Build-time checks compare donor coordinates and native map, sprite, facing and hide flag, then require a reachable adjacent interaction tile without crossing another warp or actor. The native geometry paths explicitly replace unsupported DS rides, stairs and ice obstacles. Host tests reject out-of-bounds, warp collision, solid and disconnected placements and check the directional Route 36 bottleneck. Full compiled-map art, reciprocal warp, save-ID and hardware budget checks remain active.

The Flower Shop independently checks Plain Badge ownership. Whitney gives only her badge and TM. Fly comes from Chuck's wife outside the Gym after Storm Badge ownership. Native tests exercise both gift rules, encounter results, six-generator shutdown, eight Gym rewards, duplicate field skills, story gates, services, Hall of Fame and the one-shot native Save prompt.

The release verifier checks ordinary movement from scene entrances, and the genuine Indigo battles and door transitions through Will, Koga, Bruno, Karen, Lance, Hall of Fame and Indigo Center. Cold Continue verifies the saved location, party, HZSV, story receipts and native FLASH1M bytes. Wild-encounter cases use live battle menus for fleeing and winning; the outcome-continuation case separately injects win/capture/flee/loss at the release script continuation and checks collision and legacy receipt migration. These injected continuations do not claim to exercise capture-menu UI or a full blackout.

## Adaptations

- The Violet gatehouse facade is shared by both original donor doors `(95,22)` and `(95,23)`. Stamping the facade once preserves the donor dry floor at `(94,22)` and frees the entrance approach. Both warp indices/coordinates and the Sudowoodo bottleneck terrain are retained.
- The donor deck elevator cabin is omitted; the 5F `(13,2)` and deck `(8,12)` landings connect reciprocally.
- Route 42's hiker donor spawn coincides with a cave portal before his approach animation. His native stationary handoff stays at `(20,11)`; the same-index portal moves to `(19,11)`.
- Amphy, shiny Gyarados, all three beasts and all six Electrode generators use their actual Pokémon species overworld graphics. The old 16×16 beast/Voltorb graphics produced offscreen sprites in live inspection and are deliberately not used.
- Donor movement cutscenes become stationary conversations. The two donor Blackthorn tutor references map to one Horizon ¥4,000 Swagger tutor at `(8,5)`. Olivine's ferryman retains Horizon interregional travel.
- Exterior urban/coastal art and interior artistic themes are deferred to M4.2c-2.

## Reproduction

`tools/gba_engine.py` does not exist in this repository. Its requested patch check is performed by the existing `tools/gba_build.py --check-patches` command.

```sh
make check
python3 tools/gba_build.py --check-patches
python3 tools/gba_build.py build --profile m4 --clean
python3 tools/gba_build.py test --profile m4 --filter Horizon
python3 tools/gba_build.py test --profile m4 --filter HZSV
python3 tools/gba_build.py build --profile m4 --clean
python3 tools/gba_m4_johto_verify.py --bundle <M4-bundle>
python3 tools/gba_m4_hoenn_verify.py --bundle <M4-bundle>
python3 tools/gba_m4_johto_story_preview.py --bundle <M4-bundle> --out "$EVIDENCE_DIR/m42c1-captures"
python3 tools/gba_build.py build --profile m2a --clean
python3 tools/gba_build.py build --profile m2b --clean
python3 tools/gba_build.py build --profile m3 --clean
```

## Release measurements and acceptance

Two clean builds, `56d25bd3779a4c8b933fa9022c90a331` and `d1858b7ff80c4cdf8c6b32ab655d4866`, produce identical ROM/ELF bytes and measured budgets.

| Measure | Result |
| --- | --- |
| Linked ROM content | 17,428,964 B (16.62 MiB), below 30 MiB |
| Padded cartridge image | 33,554,432 B (standard 32 MiB padding) |
| SaveBlock1 | 14,144 B used; **1,728 B headroom** (minimum 512 B) |
| HZSV | v3, **1,024 B** |
| EWRAM / IWRAM | 223,770 B / 28,292 B |
| Primary tiles / metatiles / palettes used (maximum) | 185 / 131 / 5 (limits 512 / 512 / 6) |
| Secondary tiles / metatiles / palettes used (maximum) | 108 / 49 / 6 (limits 512 / 512 / 7) |
| ROM SHA-256 | `ddf7567a16b6d3b09c6a64ebf171525b4ce00e0a37d48c5134b45954493a97d9` |
| ELF SHA-256 | `593a450a256104027266fa2779220dbcee450439dbe6daba75358df9d2df70d8` |

| Verification | Result |
| --- | --- |
| `make check` | PASS, 76 host tests |
| Ordered patch check | PASS, all 9 patches |
| Native mGBA Horizon / HZSV | PASS, 95 / 6 tests |
| Two clean M4 ROM/ELF builds | PASS, byte-identical |
| Full Johto release verifier | PASS, all 9 cases |
| Full Hoenn release verifier | PASS, all 4 cases |
| Capture dimensions and visual inspection | PASS, all 37 PNGs at 720×480 |

The release cases include native Surf from the lake shore, ordinary movement from the Violet landing to the blocked tree, and the Goldenrod-side walk through the Park door while Sudowoodo still blocks Violet, actual flee/win battles, injected loss/capture continuations, map re-entry and cold Continue. A separate capture-ending continuation run confirms that the completion bits and hidden objects also survive cold Continue after capture. Scene approaches check both controller movement and that the target NPC is active and visible; player/follower objects are excluded from the NPC visibility checks. Indigo performs two full consecutive League clears with confirmed native Save prompts and cold Continue.

The 37 frames in `$EVIDENCE_DIR/m42c1-captures/` were visually inspected. They include Sudowoodo before/after; all seven moved Gym Leaders; Gyarados and shore Lance; Jasmine and Amphy; all three beasts; both three-Electrode banks, Ariana, HQ Lance and Petrel; Observation Deck Archer; the Waterfall ball; all three guards; all four Elite Four, champion Lance, the Indigo Center Save prompt and the repaired Violet-side landing. All requested actors are visible, unclipped, and their interaction text is readable. Captures use setup checkpoints; the separate movement verifier proves approaches through ordinary controller movement. Native runtime regression now catches the old beast/generator offscreen sprite failure.

## Legacy byte identity and donor discipline

All three clean rebuilds match their pinned SHA-256 baselines exactly. All four donor repositories remain clean and at their locked commits.

| Profile | Pinned and rebuilt ROM SHA-256 | Build receipt |
| --- | --- | --- |
| `m2a` | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` | `77f45fe7830f4fd3ad42d651bde46afe` |
| `m2b` | `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc` | `9c4e255dfbc748f4af59f5d70b3b76d9` |
| `m3` | `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98` | `af1f9f00838c4094a42c39d95818da49` |
