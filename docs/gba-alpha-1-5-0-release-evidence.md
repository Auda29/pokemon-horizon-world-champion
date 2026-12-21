# alpha-1.5.0 full playtest pre-release verification

Superseded by [alpha-2.0.0](gba-alpha-2-0-0-release-evidence.md). This historical kit packages the [M15.3 final gate](gba-m15-donor-items-evidence.md#final-gate)
at `7779aa0`. It retains M9.1–M9.7 (1,331 maps), M10.0–M10.5 (five overhauled maps
and 42 regional polish batches), M12.1–M12.3 (progression gates, guards, field
obstacles and 49 Sinnoh Rock Climb runs) and the [M13.1–M13.3 dialogue and
animation work](gba-m13-playtest-polish-evidence.md), including 507 animated
building doors and 11 Kanto Pokémon Center escalators. The stable release remains
`v1.1.0`. This verification created no tag or public release.

[alpha-1.5.0 manifest](../config/release-alpha-1.5.0.json) ·
[alpha-1.4.0](../config/release-alpha-1.4.0.json) ·
[alpha-1.3.0](../config/release-alpha-1.3.0.json) ·
[alpha-1.2.0](../config/release-alpha-1.2.0.json) ·
[alpha-1.1.0](../config/release-alpha-1.1.0.json) ·
[v1.1.0](../config/release-v1.1.0.json) · [v1.0.0](../config/release-v1.0.0.json) ·
[Input pins](../config/multirom-inputs.json) · [Patcher guide](multirom-patcher.md)

## Trainers, residents and items

| Region and source | Trainer objects | Double-battle pairs | Civilian placements | Visible items | Hidden items |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kanto · FireRed | 229 | 7 | 171 | 77 | 99 |
| Johto · HnS | 179 | 3 | 128 | 150 | 66 |
| Sinnoh · Morti | 359 | 11 | 282 | 265 | 221 |
| Total | 767 | 21 | 581 | 492 | 386 |

[M14.1–M14.3](gba-m14-donor-parity-evidence.md) restore trainer sightlines
and movements with local adjustments to keep paths open. Teams scale with
Target Level T. The 767 speakers represent 746 opponents, as each pair
shares one victory bit. `MAX_TRAINERS_COUNT = 3152` and the 163 new Johto
opponents use HZSV slots 512–674. Of the 581 civilian placements, 548 use
donor dialogue and 33 retain Horizon responses in Kanto. PT4-05 adds six
working clerks across floors 1–3 of Veilstone Department Store.

[M15.1–M15.3](gba-m15-donor-items-evidence.md) restore 878 pickups, including
492 visible `ITEM_BALL` objects. Hoenn keeps all 112 of its hidden items,
bringing the four-region total to 498. The Itemfinder (`ITEM_ITEMFINDER`)
is available on Kanto Route 11, at Ecruteak Pokémon Center 2F in Johto, on
Sinnoh Route 207 and on Hoenn Route 110. Each handoff checks the Bag, PC
and shared receipt `0x10FF`. Virtual flags `0x1000–0x14BF` use 152 validated
reserved bytes in HZSV v3 without increasing SaveBlock1.

## Offline Docker reproduction

The verification root is `.local/artifacts/alpha_1_5_0/release/`. The Linux/amd64
image `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`)
ran with `--network=none --pull=never`, a read-only repository mount including all six
pinned checkouts, and a separate writable `/horizon-build` mount.

The clean `--profile m5 --clean` bundle at
`docker/artifacts/gba/builds/dbd66baf45444d7794ab8c01e558fb62/` matched the M15.3 reference build
`$EVIDENCE_DIR/hz153a/artifacts/gba/builds/6aecf2d358ff46fbb591721768606e31/`
byte for byte. Both ROM and ELF passed `cmp`. The measurements below come
from the Docker receipt. See `docker-repro.log` and `docker-cmp.log`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `2013f10698039fb2c17cb60065fae5ae76ecda19bce8513de4c23734f08e1f69` |
| ELF | 32,360,136 | `29dc548832548144beebae61642a0a9655ca9fc5989251cf50449d5f21c084cd` |
| Official HZMP1 (historical) | 9,460,296 | `1aa50bcacbc7f03531eed647ca32ae0c8d89145e9facba59d425119eff7e3d43` |

Linked ROM size is 22,054,868 bytes (21.03 MiB / 30 MiB). EWRAM uses 223,774 bytes
and IWRAM uses 28,376 bytes. SaveBlock1, SaveBlock2 and SaveBlock3 occupy 14,144,
2,544 and 4 bytes respectively. Pokémon storage occupies 34,144 bytes, with
80 bytes per boxed Pokémon. HZSV v3 has 4,096 trainer defeat bits and occupies
1,024 bytes, leaving 1,728 bytes free in SaveBlock1.

## Four-ROM HZMP1 reconstruction

The CLI used the official US Rev 0 inputs and enforced all retail pins with
`custom_inputs=false`. The DSi-signed Platinum dump normalized to the exact
NTR digest after validation. The encoder took 9.276 seconds.

| US Rev 0 source | SourceCopy bytes |
| --- | ---: |
| Emerald `BPEE` | 4,058,465 |
| FireRed `BPRE` | 756,607 |
| HeartGold `IPKE` | 234,697 |
| Platinum `CPUE` | 108,774 |

TargetCopy contributed 16,082,913 bytes and TargetInsert contributed 12,312,976 bytes.
The 13,212,816-byte action stream compressed to 9,458,878 bytes via zlib.
All six reconstructions matched the 33,554,432-byte Docker ROM byte for byte.
Four independent single-bit mutations each failed SHA-1 validation for the
affected cartridge. None produced an output file. See `hzmp-cli.log`,
`mutation-*.log`, `verify-codecs.mjs` and `hzmp-node.log`.

| Platinum variant | Python CLI | Standalone Node (v26.13.0) | Hosted Node (v26.13.0) |
| --- | --- | --- | --- |
| NTR `c5072bf5…` | Identical (`1.809 s` decode) | Identical | Identical |
| DSi-signed No-Intro `ce81046e…` | Identical (`1.800 s` decode) | Identical | Identical |

## Live libmGBA smoke and cold Continue

The NTR reconstruction booted from frame zero under libmGBA 0.10.2. Controller
input advanced through the title screen, Oak intro, Kanto selection, Pallet
House stairs, Bulbasaur selection, Silver's single visible theft and Oak's Lab
exit. Native Save wrote 131,072 bytes of FLASH1M. On close, mGBA added a
16-byte RTC footer. Continue loaded the full 131,088-byte file. Both processes
reported Pallet Town at map
`(37, 0, -1, -1)`, tile `(16, 14)`. The 1,024-byte HZSV v3 record had CRC32
`ab9cf1d5`. A fresh process resumed via Continue with the same identity, position,
save counter `1`, party of one Bulbasaur and entire HZSV record. See
`libmgba-smoke.log`.

The [M15.3 final gate](gba-m15-donor-items-evidence.md#final-gate) on this same
ROM digest separately passed 30 regional and Goldenrod cold loads across
`v1.0.0`, `v1.1.0`, `alpha-1.1.0`, `alpha-1.2.0`, `alpha-1.3.0` and
`alpha-1.4.0`. Its M14 and M15 suites also covered 11 and 42 historical
loads respectively.

## Verification summary

| Check | Result |
| --- | --- |
| Offline Docker reproduction (`--network=none --pull=never`) | Byte-identical ROM and ELF vs M15.3 build A |
| `gba_release.py verify-manifest --rom reconstructed-ntr.gba` | Pass |
| Four-ROM HZMP1 | 6/6 reconstructions and 4/4 mutation rejections |
| Live libmGBA frame-0 Save and fresh-process Continue | Pass (CRC32 `ab9cf1d5`) |
| M15.3 final gate at `7779aa0` (prior verification) | 632 Python, 215 native Horizon and 11 native HZSV checks passed |
| `release_ci.py prepare --tag alpha-1.5.0` and `package --clean` | Pass, 7/7 checksums and all 128 members in each ZIP and TAR.GZ verified |
| `make patcher-check` | 30/30 passed, including Python and Node.js |
| `make check` with the linked Docker bundle | 633/633 passed, zero failures, errors or skips |
| `python3 -B tools/gba_check.py` | 59 Markdown files, 562 local links, 421 tracked files, manifest and pins verified |
| `git diff --check` and `git diff HEAD --check` | Pass |

For full linked coverage, set `HORIZON_M57_BUNDLE`, `HORIZON_M58_BUNDLE`,
`HORIZON_M85_BUNDLE` and `HORIZON_M95_BUNDLE` to the Docker build directory
and `HORIZON_M57_BASELINE` to the historical M5.6 bundle. The default run
passed 625 tests and skipped eight linked checks. All eight passed separately
before the full linked run.
