# M12 playtest polish

M12 targets the M5 cartridge after the [alpha-1.2.0 playtest release](gba-alpha-1-2-0-release-evidence.md).
The earlier profiles, release manifests and hosted patches retain their published pins.

## M12.1 · Paths, gates and floors

The dry path through Slowpoke Well leads to Proton before Surf. The Indigo
stairs and mats, S.S. Anne pier, Pastoria observation deck and Lost Tower
landings have corrected collision or arrival tiles. Turnback Cave keeps
the Room 1 entrance and rematch path. Kanto gained 32 appended Cut trees,
including the Route 2 bypass and Erika's Gym.

## M12.2 · Interceptions

Johto, Kanto and Sinnoh guards and rivals respond to completed steps.
Loading a save leaves the player in place. The tests cover held directions,
safe retreats, battle outcomes and reopening the route after progress.
The Snowpoint monk also catches lateral entry. Silver on Victory Road
and the staged Barry encounters keep the actor through the parting line
and clear it behind a fade.

## M12.3 · Field obstacles and Rock Climb

The converter records the original local IDs before placing residents.
It matches Cut, Rock Smash and Strength separately against the pinned
Morti events on 24 maps, then applies the plan after the released object
prefix. This completes the capped M4 projection in M5 only. A per-map
mask refreshes affected saved templates in two passes and delays spawning
on a saved player's tile until they step away.

| Region | Changed maps | Existing entries edited | Appended Cut | Smash | Strength | Whirlpool |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sinnoh | 33 | 127 | 13 | 60 | 4 | 0 |
| Johto | 19 | 5 | 9 | 18 | 10 | 2 |

- Eterna's four trees retain IDs 8–11 and flags 0x10–0x13. The middle
  tree at (16,8) gates the Galactic door at (16,6). The Gym and Cynthia
  remain accessible. Oreburgh Gate's giver is on the approach at (6,18).
  Two residents moved clear of the B1F and Route 211 East obstacles.
  Roark's demonstration, the three Distortion World boulders and the
  four Stark Mountain detours retain their story positions.
- Restored push boulders use flag zero. Ravaged Path fits all 26 Smash
  rocks using distinct map-local temporary flags. The three Turnback
  rooms have 11, 12 and 12 templates including the Room 2 Max Revive at
  (7,11). The route audit checks the occupied room, each removal and the
  open room. Snowpoint Temple's second B2F rock and B4F boulder align
  with the ice lanes at (13,13) and (5,18).
- Ilex Forest keeps its story script. Its tree and all four Route 41
  whirlpools use temporary flags. Route 40 keeps the Pearl at (13,14)
  with the rock at (12,14). Chuck's boulders sit on the side ledges
  to leave the switch path open. Slowpoke Well omits the (10,3) boulder
  on the dry approach. Ice Path retains B2F's four static stops. Adding
  the four B1F boulders without a cross-floor drop mechanism would give
  the player a puzzle that cannot change those stops.
- Nine Morti secondary tilesets reuse free slots for handholds. The 49
  runs replace 209 solid cells and retain the original landings. The
  receipt lists each run and the omitted or merged Platinum paths under
  `conversion.m5_world.rock_climb`. Both field controls and the party
  menu check orientation and landing occupancy. The hidden follower
  can remain at the takeoff point during an immediate return.

## Verification

The build command is `python3 tools/gba_build.py build --profile m5 --clean`.
The verification drivers stage party, progress and starting positions.
They use controller input in libmGBA for travel and interactions and
fresh processes for battery upgrades. This is engineering coverage.
Human playtest and release approval remain separate.

Two sequential clean builds matched byte for byte with `cmp` for both
files. Each used 21,593,732 linked ROM bytes out of 30 MiB, 223,774 B
EWRAM and 28,376 B IWRAM. SaveBlock1 remains 14,144 B with 1,728 B free
after the 1,024 B HZSV v3 record. The linked census retained 1,331 maps
and 3,807 warps. Regional OBJ palettes peaked at 14 of 16.

| Artifact | Clean 1 and Clean 2 SHA-256 |
| --- | --- |
| ROM | `c5800f3a5735ede4089af24df751251ace2128c3924955d8120e92394d1d7a77` |
| ELF | `97fe9e335ee5511df0e448c8f9b71d30563b1cfd7fbc9f86a25d3e61765a4817` |

M12.3 passed 140 live checkpoints. They include 98 authorized crossings
on 49 runs, separate denials for each missing prerequisite, and the walk
from Route 216 through Route 217 and Acuity Lakefront to Snowpoint Gym
without Rock Climb. All 248 changed entries were observed in game.
The busiest field viewport contains 14 map objects, leaving the other
two slots for the player and follower. In each of v1.0.0, v1.1.0,
alpha-1.1.0 and alpha-1.2.0, saves on the Eterna and Route 29 tree
squares resumed without overlap. Each tree appeared after the first step.

The 30 reviewed 720×480 PNGs in the local M12.3 capture directory cover
all nine climb tilesets, Eterna before and after Cut, the Turnback pickup,
Chuck, Route 41 and the eight pairs of upgrade frames. The staggered grips
remain distinct in fog and snow. The three trees close the hedge gap and
the centre lane opens after Cut. No palette corruption was visible.

## Sequential gate

The counts below use each driver's summary or saved check records.
The M9 map visitors also print individual VRAM checks while travelling.
Those diagnostic lines do not add cases to the saved check lists.

| Suite | Passed |
| --- | --- |
| GBA repository check | 53 Markdown files and 503 local links, budgets and release pins |
| Python `make check` | 587 tests, zero failures, errors or skips |
| Native Horizon and HZSV | 208 of 208 and 9 of 9 |
| M12.1 | 7 controller scenarios, 45 checkpoints including two cold loads |
| M12.2 | 172 live checks, peak dialogue width 208 px |
| M12.3 | 2 linked audits, 140 live checkpoints including eight cold loads |
| M10.1 | 9 live cases and 607 labels covering 2,062 lines |
| M10.2 | 62 live cases and 700 fixtures |
| M10.3 | 123 live interactions and 107 gate texts covering 288 lines |
| M10.4 | 51 live interactions and 619 texts covering 1,109 lines |
| M10.5 | 26 live checks and 38 texts covering 140 lines |
| M9.7 with legacy builds | 87 PASS lines including 20 cold loads across four release families |
| M9.1 | 27 checks |
| M9.2 | 21 checks, including the compatibility suite and 27 live map charts |
| M9.3 | 35 checks and 19 live map charts |
| M9.4a | 22 checks |
| M9.4b | 16 checks and 40 live map charts |
| M9.5 | 41 checks |
| M9.6 static | 1 camera plan, 254 views across 102 added and 42 touched maps |
| M8.3a and M8.3b | 39 and 48 checks |
| M8.4a and M8.4b | 36 and 68 checks |
| M8.5a and M8.5b | 46 and 99 checks |
| M8.6 | 50 checks, including the controller run from New Game to Falkner |
| M5 with clean build comparison | 744 release checks |
| M5.6 | 229 playtest checks including 1,000 steps on 40 maps |
