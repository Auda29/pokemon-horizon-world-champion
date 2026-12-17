# M4.4c Sinnoh mainland runtime

The M4-only Platinum pass runs after Johto and Kanto. It activates all 355 entries in the [frozen ledger](../tools/ds_to_gba/sinnoh_m4_ledger.json), using 354 locked Platinum headers and the authored Canalave Harbor. M2a, M2b and M3 do not run this pass or consume its new map binding header.

| Packed IDs | Active maps | Stable identities |
| --- | ---: | --- |
| `0x4D00–0x4D0D` | 14 | Original M3 identities, including Twinleaf entry `0x04000001` and historical Route 219 `0x04000002` |
| `0x5000–0x507E` | 127 | Individually frozen `0x0401xxxx` IDs |
| `0x5100–0x517E` | 127 | Individually frozen `0x0401xxxx` IDs |
| `0x5200–0x5256` | 87 | Includes nine Distortion stages and Harbor `0x04015256` |

Every packed ID resolves to Sinnoh and every stable identity resolves in both directions. Unused group `0x4D` indices and the positions after each frozen range remain unregistered.

## Geometry and native art

[The runtime converter](../tools/ds_to_gba/sinnoh_runtime_maps.py) retains Platinum matrix origins, source events and each warp's source index. The strict 87-behavior adapter rejects unknown values. The `80×84` Eterna Forest crop starts at `(10,7)` and uses 9,310 padded cells. It preserves all 1,607 source walkable cells and 34 event origins. Every final layout must satisfy `(width+15)*(height+14) <= 10,240`. The 128-tile routes retain their coordinates.

Overworld art uses native Emerald and FireRed tiles, roofs, walls, canopies and other assemblies. The converter records each façade's source layout and destination and rejects coverage of source walking cells outside its door. The converter checks exterior approaches on the final packed collision with active NPC occupancy. It retains the walking connections between doors and route seams after placing the actors. Generic actors that would close a route are deferred, including the Valor and Acuity Lakefront blockers. Pokémon League terraces use their separate Victory Road approaches. The Veilstone Department Store fits inside its own plot and leaves the street route to the Warehouse at `(29,15)` open.

The ten city and town exteriors use native building fronts, hedges and full tree canopies. The two Pokétch Co. entrances and Eterna's Galactic Building each have a visible frontage. The converter filters vertically overlapping generic exterior sprites and closes excluded town doors with native masonry. Snowpoint and Route 217 use pale exterior ground and native tree silhouettes with a frosted palette. Spear Pillar uses carved columns on symmetric solid plots. Iron Island uses native mine walls and cave mouths, and Route 219 uses complete shoreline canopies.

Static palette packing preserves the opaque pixels of the selected art, both layers and tile flips. The mainland uses seven secondary palettes. Animation uploads retain native General palette indices and all 60 reserved tile slots. Interior exit mats face into their rooms on arrival. South-facing mats accept Down to leave, while stairs and cave apertures trigger when stepped on. Blank Platinum padding outside the room is solid and renders as black. Sunyshore's lower streets and upper walkways retain separate elevations.

## Transport, services and exclusions

The compiler removes the 74 excluded-destination entries and remaps their surviving warp indices. Shared landings and asymmetric source returns retain their source provenance. The ledger accounts for 239 excluded headers with sealed outward matrix edges and entrances. The build evaluates the destination tile and Emerald's arrival step for every static route, story alternate and selectable elevator return. An arrival must reach playable floor and the matching return exit through that room. Hearthome's forward-only Gym doors loop through its entrance, and the Distortion World return to Mt. Coronet uses the summit. Sendoff Spring sets a Dig and Escape Rope landing in Spring Path.

The five elevators use allowed-floor tables, a persistent native return word at `0x40DB`, and a default landing for an uninitialized entry. Cancel preserves the entered floor. Vista Lighthouse serves both the deck and the Sunyshore ground floor.

Each of the eight shared coordinates emits a single native warp entry. The engine reads the Sinnoh HZSV flag on entry and selects the corresponding destination map and warp index. The portals use a step-on trigger that leaves the player at the selected landing.

| HZSV bit | Source | Default | Set |
| --- | --- | --- | --- |
| 217 | Verity Lakefront, two entrances | Lake Verity | Lake Verity Low Water |
| 218 | Valor Lakefront, two entrances, and Valor Cavern | Lake Valor | Lake Valor Drained |
| 219 | Acuity Lakefront, two entrances | Lake Acuity | Lake Acuity Low Water |
| 220 | Mt. Coronet 6F | Spear Pillar | Distorted Spear Pillar |

In the distorted summit state, the geography route runs from Distorted Spear Pillar through Distortion World 1F (`0x524D`), B1F–B7F and Giratina's Room. The linked floors use the paired surfaces derived from overlay 009. The native route uses level walking on the paired gravity edges. M4.4b owns the campaign that sets the crisis states, the Distortion puzzles and the encounters. Victory Road, the League exterior and both floors of the North Center require all eight Sinnoh badges. The League Fly landing enforces the same badge check.

Canalave City (`0x5013`) connects its waterfront to Harbor (`0x5256`, stable identity `0x04015256`). Entering the harbor after the guest prologue discovers the regional terminal. The native ship hull is solid, and the gangway connects to the quay. The local boat leaves from the city waterfront at `(10,47)` and returns to the same tile. Both directions work before harbor discovery and require no Travel Pass or Strength. Cold Continue refreshes the city and harbor attendants from their current map headers.

There are 15 native Fly destinations at flags `0x4D3–0x4E1` with serialized byte-sized heal indices. All 15 Centers use the same native 1F and 2F layouts, reciprocal escalators, nurse, PC, respawn and `CableClub_OnResume` hooks. The upstairs attendants stand behind functional counters. The 107 positive-rate wild headers provide timed land, Surf and three native rod tables, bounded to National Dex 493. Explicit encounter attributes preserve the terrain's encounter type.


## Campaign actor reachability

The converter floods walking components from the public Fly landings and Canalave’s regional ferry arrival. A warp, stair, selectable elevator return or story portal can lead to another component only after the flood reaches its departure approach. The city-to-Iron Island boat uses the attendant’s reachable interaction tiles. Outdoor connections link the two actual edge cells. Dynamic Gym configurations use their own floor components. Fixed actors remain collision obstacles, and the graph includes directed ledge jumps and authorized field actions.

Canalave Library’s street door leads to 1F, and 1F must reach the lower landing on 2F. Only then can a successful crossing of 2F open access to 3F. The host test makes `(8,6)`, `(8,7)`, `(8,8)`, `(8,10)` and `(8,11)` solid on 2F. The stairs retain both local approaches. The world audit reports Library, Barry and the assistant as unreachable on 3F. The unchanged library passes in the full 355-map conversion.

Ledge cells carry native collision so the D-pad can jump in the authored direction and cannot walk back up the face. Iron Island's upper exterior is a cave exit. The audit reaches it through B3F. Waterfall tiles support native Surf descent, and the field script controls northward ascent. The converter recognizes Platinum’s Rock Smash and Strength object graphics and binds the existing native scripts. A map records any surplus obstacles in its build receipt when it exhausts the 16 unique temporary obstacle flags.

Scenery placement reserves every source Rock Climb face and both landings. The build traces all 39 runs in both directions and checks that every landing has a free on-foot step with actors present. Route 213's north landing is inside the connected Valor Lakefront layout. Mt. Coronet's north exterior provides a two-tile shelf for the lower dismount. Walking paths around the Acuity Lakefront and Route 213 cliffs keep the lake entrance and northeast house accessible before Rock Climb. The release probe walks from the Route 216 house to `(35,17)`, climbs seven tiles to `(35,9)`, takes a D-pad step on the upper trail and climbs back down.

The three maps with surplus templates are Ravaged Path (11), Victory Road 2F (7), and Mt. Coronet B1F (2). The build receipt retains each deferred template’s position and graphics identifier.

## Legacy cold Continue

The Route 219 pier and sailor remain retired in M4; the original M3 profile retains them. An unmarked on-foot legacy pier save resumes at `(12,14)` facing north. Obsolete warp destinations are repaired before player and follower spawn; legitimate Surf positions keep their avatar mode and coordinates. Sinnoh HZSV bit 216 records the shoreline migration.

The fourteen legacy Sinnoh maps at `0x4D00–0x4D0D` rebuild the old saved metatile viewport. Sandgem Center (`0x4D0B` and `0x4D0C`) uses the saved layout ID to detect both former rooms. Cold Continue relocates the player and follower to the new 1F nurse aisle or 2F public floor and refreshes the service actors. The legacy Sandgem heal coordinates migrate to the 1F aisle under the original heal ID. Subsequent Continues preserve the saved position. Packed map IDs and the Twinleaf emergency return retain their original identities.

[Release measurements and verification receipts](gba-m4-sinnoh-evidence.md)

## D022 field-action pickups

Each pickup has a local receipt independent of global acquisition and regional field authorization. Coordinates are final native actor tiles.

| Receipt | Action | Map | Actor tile |
| --- | --- | --- | --- |
| 184 | Rock Smash | Oreburgh Gate 1F `0x5143` | `(7,20)` |
| 185 | Cut | Eterna street `0x502D` | `(23,11)` |
| 186 | Defog | Solaceon Ruins room 7 `0x513A` | `(6,7)` |
| 187 | Fly | Veilstone Warehouse public entrance `0x506A` | `(13,8)` |
| 188 | Surf | Celestic Ruins elder `0x523F` | `(10,3)` |
| 189 | Strength | Iron Island exterior `0x5149` | `(20,10)` |
| 190 | Rock Climb | Route 217, west-house dropped guide `0x5217` | `(8,49)` |
| 191 | Waterfall | Sunyshore beach `0x5070` | `(25,5)` |

Riley's source anchor `(21,10)` is shifted left one tile to preserve the cave's southward arrival step. The Route 217 house Hiker at `(4,5)` reads receipt 190. Continue refreshes the new giver templates and derives item-ball visibility from the local receipts. No new save fields or persistent puzzle words are used by these transactions.
