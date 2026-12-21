# M15 regional ground items and Itemfinder

The M5 cartridge adds 492 visible and 386 hidden pickups across Kanto,
Johto and Sinnoh. The 112 original Hoenn hidden events bring the linked
hidden total to 498. The [M14 actors](gba-m14-donor-parity-evidence.md),
story rewards, field actions and M12 obstacles keep their existing IDs.

## Sources and census

The build reads private Git archives at the pinned commits below. Each
manifest binds a source map, event kind and one-based source index to a
permanent flag. The index is taken before filtering. The converter applies
the M14 crops and assigns each shared source event once. Map data, item
lists, scripts and generated events stay in private staging.

| Milestone | Archive | Commit | Source maps | Raw visible | Raw hidden | Visible | Hidden | Included TMs |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M15.1 | FireRed | `ce6406d8c2eaf46d543c8a2606de0c3cb1951982` | 192 | 92 | 111 | 77 | 99 | 12 |
| M15.2 | HnS | `167aa6d537b109bb229c231ddce4616974c4da71` | 175 | 177 | 68 | 150 | 66 | 6 |
| M15.3 | Morti | `762efac5eda195c59af3962cb39043c899720dc3` | 374 | 330 | 222 | 265 | 221 | 21 |
| Total | | | 741 | 599 | 401 | 492 | 386 | 39 |

| Identity manifest | SHA-256 |
| --- | --- |
| [Kanto](../tools/ds_to_gba/kanto_m15_items.json) | `d933700204b5606894d9c3325cca9a1db338fab21fb18cae52c9e0202ef3567c` |
| [Johto](../tools/ds_to_gba/johto_m15_items.json) | `21a1be10d2e6b380599dec3247059d215ed08194b17eae193c2df124b07011db` |
| [Sinnoh](../tools/ds_to_gba/sinnoh_m15_items.json) | `25a0a7b0225ae5f218855820f1424a5a7c4fb550d0cd72809b547ebe57beec61` |

### M15.1 · Kanto

Eleven special or key events, four Gym machines and twelve coin events
stay out. The [nine overrides](../tools/ds_to_gba/kanto_items_m5.py)
cover four Rocket Hideout positions, Silph 4F, two Seafoam floors,
Viridian Gym and Route 20. The Fuchsia warden's treasure requires a
Strength push. The two road treasures and the Gym treasure use adjacent
inspection and respect the story locks in both the field and the scanner.

### M15.2 · Johto

The filter excludes seven special events including the three starters,
one existing gift, five later-generation balls, five unsupported visible
machines and nine Gym machines. One hidden event each falls outside the
generation and machine policies. The [four overrides](../tools/ds_to_gba/johto_items_m5.py)
keep the Burned Tower boulder lane open, restore access below the sealed
Route 28 ledge and preserve the Goldenrod tunnel binding.

### M15.3 · Sinnoh

The converter omits five special visible events, one hidden special event,
19 unsupported machines, 27 Gym rewards and 14 duplicate machines. Each
of the 21 supported non-Gym moves appears once. Field-action grants and
the Adamant, Lustrous and Griseous Orbs retain their story logic. The
hidden events use adjacent inspection with `underfoot=false`. One event
awards three units. The other 220 award one each.

The [Sinnoh overrides](../tools/ds_to_gba/sinnoh_items_m5.py) move 61
visible and 23 hidden positions. The placement check runs after all
M10.2 fixtures have been written. It compares directed paths from each
entrance with and without the new balls and checks inspection tiles
against actors, patrols, warps, triggers, fixtures and Rock Climb courses.
The visible conflicts include 19 retained residents, four story actors,
four solid tiles, two Victory Road climb intersections and three lost
paths or interactions. The remaining 17 visible moves cover 14 direct
approach changes, two Iron Island elevation conflicts and one native
temple position. Seven other visible events have explicit elevation
corrections. Hidden overrides also cover a Route 210 climb and bridge
transitions where the player's elevation can change.

Of 14 Strength conflicts, 12 use an explicit placement override and two
retain the released positions in the Stark Mountain rooms. The 12
include the original Snowpoint Temple B4F position. These three
previously occupied cells stay outside the new push reservations. They retain the same local
IDs and positions. On Route 211 East the upper shelf is outside the
actual push path. With a boulder at (15,1) the player cannot reach
(16,1) to push west. The second ball is clear of the lane at (21,8).

## Save compatibility

| Region | Old slots | Reused flags | Other retained | Inert slots | Appended balls | Virtual range | New pickup bits |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Kanto | 45 | 5 | 0 | 40 | 72 | `0x1000–0x10FF` | 171 |
| Johto | 100 | 54 | 0 | 46 | 96 | `0x1100–0x123F` | 162 |
| Sinnoh | 66 | 25 | 3 | 38 | 240 | `0x1240–0x14BF` | 461 |
| Total | 211 | 84 | 3 | 124 | 408 | | 794 |

The 1,216-bit item bank occupies 152 bytes in HZSV v3. The global receipt
at `0x10FF` has no map owner. All 878 imported events have distinct flags.
Hoenn retains `0x1F4–0x263` and the hidden-event digest
`985e23b5cead84c9433a5bc29a06f99f0bc8a4eaf0524d9db5a3e09d5f40255b`.

Johto reuses five exact matches, 40 same-position replacements,
eight moved rewards and the tunnel slot. Sinnoh starts with 50 M8.5,
five M9.4a and eleven M9.4b slots. Fourteen M8.5 rewards and two native
Snowpoint Temple rewards match on the same map. The three Turnback
treasures keep their native bindings outside the 486 imports. Nine
Battle Zone slots change rewards in place, including Route 224 at
`0x3025`. The two retired Battle Zone flags are `0x3028` and `0x302F`.

Retired objects retain their flags and local IDs at (−128,−128) with a
null script. Continue repairs changed templates by map and local ID.
A ball under the player waits for the player to step off. A follower
on a new ball gives up its tile. A reused flag already set in FLASH
suppresses the replacement reward.

## Itemfinder

| Region | Handoff | Longest new line |
| --- | --- | ---: |
| Hoenn | Route 110, both rival branches | Existing text |
| Kanto | Route 11 east entrance 2F, local ID 2 | 199 px |
| Johto | Ecruteak Center 2F, local ID 4 | 183 px |
| Sinnoh | Route 207, appended local ID 13 at (10,24) | 198 px |

All four handoffs check the shared receipt, Bag and PC. Successful
delivery sets the receipt. A full Bag permits a retry. The three aides
share the give and explanation scripts. The six entrances from Oreburgh
reach the inspection tile (10,25). The scanner checks all four facing
directions, including the Route 31 to Route 30 connection.

## Linked budgets and camera transitions

The 1,331 map identities and 3,807 warp records retain their destinations
and indices. The M15.3 topology digest, including flag ownership, is
`0a45abd04bfc8c6e243db0faef71a3df0c33bb8663102d3227e5bb3261ef5b6d`.
The native null-template digest remains
`5766500dfdbb3b8b757cca6e49d40319a3d81dd5dfa86b307bf826402ef3b7ad`.
M10.2 checks the native variable casts separately from the fixed-palette
budget. It verifies all 700 fixtures across Kanto (240), Johto (162),
Sinnoh (296) and Hoenn (2), and checks 783 native null templates.
M14 includes the player, follower, patrol extents and temporary
story casts in its 20×17 viewport check.

| Region | Maps audited | Peak templates | Peak objects | Peak OBJ palettes |
| --- | ---: | ---: | ---: | ---: |
| Kanto | 198 | 27 | 14 | 11 |
| Johto | 197 | 17 | 12 | 12 |
| Sinnoh | 411 | 31 | 16 | 14 |
| Limit | | 64 | 16 | 14 |

Each mGBA walk takes six steps out and six back. At each stop the verifier
checks the expected local IDs, active sprite slots, graphics, follower and
OAM palette indices. The return must restore the starting cast. The live
palette count includes the six reserved slots. The static column covers
other camera positions and story phases as well.

| Map | Templates | Static objects | Live objects | Static palettes | Live palettes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ravaged Path | 29 | 16 | 16 | 8 | 6 |
| Route 211 East | 16 | 16 | 16 | 9 | 6 |
| Galactic HQ Hall | 13 | 16 | 16 | 12 | 9 |
| Victory Road 2F | 31 | 16 | 16 | 10 | 7 |
| Spear Pillar | 14 | 14 | 8 | 14 | 9 |

The Route 211 walk turns north after five eastward steps. The hall test
also stages Cyrus in slot 224 at (15,6), checks all sixteen objects and
clears the temporary actor. The Spear Pillar walk covers the spawn edge.
M8.5b separately runs the altar camera and the successive legendary casts.
The summit's 14-palette bound covers more actors than the walk encounters.

## Verification

The emulator fixtures set starting positions, story state, badges and
team strength. Field input collects the items. The tests check delivery
and the collection flag before freeing Bag space for the next pickup.
Two HQ 3F tests use the ordinary floor beside the item because warping
directly onto a south warp tile automatically steps north. Three other
approaches require a field action before stepping onto the inspection tile.

The historical M15 tests write FLASH on alpha-1.4.0, resume on M15,
save again and resume in a fresh process. The seven Sinnoh cases cover
a player or follower on a future Route 207 ball, an inert Route 202 slot
and both collection states on Route 202 and Route 224. The checks include
the save counter, complete HZSV record, CRC, location, templates and
item quantities.

### HZSV byte layout

Each region starts with 216 bits in its regional record. The remaining
bits use the global reserve. Offsets below are inclusive and relative
to the start of HZSV. Flag operations access the item bits directly.
The ordinary flag-pointer API cannot expose these bytes.

| Bank | First 27 bytes | Remaining bytes | Last assigned pickup |
| --- | --- | --- | --- |
| Kanto | 181–207 | 408–412 | `0x10AA` |
| Johto | 85–111 | 413–425 | `0x11A1` |
| Sinnoh | 373–399 | 426–478 | `0x140C` |

### Clean builds

Two sequential runs of `python3 tools/gba_build.py build --profile m5 --reuse`
used separate empty caches under `$EVIDENCE_DIR/hz153a` and `$EVIDENCE_DIR/hz153b`. Both
direct `cmp` comparisons passed. The diagnostic linker maps match after
normalizing GCC's temporary LTO filenames.

| Output | SHA-256 for both builds |
| --- | --- |
| ROM | `2013f10698039fb2c17cb60065fae5ae76ecda19bce8513de4c23734f08e1f69` |
| ELF | `29dc548832548144beebae61642a0a9655ca9fc5989251cf50449d5f21c084cd` |

The linked ROM occupies 22,054,868 bytes of the 30 MiB budget. The padded
cartridge file is 33,554,432 bytes. EWRAM uses 223,774 bytes and IWRAM
uses 28,376. SaveBlock1 remains 14,144 bytes with 1,728 bytes free.
HZSV v3 remains 1,024 bytes with 4,096 trainer defeat bits.

### Final gate

The M9.7 cold loads cover Johto, Kanto, Hoenn, Sinnoh and Goldenrod
on each of v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0
and alpha-1.4.0. M9.6 uses the static camera plan on the M15.3 ROM.
The published live capture pin stays unchanged.

| Gate | Result |
| --- | --- |
| M15 | 896 PASS lines, 60 camera steps, 42 historical cold loads and three regional collection saves |
| M14 | 116 PASS lines, including 42 paired battles and 11 alpha-1.4.0 loads |
| M13.3 | One linked audit, 21 door round trips and 22 escalator rides |
| M13.2 | 136 PASS lines |
| M13.1 | 36 live checks, 600 dialogue labels, 46 fixed actors and six sellers |
| M12.1 | Seven controller scenarios and 45 checkpoints including two cold loads |
| M12.2 | 172 live checks and eight additional alpha-1.3.0 cold loads |
| M12.3 | Two linked audits, 49 climb runs, 209 climb cells and 142 live checkpoints |
| M10.1 | Nine live cases and 623 labels covering 2,099 lines |
| M10.2 | 62 live cases and 700 fixtures |
| M10.3 | 123 live interactions and 107 labels covering 288 lines |
| M10.4 | 51 live interactions and 2,956 labels covering 6,468 lines |
| M10.5 | 26 live checks and 38 labels covering 140 lines |
| M9.1 | 27 checks including the shared Victory Road dungeon |
| M9.2 | 22 checks including the eight compatibility checks, plus 27 live map charts |
| M9.3 | 36 checks and 19 live map charts |
| M9.4a | 22 checks including all five original pickup bindings |
| M9.4b | 16 checks, 40 live map charts and the Route 224 payout and return |
| M9.5 | 41 checks, 112 native and 386 imported hidden events |
| M9.6 static | 254 views across 102 added and 42 touched maps |
| M9.7 | 102 PASS lines including 30 cold loads across six releases |
| M8.1 and M8.2 | 19 and 42 checks |
| M8.3a and M8.3b | 38 and 48 checks, including visible Kanto collection and persistence |
| M8.4a and M8.4b | 35 and 68 checks |
| M8.5a and M8.5b | 46 and 99 checks, including all 265 visible pickups against the Fly bank |
| M8.6 | 50 checks including both controller-only journeys from New Game |
| M5.6 | 229 playtest checks |
| M5 with clean build comparison | 744 release checks including the continuous 32-badge career |
| Python discovery | 632 passed, zero failures, errors or skips |
| Native Horizon and HZSV | 215 of 215 and 11 of 11 |
| Repository checks | `python3 tools/gba_check.py` and `git diff --check` |
