# alpha-1.3.0 full playtest pre-release verification

This pre-release packages the verified [M12.3 Gold Candidate](gba-m12-playtest-polish-evidence.md),
combining M9.1–M9.7 (1,331 maps), M10.0–M10.5 (five-map overhaul and 42 regional polish batches),
and M12.1–M12.3 (four-region progression gates, softlock fixes, Indigo floor cleanup, active
guard-intercept triggers, 32 Kanto Cut trees, 248 repaired/appended Johto and Sinnoh field
obstacles, and 49 Sinnoh `MB_ROCK_CLIMB` runs across 23 maps). The published `v1.1.0` stable
release remains separate; `alpha-1.3.0` is tagged and published as a GitHub Pre-Release.

[alpha-1.3.0 manifest](../config/release-alpha-1.3.0.json) ·
[alpha-1.2.0](../config/release-alpha-1.2.0.json) ·
[alpha-1.1.0](../config/release-alpha-1.1.0.json) ·
[v1.1.0](../config/release-v1.1.0.json) · [v1.0.0](../config/release-v1.0.0.json) ·
[Input pins](../config/multirom-inputs.json) · [Patcher guide](multirom-patcher.md)

## Offline Docker reproduction

The verification root is `.local/artifacts/alpha_1_3_0/release/`. The local Linux/amd64
image `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`)
ran with `--network=none --pull=never`, a read-only repository mount including all six
pinned checkouts, and an isolated writable `/horizon-build` volume.

The clean `--profile m5` bundle at
`docker/artifacts/gba/builds/dcef01ed6e62442aacefa11b3deffc95/` compared byte-for-byte
equal (`cmp`) with the M12.3 clean build
`.local/artifacts/gba/builds/5f9f144222684badb0ea6bddf25b5cf4/`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `c5800f3a5735ede4089af24df751251ace2128c3924955d8120e92394d1d7a77` |
| ELF | 31,615,192 | `97fe9e335ee5511df0e448c8f9b71d30563b1cfd7fbc9f86a25d3e61765a4817` |
| Official HZMP1 (historical) | 9,295,160 | `015d52cde54a419aaf5130e5aaceb2176257e94cd0e07f39e1ff416f30718b0f` |

Linked ROM size is 21,593,732 bytes (20.59 MiB / 30 MiB). EWRAM uses 223,774 bytes and
IWRAM uses 28,376 bytes. SaveBlock1, SaveBlock2, and SaveBlock3 occupy 14,144, 2,544,
and 4 bytes; after the 1,024-byte HZSV v3 block, 1,728 bytes remain free in SaveBlock1.

## Four-ROM HZMP1 reconstruction

The official bundle uses strict retail US Rev 0 pins with no custom-input override.

| US Rev 0 source | SourceCopy bytes |
| --- | ---: |
| Emerald `BPEE` | 4,021,919 |
| FireRed `BPRE` | 723,169 |
| HeartGold `IPKE` | 237,753 |
| Platinum `CPUE` | 102,530 |

TargetCopy contributed 16,446,946 bytes and TargetInsert contributed 12,022,115 bytes.
The 12,875,000-byte action stream compressed to 9,293,742 bytes via zlib. Both Platinum
editions reconstructed the exact 33,554,432-byte ROM across all three decoders, and
separate single-bit mutations in each of the four input ROMs failed SHA-1 verification
with no output written.

| Platinum variant | Python CLI | Standalone Node (v26.13.0) | Hosted Node (v26.13.0) |
| --- | --- | --- | --- |
| NTR `c5072bf5…` | Identical (`1.826 s` decode) | Identical | Identical |
| DSi-signed No-Intro `ce81046e…` | Identical (`1.778 s` decode) | Identical | Identical |

## Live libmGBA smoke and cold Continue

The reconstructed NTR ROM booted from frame zero under libmGBA 0.10.2 through the
Horizon title screen, Oak intro, Kanto region selection, Oak's starter ceremony with
Silver's single visible theft, Bulbasaur selection, and native in-game Save in Pallet
Town at tile `(16, 14)` (FLASH1M `131,072` bytes, HZSV v3 `1,024` bytes, CRC32
`ab9cf1d5`). A separate fresh libmGBA process resumed via Continue with identical
identity, position, party, save counter `1`, and HZSV v3 digest.

Combined with the [M12.3 legacy verification](gba-m12-playtest-polish-evidence.md),
all 20 cold Continues from `v1.0.0`, `v1.1.0`, `alpha-1.1.0`, and `alpha-1.2.0` plus
8 obstacle-overlap saves pass on this exact ROM digest.

## Verification summary

| Check | Result |
| --- | --- |
| Offline Docker reproduction (`--network=none --pull=never`) | Byte-identical ROM & ELF vs M12.3 clean builds |
| `gba_release.py verify-manifest --rom reconstructed-ntr.gba` | Pass |
| `release_ci.py prepare --tag alpha-1.3.0` & `package` | Pass (`7/7` SHA256SUMS + ZIP & TAR.GZ `114` files / `52` Markdown / `447` links) |
| `make patcher-check` (Python + Node.js standalone & hosted) | `30` passed, `0` failed |
| `test_gba_release_site.py` | `17` passed, `0` failed |
| `test_gba_m6_release.py` | `20` passed, `0` failed |
| `tools/gba_check.py` | `54` Markdown files, `515` local links, `385` tracked files, manifest & pins OK |
| M12.3 full `make check` (`ce25050`) | `587/587` passed, `0` failed |
| Live libmGBA Frame-0 Save + fresh-process Continue | Pass (`CRC32 ab9cf1d5`) |
