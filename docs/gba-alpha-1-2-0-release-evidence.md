# alpha-1.2.0 full playtest pre-release verification

This pre-release packages the verified [M10.5 Gold Candidate](gba-m10-playtest-evidence.md),
combining the complete [M9.1–M9.7 four-region expansion](gba-m9-world-expansion-evidence.md)
(1,331 maps) with the M10.0 five-map overhaul and 42 M10.1–M10.5 regional polish batches.
The published `v1.1.0` stable release remains separate; `alpha-1.2.0` is tagged and
published as a GitHub Pre-Release.

[alpha-1.2.0 manifest](../config/release-alpha-1.2.0.json) ·
[alpha-1.1.0](../config/release-alpha-1.1.0.json) ·
[v1.1.0](../config/release-v1.1.0.json) · [v1.0.0](../config/release-v1.0.0.json) ·
[Input pins](../config/multirom-inputs.json) · [Patcher guide](multirom-patcher.md)

## Offline Docker reproduction

The verification root is `.local/artifacts/alpha_1_2_0/release/`. The local
Linux/amd64 image `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`)
ran with `--network=none --pull=never`, a read-only repository mount including all six
pinned checkouts, and an isolated writable `/horizon-build` volume.

The clean `--profile m5` bundle at
`docker/artifacts/gba/builds/e1609f4c68c1417fa2a74bdabd5dd9a9/` compared byte-for-byte
equal (`cmp`) with the M10.5 Clean 2 build
`.local/artifacts/gba/builds/63d6136e6d374e69b44b6350dc946a7b/`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `f71788cf4dd0cdd24ace56e779bb7a98c604cbf4aa1ccfe9146b56b65e268dc2` |
| ELF | 31,593,232 | `3d1a7260a01d4cfc53cc957fce8877b0e17af0a3c1c23529ee1ac32e2d71a59e` |
| Official HZMP1 (historical) | 9,289,818 | `8ed8b24ab4d4943d8377111aab6f6154a992bd243fa66ea919efe682426364e2` |

Linked ROM size is 21,578,720 bytes (20.58 MiB / 30 MiB). EWRAM uses 223,766 bytes and
IWRAM uses 28,376 bytes. SaveBlock1, SaveBlock2, and SaveBlock3 occupy 14,144, 2,544,
and 4 bytes; after the 1,024-byte HZSV v3 block, 1,728 bytes remain free in SaveBlock1.

## Four-ROM HZMP1 reconstruction

The official bundle uses strict retail US Rev 0 pins with no custom-input override.

| US Rev 0 source | SourceCopy bytes |
| --- | ---: |
| Emerald `BPEE` | 4,037,408 |
| FireRed `BPRE` | 727,446 |
| HeartGold `IPKE` | 264,028 |
| Platinum `CPUE` | 107,369 |

TargetCopy contributed 16,402,019 bytes and TargetInsert contributed 12,016,162 bytes.
The 12,880,409-byte action stream compressed to 9,288,400 bytes via zlib. Both Platinum
editions reconstructed the exact 33,554,432-byte ROM across all three decoders, and
separate single-bit mutations in each of the four input ROMs failed SHA-1 verification
with no output written.

| Platinum variant | Python CLI | Standalone Node (v26.13.0) | Hosted Node (v26.13.0) |
| --- | --- | --- | --- |
| NTR `c5072bf5…` | Identical (`1.806 s` decode) | Identical | Identical |
| DSi-signed No-Intro `ce81046e…` | Identical (`1.767 s` decode) | Identical | Identical |

## Live libmGBA smoke and cold Continue

The reconstructed NTR ROM booted from frame zero under libmGBA 0.10.2 through the
Horizon title screen, Oak intro, Kanto region selection, Oak's starter ceremony with
Silver's single visible theft, Bulbasaur selection, and native in-game Save in Pallet
Town at tile `(16, 14)` (FLASH1M `131,072` bytes, HZSV v3 `1,024` bytes, CRC32
`ab9cf1d5`). A separate fresh libmGBA process resumed via Continue with identical
identity, position, party, save counter `1`, and HZSV v3 digest.

Combined with the [M10.5 legacy verification](gba-m10-playtest-evidence.md#cold-continue-on-clean-2),
all 15 cold Continues from `v1.0.0`, `v1.1.0`, and `alpha-1.1.0` across Johto, Kanto,
Hoenn, Sinnoh, and Goldenrod pass on this exact ROM digest.

## Verification summary

| Check | Result |
| --- | --- |
| Offline Docker reproduction (`--network=none --pull=never`) | Byte-identical ROM & ELF vs M10.5 Clean 2 |
| `gba_release.py verify-manifest --rom reconstructed-ntr.gba` | Pass |
| `release_ci.py prepare --tag alpha-1.2.0` & `package` | Pass (`7/7` SHA256SUMS + ZIP & TAR.GZ `111` files / `50` Markdown / `433` links) |
| `make patcher-check` (Python + Node.js standalone & hosted) | `30` passed, `0` failed |
| `test_gba_release_site.py` | `17` passed, `0` failed |
| `test_gba_m6_release.py` | `20` passed, `0` failed |
| `tools/gba_check.py` | `52` Markdown files, `500` local links, `374` tracked files, manifest & pins OK |
| `make check` | `579` tests (`8` optional explicit-bundle tests skipped, covered in M10.5), `0` failed |
| Live libmGBA Frame-0 Save + fresh-process Continue | Pass (`CRC32 ab9cf1d5`) |
