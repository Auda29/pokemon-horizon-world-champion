# M14 regional trainers and residents

M14 targets the M5 cartridge after [alpha-1.4.0](gba-alpha-1-4-0-release-evidence.md).
The earlier profiles, engine patch series and release pins remain unchanged.
The build reads pinned private archives. The manifests contain object identities,
local IDs, policy decisions and placement overrides. Dialogue, parties and
generated event scripts stay in the private build tree.

## Coverage

A pair has two speakers, one opponent, one party and one victory bit.
The text column counts linked trainer references per speaker, including
both refusal messages for each pair. The residents column counts imported
speakers. Kanto also keeps 33 Horizon responses. Clerks are counted separately.

| Region | Trainer objects | Opponents | Pairs | Party members | Trainer texts | Residents | Clerks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Kanto | 229 | 222 | 7 | 543 | 701 | 138 | 0 |
| Johto | 179 | 176 | 3 | 377 | 543 | 128 | 0 |
| Sinnoh | 359 | 348 | 11 | 700 | 1,099 | 282 | 6 |
| Total | 767 | 746 | 21 | 1,620 | 2,343 | 548 | 6 |

## M14.1 · Kanto

FireRed supplies 164 route objects, 38 Gym and Dojo objects and 27 others.
The story owns the 46 Rocket encounters and the Dojo master. IDs 979–1200
use slots 99–320. All 37 former route records remain in the table. Thirteen
former templates are inert. The other 24 local IDs are reused independently
of their old defeat bits.

Route 1 has no ordinary trainer. Route 13 uses (17,5) to leave the western
lane open. Route 21 North keeps the trainer at (7,27). The Celadon diner
uses (11,3). The restaurant, hotel, Game Corner and the Route 11 and 12
counters keep their fixed facing. Of 171 resident decisions, 138 use
donor text and 33 retain Horizon text. The 157 imported text references
include both branches of the Silph and choice conversations.

## M14.2 · Johto

The HnS census covers 97 route, 29 Gym and 53 other trainer objects.
The 32 Rocket objects stay with the story. Two Route 26 positions
at (16,−10) and (9,−19) fall north of the retained layout.
IDs 858–863 and 2982–2988 retain their identities. The 163 new opponents
at 2989–3151 use slots 512–674. The 37 old route records retain slots
900–936. Eight retired route holes and one underground storage hole
preserve the local numbering. The Barry partner index remains 3155.

The five Mahogany ice stops at (5,8), (8,3), (12,11), (17,9) and (17,23)
must stop a slide before and after the fight. Route 42 keeps the
interaction-only battle and moves the sight encounter to (85,14), beside
the boulder. The Goldenrod switch room keeps its opponent at (11,13).
The Gym placement overrides are Azalea (5,24), (6,24), (17,24), (17,13)
and (6,13), Blackthorn (23,30), and Ecruteak (12,32) and (6,18). They keep
the unified floors and the Ecruteak reset warp accessible. The other
overrides are Violet Center (2,3), the Route 29 and 43 gates (5,5) and
(5,6), and National Park (11,43) and (12,43).

Of 183 civilian candidates, 109 use a single message and 19 use reviewed
branches. The remaining 49 dialogue exclusions and six protected roles
retain the local presentation. The imported residents have 136 text references.

## M14.3 · Sinnoh

The Morti archive is pinned to `762efac5eda195c59af3962cb39043c899720dc3`.
The parser follows each map, object, battle command and resolved class.
Recycled Emerald opponent symbols alone cannot identify a story battle.
All ten Stark Mountain Room 2 East actors resolve through the West labels.
The story and school exclusions are 11 bosses, 36 Galactic grunts, three
Galactic scientists and two Jubilife school trainers.

| Group | Objects | Opponents | Global IDs | Sinnoh slots |
| --- | ---: | ---: | --- | --- |
| Routes, dungeons and other maps, standard Gym placements | 348 | 337 | 2028–2364 | 125–461 |
| Eterna clock and Oreburgh terrace | 5 | 5 | 1967–1971 | 64–68 |
| Hearthome trainer rooms | 6 | 6 | 2365–2370 | 462–467 |

The first group has 243 route, 80 other and 25 Gym objects. Its 326 singles
and 22 double-battle speakers account for 680 party members and 1,066 text
references. The eleven Gym exceptions add 20 party members and 33 texts.
All six cropped Hearthome trainers fit. Their six extra IDs follow the
337 new opponents and stay below the Barry alias at 2767. Room 1 takes
donor objects 1, 5 and 6. Room 2 takes 2, 3 and 4. Both leave (5,2) free.
Sunyshore assigns objects 1–2, 3–5 and 6–8 once across its three rooms.
Eterna keeps its clock callbacks and all five protected Gym trainers keep
their positions. Oreburgh now uses normal sight with ranges three and four.

The [Sinnoh manifest](../tools/ds_to_gba/sinnoh_m14_actors.json) records
all 52 explicit trainer and nine resident coordinate overrides, including
the cropped rooms. The private receipt also records the 31 reduced patrols
and their final approaches. The other regions have 19 and seven reduced
patrols respectively. The placement check compares directed entrances and
interactions in the obstacle states, reserves story and climb lanes, and
includes the Victory Road 2F southward push from (23,37) to (23,38).

| Protected role | Old tile | New tile |
| --- | --- | --- |
| Eterna Forest companion | (55,75) | (54,75) |
| Route 203 rival | (10,12) | (9,12) |
| Route 204 North Cut tree | (17,18) | (18,18) |
| Route 208 pickup | (49,18) | (50,18) |
| Route 217 Rock Climb gift | (8,40) | (9,40) |

The old 1972–2027 table records and slots 69–124 remain independent.
Forty-one M8.5 trainer slots and all eight Battle Zone trainer slots
receive new bindings. The seven inert holes are Acuity Lakefront 1,
Mt. Coronet 1F South 5 and Outside North 8, Route 201 slot 1, Route 205
South slots 9 and 10, and Wayward Cave B1F slot 1. Each uses (−128,−128)
and a null script. Route 211 East local ID 8 retains its M12 field role.

Of 552 historical M8.5 residents, 323 retain their scripts, 174 receive
resident dialogue and 55 give way to trainers. All 53 Pokémon roles stay
in place. The historical comparison reconstructs the original 596 neutral
identities after checking the linked edits. Six Battle Zone residents
receive dialogue and one slot receives a trainer.

The civilian review covers all 522 candidates, 493 pure and 29 conditional.
It imports 273 pure messages, six default branches, one alternative
branch and two two-way choices, for 282 speakers and 286 text references.
The other decisions cover 184 dialogue exclusions, 53 story or facility
contexts and three protected collisions. The review excludes unavailable
services, app and gift claims, multiplayer features, obsolete travel
instructions and assumptions about the player's progress. Twenty-two
trainer text phases use original replacements. The 21 bespoke maps and
the 289 regional reception, story, field service and puzzle roles remain
under Horizon control. M10.4 checks the 119 Kanto residents, ten Pallet
NPCs, 30 Johto and 20 Sinnoh receptionists and three Oreburgh Machops.

### PT4-05 · Veilstone Department Store

| Floor | First seller | Second seller | Customer tiles |
| --- | --- | --- | --- |
| 1F | (1,5) right | (0,5) down | (2,5), (0,6) |
| 2F | (1,5) right | (1,6) right | (3,5), (3,6) |
| 3F | (1,5) down | (1,13) up | (1,6), (1,12) |

All six unflagged Mart employees use the ordinary target-scaled stock.
The two 2F interactions cross counter behavior `0x80`. Local ID 3 on 2F
uses a reviewed resident message in place of the Counter app claim.
The B1F layout has its own actor list. The lifts and floor directories
retain their original scripts.

## Verification

The build command is `python3 tools/gba_build.py build --profile m5 --reuse`
with a separate empty cache for each run. The native tests use the same
M5 conversion and trainer control data. Emulator runs stage party, badges
and starting positions, then use the game's field and battle controls.
The historical tests save and resume in separate emulator processes.

### Clean builds

Both independent runs used empty caches under `$EVIDENCE_DIR/hz143a` and
`$EVIDENCE_DIR/hz143b`, in that order. Both direct `cmp` checks passed. The
diagnostic linker maps differ only in GCC's temporary LTO filenames.

| Output | SHA-256 for both builds |
| --- | --- |
| ROM | `9d393cd61cf05affcb340216935fdf533dfd781c19ee7b2f72fde77b7f778d5d` |
| ELF | `f115eef1611ce95cd75517e013fdccfdfa38cd8d0baf61f7763f86a108080c5e` |

### Map and save budgets

The linked ROM uses 22,037,132 bytes of the 30 MiB budget. EWRAM uses
223,774 bytes and IWRAM uses 28,380. SaveBlock1 remains 14,144 bytes with
1,728 bytes free. HZSV v3 remains 1,024 bytes with 4,096 defeat bits.
All 1,331 map identities, 3,807 warp destinations and indices, and 704
nonzero regional template flags match the previous release. The comparison
also checks the 392 Kanto, 374 Johto and 906 Sinnoh protected slots.
The M5 save repair reads a table of 64-bit masks by map. A single switch
over the three regions exceeded the Thumb-1 branch range with GCC 13.

The object measure includes the player, follower, patrol footprints and
temporary story casts in a 20×17 viewport. The linked audit expands
zero ranges to one for walkers, as the engine does at spawn. Palette
counts use the linked Emerald graphics pointers and count a shared
palette tag once. The summit
check distinguishes the two initial battles from the later altar scene.

| Linked region or map | Maps | Peak objects | OBJ palettes |
| --- | ---: | ---: | ---: |
| Kanto | 198 | 14 | 11 |
| Johto | 197 | 12 | 12 |
| Sinnoh | 411 | 16 | 14 |
| Route 209 | 1 | 9 | 9 |
| Route 210 South | 1 | 12 | 12 |
| Route 212 South | 1 | 9 | 10 |
| Route 213 | 1 | 9 | 10 |
| Route 224 | 1 | 6 | 10 |
| Route 228 | 1 | 8 | 10 |
| Stark Mountain Room 2 East | 1 | 7 | 10 |
| Contest Hall Lobby | 1 | 11 | 10 |
| Foreign Building | 1 | 10 | 10 |
| Ravaged Path | 1 | 16 | 8 |
| Victory Road 2F | 1 | 16 | 10 |
| Spear Pillar | 1 | 14 | 14 |

M10.2 checks every linked header and reports a fixed-cast peak of 14
palettes. The 40 native maps with variable casts have the same object,
graphics and flag digest as before. Their mutually exclusive actors are
not a single live cast. The native null-template digest remains unchanged.
The 29 regional holes are checked separately by map and local ID.

### Emulator coverage

M14 loads three alpha-1.4.0 saves with the player on a new actor tile.
Eight more saves cover both states of the old victory flag on Sinnoh
Route 202, Johto Route 30 and Kanto Routes 1 and 3. Each load compares
the complete HZSV record, location, position, save counter, follower
and replacement templates. The live checks also cover the Mt. Silver
summit, Battle Pyramid, Spear Pillar partner and the five Gym victories.

All 42 double-battle speakers refuse a player with one usable partner.
The tests then win from each side of each pair at targets 5 and 37,
check both opponents' levels and the shared bit, and talk to the other
speaker. Thirteen conditional conversations exercise both replies.
The six store checks use targets 5, 9, 13, 21, 29 and 37.

M9.7 saves at each of the four homes and in Goldenrod on v1.0.0, v1.1.0
and every alpha from 1.1.0 through 1.4.0. M9.4b walks the full Battle Zone
loop with the sight encounters marked complete, then clears opponent 2283
and verifies levels 56 and 57 at 32 badges and the isolated victory in
slot 380. The travel driver waits for a moving resident to clear an aisle
when its full patrol leaves no route.

M8.6 reaches Brock in 9 minutes 20 seconds and Falkner in 50 minutes
47 seconds of game time. It takes the eastern aisle in Pewter, uses the
Options menu for Fast text and Battle Scene Off in Johto, and trains
the starter to level 11 in the field. The one-hour limits remain in force.

### Final gate

| Gate | Result |
| --- | --- |
| Python discovery | 623 passed, zero failures, errors or skips |
| M14 | 114 PASS lines including 42 double-battle runs and 11 alpha-1.4.0 cold loads |
| M13.3 | 1 linked audit, 21 door round trips and 22 escalator rides |
| M13.2 | 136 PASS lines including 32 stair pairs, 79 PCs and 8 lift checks |
| M13.1 | 36 live checks, 600 dialogue labels and 46 fixed actors plus 6 sellers |
| M12.1 | 7 controller scenarios, 45 checkpoints including two cold loads |
| M12.2 | 172 live checks plus eight cold loads from alpha-1.3.0 |
| M12.3 | 2 linked audits, 142 live checkpoints including ten overlap saves |
| M10.1 | 9 live cases and 623 labels covering 2,099 lines |
| M10.2 | 62 live cases and 700 fixtures |
| M10.3 | 123 live interactions and 107 gate texts covering 288 lines |
| M10.4 | 51 live interactions and 2,956 texts covering 6,468 lines |
| M10.5 | 26 live checks and 38 texts covering 140 lines |
| M9.7 | 102 PASS lines including 30 cold loads across six releases and 41 ordinary Mart clerks |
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
| M8.6 | 50 checks including both controller-only journeys from New Game |
| M5.6 | 229 checks including 1,000 steps on 40 maps |
| M5 with clean build comparison | 744 release checks including the continuous 32-badge career |
| Native Horizon and HZSV | 213 of 213 and 9 of 9, including all 700 Sinnoh party members at two targets |
| Repository checks | `python3 tools/gba_check.py` and `git diff --check` |
