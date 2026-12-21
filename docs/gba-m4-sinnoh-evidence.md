# Sinnoh M4 release evidence

The final section records the M4.4c fix pass and its release qualification. Earlier sections retain historical release results.

## M4.4a Sinnoh mainland Round 2 verification

The M4 release links 355 Sinnoh maps, 823 native warp entries, 82 directed outdoor connections, five elevator tables, 15 Fly destinations, 15 Centers and 107 positive-rate wild headers. The build and independent ROM decode check 842 landing edges across the static routes, eight story alternates and 16 elevator floor choices. The linked scan covers all 222 previously unsafe target warps across 195 maps.

The arrival audit models Emerald's final position after the southward door animation or eastward escalator step. It checks access to playable floor and the return exit. The exterior checks include static actors on all 64 outdoor maps. The Eterna entry probe cuts the tree through the native interaction and walks across its cell. Temporary object flags keep removed obstacles gone for the rest of the map visit.

## Release measurements

| Metric | Measurement |
| --- | ---: |
| Linked ROM | 20,587,024 B |
| Padded ROM file | 33,554,432 B |
| EWRAM | 223,770 B |
| IWRAM | 28,292 B |
| SaveBlock1 | 14,144 B |
| SaveBlock1 headroom | 1,728 B |
| HZSV v3 | 1,024 B |

ROM SHA-256 `8c0d52e2cc4c3add7298d302dcb3a669f27cb67b87635c7b307ee32100e93d56`

ELF SHA-256 `fe80387414e7d1e299ff8e9c68a073a1de7a620b778c5357f0bc0037883a17d2`

## Linked Sinnoh banks

The ELF and ROM scan verifies every linked tileset reference and reads metatile counts, LZ77 tile extents and palette indices. The 20 pooled banks each store 512 tile slots. Primary banks store six palettes and secondary banks store seven. The primary General bank reserves all 60 animation tiles. The converter checks each of the 198 stamped façades against source collision.

| Bank | Static / reserved tiles | Referenced tiles | Linked metatiles | Used palettes |
| --- | ---: | ---: | ---: | ---: |
| CavePrimary | 98 / 60 | 114 | 85 | 6 |
| CaveSecondary | 19 / 0 | 19 | 42 | 2 |
| CenterPrimary | 5 / 0 | 5 | 2 | 1 |
| CenterSecondary | 121 / 0 | 121 | 74 | 5 |
| CenterUpperSecondary | 107 / 0 | 107 | 58 | 6 |
| DistortionSecondary | 12 / 0 | 12 | 6 | 2 |
| ElevatorPrimary | 4 / 0 | 4 | 5 | 1 |
| ElevatorSecondary | 29 / 0 | 29 | 21 | 3 |
| GymSecondary | 11 / 0 | 11 | 13 | 4 |
| HarborSecondary | 141 / 0 | 141 | 71 | 4 |
| HomePrimary | 9 / 0 | 9 | 3 | 1 |
| HomeSecondary | 49 / 0 | 49 | 30 | 5 |
| LabPrimary | 1 / 0 | 1 | 1 | 1 |
| LabSecondary | 31 / 0 | 31 | 13 | 3 |
| LeagueSecondary | 10 / 0 | 10 | 6 | 2 |
| MainlandSecondary | 95 / 0 | 95 | 68 | 7 |
| MartSecondary | 85 / 0 | 85 | 53 | 5 |
| OfficeSecondary | 8 / 0 | 8 | 15 | 4 |
| SnowSecondary | 44 / 0 | 44 | 27 | 3 |
| SummitSecondary | 62 / 0 | 62 | 38 | 5 |

The linked bank data (`$EVIDENCE_DIR/m44a-round2/linked-banks.json`) records ROM addresses, callbacks and palette IDs.

## Release verification

The physical-input trials start at public streets and walk both ways through the Warehouse, both Pokétch Co. doors, Galactic Eterna and the representative home, Mart, Gym, cave and route gate. The Warehouse, Pokétch Co. and Galactic Eterna trials reach their stairs and continue onto the connected floor before returning to the street.

Sixteen trials take the eight story portals in both states from their public routes and confirm their arrival and return. The approach starts on Route 201, Routes 214 and 213, Route 217, in Snowpoint City or on Mt. Coronet 5F. The normal Lake Acuity trial uses native Surf and walks five tiles inside the cavern from `(14,29)`. The distorted summit trial continues on foot across nine map transitions to Giratina's Room.

The suite covers 15 Center pairs, their native escalators, PC, nurse, whiteout and FLASH1M Continue. Eleven historical saves from M3 and M4.3c each receive two cold Continues in separate processes. The release checks also cover the Canalave harbor boat round trip, land and water seams, Fly, elevators and native General animation.

| Qualification | Result |
| --- | --- |
| `make check` | 136 tests passed, exit 0 |
| Ordered patches | 11 of 11 applied cleanly |
| Native mGBA | Horizon 129 of 129 and HZSV 7 of 7, zero failures |
| Two clean M4 builds | Byte-identical ROM and ELF |
| M2a clean ROM | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` |
| M2b clean ROM | `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc` |
| M3 clean ROM | `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98` |
| Sinnoh release | 919 other mainland checks, 842 linked landing checks and 22 legacy cold Continues |
| Kanto release regression | 251 passed |
| Johto release regression | 16 passed |
| Hoenn release regression | 4 passed |
| Locked donors | Four clean checkouts at their pinned commits |

The retained builds are M4 A (`$EVIDENCE_DIR/m44a-round2/m4-a/artifacts/gba/builds/4a19b14832e848668e15742f7b46f02f/receipt.json`) and M4 B (`$EVIDENCE_DIR/m44a-round2/m4-b/artifacts/gba/builds/efa6b8be24554a759333d35076f5af1f/receipt.json`). The hash and budget verification (`$EVIDENCE_DIR/m44a-round2/verified-builds.json`) records the ROM and ELF digests, frozen pins and donor commits. The serial log (`$EVIDENCE_DIR/m44a-round2/status.log`) records the run order. The linked audit (`$EVIDENCE_DIR/m44a-round2/linked-audit.log`) records the former landing failures and the actor coordinates cleared from approaches.

## Visual review

The updated Valor Lakefront, room entry and sealed entrance captures were inspected at 3×.

- Valor Lakefront north gate, normal (`$EVIDENCE_DIR/m44a-captures/release/valor-lakefront-24-0-3x.png`)
- Valor Lakefront north gate, drained (`$EVIDENCE_DIR/m44a-captures/release/valor-lakefront-24-1-3x.png`)
- Valor Lakefront south gate, normal (`$EVIDENCE_DIR/m44a-captures/release/valor-lakefront-25-0-3x.png`)
- Valor Lakefront south gate, drained (`$EVIDENCE_DIR/m44a-captures/release/valor-lakefront-25-1-3x.png`)
- Warehouse arrival (`$EVIDENCE_DIR/m44a-captures/release/veilstone_city_galactic_warehouse-0-arrival-3x.png`)
- Warehouse stairs (`$EVIDENCE_DIR/m44a-captures/release/veilstone_city_galactic_warehouse-0-interior-3x.png`)
- Pokétch west arrival (`$EVIDENCE_DIR/m44a-captures/release/poketch_co_1f-0-arrival-3x.png`)
- Pokétch east arrival (`$EVIDENCE_DIR/m44a-captures/release/poketch_co_1f-1-arrival-3x.png`)
- Galactic Eterna arrival (`$EVIDENCE_DIR/m44a-captures/release/team_galactic_eterna_building_1f-0-arrival-3x.png`)
- Galactic Eterna stairs (`$EVIDENCE_DIR/m44a-captures/release/team_galactic_eterna_building_1f-0-interior-3x.png`)
- Acuity Cavern arrival (`$EVIDENCE_DIR/m44a-captures/release/acuity-cavern-arrival-3x.png`)
- Acuity Cavern interior (`$EVIDENCE_DIR/m44a-captures/release/acuity-cavern-interior-3x.png`)
- Sealed Jubilife entrance (`$EVIDENCE_DIR/m44a-captures/release/jubilife-sealed-door-3x.png`)
- Sealed Veilstone entrance (`$EVIDENCE_DIR/m44a-captures/release/veilstone-sealed-door-3x.png`)
- Sealed Snowpoint Temple entrance (`$EVIDENCE_DIR/m44a-captures/release/snowpoint-sealed-temple-3x.png`)

Frame, battery and movement receipts are in `$EVIDENCE_DIR/m44a-captures/release/verification.json`. The VRAM trace (`$EVIDENCE_DIR/m44a-captures/release/native-animation-vram.json`) records the General animation cycle. The root filesystem had 41.5 GiB free after pruning this round's temporary build trees.

## Canalave ferry service and League entry

The local boat trial walks 58 tiles from the Canalave City Fly landing and sails to Iron Island and back with an undiscovered harbor, no Travel Pass and no Strength acquisition. Both legs preserve the discovery state. Walking into the regional harbor then records `0x04015256` and makes the regional ferry menu available. A native Continue test restores the city attendant, removes the former local attendant from the harbor and preserves the player's saved coordinates.

Native tests exercise first crossings from both home regions, refusal without destination authorization, and regional arrivals at the harbor after discovery. The Twinleaf host heals and arranges an emergency crossing home before discovery, including with a historical Route 219 receipt. After discovery the host heals and directs the guest to the ferry. Four Sinnoh plus four Johto badges fail the Victory Road, North Center and League Fly entry checks. Eight Sinnoh badges pass those checks.

The one-screen local boat prompt and the regional ferry destination menu were inspected at 3×. The registry records their map IDs, docking tiles and observed walk lengths. Ferry contact sheet (`$EVIDENCE_DIR/m44b-captures/canalave-ferries-3x.png`) · Transport registry (`$EVIDENCE_DIR/m44b-captures/transport-registry.json`)

The two clean M4 builds produced byte-identical ROM and ELF files. The linked ROM measures 20,586,904 bytes. SaveBlock1 is 14,144 bytes with 1,728 bytes of headroom and a 1,024-byte HZSV v3 record. M4 A receipt (`$EVIDENCE_DIR/m44b-transport/m4-a/artifacts/gba/builds/f710df9718624fd297b20e2ca0fb803d/receipt.json`) · M4 B receipt (`$EVIDENCE_DIR/m44b-transport/m4-b/artifacts/gba/builds/210010f4b4324aa79429d0a3bcbef379/receipt.json`)

| Verification | Result |
| --- | --- |
| `make check` and patch stack | 136 tests passed and all 11 patches applied |
| Native mGBA | Horizon 130 of 130 and HZSV 7 of 7 |
| Fresh M2a, M2b and M3 builds | All pinned ROM hashes matched |
| Sinnoh release | 919 mainland checks, 842 linked warp landings and 22 legacy cold Continues passed |
| Regional release regressions | Kanto 251 on retry, Johto 16 and Hoenn 4 passed |

Sinnoh release verification (`$EVIDENCE_DIR/m44b-captures/verification.json`) · Kanto release verification (`$EVIDENCE_DIR/m44b-transport/kanto-captures/verification.json`) · Serial verification log (`$EVIDENCE_DIR/m44b-transport/status.log`)

## M4.4b roster and D022 development slice (historical `64f55745`)

**Historical slice: full M4.4b was incomplete at `64f55745`.** This slice adds encounter data and pickup transactions. The ordered Gym battles and puzzles, ordinary fixed trainers, Galactic/lake/Distortion story, Barry partner scenes, Giratina outcomes, Sinnoh League run and Hall/qualification are still pending. Named encounter actors and their battle scripts are not installed by this slice. Fly and Surf are tested at explicitly seeded local story checkpoints; this does not demonstrate their preceding campaign battles.

The 28 named encounters occupy global IDs `1904–1931`, Sinnoh slots `1–28`. Each has five total-badge composition tiers at `0/4/8/16/24`, selected through the native trainer factory and `HorizonRules`. Barry's five later encounters use separate identities, the saved starter's counterstarter and its complementary species. Cynthia keeps Garchomp in every tier. The opening Barry remains global/local `864`; global alias `2767` remains unused. Other regional rosters and trainer-bank mappings are preserved.

Eight D022 transactions use regional bits `184–191`. Capacity checking, actual item delivery, global acquisition and the local receipt run synchronously. An already acquired global action yields one Rare Candy; a full bag leaves the receipt unset. The three item balls use native hide mirrors `0x4E2–0x4E4`, reconstructed from regional receipts on entry and Continue. The Route 217 house Hiker acknowledges the local Rock Climb receipt independently of global acquisition.

Riley stands at `(20,10)`, one tile left of his projected DS anchor `(21,10)`, to leave the Iron Island cave's arrival step open. The local boat and harbor discovery remain independent. Native overworld stand-ins identify the givers through their dialogue; this slice does not claim M4.4c character-art fidelity.

| Verification | Result |
| --- | --- |
| Full `make check` | 140 passed, exit 0 with frozen sources |
| Ordered patches | 11 of 11 applied cleanly |
| Native mGBA | Horizon 134 of 134 and HZSV 7 of 7 |
| Native roster coverage | Both home regions, tier thresholds and their lower boundaries, qualification offsets, three Barry starter variants, all 28 real encounter IDs |
| Native pickup coverage | All eight first/duplicate/full-bag/retry transactions, persistent local receipts, hide mirrors and late-pickup prerequisites |
| Release D022 checkpoints | Eight actual giver/ball interactions; two separate-process cold Continues, native FLASH resaves and unchanged decoded inventory after revisits |
| Two clean M4 builds | Byte-identical ROM and ELF |
| Fresh M2a, M2b and M3 builds | All three frozen ROM hashes matched |
| Sinnoh mainland release | 927 other checks, 842 linked landings and 22 historical cold Continues |
| Regional release regressions | Kanto 251, Johto 16 and Hoenn 4 passed |
| Locked donors | Four clean checkouts at their pinned commits |

The first host attempt changed inputs while its two comparison trees were being generated and failed byte identity. The frozen-source rerun passed all 140 tests. The release pickup verifier was corrected to read the compiler's eight-byte table stride and to compare decoded inventory across the native encryption-key change on Continue.

The linked ROM measures **20,592,788 B**; the padded file is **33,554,432 B**. SaveBlock1 remains **14,144 B**, with **1,728 B** of headroom and **1,024 B** of HZSV v3. EWRAM is **223,770 B** and IWRAM **28,292 B**.

ROM SHA-256 `8276de83e630f73480ffc9e60baea1f113d37895472552f2951777ba12d4254a`

ELF SHA-256 `1af8386aea89730e9950ebec97d49c0aa06d9ab8ffb920b2d2a84c18f81dd3a4`

Campaign registry with explicit pending scope (`$EVIDENCE_DIR/m44b-captures/campaign-registry.json`) · D022 release and cold Continue checks (`$EVIDENCE_DIR/m44b-captures/campaign/d022-verification.json`) · 3× pickup contact sheet (`$EVIDENCE_DIR/m44b-captures/campaign/d022-pickups-3x.png`) · Build hashes and budgets (`$EVIDENCE_DIR/m44b-campaign/verified-builds.json`) · Serial qualification log (`$EVIDENCE_DIR/m44b-campaign/status.log`)

## M4.4b-2 ordered Gyms and Barry duels

The release gates below passed on two byte-identical clean M4 builds. At `39561666`, M4.4b-3 remained pending; this section verifies the historical Gym and Barry slice. The complete Galactic-to-League campaign remains a separate release gate.

The M4-only Gym converter installs 13 rooms for the eight ordered Platinum Gyms. Badge order is Coal, Forest, Relic, Cobble, Fen, Mine, Icicle and Beacon. Roark's Mine demonstration, Fantina's Contest Hall introduction, Flint's street meeting and Volkner's Lighthouse meeting use local receipts `128–131`. Team Galactic, lake, Distortion World and Sinnoh League scripts remain pending for M4.4b-3.

| Gym | Runtime map | 2D adaptation | TM |
| --- | --- | --- | --- |
| Roark | `0x5020` | Rock terraces, stair approaches and optional trainers | Stealth Rock |
| Gardenia | `0x502F` | Three trainer victories rotate the four clock spokes | Grass Knot |
| Fantina | `0x5041–0x5044` | Lamp pools, blue floor symbols and safe wrong-door returns | Shadow Claw |
| Maylene | `0x5061` | Two directional bag rails and breakable tire barriers | Drain Punch |
| Wake | `0x5056` | Three colored switches and dry raft crossings | Brine |
| Byron | `0x5015` | Paired lift nodes, a wrong branch and return platforms | Flash Cannon |
| Candice | `0x5100` | Native `MB_ICE`, snow stopping pads and momentum-only snowball clearing | Avalanche |
| Volkner | `0x5074–0x5076` | Three independently rotating gear bridges | Charge Beam |

`0x40DB` is a map-scoped puzzle cache, shared with the existing elevators. Map loads reconstruct Gym state from Sinnoh receipts and encounter defeats. The native mirrors `0x4E5–0x4EF` are derived caches; the D022 mirrors `0x4E2–0x4E4` retain their existing purpose. Lamp receipts occupy `152–155`, snowballs `160–161`, gear orientations `162–167`, water level `168–169` and bag rail positions `170–173`. Fresh Maylene and Candice entries reset their attempts; cold Continue rebuilds the saved attempt. No SaveBlock1 or HZSV allocation is added.

Leader victories and TM delivery are separate transactions. A full TM pocket preserves the badge and leaves bits `176–183` unset. A subsequent interaction delivers the outstanding TM once. Rematches preserve the career defeat identity and never issue another badge or TM. The eight added move aliases use the existing reserved TM53–TM60 item IDs, preserving HM numbering and saved item IDs.

Barry's Route 203, Hearthome gate, Pastoria, Canalave bridge and North League Center encounters use global IDs `1917–1921`, local slots `14–18`. They counter the saved Sinnoh starter choice. The League duel requires all eight Sinnoh badges; the opening Barry identity `864` remains independent.


The release probes operate at labelled local checkpoints, then use physical inputs for every puzzle, battle, TM refusal/retry and rematch. Five Barry encounters run with each starter variant and a real loss/retry. All eight puzzle checkpoints, the additional low/mid water states and the completed career receive native FLASH1M cold Continues. All three water states flood or expose different shore rows, the wrong Canalave lift ends on an isolated platform, and the gear arms rotate about their hubs with elevation-15 bridge support. No party HM move is used.

The native factory tests cover all eight leaders at every composition tier; the existing Barry factories cover all five tiers and three saved starter variants. The release captures use native GBA object and terrain stand-ins, including bags and ice boulders. They verify the 2D mechanics; M4.4c character/prop fidelity is separate.

| Qualification | Result |
| --- | --- |
| Full `make check` | 140 passed, exit 0 |
| Ordered patches | 11 of 11 applied cleanly |
| Native mGBA | Horizon 137/137 and HZSV 7/7 |
| Gym/Barry release | 61 checks/receipts passed, including all eight leaders, TM full-bag retry/rematches and five Barry duels |
| D022 release | 10 pickup and cold Continue checks |
| Sinnoh mainland | 927 other checks, 848 linked landings and 22 historical cold Continues |
| Regional regressions | Kanto 251, Johto 16, Hoenn 4 |
| Two clean M4 builds | Byte-identical ROM and ELF |
| Fresh M2a/M2b/M3 builds | All frozen pinned ROM hashes matched |
| Locked donors | Four clean checkouts at their pinned commits |

Linked ROM **20,621,968 B**, padded ROM **33,554,432 B**, EWRAM **223,770 B**, IWRAM **28,308 B**. SaveBlock1 remains **14,144 B**, headroom **1,728 B**, HZSV v3 **1,024 B**.

ROM SHA-256 `6b6bae2a3a7f6182412f8d711008629779afc10cd54fc82bbff0a657cba2475f`

ELF SHA-256 `caeec1638967a316dd9d3dec8637168479f641ddd87581d58f2c2317d2967b77`

M4 A receipt (`$EVIDENCE_DIR/m44b-gyms/m4-a/artifacts/gba/builds/2a073353c51d4c2488aa12136663d71b/receipt.json`) · M4 B receipt (`$EVIDENCE_DIR/m44b-gyms/m4-b/artifacts/gba/builds/9d73a72ca7b3418d88e51786d9e47865/receipt.json`) · Build hashes and budgets (`$EVIDENCE_DIR/m44b-gyms/verified-builds.json`) · Serial log (`$EVIDENCE_DIR/m44b-gyms/status.log`)

Eight-Gym contact sheet (`$EVIDENCE_DIR/m44b-captures/gyms/sinnoh-gyms-3x.png`) · Release checks (`$EVIDENCE_DIR/m44b-captures/gyms/gyms-verification.json`) · Campaign registry (`$EVIDENCE_DIR/m44b-captures/campaign-registry.json`) · Mainland/Continue checks (`$EVIDENCE_DIR/m44b-captures/gyms-mainland/verification.json`)

The contact sheet and individual Candice, Maylene, three Wake water-level and three Volkner gear captures were visually inspected at 3×. Temporary development trees and the frozen-profile ROM/ELF copies were pruned after verification; receipts and the final M4 pair remain available.

## M4.4b-3 campaign release (historical `7e5eabb0`)

This historical slice installed the campaign scripts and encounter identities. Subsequent physical review found three disconnected progression approaches and a legacy Gym Continue trap, corrected by the remediation below. Both Johto-home and Kanto-home guest careers passed the Galactic chain, three lakes, HQ, Spear Pillar, nine Distortion stages and sequential Sinnoh League on the same release ROM. The earlier sections above describe historical slices. Existing ordinary mainland NPC coverage is inherited; this change adds ten Galactic grunt identities. M4.4c character and prop artwork remains separate.

The campaign uses the existing 28 five-tier named rosters. Jubilife and Veilstone use native assistant tag battles; Spear Pillar uses Barry against Mars and Jupiter. Cheryl follows through Eterna Forest and heals until its north exit. The Works Key, SecretPotion, Old Charm, Storage Key and Galactic Key are distinct physical items appended after the retained Defog ID. Delivery receipts commit only after bag insertion succeeds. The Eterna rescue delivers a Bicycle without changing the Route 206 lower footpath.

Canalave Library 3F starts the lake crisis. Canonical story receipts reconstruct the drained Valor and low-water lake alternates on entry and Continue. Acuity is a Barry/Jupiter witness scene, with no player–Jupiter battle. Releasing the lake trio restores normal water states and opens the summit occupation. Optional Dialga/Palkia rematches and Hall of Origin remain sealed.

All nine Distortion maps use paired 2D gravity nodes and walkable native platforms. A local paired waterfall works without Beacon or the global Waterfall action. Three independent Strength deliveries persist in HZSV bits `192–194`; resetting one misplaced upper boulder never clears an accepted pit. Cyrus and Cynthia gate the Giratina chamber in both directions. The static encounter is **Origin Giratina at level 47**, independent of roster scaling. Native form construction keeps Origin inside the realm without giving a Griseous Orb; leaving normalizes captured party/PC Giratina.

Capture commits caught and resolved; defeat and flee commit resolved alone. Loss/draw leave resolution clear and black out for retry. The release probes exercise all four outcomes, six-party capture into PC storage, a full-party/full-PC ball refusal without consumption, duplicate suppression, native FLASH/cold Continue/resave and Rowan's report. Every resolved route exits to Sendoff Spring, meets Cynthia, then reports to Rowan before Route 222/Sunyshore opens.

League word `0x40DC` records the current run and pending Hall save. Every lift and room checks its current-run predecessor, independently of career wins. Blackout resets the run while retaining badges, rewards and career history. A mid-run native save resumes in the matching room. Only Cynthia after all four current-run Elite Four wins admits the Hall transaction. Native Hall/credits save the team and `HORIZON_QUALIFICATION_SINNOH`; cold Continue reaches the North Center. Qualification mask `0x03 → 0x07` proves the existing Red and Hoenn bits remain set. Repeated grants are idempotent.

`0x40DB` remains a map-scoped puzzle cache, with `0x4E2–0x4EF` derived hide mirrors. The reviewed Sinnoh HZSV ranges hold all new receipts; the existing `217–220` portal selectors are derived caches. SaveBlock1, HZSV v3 and other regional allocations do not grow.

| Qualification | Result |
| --- | --- |
| Full `make check` | 142 passed, exit 0 |
| Ordered patches | 11/11 applied cleanly |
| Native mGBA | Horizon 143/143; HZSV 8/8; zero failures |
| Galactic/Distortion/League release | 158 passed across Johto-home and Kanto-home careers |
| Gym/Barry and D022 release | 61 and 10 passed |
| Sinnoh mainland | 928 other checks, 849 linked landings, 22 historical cold Continues |
| Regional regressions | Kanto 251, Johto 16, Hoenn 4 passed |
| Two clean M4 builds | Byte-identical ROM and ELF |
| Fresh clean M2a/M2b/M3 | All three frozen pinned ROM hashes matched |
| Locked donors | Four clean checkouts at their pinned commits |

Linked ROM **20,593,604 B**, padded ROM **33,554,432 B**, EWRAM **223,770 B**, IWRAM **28,308 B**. SaveBlock1 **14,144 B**, headroom **1,728 B**, HZSV v3 **1,024 B**.

ROM SHA-256 `2cee92c3416e35080843b6315e14e0f30a86e74c94bf8f5ee5924f68906f39a7`

ELF SHA-256 `1234374b279119c86912e22534bc622f9198bc139da94b01f990ca0caf6177d3`

M4 A receipt (`$EVIDENCE_DIR/m44b-story/m4-a/artifacts/gba/builds/0e940ec044ce4c6fb6450174af331fdf/receipt.json`) · M4 B receipt (`$EVIDENCE_DIR/m44b-story/m4-b/artifacts/gba/builds/6ba1db1f195148d291b21d50f279bc2b/receipt.json`) · Build hashes and budgets (`$EVIDENCE_DIR/m44b-story/verified-builds.json`) · Serial log (`$EVIDENCE_DIR/m44b-story/status.log`)

Campaign registry (`$EVIDENCE_DIR/m44b-captures/campaign-registry.json`) · Story release checks (`$EVIDENCE_DIR/m44b-captures/story/verification.json`) · Gyms/Barry (`$EVIDENCE_DIR/m44b-captures/story-gyms/gyms-verification.json`) · D022 (`$EVIDENCE_DIR/m44b-captures/story-d022/d022-verification.json`) · Mainland/Continue (`$EVIDENCE_DIR/m44b-captures/story-mainland/verification.json`) · 3× story and League contact sheet (`$EVIDENCE_DIR/m44b-captures/story/sinnoh-story-league-3x.png`)

The final contact sheet and individual Origin Giratina, Acuity Barry/Jupiter, drained Valor, boulder, Rowan and Hall frames were visually inspected before commit. The combat fixture is explicitly level 100 with diagnostic stats; opponent rosters and the level-47 static encounter execute native release battle code. One initial Spear Pillar combat-fixture run returned an unexpected outcome; the complete rerun passed, and the verifier now records outcome/party diagnostics on failure. Temporary development trees and frozen-profile artifacts are pruned after verification; receipts and the final M4 pair remain available.


## M4.4b remediation: public approaches and legacy puzzle saves

Floaroma now opens onto Route 205 South before the Mars victory. The Works Key still gates the Windworks building; Mars gates the onward forest entrances and forest bypass. The release campaign earns the key in battle, then walks from Floaroma through Route 205 South into Windworks, defeats Mars and walks north into Eterna Forest.

Cynthia's SecretPotion scene now stands on Valor Lakefront's public route at `(48,28)`. The release campaign enters on foot from Route 213, walks to Cynthia and earns the SecretPotion receipt. Spear Pillar's commanders and Barry stand at `(28,14)` and `(29,14)`; the distorted summit's Cynthia stands at `(28,17)`. The summit campaign starts at the real 5F arrival in Mt. Coronet 6F and keeps field control through both summit tag battles, the return through Coronet and the distorted summit's actual Distortion World portal.

Gym loads first restore the current base layout, then reconstruct the puzzle from receipts, so an obsolete saved viewport cannot reinstall old walls at the entrance. Cold Continue then checks live collision, water behavior and elevation. An unsafe position in any of the thirteen rebuilt rooms lands at `(12,21)`. Player and follower initial/current/previous coordinates, elevation, tile behavior and movement state are synchronized. Unsafe saved Surf graphics are restored to the normal walking avatar. Valid positions retain their coordinates. The release probe writes native FLASH saves representing legacy invalid coordinates in every puzzle room, including Eterna `(9,10)`, then tests two separate cold processes, resaving, four D-pad inputs, the actual M4.4a Roark entrance-wall viewport word and full recovered Eterna traversal through all three clock trainers and Gardenia. Native tests also exercise both player and follower objects in every room.

The converter now audits all 355 maps and all 98 campaign/story/Gym/Barry/Galactic/D022 actors, including hidden story stages and opening Barry scenes. Interaction cells must connect to real incoming warp landings or walkable connection edges. Local lift/gravity nodes only open after their departure is reachable; native elevator menu arrivals are explicit. Other active actors remain collision obstacles. Clock spokes, flooded terraces and rotating gears are checked in coherent live configurations. Ordinary counter staff and decorative neutral stand-ins still participate in collision checks; field-move obstacles use their existing action rules. The build receipt lists each audited actor and a reachable interaction cell. Host tests convert the complete pinned inventory and reject isolated pockets, isolated self-warps, blocked interactions, solid/water crossings and permanently flooded puzzle cells.


| Remediation qualification | Result |
| --- | --- |
| Full `make check` | 149 passed, exit 0 |
| Ordered patches | 11/11 applied cleanly |
| Native mGBA | Horizon 145/145; HZSV 8/8; zero failures |
| Public actor audit | 98 actors on all 355 maps |
| Galactic/Distortion/League | 170 checks across both home careers; all three corrected paths use physical input |
| Gym/Barry release | 91 checks, including 30 recovery Continues across 13 rooms and the extra saved-Surf and obsolete-viewport cases |
| D022 release | 10 pickup and Continue checks |
| Sinnoh mainland | 1777 checks plus 22 legacy cold Continues |
| Kanto / Johto / Hoenn | 251 / 16 / 4 passed |
| Two fresh clean M4 builds | ROM and ELF byte-identical by direct comparison and SHA-256 |
| Fresh clean M2a / M2b / M3 | All three frozen ROM pins matched |

Linked ROM **20,594,148 B**, padded ROM **33,554,432 B**, EWRAM **223,770 B**, IWRAM **28,308 B**. SaveBlock1 **14,144 B**, headroom **1,728 B**, HZSV v3 **1,024 B**. The linked ROM remains below 30 MiB.

ROM SHA-256 `d3ac3359ab91d458b282c200363b5ababdb6363bca2b8042cfb9060a29b65750`

ELF SHA-256 `6343defb9671f7a4afce708c3ae320d160f78e600224b6dd581a7371777ed09e`

M4 A receipt (`$EVIDENCE_DIR/m44b-remediation/m4-a/artifacts/gba/builds/53c4260822604a64b0c2b1298796d0d2/receipt.json`) · M4 B receipt (`$EVIDENCE_DIR/m44b-remediation/m4-b/artifacts/gba/builds/f015d315f9db47b9a355394ef0ab6a6a/receipt.json`) · All build hashes and frozen pins (`$EVIDENCE_DIR/m44b-remediation/verified-builds.json`) · Qualification summary (`$EVIDENCE_DIR/m44b-remediation/final-qualification.json`) · Serial log (`$EVIDENCE_DIR/m44b-remediation/status.log`)

Actor reachability inventory (`$EVIDENCE_DIR/m44b-remediation/actor-reachability.json`) · Physical campaign checks (`$EVIDENCE_DIR/m44b-remediation/story/verification.json`) · Gym and recovery checks (`$EVIDENCE_DIR/m44b-remediation/gyms/gyms-verification.json`) · D022 checks (`$EVIDENCE_DIR/m44b-remediation/d022/d022-verification.json`) · Mainland and legacy Continues (`$EVIDENCE_DIR/m44b-remediation/sinnoh/verification.json`) · Kanto (`$EVIDENCE_DIR/m44b-remediation/kanto/verification.json`) · Johto (`$EVIDENCE_DIR/m44b-remediation/johto.log`) · Hoenn (`$EVIDENCE_DIR/m44b-remediation/hoenn.log`) · Native suites (`$EVIDENCE_DIR/m44b-remediation/native-final.log`)

All four donor checkouts remain spotless at their locked commits. Temporary build trees and frozen-profile binaries were pruned; the final M4 pair, frozen receipts and evidence remain. Root free space after pruning: **37.2 GiB**. Donor and gate integrity (`$EVIDENCE_DIR/m44b-remediation/final-integrity.json`) · Full host entrypoint (`$EVIDENCE_DIR/m44b-remediation/make-check-final.log`)

## M4.4c verification methods

The actor audit starts outdoors and follows a directed graph of connected floor regions. Cross-map stairs and elevator returns depend on reachable departure approaches. The compiled-world Canalave Library regression makes five cells solid on 2F, leaves both stairs locally usable, and requires all three actors on 3F to fail the global audit. The original 355-map conversion passes with 98 actors.

The release surface verifier stages its starting tile and facing, applies two frames of directional input, releases the controller, and measures the settled field. It records SaveBlock and live object coordinates, the follower object, elevation, facing, avatar mode, and the camera tracker sprite and scrolling registers. Interactions such as Surf, Rock Climb, Defog, Cut, Strength activation, switches and boats use the native A-button scripts and their confirmation menus. Fixtures that preseed story prerequisites are identified in the verifiers. Warm and cold seam cases also check the connected metatile immediately across the border.

The FLASH1M receipt stores the original 131,072-byte native battery file and a resave. Each Continue uses a separate mGBA process. Decoding validates the 14 active section checksums and the HZSV CRC independently of the emulator’s loaded state. Receipts capture the first visible field before directional input and track party identity, PC storage, live map words, global qualifications and current puzzle variables. Historical initial saves are produced in the matching source cartridge or taken from the retained native battery archive. In the chosen-and-undelivered case, the source emulator stages the interrupted choice bit because ordinary starter dialogue completes delivery in one transaction.

The Platinum reference set is eight original 256×192 top-screen frames captured with physical inputs in melonDS 1.1 under Xvfb. The emulator opened a read-only copy of the pinned cartridge. The frames include the Twinleaf player house floors and frontage, the north lane, the rival house frontage and floors, and the Route 201 entrance. The rival bedroom frame includes its opening dialogue. The camera anchors record visible landmarks, the donor camera presets and the exact screen crop. The rest of the world and campaign use pinned donor data and native GBA checks. Paired reference sheet (`$EVIDENCE_DIR/m44c-captures/platinum-comparisons-3x.png`) · Frame and ROM hashes (`$EVIDENCE_DIR/m44c-captures/platinum/frame-index.json`)

## M4.4c release receipts

The linked ROM uses **20,597,820 B** of the 30 MiB budget. The cartridge image is padded to **33,554,432 B**. EWRAM uses **223,770 B** and IWRAM uses **28,308 B**. SaveBlock1 remains **14,144 B**, with **1,728 B** of free space after the **1,024 B** HZSV v3 record. The linked audit reads all **27** Sinnoh art banks from the ELF and ROM. The largest uses **88** of its 512 metatile slots. Both clean M4 builds produced byte-identical ROM and ELF files. Build A receipt (`$EVIDENCE_DIR/m44c-qualification/m4-a/artifacts/gba/builds/62d5a20015e748c2a40df9c9dc029b3d/receipt.json`) · Build B receipt (`$EVIDENCE_DIR/m44c-qualification/m4-b/artifacts/gba/builds/ccd2e54b0efb467ab63a7a6b6fa6b3de/receipt.json`)

| Release fingerprint | SHA-256 |
| --- | --- |
| ROM | `4c0213b274d0c27a4b97c3a8442e8dfd41e35700425482c23b236e282ad0a092` |
| ELF | `2423258c73b5319dd4f14977b4467094207ef6386549c202e81ad4911a89c948` |
| Platinum DS cartridge (`POKEMON PL`, `CPUE`) | `67de86a1bc8e7eb6479dbbbd6e8f5edfc2fa160576a38e40e06d2180ed63b110` |

The mainland suite passed **1,771** checks, including **849** linked warp landings and live entry on all **355** maps. It contains **37** two-Continue save pairs across all 30 Center floors, five selected elevator floors and both Lake Valor states. The comparable Valor frames start at native tile `(32,33)` in each version. The terrain suite passed **50** checks. The seam suite passed **128** records, covering 16 directed lanes warm and through two independent Continues per lane. Mainland (`$EVIDENCE_DIR/m44c-captures/mainland/verification.json`) · Terrain (`$EVIDENCE_DIR/m44c-captures/terrain/fidelity-terrain.json`) · Seam checks (`$EVIDENCE_DIR/m44c-captures/seams/fidelity-seams.json`) · Seam contact sheet (`$EVIDENCE_DIR/m44c-captures/seam-review.png`)

All **eight** animation cases passed. Canalave water and shore, Floaroma flowers, and the League waterfall each record 256 callback ticks plus the wrap frame, every scheduled animation DMA write, BG and palette hashes, and an invariant screen region. Route 217 and Snowpoint each trace all 16 snowflake sprites across a 65,536-tick period. The snow verifier records hardware palette values as they change and checks them against the native fade buffer. Each of Volkner's three rooms completes phases `0 → 1 → 2 → 3 → 0`, comparing the terrain tilemap and recording the UI layer separately. Animation cycles (`$EVIDENCE_DIR/m44c-captures/animation/fidelity-animation.json`)

The campaign passed **226** checks across Johto and Kanto home careers. Both paths test the local Distortion waterfall before Waterfall acquisition, all three boulder deliveries, the B6F pits, Giratina's loss, capture, defeat and flee, and the full storage refusal. The League saves include a current Elite Four run, Cynthia's real blackout, and the native Hall of Fame save. Each Hall save retained the Sinnoh, Hoenn and Red qualifications after both Continues. The verifier initializes the existing Hoenn and Red bits as sentinels. Battles use the labelled combat fixture and the native opponents, field scripts and result callbacks. Johto-home campaign (`$EVIDENCE_DIR/m44c-captures/story/johto-home/story-verification.json`) · Kanto-home campaign (`$EVIDENCE_DIR/m44c-captures/story/kanto-home/story-verification.json`)

The ferry and cross-region suite passed **eight** checks, including **seven** two-Continue save pairs. The Canalave discovery and ferry records preserve the active `0x5256` Harbor across travel to Johto and back. The unchanged Hoenn control retains an altered Fallarbor viewport tile. The Route 36, Seafoam and retired Pallet controls retain their expected live geometry and movements. Ferry and regional controls (`$EVIDENCE_DIR/m44c-captures/battery/fidelity-battery.json`)

The Gym and Barry suite passed **113** checks, including the native puzzles for each badge, the 13 legacy room recovery pairs, the snow pad Continue, and the saved room state for all eight Gym leaders. Candice's load callback rebuilds the puzzle word from the durable snowball receipts. The verifier checks `0x8601` after the first snowball and `0x8603` after both. The separate D022 suite passed **ten** pickup and persistence checks. Gym and Barry (`$EVIDENCE_DIR/m44c-captures/gyms/gyms-verification.json`) · D022 (`$EVIDENCE_DIR/m44c-captures/d022/d022-verification.json`)

Two native Continues passed for the archived M4.4a Eterna Gym position `(9,10)` and the two Sandgem Center floors. The Eterna fixture uses the retained FLASH1M archive. The Sandgem fixtures use new native Saves written by the pinned M4.4a ROM. M4.4a saves and Continues (`$EVIDENCE_DIR/m44c-captures/archives-m44a/verification.json`)

The remaining **57** historical cases passed two Continues each. M3, M4.1 and M4.2 contributed 14 saves apiece. M4.3c contributed 15, including the Fallarbor viewport control. Both home careers cover the Route 219 pier and Surf states and the Twinleaf guest house. The old discovered pier keeps stable ID `0x04000002`. Canalave's `0x04015256` stays undiscovered during the historical upgrades. The replay verifies the relocated on-foot player and follower at `(12,14)`, the preserved Surf position, the repaired cached warp, and native emergency return. Historical FLASH1M matrix (`$EVIDENCE_DIR/m44c-captures/archives/verification.json`) · Route 219 before and after (`$EVIDENCE_DIR/m44c-captures/archives/route219-contact-sheet.png`)

The same M4 cartridge passed **251** Kanto, **16** Johto and **four** Hoenn regression checks. Kanto (`$EVIDENCE_DIR/m44c-captures/kanto/verification.json`) · Johto (`$EVIDENCE_DIR/m44c-qualification/johto.log`) · Hoenn (`$EVIDENCE_DIR/m44c-qualification/hoenn.log`)

All **11** ordered patches applied to the pinned engine checkout. The native mGBA suites passed **145 Horizon** and **eight HZSV** tests with zero failures. Fresh M2a, M2b and M3 builds reproduced their pinned ROM SHA-256 values. The M4.1 source build matched its published hash and supplied the historical saves. All four donor worktrees match their lockfile commits and have clean status. Patch check (`$EVIDENCE_DIR/m44c-qualification/patches.log`) · Native suites (`$EVIDENCE_DIR/m44c-qualification/native.log`) · Build and donor integrity (`$EVIDENCE_DIR/m44c-captures/build-integrity.json`) · Actor reachability inventory (`$EVIDENCE_DIR/m44c-captures/actor-reachability.json`) · Surplus field obstacle templates (`$EVIDENCE_DIR/m44c-captures/deferred-field-obstacles.json`)

The final `make check` passed all **149** tests, including the Canalave Library 2F partition regression. Full host entrypoint (`$EVIDENCE_DIR/m44c-qualification/make-check-final.log`)

Temporary frozen build trees were removed after hashing and replay. The full M4 pair and the frozen build receipts remain available. Root free space after pruning was **35.71 GiB**. Frozen build receipts (`$EVIDENCE_DIR/m44c-captures/frozen-receipts`) · Sequential qualification log (`$EVIDENCE_DIR/m44c-qualification/status.log`)

I inspected all four contact sheets and the 18-frame blind batch. The world sheet uses landmark camera anchors in the candidate ROM and native route frames for the solar elevations. The campaign sheet includes the two Lake Valor states at the same camera tile. The blind images contain only the frame pixels, with captions and source names in a separate key. World showcase (`$EVIDENCE_DIR/m44c-captures/sinnoh-world-showcase-3x.png`) · Campaign showcase (`$EVIDENCE_DIR/m44c-captures/sinnoh-campaign-showcase-3x.png`) · Blind batch (`$EVIDENCE_DIR/m44c-captures/blind-batch`) · Blind key (`$EVIDENCE_DIR/m44c-captures/blind-key.json`) · Visual file hashes (`$EVIDENCE_DIR/m44c-captures/visual-files.json`)

Qualification manifest (`$EVIDENCE_DIR/m44c-captures/qualification.json`)

## M4.4c fix pass

The qualified source commit is `e21e5b265c2c292a5bba8654dd17cbde5cd0865f`. Two clean M4 builds from that commit produced byte-identical ROM and ELF files. The receipts match the committed converter, overlay, patch and build-runner inputs. The linker map reports embed different GCC temporary LTO filenames.

| Release fingerprint | SHA-256 |
| --- | --- |
| ROM | `d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1` |
| ELF | `a6059c230ef6bf5f2f17176918d8ddbc372d586f7e2edc1bcd88b3e5dc63dec6` |

The linked ROM uses **20,597,820 B** of the 30 MiB budget. The padded image is **33,554,432 B**. EWRAM uses **223,770 B** and IWRAM uses **28,308 B**. SaveBlock1 uses **14,144 B**, with **1,728 B** of headroom after the **1,024 B** HZSV v3 record. The linked scan verified all **27** Sinnoh art banks. The largest uses **88** of 512 metatile slots. Peak tile and palette use remained within the native bank limits.

| Gate | Result |
| --- | --- |
| Public Markdown check with empty `/tmp` | Passed. The guard rejects private path links even if the target exists. |
| Full `make check` and ordered patches | 151 tests passed, 11/11 patches applied |
| Native mGBA | Horizon 145/145 and HZSV 8/8, zero failures |
| Frozen ROM baselines | Fresh M2a, M2b and M3 builds reproduced all three SHA-256 pins |
| Sinnoh mainland | 1,810 checks, including 39 Rock Climb runs audited on the linked layouts |
| Sinnoh terrain, seams, animation and ferry controls | 54, 128, 8 and 8 checks |
| Sinnoh campaign, Gyms and D022 | 226, 113 and 10 checks |
| Historical FLASH1M | 60 fixtures passed two independent cold Continues each |
| Kanto, Johto and Hoenn | 251, 16 and 4 checks |

The geometry audit covers 134 source Rock Climb cells across the 355-map inventory and checks both landings on every run. The Route 216 mGBA trial exited the house, walked 22 steps to `(35,17)`, reached `(35,9)` with native Rock Climb, took a D-pad step to `(35,8)`, then returned and descended to `(35,17)`.

The historical tests replayed the 14 archived M4.1 source batteries on the new ROM. The other cases used pinned source bundles and the archived M4.4a Eterna fixture.

Build A receipt (`$EVIDENCE_DIR/m44c-fix-qualification/m4-a/artifacts/gba/builds/06fd14e820d444bca026ae6c5cebe4cc/receipt.json`) · Build B receipt (`$EVIDENCE_DIR/m44c-fix-qualification/m4-b/artifacts/gba/builds/2570ad63cd5043c3b368c4cc33284b03/receipt.json`) · Integrity (`$EVIDENCE_DIR/m44c-fix-qualification/build-integrity.json`) · Sequential log (`$EVIDENCE_DIR/m44c-fix-qualification/status.log`) · Physical Route 216 and terrain (`$EVIDENCE_DIR/m44c-fix-qualification/captures/terrain/fidelity-terrain.json`) · Linked mainland (`$EVIDENCE_DIR/m44c-fix-qualification/captures/mainland/verification.json`)

All four donor checkouts were clean at their locked commits before and after the runs. The Platinum cartridge SHA-256 remained `67de86a1bc8e7eb6479dbbbd6e8f5edfc2fa160576a38e40e06d2180ed63b110`. Free root space after pruning temporary build trees was **35.24 GiB**. The clean M4 pair and the frozen-profile receipts are retained.
