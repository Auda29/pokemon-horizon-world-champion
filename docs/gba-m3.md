# M3 four-region hub and prologues

`python3 tools/gba_build.py build --profile m3 --clean` stages all four locked
repositories through immutable `git archive` exports. It first runs the unchanged
Johto converter, then adds the Kanto and Sinnoh map groups. Donor worktrees are
verified clean before use. Generated maps, tiles, palettes, ROMs and evidence stay
outside Git. `m2a` and `m2b` never invoke the M3 converter.

The persistent map bindings are append-only:

| Map | Packed ID |
| --- | --- |
| Pallet Town (native FRLG) | `0x2500` |
| Red's house 1F / 2F, Blue's house, Oak's Lab | `0x2600`–`0x2603` |
| Horizon house 2F / 1F | `0x4C00` / `0x4C01` |
| Twinleaf guest room | `0x4D00` |
| Route 219 and beach pier | `0x4D01` |
| Remaining Sinnoh opening maps | `0x4D02`–`0x4D0D` |

Under `HORIZON_M3_HUB`, future Kanto Routes 26–28 reserve `0x4C7C`–`0x4C7E`.
Johto's Mt. Silver reservation remains `0x4B7E`.

The Platinum reader validates the four-section land-data container and uses the
JSON matrices, header references, event anchors and encounter tables. Native GBA
art replaces DS 3D models. Sinnoh's palette banks keep cool greens alongside the
Center's red roof and Route 201's earthy ledges. Interiors use GBA-sized layouts
with explicit floor and furniture collision.
The lake's separate DS matrix retains its paired gate warps and gains a symmetric
GBA border corridor. Lake Verity and Route 219 draw their banks on the water
metatiles, using cardinal and diagonal neighbors to join the straight edges and
both kinds of corner. The Route 219 pier uses separate walkable deck tiles.
Map sections append after Johto and keep u16 storage.

M3 links the existing FRLG Pallet interiors and supplies Horizon interactions
for Red’s Mom, Daisy, Oak, and the starter choice. Pallet’s imported exit mats
and stairs use Emerald’s warp behavior. The third house serves as the player’s
home or guest house.
Pallet's southwest flower plot becomes the third house, and its south shore grows
a small pier. The existing Red/Blue/Oak buildings and the Route 1 path retain their
native art. Connections beyond the Pallet pilot are closed.

The Sinnoh pilot includes Twinleaf's guest and rival houses, Route 201, Verity
Lakefront, Lake Verity, Sandgem, Rowan's Lab, Center 1F/2F, Mart and Route 219.
Optional town houses, Verity Cavern, Union Room, additional routes and Platinum
story events beyond the prologue are outside the frontier. Omitted house doors
are solid and render complete facades.

Guest houses provide regional blackout recovery until the player visits a
Pokémon Center. M3 records each region’s last heal location in byte 68 of
its 96-byte HZSV bank. Zero denotes an unrecorded location. Published heal IDs
must remain stable. Pier crossings restore the destination’s remembered
location. Returning to a guest house preserves a previously registered Center.

The nurse, the Mart clerk, and all three Center 2F receptionists use blocked `MB_COUNTER` tiles to accept north-facing interactions
from the lobby. The clinic also has a solid, interactive storage PC.
Platinum encounters retain morning/day/night slots and reuse the day table in
the evening. GBA fishing uses 2/3/5 slots derived from the DS 5/5/5 slots, with
species within National Dex 1–493.

## Playing the opening

Professor Oak welcomes the player once on New Game, using his portrait and
palette from the locked FireRed donor. Name the player and choose Johto or Kanto.
The house in that region is home.
The three other houses have hosts who heal the party and offer return passage
to regions you have already reached. The host can arrange return travel before
the local pier opens or the player has a Travel Pass.

At four total badges, the home professor issues the Travel Pass and authorizes
first entry into the three guest regions. A crossing to an undiscovered pier
starts at that region’s prologue. Talking to its attendant registers the pier
for future arrivals. The Route 104 and Route 219 attendants wait for the local
prologue to finish. The M3 frontier contains the opening areas and leaves later
Gym routes closed. The release crossing verification begins at an approved
four-badge checkpoint.

- **Johto** starts at the New Bark house. Elm offers a starter and the Mystery
  Egg errand. The first Johto badge remains available from Falkner.
- **Kanto** starts at the third house in Pallet. Oak supplies a partner and enables
  the National Pokédex. Red’s Mom and Daisy retain their original houses.
- **Hoenn** starts in the truck. The Littleroot host leads the player to the guest
  house. Birch’s Route 101 rescue and lab visit precede the Route 104 pier.
- **Sinnoh** starts in Twinleaf’s guest room. Watch the television report, meet
  Barry when he comes upstairs, then choose a starter and battle him at Lake
  Verity. The win sets Barry’s Sinnoh trainer bit. Report to Rowan in Sandgem
  before using Route 219’s pier.

If both the party and PC are full, the starter interaction leaves the save
record unchanged. After freeing a slot, the player can choose any starter.
The regional starter flag is set after delivery. Field actions still
require permanent acquisition and the badge for the current map’s region.

## Verifying the release

```sh
make check
python3 tools/gba_build.py --check-patches
python3 tools/gba_build.py build --profile m3 --clean
python3 tools/gba_m3_verify.py
python3 tools/gba_build.py test --profile m3 --filter Horizon
python3 tools/gba_build.py test --profile m3 --filter HZSV
```

`tools/gba_m3_verify.py` validates the published ROM and ELF against the receipt.
The on-foot release run starts at the four-badge checkpoint and travels from
Elm to Pallet and back to New Bark. Four additional release cases use setup warps
between regional gameplay interactions and check persistence from each region’s
pier. The native suite covers the 12 directed crossings and the recovery and
storage regressions. All five release cases open the same battery save in a
second mGBA process and compare the party, location, and 1,024-byte HZSV v3
record. [M3 Evidence](gba-m3-evidence.md)

Run `python3 tools/gba_m3_preview.py PATH/TO/pokeemerald-release.gba` for map
and story captures in `$EVIDENCE_DIR/m3-visual-preview/`. The 720×480 captures use 3×
nearest-neighbor scaling and include Oak’s welcome, both pages of the Travel Pass
dialogue, and Barry’s arrival upstairs in Twinleaf.
