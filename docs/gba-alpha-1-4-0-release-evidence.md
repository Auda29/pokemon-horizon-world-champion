# alpha-1.4.0 full playtest pre-release verification

This pre-release packages the verified [M13.3 Gold Candidate](gba-m13-playtest-polish-evidence.md),
combining M9.1–M9.7 (1,331 maps), M10.0–M10.5 (five-map overhaul and 42 regional polish batches),
M12.1–M12.3 (four-region progression gates, softlock fixes, guard-intercept triggers, field
obstacles, and 49 Sinnoh `MB_ROCK_CLIMB` runs), and M13.1–M13.3 (reordered reward dialogues across
all 15 early-`giveitem` NPC handoffs, 11 branching-dialogue and sequencing fixes, 27 counter and
Mart clerk facing fixes, 32 animated bilateral side-stair pairs, 79 imported PC animations, 8
selectable lifts across 35 floors, 6 animated Johto Whirlpools, train/ferry departures, 9 story
encounter cries, Sinnoh puzzle polish, 507/507 registered animated building doors with
collision-free VRAM scratch slots, and 11 Kanto Pokémon Center escalators). The published `v1.1.0`
stable release remains separate; `alpha-1.4.0` is tagged and published as a GitHub Pre-Release.

[alpha-1.4.0 manifest](../config/release-alpha-1.4.0.json) ·
[alpha-1.3.0](../config/release-alpha-1.3.0.json) ·
[alpha-1.2.0](../config/release-alpha-1.2.0.json) ·
[alpha-1.1.0](../config/release-alpha-1.1.0.json) ·
[v1.1.0](../config/release-v1.1.0.json) · [v1.0.0](../config/release-v1.0.0.json) ·
[Input pins](../config/multirom-inputs.json) · [Patcher guide](multirom-patcher.md)

## Offline Docker reproduction

The verification root is `.local/artifacts/alpha_1_4_0/release/`. The local Linux/amd64
image `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`)
ran with `--network=none --pull=never`, a read-only repository mount including all six
pinned checkouts, and an isolated writable `/horizon-build` volume.

The clean `--profile m5` bundle at
`docker/artifacts/gba/builds/f0ddfbb437c6478e97ee3d788c66f00b/` compared byte-for-byte
equal (`cmp`) with the M13.3 clean builds (`2ed70c33…` and `320e2714…`).

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `97cebb3d5e4cd8ef73eb3efdf6c511e57677ba2300700448602fa50307b9e291` |
| ELF | 31,687,784 | `188fa700a49d2e00131440e32bb2aa479784bb601f4657338bd786a49845073d` |
| Official HZMP1 (historical) | 9,318,915 | `bbef1c42c9ad501913c01442fff26483b84f9a76d3016314c80a376c5c0dd116` |

Linked ROM size is 21,649,836 bytes (20.65 MiB / 30 MiB). EWRAM uses 223,774 bytes and
IWRAM uses 28,380 bytes. SaveBlock1, SaveBlock2, and SaveBlock3 occupy 14,144, 2,544,
and 4 bytes; after the 1,024-byte HZSV v3 block, 1,728 bytes remain free in SaveBlock1.

## Four-ROM HZMP1 reconstruction

The official bundle uses strict retail US Rev 0 pins with no custom-input override.

| US Rev 0 source | SourceCopy bytes |
| --- | ---: |
| Emerald `BPEE` | 4,066,989 |
| FireRed `BPRE` | 717,609 |
| HeartGold `IPKE` | 216,611 |
| Platinum `CPUE` | 108,565 |

TargetCopy contributed 16,396,248 bytes and TargetInsert contributed 12,048,410 bytes.
The 12,900,550-byte action stream compressed to 9,317,497 bytes via zlib. Both Platinum
editions reconstructed the exact 33,554,432-byte ROM across all three decoders, and
separate single-bit mutations in each of the four input ROMs failed SHA-1 verification
with no output written.

| Platinum variant | Python CLI | Standalone Node (v26.13.0) | Hosted Node (v26.13.0) |
| --- | --- | --- | --- |
| NTR `c5072bf5…` | Identical (`1.784 s` decode) | Identical | Identical |
| DSi-signed No-Intro `ce81046e…` | Identical (`1.818 s` decode) | Identical | Identical |

## Live libmGBA smoke and cold Continue

The reconstructed NTR ROM booted from frame zero under libmGBA 0.10.2 through the
Horizon title screen, Oak intro, Kanto region selection, animated Pallet House stairs,
Oak's starter ceremony with Silver's single visible theft, Bulbasaur selection, animated
Oak's Lab door exit, and native in-game Save in Pallet Town at tile `(16, 14)` (FLASH1M
`131,072` bytes, HZSV v3 `1,024` bytes, CRC32 `7fa85cc6`). A separate fresh libmGBA
process resumed via Continue with identical identity, position, party, save counter `1`,
and HZSV v3 digest.

Combined with the [M13.3 legacy verification](gba-m13-playtest-polish-evidence.md),
all 25 cold Continues across `v1.0.0`, `v1.1.0`, `alpha-1.1.0`, `alpha-1.2.0`, and
`alpha-1.3.0` plus 10 obstacle-overlap saves pass on this exact ROM digest.

## Verification summary

| Check | Result |
| --- | --- |
| Offline Docker reproduction (`--network=none --pull=never`) | Byte-identical ROM & ELF vs M13.3 clean builds |
| `gba_release.py verify-manifest --rom reconstructed-ntr.gba` | Pass |
| `release_ci.py prepare --tag alpha-1.4.0` & `package` | Pass (`7/7` SHA256SUMS + ZIP & TAR.GZ kit verified) |
| `make patcher-check` (Python + Node.js standalone & hosted) | Pass |
| `test_gba_release_site.py`, `test_gba_m6_release.py`, `test_gba_m7_multirom_patcher.py` | Pass |
| `tools/gba_check.py` | Pass (all Markdown files, local links, manifest & pins OK) |
| M13.3 full `make check` & 32-suite Final Gate (`2812258`) | `608/608` Python, `217/217` native, `0` failures |
| Live libmGBA Frame-0 Save + fresh-process Continue | Pass (`CRC32 7fa85cc6`) |
