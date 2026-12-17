# M13 playtest polish

M13 targets the M5 cartridge after the [alpha-1.3.0 playtest release](gba-alpha-1-3-0-release-evidence.md).
The earlier profiles and published release pins remain unchanged.

## M13.1 · Rewards, dialogue and facing

Full Bags and full TM Cases leave rewards available on a later visit.
In Hoenn the original TM offer precedes the rematch question. The
regional encounters now select dialogue for the current story state.
Fixed counter staff face the customer. The checks include both bikes,
the ferry scenes, the Mahogany gates and Rowan's return dialogue.

## M13.2 · Field interactions

The 32 stair pairs have reciprocal landings and directional movement.
The PC screen flashes during startup and shutdown. Lift rides use the
selected floor, with no motor on a same-floor selection. The checks
also cover Whirlpool, train and ferry departure, Gym switches and
punching bags, Distortion World boulders, healing and story cries.

## M13.3 · Building entrances and escalators

The M5 conversion reads both layers of each final door metatile, including
the palette and flip bits. The native closed frame leads into three
generated phases. Glass panels slide, hinged doors swing inward and the
Goldenrod tunnel shutter rises. A second warp beside nine Sinnoh doors
animates the door on its left, leaving the adjacent window in place.
Imported entries require both tileset pointers and the metatile number.

The scratch allocator excludes every tile referenced by either bank.
It reserves the Windworks rotor separately. Goldenrod uses 536–543,
Mahogany uses 968–975 and Windworks uses 1012–1019. The original 157,
eight and nine high-tile placements stay in place. The seven Ice Path
cells use static tiles outside the HnS animation transfers.

The seven packed Kanto escalator sections match the FireRed idle
graphics. Two transition frames per section reuse the original floor,
attributes and foreground palette. The ride updates one flight per
redraw and restores the idle tiles when the task stops.

## Verification

The clean build command is `python3 tools/gba_build.py build --profile m5 --clean`.
The live checks stage starting positions, progress and party state.
Travel uses controller input in libmGBA. Human playtest and release
approval remain separate.

Two sequential clean builds matched byte for byte with `cmp` for both
files. Each used 21,649,836 linked ROM bytes out of 30 MiB, 223,774 B
EWRAM and 28,380 B IWRAM. SaveBlock1 remains 14,144 B with 1,728 B free
after the 1,024 B HZSV v3 record. The linked regional audits peaked at
14 of 16 OBJ palettes and 208 px per dialogue line.

| Artifact | Clean 1 and Clean 2 SHA-256 |
| --- | --- |
| ROM | `97cebb3d5e4cd8ef73eb3efdf6c511e57677ba2300700448602fa50307b9e291` |
| ELF | `188fa700a49d2e00131440e32bb2aa479784bb601f4657338bd786a49845073d` |

The linked audit covers 1,331 maps and 3,807 warp records. All 507
animated-door warps resolve. Kanto accounts for 103, Johto 55, Sinnoh
153, Hoenn 132 outdoor and 63 indoor, and the Championship plaza one.
The imported banks use 132 registrations and 52 distinct sheets. The
audit checks the linked palettes, sound types and scratch intervals
against placed metatiles, borders and the DMA ranges of the linked
tileset callbacks. There were no overlaps.

The 21 round trips verify the returned task ID, the four visible
states in both directions, the uploaded frames and the static BG tiles.
The Windworks check also matches rotor VRAM against the linked rotor
frames and requires motion during each door task. The 84 opening
captures show the jambs and surrounding buildings staying in place.
All 11 Kanto Centers passed both directions with moving treads and
restored idle tiles after the arrival step.

Cold Continue covered v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0 and
alpha-1.3.0. Each release supplied saves for four regional starts,
Goldenrod and the two tree squares in Eterna and on Route 29. The
alpha-1.3.0 trees already exist, so those two saves came from loading
alpha-1.2.0 on alpha-1.3.0 and saving again before moving. On M13 each
tree stayed hidden under the player and appeared after the first step.
The checks compared HZSV and the native save counter across processes.

## Sequential gate

Counts come from the driver summaries and saved check records unless
marked as PASS lines. Map visitors also log VRAM comparisons in transit.
M9.6 uses the M13 ROM hash above for the static camera plan. Its live
capture matrix remains pinned to alpha-1.2.0.

| Suite | Passed |
| --- | --- |
| Repository check | 55 Markdown files and 516 local links, budgets and release pins |
| Python `make check` | 608 tests, zero failures, errors or skips |
| Native Horizon and HZSV | 208 of 208 and 9 of 9 |
| M13.3 | 1 linked audit, 21 door round trips and 22 escalator rides |
| M13.2 | 136 PASS lines including 32 stair pairs, 79 PCs and 8 lift checks |
| M13.1 | 30 live checks, 600 dialogue labels and 46 fixed actors |
| M12.1 | 7 controller scenarios, 45 checkpoints including two cold loads |
| M12.2 | 172 live checks plus eight cold loads from alpha-1.3.0 |
| M12.3 | 2 linked audits, 142 live checkpoints including ten overlap saves |
| M10.1 | 9 live cases and 623 labels covering 2,099 lines |
| M10.2 | 62 live cases and 700 fixtures |
| M10.3 | 123 live interactions and 107 gate texts covering 288 lines |
| M10.4 | 51 live interactions and 619 texts covering 1,109 lines |
| M10.5 | 26 live checks and 38 texts covering 140 lines |
| M9.7 with legacy builds | 97 PASS lines including 25 cold loads across five releases |
| M9.1 | 27 checks |
| M9.2 | 21 checks including compatibility, 27 live map charts |
| M9.3 | 35 checks and 19 live map charts |
| M9.4a | 22 checks |
| M9.4b | 16 checks and 40 live map charts |
| M9.5 | 41 checks |
| M9.6 static | 254 camera views across 102 added and 42 touched maps |
| M8.1 and M8.2 | 19 and 42 checks |
| M8.3a and M8.3b | 39 and 48 checks |
| M8.4a and M8.4b | 36 and 68 checks |
| M8.5a and M8.5b | 46 and 99 checks |
| M8.6 | 50 checks including the controller run from New Game to Falkner |
| M5 with clean build comparison | 744 release checks |
| M5.6 | 229 playtest checks including 1,000 steps on 40 maps |
