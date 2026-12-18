# alpha-2.2.0 Public Alpha verification

Superseded by the [beta-3.0.0 Public Beta candidate](gba-beta-3-0-0-release-evidence.md). This historical kit packages M17.3 and M17.4 at `0c58224`. The English game spans 1,354 maps,
32 Gyms and four regions. The full human playthrough and sign-off for
stable v2.0.0 are still pending.

[Release manifest](../config/release-alpha-2.2.0.json) ·
[Current input pins](../config/multirom-inputs.json) ·
[Previous kit](gba-alpha-2-1-0-release-evidence.md) ·
[Reproduction commands](build-and-release.md#build-offline-with-docker)

## Changes since the previous kit

- **M17.3** (`f0dd23f`) protects all seven fossils and the Odd Keystone
  from sale and disposal. The Fossil Maniac behind his Route 114 house
  replaces missing Root or Claw Fossils from older saves. Checks include
  held items in PC boxes and Day Care, Devon revival and Pokédex status.
- **M17.4** (`0c58224`) finds more matches in verified cartridge dumps
  and emits `SourceCopy` references using the existing HZMP1 format.
  Both browser patchers keep the same decoder, ZIP detection, trimmed
  NDS guidance and local .sav/.srm support.
- **Public Alpha** downloads use the exact release tag. The manual release
  workflow supports prereleases and keeps publication opt-in for alphas.
  The bilingual site recommends desktop browsers and explains mobile
  memory limits.

The [player guide](player-guide.md) covers the single-save goals of
484/484 National and 209/209 Hoenn entries. Nine Mythical Island quests
remain on the [v2.1 backlog](milestones.md). The six showcase screenshots
retain their original [M16.8 provenance](gba-alpha-2-0-0-release-evidence.md).

## Local builds and offline Docker reproduction

All three builds used `python3 tools/gba_build.py build --clean --profile m5`.
The existing clean M17.3 control A (`d2cafe774c0f44c5b3b371e6b20e5565`) and
fresh local control B (`55c7cb5e3b7649d1b28d3ae64db5c739`) matched the
offline Docker build (`10157d4581f54b04a519f3aa89ec99b1`). Both ROM and
ELF passed byte comparison and SHA-256 verification. All three receipts
agree on the measurements, compiler, upstream revision and five donor pins.
The build runner, patches, overlay, converter and M5 data hashes in
control A also match this checkout. The compiler was `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`.

The Linux/amd64 image `horizon-release:v1.1.0` had digest
`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`.
Docker ran with `--network=none --pull=never`, a read-only checkout at
`/workspace` and a separate writable `/horizon-build`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `1b5448ee90b1c36f100f544ae63edac08c6689be99cc8c0d0a7fbc22f572b9ad` |
| ELF | 32,507,152 | `349310489497163a668007bba3faf3a0af1ccbaf42fa8b8d7e3470db1990e3ea` |
| Historical HZMP1 | 9,304,560 | `bc3d33a44d1982d4919a232834d4aa750a9c3b943e8eb3eec1e59c72a9f25337` |

| Resource | Used (bytes) | Ceiling (bytes) |
| --- | ---: | ---: |
| Linked ROM | 22,155,152 | 31,457,280 |
| EWRAM | 223,770 | 262,144 |
| IWRAM | 28,376 | 32,768 |
| SaveBlock1 | 14,144 | 15,872 |
| SaveBlock2 | 2,544 | 3,968 |
| SaveBlock3 | 4 | 1,624 |
| Pokémon storage | 34,144 | 35,712 |

Boxed Pokémon occupy 80 bytes each. SaveBlock1 retains **1,728 bytes**
after the 1,024-byte HZSV v3 record with 4,096 trainer bits, 1,216 item flags
and 66 reserved zero bytes.

## Four-ROM HZMP1

The [Python CLI](multirom-patcher.md#command-line-patcher) created an
official bundle with `custom_inputs=false`. Both Platinum images passed
their own retail SHA-1 check before normalization.

| US Rev 0 input | Code | SHA-1 | SourceCopy bytes |
| --- | --- | --- | ---: |
| Emerald | BPEE | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` | 5,344,215 |
| FireRed | BPRE | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` | 637,082 |
| HeartGold | IPKE | `30793e274fb4c7ba070ae226edbdfe355504b1f5` | 168,653 |
| Platinum | CPUE | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` | 23,486 |

The DSi-signed Platinum image (`ce81046eda7d232513069519cb2085349896dec7`)
produced the same output as the NTR image above. TargetCopy contributed
17,011,567 bytes and TargetInsert 10,369,429 bytes. The
11,745,399-byte action stream compressed to 9,303,142 bytes with zlib.
The four `SourceCopy` totals sum to **6,173,436 bytes**
including reused ranges. Together the three action types account for all
33,554,432 output bytes.

### Retail literal audit

After verifying all four US Rev 0 inputs, the [audit command](multirom-patcher.md#audit-patch-literals-in-a-development-checkout)
checked each decompressed `TargetInsert` against all four normalized
dumps. The command exited successfully at the explicit 16-byte threshold.

```text
TargetInsert matches >= 16 bytes: 0 (longest reported: 0)
```

This result covers exact contiguous matches within one insert. Shorter
matches, sequences split across actions and adapted material are outside
its scope. The literals can be read without supplying a ROM. See the
[asset policy](multirom-patcher.md#asset-policy) and [credits](../CREDITS.md)
for distribution review.

### Decoder verification

| Reconstruction path | NTR | DSi-signed | Single-bit changes rejected |
| --- | --- | --- | ---: |
| Python CLI | Identical | Identical | 4/4 |
| Hosted JavaScript | Identical | Identical | 4/4 |
| Source HTML with separate patch | Identical | Identical | 4/4 |
| Kit HTML with embedded patch | Identical | Identical | 4/4 |

Each positive case compared all 33,554,432 output bytes and the ROM SHA-256.
Each negative case flipped one bit halfway through one cartridge, leaving
the other three intact. SHA-1 verification stopped assembly before output.
Node.js v26.13.0 used a local response for the hosted URL and a simulated
DOM with networking disabled for both HTML files. Instrumented file reads
confirmed one live full ROM buffer at a time in slot order during assembly
(`live=1`, `donorMiB=128`, `parallel=1`). The 128 MiB figure measures
only live input buffers. The tab also needs memory for the patch, decoded
actions, selected ranges and output.
These tests cover the browser code without measuring a physical phone.

## Live save and cold Continue

The NTR reconstruction booted at frame zero under libmGBA 0.10.2. Controller
input advanced through the title screen and Oak’s introduction to a Kanto
start with Bulbasaur. The native Save command wrote 131,072 bytes of FLASH1M
plus a 16-byte RTC footer. A fresh process resumed in Pallet Town, tile
(16, 14), with save counter 1 and HZSV CRC32 `ab9cf1d5`. Trainer identity,
party, location and the entire HZSV record matched. A separate cold Continue
also restored a copy of the previous alpha-2.1.0 Pallet Town save.

## Release assets and checks

The [packaging commands](build-and-release.md#verify-the-playtest-kit)
produce eight public assets. Only the single-file HTML download embeds
the patch. Both archives include the original source HTML and the separate
bundle under `docs/patches/`. Both contain `LICENSE` and `CREDITS.md`.
Neither the eight assets nor the archive members include ROMs, ELF files,
battery saves or BPS patches.

- `pokemon-horizon-world-champion-alpha-2.2.0.hzmp`
- `horizon-patcher.html`
- `multirom-inputs.json`
- `release-alpha-2.2.0.json`
- `pokemon-horizon-world-champion-alpha-2.2.0-tools.zip`
- `pokemon-horizon-world-champion-alpha-2.2.0-tools.tar.gz`
- `RELEASE_NOTES.md`
- `SHA256SUMS.txt`

For linked host tests point `HORIZON_M57_BUNDLE`, `HORIZON_M58_BUNDLE`,
`HORIZON_M85_BUNDLE`, `HORIZON_M95_BUNDLE`, `HORIZON_M161_BUNDLE`,
`HORIZON_M164_BUNDLE` through `HORIZON_M167_BUNDLE` and
`HORIZON_M171_BUNDLE` at the Docker bundle. Set `HORIZON_M57_BASELINE`
to the historical M5.6 bundle.

| Check | Result |
| --- | --- |
| `gba_release.py verify-manifest` on reconstructed ROM | Pass |
| `release_ci.py prepare` | alpha-2.2.0 accepted, v2.0.0 rejected |
| `release_ci.py package` | Eight assets, 7/7 checksums, 148/148 files in each archive matched the checkout |
| `make patcher-check` | 37/37 passed, no skips |
| Linked `make check` | 687/687 passed, no skips |
| `python3 tools/gba_check.py` | 63 Markdown files, 636 local links, manifest and pins validated |
| `git diff --check` | Pass |
