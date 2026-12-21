# M4 Kanto runtime evidence

## M4.3c release qualification

The station, harbor gate and Radio lobby use the standard solid black border
below their exit mats. An archived M3 Pallet Continue exposed a separate
migration bug. The camera focused on `(6, 15)` while the player ObjectEvent
still occupied the retired pier at water elevation. The reload now aligns
the player and follower ObjectEvents with the shoreline when their saved
coordinates are stale. The verifier compares camera and player coordinates,
the live viewport, and immediate controller movement on the migrated save.

| Candidate artifact | SHA-256 |
| --- | --- |
| ROM | `c3c7e396139f32e86b47a1da1333555bd63df3d87265a8bd90631f0915412fa9` |
| ELF | `e11e95d7fdc57452a4f4f2b0d8117f22cb40fd3c0e50d486b231729f6a9b3037` |

| Budget | Measured |
| --- | --- |
| Linked ROM | 18,954,668 B, with 12,502,612 B below 30 MiB |
| Padded ROM | 33,554,432 B |
| SaveBlock1 | 14,144 B, with 1,728 B of headroom |
| HZSV | Version 3, 1,024 B at SaveBlock1 offset `0x3340`, four 1,024-bit trainer banks |
| EWRAM / IWRAM | 223,774 B / 28,292 B |
| Linked map and tileset audit | 880 map headers reference 286 banks. 213 emitted banks are active, including 71 Kanto banks. |
| Kanto primary banks | 27 banks, peaking at 512 allocated tiles, 376 metatiles, 6 palettes and 84 animation slots |
| Kanto secondary banks | 44 banks, peaking at 472 allocated tiles, 363 metatiles, 7 palettes and 8 animation slots |

| Qualification gate | Result |
| --- | --- |
| Host `make check` and patch applicability | 122 tests passed, all 11 ordered patches applied |
| Native mGBA, four workers | 118 Horizon tests and 7 HZSV tests passed |
| Clean M4 builds | Independent ROM and ELF files match byte for byte |
| Frozen profiles | Fresh M2a, M2b and M3 builds match all three pinned ROM hashes |
| Release mGBA | 251 Kanto checks passed across the full run and directional follow-ups. All 16 Johto and 4 Hoenn cases passed. |
| Locked checkouts | All four donors match their pins and have clean working trees before and after qualification |

The two clean M4 bundles, compiler and input manifests, native and release
logs, and linked-bank audit are under `$EVIDENCE_DIR/m43c-qualification/`.
The build used Arm GNU Toolchain 13.2.1 and the release verifiers used libmGBA
0.10.2. Reproduce the full Kanto run with the candidate and frozen M4.3b
receipt directories.

```sh
python3 tools/gba_m4_kanto_verify.py --bundle <M4.3c-bundle> --baseline <M4.3b-bundle> --out "$EVIDENCE_DIR/m43c-captures"
```

The release verifier records a two-frame directional press with no input
during settling. Each measured press records map, coordinates, facing,
elevation and avatar mode before and after the action. The checks cover
all three linked one-way ledge directions and their reverse blocks, the Aqua ramp and hull, Surf embark by
the native A interaction and directional disembark, Cut and Rock Smash
before and after authorization, Seafoam Strength and Waterfall, the Route 17
slope on foot and on a bike, Rocket spin paths and both teleport-pad families.
The Cut tree is traversed from its north and east approaches. The Rock Smash
rock is traversed from its east and west approaches. Rocket B1F and B4F
have no spinning tiles. B2F and B3F have 42 and 16 respectively, with
all four push directions exercised on both floors. The linked surface inventory
groups native behaviors by collision and elevation across 201 maps and
counts no Kanto ice tiles. The Johto suite covers the Mahogany slide and stop.

The 11 Center families check the compiled `CableClub_OnResume` hook,
nurse healing, native Start-menu Save, cold Continue, immediate movement,
whiteout recovery and reciprocal stairs. The separate campaign run exercises
an actual lost battle and blackout.

| Animation scene | Callback cycle in ticks |
| --- | ---: |
| Pallet water and shoreline, Viridian flowers, Seafoam waterfall | 640 each |
| Celadon fountain | 60 |
| Silph fountain | 40 |
| Vermilion Gym door | 4 |
| Celadon Gym flowers | 64 |

The per-tick trace records the animated pixels, the designated DMA destination
in BG VRAM, hardware BG palette RAM and a nearby static control. Each imported
callback transfers tile graphics. The hardware BG palette stays stable in
these scenes. The trace closes at the initial counter and hashes. Eight
connected-map seams are crossed in both directions with live input before
Save and after cold Continue, including the Pallet–Route 21 water seam.
The connected metatile word is checked under both map headers.

The geometry verifier joins the declared lobby, ship, volcanic and portal
roles to the final packed collision and elevation. The host negative
fixtures open a solid wall and block a passable door, and both are rejected.

The FLASH1M matrix uses the native Save menu. The verifier archives the raw
128 KiB flash dump and checks the HZSV CRC in the active sector set. It captures
the first fully visible field with no movement after Continue and retains
the re-Save and second Continue receipts.

| Save family | Checked state |
| --- | --- |
| M3 and M4.2 Pallet, Kanto home and Johto guest | Valid shoreline spawn, cleared saved viewport, preserved party and receipts, and no new harbor discovery from the retired `0x02000002` receipt. The two guest careers exercise the emergency return. |
| Candidate Centers and Route 11 | Center recovery and movement. Snorlax remains solid after loss or flight and clears the Diglett’s Cave entrance after a win or capture. |
| Candidate Seafoam and Aqua | B1F receiving boulder, the B4F calm layout and both receiving boulders, and boarding through the gangway with a reload in the passenger corridor. |
| M4.3b campaign | Repaired Power Plant, the shared Indigo gatehouse, and a legacy Mt. Silver save relocated from above the cliff without Rock Climb. |
| M4.3b Hoenn and Sinnoh controls | Fallarbor and Sandgem restore a deliberately altered viewport metatile. Their first fields and controller results match M4.3b. |

| Archived Pallet fixture | FLASH1M SHA-256 |
| --- | --- |
| M3 Kanto home | `a196e6faa276a8e1d464b77e0fdef388d814d5658f24670ce40b2f68c9210853` |
| M4.2 Kanto home | `222bdb73dbcbfb809955e04a11b2efea4f8285301be922f3988dffc574a0be3c` |
| M3 Johto guest | `88457d6b25761ba5c274061e0dc0ea86465fdd1797db7bd3359581abc8df9e18` |
| M4.2 Johto guest | `3f4acb0efc08dc49cf4d32990f4a1f36ad168c930291195f59eceb9cf219d288` |

The capture directory is `$EVIDENCE_DIR/m43c-captures/`. The comparison index ties
each original and candidate native panel to its map, camera position and frame
hash. `review-1.png` through `review-5.png` show the 41 FireRed pairs.
The FireRed Tower 7F and old Cinnabar Gym are archived from the active graph.
`campaign-contact-sheet.png` records the release-only story checkpoints and
the three polished interiors. Its defeated Snorlax panel shows the first
settled field after the resolved save is continued. `seam-review.png`
shows the warm and cold seam frames. The 18 unlabeled native frames in `blind-batch/`
have a separate answer key in `blind-key.json`. Independent recognition
guesses remain a reviewer deliverable.

The HeartGold DS reference remains open. The staged HeartGold saves produced
black screens on Continue in both tested emulators. A normal-play 256×192
top-screen capture from Saffron Station and Vermilion Port is still required.
FireRed site frames and the existing Goldenrod station exterior supply
context for those changes.

## M4.3b campaign

The M4 converter emits `m4-kanto-campaign-registry.json` into the staging
tree and publishes the same registry under `conversion.m4_kanto.campaign` in
the build receipt. The registry lists the Kanto HZSV story bits, native
object flags, trainer IDs and regional slots. New HZSV campaign bits default
to zero on older records. An earlier Johto Radio victory remains authoritative
when an older save first resolves the Silph story. At Continue, the Pallet
migration redirects saved positions and warps from the retired pier and
preserves its historical receipt.

The first gym battles use global opponent IDs 881–888 and Kanto slots 1–8.
The eight rematches use slots 512–519. Field-action pickups use the
global action mask and a local handoff receipt, and key items use the existing
bag and campaign flags. After the Power Plant repair, Copycat exchanges a
Poké Doll from Celadon's fourth-floor shop for the Train Pass. The design
requires no additional SaveBlock1 fields.

The expanded host check passed 122 tests, including ordered patch
application. Fresh clean M2a, M2b, and M3 ROMs matched the frozen hashes
listed under M4.3a. The frozen M4.2 Johto-guest FLASH1M fixture has SHA-256
`3f4acb0efc08dc49cf4d32990f4a1f36ad168c930291195f59eceb9cf219d288`.
It carries the original Pallet receipt and returns the guest to the
already-reached Olivine Harbor with the Travel Pass and Kanto authorization
cleared. The earlier M3 guest fixture returns to New Bark Town with the same
flags cleared.

The release ROM uses 18,954,476 linked bytes, leaving 12,502,804 bytes below
the 30 MiB ceiling. SaveBlock1 remains 14,144 bytes with 1,728 bytes of
headroom. HZSV v3 remains 1,024 bytes with four 128-byte trainer banks.

| Gate | Result |
| --- | --- |
| Host check and ordered patches | 122 tests passed and 11 patches applied |
| Native mGBA | 118 Horizon and 7 HZSV tests passed |
| Release mGBA | 16 Johto, 4 Hoenn, and 122 Kanto checks passed |
| Frozen profiles | Fresh M2a, M2b, and M3 hashes matched their pins |
| M4 reproducibility | Both clean builds produced byte-identical ROM and ELF files |
| Donor checkouts | All four pinned commits and clean working trees verified |

| Artifact | SHA-256 |
| --- | --- |
| ROM | `b24d8208334268a6985e1c81da34bf4fb259faa914866e337c5495238eaf7f5d` |
| ELF | `b62295180dffc7895838cf5969a2f36cec28459484fb0c7543ac387f374513eb` |

The independent build bundles are under `$EVIDENCE_DIR/m43b-remediation-gates/final/m4-a/`
and `$EVIDENCE_DIR/m43b-remediation-gates/final/m4-b/`. The same parent directory holds
the qualification logs and the three frozen-profile build receipts. The
release verifiers used the ROM and ELF hashes listed above.

The release checks include both Rocket climax orders, a real Hideout blackout,
all eight Gym battles, and all five roster tiers. At the Indigo gatehouse,
both home careers can reach Victory Road with eight home badges. Each exit
toward an unentered region refuses passage until that region's ferry arrival.
The same careers pass through both regional exits after entering via the guest
prologues and enter Mt. Silver with sixteen badges and the League victory recorded.

The four Snorlax outcomes each use the native Save menu on Route 11 and cold
Continue in a fresh emulator. After fleeing or losing, Snorlax remains visible
and solid, and pressing A begins another encounter. After defeating or catching
Snorlax, it stays hidden and the player can walk directly into Diglett's Cave.

Mt. Silver's full-width cliff uses a native cave metatile and an appended
Rock Climb variant from the Victory Road graphics bank. The release probe
blocks walking and climbing with an empty global field-action mask. With
Rock Climb acquired and no party HM moves, the player climbs to Red, saves
the resulting qualification, and climbs back down after cold Continue.
The Power Plant repair also persists through that Continue. A legacy save
made above the new cliff without Rock Climb resumes at its foot, where the
player can leave for Route 28.

The Waterfall sailor stands at `(8, 18)` inside Seafoam Islands 1F
(`0x2353`). The verifier walks from the west Route 20 entrance before the
Waterfall pickup and checks a duplicate handoff with a full Bag. Freeing Bag
space allows the retry to grant one Rare Candy.

The machine-readable registry and release verification are at
`$EVIDENCE_DIR/m43b-captures/campaign-registry.json` and
`$EVIDENCE_DIR/m43b-captures/verification.json`. The inspected frames in that directory
are `Mt-Silver-RockClimb-3x.png`, `Mt-Silver-Red-3x.png`, and
`Seafoam-Waterfall-NPC-3x.png`. The reviewed contact sheet is
`$EVIDENCE_DIR/m43b-captures/visual-review/contact-sheet.png`.

## M4.3a remediation

The mainland audit restored the 14 Seafoam boulders and the Fuchsia Warden's
house boulder. The Seafoam probes cover unauthorized Right input from
`(21, 12)`, Strength activation through the native A-button script, and a
real push into the 1F hole. B1F receives the dropped boulder, which remains
visible after native Save and cold Continue. The two independent B3F drops
leave the B4F current running after the first and calm it after the second.

The release verifier reads all 22 Center layout pointers from the compiled map
table and walks the reciprocal stairs in each of the 11 pairs. It checks the
three upstairs attendants against the solid counter tiles and captures Lavender
2F. All three rebuilt lobbies use complete native metatile assemblies, with
both tiles of each exit mat exercised through controller input.

The archived guest fixture was saved on the frozen M3 ROM after a Johto-home
career traveled to Pallet and discovered its old pier. Its FLASH1M SHA-256 is
`88457d6b25761ba5c274061e0dc0ea86465fdd1797db7bd3359581abc8df9e18`.
Each cold Continue keeps the Pallet receipt `0x02000002` and leaves
Vermilion Harbor `0x02012304` undiscovered. Accepting the Pallet host's offer
returns the guest to New Bark Town at `(23, 13)` on both boots.

### Remediation qualification

| Gate | Result |
| --- | --- |
| `make check` | Exit 0, Markdown validation and all 121 host tests passed |
| Patch stack | 11 ordered patches applied to the pinned engine |
| Native mGBA | 111 Horizon and 7 HZSV cases passed |
| Clean M4 builds | Independently built ROM and ELF byte-identical |
| Fresh M2a, M2b, M3 | Reproduced all three pinned ROM hashes listed below |
| Release mGBA | 16 Johto, 4 Hoenn and 78 Kanto cases passed |
| Final lobby geometry | 450 cells checked against their art roles, collision and elevation |
| Comparison captures | 41 FireRed pairs regenerated at 1× and 3× |
| Pinned checkouts | All four at their locked revisions with clean working trees |

| M4 artifact | SHA-256 |
| --- | --- |
| ROM | `98476bb6f0fcf3e84bf0c06ac901d3b3a0919a7baf1ddaf8ad2be87756f1ca21` |
| ELF | `8c2f14386e3e8977b1be16a0d1c6829f88b14a9efd7e1853ab5c81cf2efe0720` |

Linked content is 18,779,244 B, which is 12,678,036 B below the 30 MiB limit.
SaveBlock1 uses 14,144 B with 1,728 B of headroom. HZSV v3 uses 1,024 B.
EWRAM and IWRAM use 223,774 B and 28,288 B respectively.

The two release bundles, gate logs and aggregate receipt are under
`$EVIDENCE_DIR/m43a-remediation/`. The release captures and `verification.json` are in
`$EVIDENCE_DIR/m43a-captures/`. The three rebuilt lobby captures, their `extra-review.png`
sheet, Lavender 2F and the Seafoam boulder captures were inspected from the
release ROM. The archived guest battery and its snapshot are under
`$EVIDENCE_DIR/horizon-m43a/pallet/m3-johto-guest/`. Use the verifier's
`--archive-guest-from` option with the pinned M3 bundle to generate the fixture.

## M4.3a runtime activation

The following measurements record the initial activation at `6acc8ea`.

The compiled M4 ROM activates all 187 approved mainland imports, five retained M3
source maps, the two Horizon house rooms, six shared border aliases, and the three
HGSS lobbies at `0x4F00`, `0x4F02`, `0x4F03`. All 44 source pairs pass strict
behavior translation and animation packing. The runtime graph contains 716 Kanto
warp entries; excluded destinations are sealed and archived indices stay NULL.

| Qualified artifact | SHA-256 |
| --- | --- |
| M4 ROM | `c22e9930964c62a13a031be79a42718026ad78d347a232a1b40767b57959c771` |
| M4 ELF | `6272c5d34613f7608cde82daccea76a21a0c82552ee22708f4918a97d1fe846f` |

| Budget | Measured |
| --- | --- |
| Linked ROM | **18,781,592 B**, **+665,596 B** versus 18,115,996 B; 12,675,688 B below 30 MiB |
| Padded cartridge image | 33,554,432 B (padding is excluded from the linked-content budget) |
| SaveBlock1 | 14,144 B; **1,728 B headroom** (minimum 512 B) |
| HZSV v3 | **1,024 B**, four 1,024-bit trainer banks |
| EWRAM / IWRAM | 223,774 B / 28,288 B |
| New Kanto banks | 27 primary + 44 secondary |
| All referenced banks | **107** (45 primary + 62 secondary) across **211** compiled Kanto/shared map headers; every bank audited |
| All referenced primary peaks | 512 tiles including animation reservations; 399 metatiles; 6 palettes |
| All referenced secondary peaks | 504 tiles including animation reservations; 363 metatiles; 7 palettes |

The newly emitted banks alone peak at 376 primary metatiles and 472 secondary
tiles. Reused border/League/HGSS banks account for the larger totals above.
The complete per-bank table is in [the map document](gba-m4-kanto-maps.md#activated-runtime-bank-ceilings),
with the ROM-pointer audit in `qualified-receipts/all-active-kanto-banks.json`.

Banks retain the native 512-slot serialized storage size. Used/reserved counts,
not file padding, determine the VRAM ceiling. Primary animation reservations peak
at 84 tiles, secondary at 8. Shared General data is identical across connected
outdoor pairs. Five native animation callbacks are linked, with generated-C
probes covering complete animation cycles.

| Verification | Result / receipt |
| --- | --- |
| `make check` | **121 passed**; 44/44 source pairs, art fidelity, negative geometry/hardware fixtures, graph containment, exact map table NULL holes and host policy contracts |
| `python3 tools/gba_build.py --check-patches` | **11 ordered patches applied** against the pinned engine |
| Native `Horizon` / `HZSV` | **111 / 7 passed**; tagged encounter consumer and compiled tables, every Center resume hook, all twelve Fly destinations and access gates, exact viewport allowlist, Pallet stairs and migration |
| Two clean `--profile m4` builds | ROM and ELF byte-identical; external staging/publication only |
| Existing release verifiers | **16 Johto + 4 Hoenn passed**, using the exact ROM SHA above |
| Kanto release verifier | **56 passed**; native Center healing, Save, cold Continue and whiteout in all 11 families; town/service/cave doors, reciprocal Saffron/Seafoam/Rock Tunnel/shared Indigo portals, elevator selection, five outdoor seams, ship/ledge/Surf/grass inputs and three animation ROI checks |
| Archived Pallet saves | Actual M3 and M4.2 saves pass first and second cold Continue, old pier landing `(6, 15)`, preserved career and no false Harbor discovery |
| Original FireRed comparisons | **41 unique comparison pairs**, each at 1× and 3×; every landmark pair visually inspected |
| Four `.local/` donors | Clean; no staging, build products or edits inside donor repositories |

Fresh clean legacy rebuilds reproduced all pinned ROM hashes:

| Profile | ROM SHA-256 |
| --- | --- |
| M2a | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` |
| M2b | `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc` |
| M3 | `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98` |

The new release verifier is `tools/gba_m4_kanto_verify.py`. It uses the release
ELF for symbol lookup and libmGBA 0.10.2 for actual engine execution. Fixtures
position and train the player, acquire Surf, or enter the engine whiteout callback;
they do not patch collision, map art, warp results, animation pixels or Continue.
Surf embarks through the actual A-button water interaction and native confirmation.
The hull and reverse ledge probes hold a continuous direction so merely turning
cannot satisfy a blocked-movement assertion. Grass uses a single continuous Right
input with a recorded RNG seed and waits for the native battle transition.

Water, flower and waterfall checks compare frames 48 apart, require differences
inside the declared animated ROI, and require an unchanged static control ROI.
Both frames and the rectangles are archived in the Kanto verification receipt.
Reciprocal cave tests use functional ladders rather than asserting that a falling
hole has a reverse hole. Wide native arrival indices use their functional aperture.

Legacy migration is scoped to the seven Pallet maps and marker 219 in the Kanto
HZSV flag bank. The old transfer `0x02000002` remains historical Pallet discovery;
Harbor uses `0x02012304`. Native tests retain guest-house emergency return until
actual Harbor discovery. Archived cold boots compare all HZSV bytes except the
migration marker and CRC, plus player name, party, species, badges and starters;
the second Continue must leave the migrated HZSV byte-identical. Fresh careers
initialize the marker, and unrelated legacy regions do not execute migration.

Archived save SHA-256 values are unchanged:

| Fixture | SHA-256 |
| --- | --- |
| M3 Pallet | `a196e6faa276a8e1d464b77e0fdef388d814d5658f24670ce40b2f68c9210853` |
| M4.2 Pallet | `222bdb73dbcbfb809955e04a11b2efea4f8285301be922f3988dffc574a0be3c` |

Temporary build trees and obsolete development bundles were removed after
receipts were archived. Disk free space is 51 GB; `$EVIDENCE_DIR/kanto-audit/` is intact.
Builds and logs are under `$EVIDENCE_DIR/m43a-activation/`; final clean bundles are under
`$EVIDENCE_DIR/m43a-activation/frozenwork/artifacts/gba/builds/`. The first clean bundle is
`e17c3fcf56344608b1635a3694677fab`; the second is
`8351ad3b86f64ac1b9a6edd48ce144d0`. Runner, converter, overlay and patch
fingerprints match. `reproducibility.json` records both receipts.
`native-qualified-final2.log`, `host-final.log`, `legacy.log`, `johto-dev.log` and
`hoenn-dev.log` retain their complete output. The latter verifiers ran the same
ROM bytes as the clean release. `kanto-qualified-final.log` records the final
Kanto run, with its machine-readable result at `$EVIDENCE_DIR/m43a-captures/verification.json`.
Build with `HORIZON_GBA_WORK_ROOT="$EVIDENCE_DIR/m43a-work" python3 tools/gba_build.py build --profile m4`
to keep every intermediate outside `.local/`.

Original frames remain in `$EVIDENCE_DIR/kanto-audit/original-captures/`. The comparison
sheets are `$EVIDENCE_DIR/m43a-captures/*-comparison-1x.png` and `*-comparison-3x.png`;
`review-1.png` through `review-5.png` index all 41 pairs.
`comparison-index.json` records the per-landmark visual review and both image
hashes; each 3× sheet was also checked against its exact nearest-neighbor 1×
source. Additional live captures show the fourth house/shoreline and all three
new lobbies. Towns, service counters,
Silph, caves, coastal art and ship assembly were reviewed for palette, layer,
clipping and assembly errors. Expected differences are native Emerald civilians
and followers, archived campaign actors, Pallet's expanded coast, volcanic
Cinnabar, and the HGSS Radio/Indigo/Victory Road replacements. The S.S. Aqua art
uses the original half-metatile pixel origin and separate passable deck cells.
Game Corner keeps the original room art with neutral interactions.

M4.3b still supplies Blaine's arena and Gym/Rocket/Power Plant/Snorlax/D023 campaign
progression. The train lobby is active; train service and its story gates are not
part of this foundation. No push to `origin/main` is authorized by this evidence.

---

## Historical trainer-slot prerequisite (`881102b`)

The M4 battle and rematch paths translate global opponent IDs to HZSV defeat slots. HZSV v3 retains its existing four 1,024-bit regional banks and its 1,024-byte record.

| Allocation | Global opponent IDs | Regional HZSV slots |
| --- | --- | --- |
| Existing opponents | 1–880 | Same numeric slots in existing non-Kanto regions, including Johto’s 865–880 |
| Kanto fixed identities | 881–1391 | Kanto 1–511 |
| Kanto authored battles and rematches | 1392–1903 | Kanto 512–1023 |
| Kanto slot 0 | Unassigned | Unused |

Kanto opponent IDs resolve only on Kanto maps. Rematch lookups use the rematch entry’s map region. Global IDs 1023 and 1024 map to Kanto slots 143 and 144. Partner IDs begin above the reserved range, and native system flags still start at `0x860`. Native trainer flag numbers can access the legacy banks through the existing flag API. Kanto scripts use the trainer commands, which translate the full opponent ID.

The opponent table still holds the existing 881 entries. Registering a new battle also requires its trainer data and the corresponding table count. The reserved IDs define the save mapping in advance.

Pallet’s layout and ferry service remain those of M4.2. Its viewport and discovery receipt retain their current interpretation. A later layout change needs actual old and new landing coordinates for a migration, and a new harbor should register its own stable transfer ID.

### Verification at the trainer-slot prerequisite

The linked M4 ROM uses 18,115,996 bytes. SaveBlock1 remains 14,144 bytes, with 1,728 bytes of headroom. Moving the partner ID range adds 319,176 bytes to the dense trainer slide table.

The existing Johto tileset budgets are unchanged. Peak allocated tile, metatile, and palette counts are 512 / 414 / 6 in primary banks and 504 / 204 / 7 in secondary banks. The primary tile count includes the General animation reservations.

| M4 artifact | SHA-256 |
| --- | --- |
| ROM | `8a41f24498a431108769250ba4636610c43378d86f7a319ff86220a70abe6f1d` |
| ELF | `91ca24b59b94d9a89a990628a1e20ef351a38a2961e5598e9cf6b29dc1923acc` |

| Check | Result |
| --- | --- |
| Host `make check` | 98 passed, including the full Kanto slot range and all other region banks |
| `gba_build.py --check-patches` | 10 patches applied against the pinned engine |
| Two clean M4 builds | ROM and ELF byte-identical |
| Clean M2a, M2b and M3 builds | Each ROM matched its pinned SHA-256 |
| Native mGBA tests | 102 Horizon and 7 HZSV passed, including the new defeat and rematch flash round-trip |
| Release mGBA verifiers | 16 Johto and 4 Hoenn passed |
| Archived M3 and M4.2 Pallet saves | Saved through the native menu at `0x2500`, tile `(10, 20)`. Candidate cold Continue preserved the position, badges, starters, Pallet discovery and all FLASH1M and HZSV bytes. |
| Pinned donor checkouts | All four clean after verification |

The retained M4 bundle, five build receipts, native test output, and Pallet save fixtures are under `$EVIDENCE_DIR/horizon-m43a/`. Staging directories and duplicate build artifacts were removed.

## Historical M4.3a packing prerequisite

The [Kanto ledger and static budgets](gba-m4-kanto-maps.md) and
[pinned adapter](../tools/ds_to_gba/frlg_adapter.py) now cover raw FireRed source
assets, including Silph's shared graphics. Whole assemblies using source palettes
≥ 6 move into secondary banks. All seven previously overflowing source families
pack within Emerald's 512/512-tile and 6/7-palette ceilings. The approved subset
uses 44 pairs; all 47 audit pairs are tested, including archived geometry.

Tests compare all eight references per used map/border metatile for colored pixels,
transparency, flips and layer order, and repeat packing for determinism. Approved
static peaks are 512 allocated / 393 occupied primary slots (including 60 General
animation reservations), 402 allocated/occupied secondary slots, 6/7 palettes,
and 260/359 primary/secondary metatiles.

School `0x2C0` is a genuine unloaded VRAM reference. Its four uses are completely
occluded lower-layer quadrants, so the adapter aliases their backing to existing
nonblank tile `0x2B0`. Tests reject a transparent cover and every other unresolved
reference. This resolves the static image deterministically without inventing or
blanking visible donor art. The detailed donor-load explanation is in the map ledger.

The M4 build performs this art-only preflight from an extracted pinned Git commit.
The preflight neutralizes behaviors and installs no runtime layouts or callbacks.
It therefore does not change linked ROM content. M2a/M2b/M3 never invoke it.
The final-geometry validator has negative fixtures for walkable wall, roof,
pedestal, glass, prop and ship-hull cells and blocked doors/gangways, with explicit
standing elevation for overhang/walk-behind art. The future importer must register
all stamps and run that validator after its final geometry edits.

Still required for M4.3a: behavior translation; immutable connected-map seam
prefixes; live primary/secondary animation callbacks; mainland map installation;
HGSS Cinnabar, Seafoam arena, Radio lobby, train and harbor adaptation; complete
reciprocal warp/connection/elevator closure; Center/Fly/heal/encounter wiring;
exact changed-map viewport allowlist and legacy Pallet migration; native and
release Kanto tests; original-vs-release-ROM comparison sheets and visual review.
No new Kanto release captures or playable-import sign-off are claimed here.

### Packing-prerequisite verification

All staging and artifacts for this prerequisite are outside `.local/`, under
`$RAM_WORK_DIR/m43a-adapter-*` and `$EVIDENCE_DIR/m43a-adapter/`. The build runner uses the same
production entry points with an external staging/publication root.

| Check | Result |
| --- | --- |
| Host `make check` | 110 passed; 12 new Kanto prerequisite tests |
| Final targeted adapter tests | 12 passed |
| `gba_build.py --check-patches` | 10 ordered patches applied against the pinned engine |
| Three clean M4 builds | ROM and ELF identical to each other and `881102b`; last two runner/converter/patch/overlay fingerprints identical |
| Linked ROM | 18,115,996 B; **0 B delta** from the trainer-slot baseline; below 30 MiB |
| SaveBlock1 / HZSV | 14,144 B / 1,024 B; 1,728 B SaveBlock1 headroom |
| Native Horizon / HZSV | 102 / 7 passed |
| Fresh M2a / M2b / M3 | All three exact pinned ROM SHA-256 values reproduced |
| Existing release verifiers | 16 Johto + 4 Hoenn passed |
| Kanto runtime/cold-Continue/migration verifier | Not implemented |
| Original-vs-M4.3a ROM comparison sheets | Not produced: mainland layouts are not installed |

ROM SHA-256 remains `8a41f24498a431108769250ba4636610c43378d86f7a319ff86220a70abe6f1d`.
ELF SHA-256 remains `91ca24b59b94d9a89a990628a1e20ef351a38a2961e5598e9cf6b29dc1923acc`.

All four private donor/base repositories remained spotless (`git status --short` empty).
Only the verified M4 bundle, six receipts, packing budgets, and logs were retained
under `$EVIDENCE_DIR/m43a-adapter/`; the prerequisite’s staging trees were removed.

## Historical translation prerequisite (`f94ddfa`)

The [compiler probe](gba-m4-kanto-maps.md#historical-behavior-and-animation-compiler-prerequisite-before-activation)
adds strict behavior translation, opt-in tagged encounter eligibility, and
source-faithful General and secondary animation callback generation. Seven host
tests exercise explicit numeric behavior oracles, metadata-sensitive metatile
deduplication, illegal/overlapping uploads, every packed static reference and
animated palette index, hardware ceilings, and execution of generated C for two
complete cycles with static VRAM controls.

The M4 build records the result under `m4_kanto_preflight.translation_probe`.
Its status is explicitly `compiler_probe_not_runtime_import`; both
`runtime_maps_installed` and `engine_encounter_consumer_installed` are false.
The probe reports the two cave-sand blockers without replacing them with
normal floor or claiming those banks passed. This stage does not change the
Pallet layout, viewport allowlist, discovery interpretation, or release content.

At the compiler-prerequisite commit, the M4.3a runtime import remained **incomplete**. No Kanto runtime
verifier, native map migration tests, archived-save migration proof, live Kanto
animation pixel diffs or original-vs-port capture sheets are supplied by this
probe. Existing foundation verifiers cannot substitute for those missing gates.

### Translation-probe verification

All staging and publication for this probe are outside `.local/`, under
`$RAM_WORK_DIR/m43a-runtime-probe-*` and `$EVIDENCE_DIR/m43a-runtime-probe/`.

| Check | Result |
| --- | --- |
| Final host `make check` | 117 passed |
| New compiler tests | 7 passed, including generated-C execution over two complete animation cycles |
| Patch applicability | 10 ordered patches applied against the pinned engine |
| Clean M4 builds | Three ROM/ELF pairs identical; last two have identical converter/runner/patch/overlay fingerprints |
| Linked ROM | 18,115,996 B; **0 B delta** from `d126170`; below 30 MiB |
| SaveBlock1 / HZSV | 14,144 B / 1,024 B; 1,728 B headroom |
| EWRAM / IWRAM | 223,770 B / 28,288 B |
| Clean M2a, M2b, M3 rebuilds | All three exact pinned ROM SHA-256 values reproduced |
| Existing release verifiers | 16 Johto + 4 Hoenn passed |
| Existing native Horizon / HZSV | 102 / 7 passed |
| M4.3a Kanto runtime, migration and release captures | Not implemented; no runtime qualification claimed |

ROM SHA-256 is `8a41f24498a431108769250ba4636610c43378d86f7a319ff86220a70abe6f1d`.
ELF SHA-256 is `91ca24b59b94d9a89a990628a1e20ef351a38a2961e5598e9cf6b29dc1923acc`.

The retained M4 bundle, six receipts, static/translation budgets, generated-C test
log, and verification logs are under `$EVIDENCE_DIR/m43a-runtime-probe/`. The original
`$EVIDENCE_DIR/kanto-audit/` material is untouched. No original-vs-port comparison sheets
exist for this probe, because the mainland maps remain uninstalled.

All four pinned donor/base repositories remained spotless after verification.
Staging trees and duplicate build artifacts were removed after archiving receipts.
