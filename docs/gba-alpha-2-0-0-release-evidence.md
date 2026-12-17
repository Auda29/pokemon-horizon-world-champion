# alpha-2.0.0 playtest pre-release verification

Superseded by [alpha-2.1.0](gba-alpha-2-1-0-release-evidence.md). This historical kit packages [M16.8](gba-m16-parity-evidence.md) at `2581fae` with
no changes to the game. The English-language cartridge contains 1,354 maps,
32 Gyms and the four-professor World Championship finale. The linked Pokédex
audit covers **484/484 National** and **209/209 Hoenn** in one save for all
81 starter combinations with both Dojo choices. Nine Mythical Island quests
remain on the [v2.1 backlog](milestones.md). Stable v2.0.0 awaits the full
four-region human playtest and sign-off. Stable v1.1.0 remains separate.

[Release manifest](../config/release-alpha-2.0.0.json) ·
[Input pins](../config/multirom-inputs.json) ·
[Previous kit](gba-alpha-1-5-0-release-evidence.md) ·
[Reproduction commands](build-and-release.md#build-offline-with-docker)

## Offline Docker reproduction

The Linux/amd64 image `horizon-release:v1.1.0` had local image ID
`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`.
Docker ran with `--network=none --pull=never`, a read-only checkout including
the pinned engine and five donors, and a writable `/horizon-build`.
The release command was `python3 tools/gba_build.py build --clean --profile m5`.

The Docker bundle `15c8deac850646bea1b4afcc43109f07` matched M16.8 Build A
`d5943db99c3d4f64a3118618e7833a91` byte for byte. Both ROM and ELF passed
`cmp` and SHA-256 checks. The receipts agree on every measured value.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `e22de93f64c6b41ea529669031f6492f36b9ed0905d06ca6e920a2fe916c775e` |
| ELF | 32,506,368 | `f15e04093d137319cfc5b1aa289acf60f06e1bef8f07b403b56c16a8c97a1683` |
| Official HZMP1 (historical) | 9,501,580 | `f4ada9165c04dae0f96b22e6e7af88a7340cdd756d610999d521f61a21247f25` |

| Resource | Used | Ceiling |
| --- | ---: | ---: |
| Linked ROM | 22,153,908 | 31,457,280 |
| EWRAM | 223,770 | 262,144 |
| IWRAM | 28,376 | 32,768 |
| SaveBlock1 | 14,144 | 15,872 |
| SaveBlock2 | 2,544 | 3,968 |
| SaveBlock3 | 4 | 1,624 |
| Pokémon storage | 34,144 | 35,712 |

Boxed Pokémon occupy 80 bytes each. SaveBlock1 retains 1,728 bytes of headroom
after the 1,024-byte HZSV v3 record with 4,096 trainer bits, 1,216 item flags
and 66 reserved zero bytes. Both inspectors retain the M16 transfer ranges
through `0x24e59` and `0x2543a`, map group bounds 90 and 59, and heal IDs
128–132 in their respective regions.

## Four-ROM HZMP1

All four US Rev 0 inputs passed the retail checks with `custom_inputs=false`.
The two accepted Platinum images passed their individual SHA-1 checks before
normalization. The Python encoder produced the following SourceCopy counts.

| Slot | Game code | Copied bytes |
| --- | --- | ---: |
| Emerald | BPEE | 4,070,618 |
| FireRed | BPRE | 755,181 |
| HeartGold | IPKE | 254,025 |
| Platinum | CPUE | 110,749 |

TargetCopy contributed 15,987,165 bytes and TargetInsert 12,376,694 bytes.
The 13,281,659-byte action stream compressed to 9,500,162 bytes with zlib.
The [CLI and browser instructions](multirom-patcher.md) list all input hashes.

| Platinum variant | Python CLI | Standalone Node v26.13.0 | Hosted Node v26.13.0 |
| --- | --- | --- | --- |
| NTR decrypted `c5072bf5…` | Identical | Identical | Identical |
| DSi-signed No-Intro `ce81046e…` | Identical | Identical | Identical |

All six outputs matched the Docker ROM byte for byte. The hosted codec used a
local response for the pinned URL. A single bit flipped halfway through each
input independently produced four SHA-1 rejections, each with the other three
slots verified and no output written.

## Live save and cold Continue

The NTR reconstruction booted at frame zero under libmGBA 0.10.2. Controller
input advanced through Oak’s introduction, the Kanto start and Bulbasaur
selection. After leaving the lab, the native Save command wrote 131,072 bytes
of FLASH1M. The emulator appended a 16-byte RTC footer. A second process used
Continue on that file. Trainer identity, party, map, position, counter and
the entire HZSV record matched the original save. Both processes reported
Pallet Town, tile (16, 14), one Bulbasaur, save counter 1 and CRC32 `ab9cf1d5`.

The showcase uses six live libmGBA frames from the Docker ROM. Each full
240 × 160 frame was exported at 720 × 480 with nearest-neighbor sampling.
All six passed a pixel comparison against 3× scaling.

The [M16.8 matrix](gba-m16-parity-evidence.md#m168-verification-matrix)
separately passed 35/35 historical Continues across seven releases from
v1.0.0 through alpha-1.5.0, covering the four regions and Goldenrod. It also
passed 745/745 M5 release checks and 228 Horizon and 11 HZSV native tests.

## Release assets and checks

The public kit contains exactly eight files. The standalone HTML download
embeds the verified HZMP1. Both archives preserve the source HTML and keep
the patch separate in `docs/patches/`.

- `pokemon-horizon-world-champion-alpha-2.0.0.hzmp`
- `horizon-patcher.html`
- `multirom-inputs.json`
- `release-alpha-2.0.0.json`
- `pokemon-horizon-world-champion-alpha-2.0.0-tools.zip`
- `pokemon-horizon-world-champion-alpha-2.0.0-tools.tar.gz`
- `RELEASE_NOTES.md`
- `SHA256SUMS.txt`

Reproduce the package with [the kit commands](build-and-release.md#verify-the-playtest-kit).
For linked host tests point `HORIZON_M57_BUNDLE`, `HORIZON_M58_BUNDLE`,
`HORIZON_M85_BUNDLE`, `HORIZON_M95_BUNDLE`, `HORIZON_M161_BUNDLE` and
`HORIZON_M164_BUNDLE` through `HORIZON_M167_BUNDLE` at the Docker bundle.
Set `HORIZON_M57_BASELINE` to the historical M5.6 bundle.

| Check | Result |
| --- | --- |
| Docker ROM and ELF vs Build A | Both identical |
| HZMP1 and single-bit rejection | 6/6 exact outputs, 4/4 rejections |
| Native Save and fresh-process Continue | HZSV CRC32 `ab9cf1d5` |
| `gba_release.py verify-manifest` on reconstructed ROM | Pass |
| Standalone download under Node with a simulated DOM and networking disabled | 2/2 Platinum variants, embedded patch, exact ROM downloads |
| Linked `make check` | 664/664 passed, no skips |
| `make patcher-check` | 30/30 passed |
| `python3 tools/gba_check.py` | 61 Markdown files and 600 local links, manifest and input pins validated |
| `release_ci.py prepare` and `package --clean` | Eight assets, 7/7 checksums, 143/143 members in each archive matched the checkout |
| `git diff --check` and `git diff HEAD --check` | Pass |
