# M3 four-region hub evidence

This M3.2 build addresses the remaining starter handoff finding from the review
of `17db2bb`. The regional entry contract defines where first crossings and later
pier arrivals land. [Regional entry points](regional-entry-points.md)

The four-badge checkpoint supplies the total required by Elm’s Travel Pass
dialogue. M3 leaves later Gym routes closed. From that checkpoint the controller
drives the crossing, starter handoff, pier discovery, return, and Save. The four
additional persistence cases start from both New Game regions and use setup
warps between production interactions in the four regional openings.

## Travel and recovery

The native matrix selects each destination from its production pier menu. It
checks the first arrival map, registers the target pier, then verifies a return
crossing and a repeat crossing to the physical pier. This is a native mGBA
matrix with setup warps to reach the attendants.

| Origin | Verified directions |
| --- | --- |
| New Bark | Pallet · Route 104 · Route 219 |
| Pallet | New Bark · Route 104 · Route 219 |
| Route 104 | New Bark · Pallet · Route 219 |
| Route 219 | New Bark · Pallet · Route 104 |

The pass tests exercise Elm and Oak at three badges, again after the fourth
badge with no pass, and after the professor grants the pass. Each guest host
returns a player to a reached pier with local discovery and authorization
cleared. The starter retry covers Elm, Oak, Birch, and Lake Verity. Each case
fills all six party slots and 420 PC slots, compares all 1,024 bytes of HZSV
after the failed handoff, frees one PC slot, and delivers a different starter.
A second free slot stays empty on repeat. The tests drive the field menus for
Elm, Oak, and Lake Verity and invoke the delivery routine used by Birch's native
chooser before the rescue battle.

On the release ROM, Birch's Route 101 bag also left HZSV unchanged after
selecting Torchic with full storage. Freeing one PC slot allowed the player to
choose Mudkip and finish the rescue. Returning to the bag location with another
free slot left that slot empty.

The field-action matrix uses the compiled Johto, Kanto, Hoenn, and Sinnoh map IDs,
including the existing Earth Badge authorization for Rock Climb in Kanto and
Johto.
Whiteout recovery runs through the four houses and the Cherrygrove, Violet,
Oldale, and Sandgem Pokémon Centers. The Sinnoh regression blacks out before
visiting a Center, heals in Sandgem, and checks that the Sandgem recovery point
survives a round trip through New Bark and a return to Twinleaf’s guest room.
The Lake Verity regression defeats Barry and checks that his Sinnoh trainer bit
is independent of `FLAG_SYS_POKEMON_GET`.

## Compatibility

Both clean legacy ROMs matched their baseline artifacts byte for byte and
retained their pinned SHA-256 values.

| Profile | Build receipt | SHA-256 |
| --- | --- | --- |
| M2a | `6a3a4db5991143c4b178bbd79e788ed9` | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` |
| M2b | `70b2e0ce21394c0285d159e6124858ae` | `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc` |

The four pinned donor repositories are read from immutable exports.

## Reproducible release

Two clean `--profile m3 --clean` builds produced byte-identical ROMs.
The ELFs also matched. The linker maps record build-specific temporary object
paths. The build receipt IDs are `25ab072037604884ae56525acd2ee7cf` and
`b84b883afa084659b3d5cd4e6eab8156`.

```text
d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98  pokeemerald-release.gba
96dcd5308cdf879d1f57cb1e63de714dc93b54a5b82fbef83a5927f3a826a6ee  pokeemerald-release.elf
```

## Build measurements

Compiler `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`.

| Measurement | Bytes |
| --- | ---: |
| Linked ROM | 16,869,252 |
| Padded cartridge image | 33,554,432 |
| EWRAM | 223,770 |
| IWRAM | 28,292 |
| SaveBlock1 | 14,144 |
| SaveBlock1 ceiling | 15,872 |
| SaveBlock1 headroom | 1,728 |
| HZSV v3 | 1,024 |

The linked image is 16.09 MiB against the 30 MiB ceiling. Cartridge padding
rounds the file to 32 MiB.

## Test results

| Check | Result |
| --- | --- |
| `make check` | 57/57 host tests passed |
| `tools/gba_build.py --check-patches` | 8/8 ordered patches applied |
| Native mGBA `Horizon` | 63/63 passed |
| Native mGBA `HZSV` | 6/6 passed |
| Native directed crossings | 12/12 reached the correct prologue and returned to the correct pier |
| Native full-storage starter retries | 4/4 left HZSV unchanged on failure and delivered the new choice once |
| Release Save and Continue | 5/5 passed in separate mGBA processes |

The 24 review frames in `$EVIDENCE_DIR/m3-visual-preview/` use 720 × 480, 3× nearest-neighbor
scaling. The Oak welcome, both Travel Pass pages, and Barry’s appearance upstairs
in Twinleaf were visually inspected. The dialogue audit checked 37 strings and
75 lines against Emerald’s character map and normal font. The widest line is
190 px of the 212 px text budget.

## Release Save and Continue

The verifier checked the published ROM and ELF against the receipt and opened
each save in a second mGBA 0.10.2 process. It compared the player, map and tile,
party, badge banks, starter flags, and discovered piers. The complete 1,024-byte
HZSV v3 record matched both the live and on-flash copies. Continue preserved
each 131,072-byte FLASH1M image byte for byte.

The continuous run used the four-badge Johto checkpoint and obtained the
Travel Pass from Elm. It then walked and sailed to Pallet, received Bulbasaur
and the National Pokédex, discovered Pallet’s pier, returned to New Bark’s
deck, and saved through the Start menu. The four other cases ran the Hoenn
rescue and the Sinnoh report, starter, Barry battle, and Rowan handoff. Each
of those saves contained all four starters, all four piers, Barry’s Sinnoh
trainer bit, and the Sandgem Center recovery point. The verifier observes Oak
before naming for both starts and drives both approaches to the Twinleaf TV.
Barry walks up to the player on the first viewing and leaves before control
returns. A repeat viewing keeps him out of the room. The native suite also checks
that a Twinleaf room save from before the scene was added can trigger it.

The CRCs below come from the recorded release-verification run.

| Save location | Home | FLASH1M CRC32 | HZSV v3 CRC32 |
| --- | --- | --- | --- |
| New Bark after the continuous crossing | Johto | `80c6397d` | `f975aa7d` |
| New Bark | Johto | `820585b8` | `49795956` |
| Pallet | Kanto | `09c72c69` | `2418445e` |
| Route 104 | Johto | `877fae6e` | `49795956` |
| Route 219 | Kanto | `11bd5388` | `2418445e` |
