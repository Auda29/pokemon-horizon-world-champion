# M16 regional parity and World Championship evidence

M16.8 verifies the M5 cartridge built from `3c1d57d` with the two review
fixes below. The linked Pokédex data supports **484/484 National** and
**209/209 Hoenn** species in each of 162 starter and Dojo combinations.
All 35 historical saves resumed, and the continuous career and release
suite passed 745/745 checks. This record covers the engineering gate only.

## Changes since [M15](gba-m15-donor-items-evidence.md)

| Milestone | Commit | Change |
| --- | --- | --- |
| M16.1 | `db5a95d` | Save inspection, clock and Running Shoes, Summary text, Kanto rematches, regional equipment and Fly destinations |
| M16.2 | `7c5ee19` | Boss movesets and signature aces, Sinnoh partners, battle music and fanfares |
| M16.3 | `45cc08c` | Department stores, League Marts, Linking Cord, rest stops, friendship checks, Move Deleters and tutors |
| M16.4 | `bd10f30` | Single-save Pokédex coverage through encounters, adoption, gifts, eggs, fossils, trades and evolutions |
| M16.5 | `0439a2c` | Battle scenes, Gym puzzles, dungeon traversal, Flash, Defog, weather and entrance banners |
| M16.6 | `cf5337f` | Map seams, 16 interiors, Berry plots, Apricorn Balls and follower movement |
| M16.7 | `3c1d57d` | Stadium choreography, four-professor coronation, title defense and recognition after victory |
| M16.8 | This gate | Tuck a follower occupying Red’s destination before moving him on Continue. Keep separate Hall captures for the attendant and professor positions. |

## Clean builds

Two clean M5 builds ran sequentially under Arm GCC 13.2.1. Both
`sha256sum` and direct `cmp` checks passed for all three files. The
linker maps were compared as emitted, without post-processing.

GCC normally gives link-time optimization (LTO) objects random temporary
names. Two control builds reproduced the same ROM and ELF, but their maps
differed at 8,884 occurrences of that filename prefix. For builds A and B,
a temporary GNU Make include applied `-save-temps=obj` only when linking
the release ELF. This gives the objects stable names derived from the
output file. The ROM and ELF also match the controls byte for byte.

With the pinned private checkouts available and fresh work roots, reproduce
the comparison from the repository root with Bash.

```bash
set -eu
link_rules=$(mktemp)
trap 'rm -f "$link_rules"' EXIT
echo 'pokeemerald-release.elf: private override LDFLAGS += -save-temps=obj' > "$link_rules"
work=$(mktemp -d)
for root in "$work"/hz168{a,b}; do
    mkdir "$root"
    ln -s "$PWD"/.local/{pokehns-expansion,sinnoh-pokeemerald-expansion} "$root/"
    MAKEFILES="$link_rules" HORIZON_GBA_WORK_ROOT="$root" \
        python3 tools/gba_build.py build --profile m5 --clean
done
for ext in gba elf map; do
    set -- "$work"/hz168{a,b}/artifacts/gba/builds/*/pokeemerald-release."$ext"
    sha256sum "$@"
    cmp "$1" "$2"
done
```

| File | SHA-256 for both builds |
| --- | --- |
| `pokeemerald-release.gba` | `e22de93f64c6b41ea529669031f6492f36b9ed0905d06ca6e920a2fe916c775e` |
| `pokeemerald-release.elf` | `f15e04093d137319cfc5b1aa289acf60f06e1bef8f07b403b56c16a8c97a1683` |
| `pokeemerald-release.map` | `2191adec63ef7e6b667a177e1212ad075e98d2363fab217803f7aa08d3270836` |

## Resource and save budgets

| Measurement | Build A |
| --- | --- |
| Linked ROM | 22,153,908 B (21.13 MiB), 9,303,372 B below 30 MiB |
| Padded cartridge | 33,554,432 B |
| EWRAM / IWRAM | 223,770 B / 28,376 B |
| SaveBlock1 | 14,144 B with 1,728 B free |
| HZSV v3 | 1,024 B at offset `0x3340`, epoch 1, all 66 reserved bytes zero |
| `MAX_TRAINERS_COUNT` / `MAPSEC_NONE` | 3,152 / 440 |
| Linked maps / warps | 1,354 / 3,876 |
| Virtual flags | 340 free of 1,216 (69 Kanto, 114 Johto, 157 Sinnoh) |
| Regional maxima | 14 OBJ palettes, 16 actors in one viewport, 34 object templates per map |
| Hall of Champions | 11 OBJ palettes, 7 actors in one viewport |
| Dialogue | 208 px maximum across audited regional lines, 203 px across 125 Stadium labels |

The linked map comparison preserves all 6,427 object slots from
`alpha-1.5.0`. Against M16.6, all 1,354 map IDs, layouts, sections,
3,876 warps and 6,512 prior object slots remain intact. The four professors
follow the Hall attendant, who retains local ID 1 at (7, 5).

## Appended maps

The [Goldenrod store](../tools/ds_to_gba/department_stores_m5.py) keeps
its existing ground floor at `0x4B58`. Seven new store maps and
[16 later interiors](../tools/ds_to_gba/interiors_m166.py) bring the
world from 1,331 to 1,354 maps.

| Packed ID | Added in | Map |
| --- | --- | --- |
| `0x4E46` | M16.3 | Goldenrod Department Store 2F |
| `0x4E47` | M16.3 | Goldenrod Department Store 3F |
| `0x4E48` | M16.3 | Goldenrod Department Store 4F |
| `0x4E49` | M16.3 | Goldenrod Department Store 5F |
| `0x4E4A` | M16.3 | Goldenrod Department Store 6F |
| `0x4E4B` | M16.3 | Goldenrod Department Store B1F |
| `0x4E4C` | M16.3 | Goldenrod Department Store elevator |
| `0x4E4D` | M16.6 | S.S. Aqua, player’s cabin |
| `0x4E4E` | M16.6 | S.S. Aqua, northeast cabin |
| `0x4E4F` | M16.6 | S.S. Aqua, southwest cabin |
| `0x4E50` | M16.6 | S.S. Aqua, south-southwest cabin |
| `0x4E51` | M16.6 | S.S. Aqua, south-southeast cabin |
| `0x4E52` | M16.6 | S.S. Aqua, southeast cabin |
| `0x4E53` | M16.6 | Route 39 farmhouse |
| `0x4E54` | M16.6 | Route 39 barn |
| `0x4E55` | M16.6 | Goldenrod City, Bill’s house |
| `0x4E56` | M16.6 | Olivine City café |
| `0x4E57` | M16.6 | Lake of Rage, house 1 |
| `0x4E58` | M16.6 | Lake of Rage, house 2 |
| `0x4E59` | M16.6 | Ruins of Alph puzzle and reward chambers |
| `0x5438` | M16.6 | Old Chateau, east side room |
| `0x5439` | M16.6 | Canalave City, Harbor Inn |
| `0x543A` | M16.6 | Maniac Tunnel |

## M16.8 verification matrix

All suites ran sequentially. Host tests used explicit Build A bundle paths
and an isolated temporary fixture directory. Native tests used a separate
M5 test conversion. The release verifiers ran against Build A. Counts
for M16.7 through M9.7 are the number of `PASS` lines each verifier
printed. One line can cover multiple cases.

| Suite | Passed | Coverage |
| --- | ---: | --- |
| `make check` | 664 | Host, conversion, linked cartridge and repository checks |
| `make patcher-check` | 30 | Standalone patcher and multi-ROM tests |
| Native Horizon + HZSV | 228 + 11 | Separate C test filters under mGBA |
| [M16.7](../tools/gba_m167_verify.py) | 48 | Both brackets, Red stepping aside, four professors, full-Bag deferral and resume, title defense, forfeits, whiteouts, Plaza and lab recognition, five M16.6 Continues |
| [M16.6](../tools/gba_m166_verify.py) | 70 | Geometry, all 16 interiors including six cabins, 38 Sinnoh Berry plots, Kurt’s seven Apricorn Balls, follower movement and save inspection |
| [M16.5](../tools/gba_m165_verify.py) | 77 | Cave, snow, rift, space, Gym and League battles, Hearthome, Canalave, Vermilion, Ice Path, Cycling Roads, Johto dungeons, seven Flash caves, 13 Defog maps, weather and banners |
| [M16.4](../tools/gba_m164_verify.py) | 77 | 162 Pokédex combinations, 12 gifts and eggs, five fossil pickups, seven revivals at each museum, six trades, Drifloon, Spiritomb, wild encounters and Sinnoh location evolutions |
| [M16.3](../tools/gba_m163_verify.py) | 124 | Marts, Linking Cord, three department stores, Goldenrod elevator and basement, Move Deleters, seven rest spots and 42 distinct tutor moves |
| [M16.2](../tools/gba_m162_verify.py) | 102 | Moveset safeguards, signature aces, 32 Gyms, Elite Four, Champions, villains, partners and audio |
| [M16.1](../tools/gba_m161_verify.py) | 44 | Both save inspectors, Johto Running Shoes, clock, Summary buffer and 16 Sinnoh names, Kanto rematches, four-region rods and Exp. Share, five Fly destinations |
| [M15](../tools/gba_m15_verify.py) | 896 | 492 visible and 386 hidden imports, 112 Hoenn hidden items and the 1,216-bit item bank |
| [M14](../tools/gba_m14_verify.py) | 116 | Four-region trainer and resident regressions, party data, text and actor placement |
| [M9.7](../tools/gba_m97_verify.py) | 107 | World consistency and 35/35 historical cold Continues |
| [M5](../tools/gba_m5_verify.py) | 745/745 | Continuous 32-badge career, three qualifications, Stadium and release regressions |

The Pokédex proof uses the linked encounters, gifts, trades and evolution
graph. Each of the 81 regional starter selections is tested with both
Dojo choices. Every combination reaches all 484 required National species
and all 209 required Hoenn species, excluding Mythicals. Separate live
checks exercise individual acquisition and evolution paths.

The historical matrix covers Johto, Kanto, Hoenn, Sinnoh and Goldenrod
for each of `v1.0.0`, `v1.1.0` and `alpha-1.1.0` through `alpha-1.5.0`.
The five M16.6 probes separately cover the Grand Final, the Hall at
(7, 6) and (4, 6), the Lobby and the Plaza.

One additional M16.6 save staged the player at (9, 5), Red at (7, 5)
and the follower at (8, 5). Across 581 frames of Continue, Red and the
follower never shared the destination tile. The follower moved to (9, 5),
resumed following on the next step and left the route to the exit clear.
