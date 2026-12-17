# alpha-2.1.0 playtest pre-release verification

Superseded by [alpha-2.2.0 Public Alpha](gba-alpha-2-2-0-release-evidence.md). This historical kit packages M17.2 at `4dba33c`. The English game spans 1,354 maps,
32 Gyms and four regions. The full human playthrough and sign-off for
stable v2.0.0 are still pending. The stable release at that time was v1.1.0.

[Release manifest](../config/release-alpha-2.1.0.json) ·
[Input pins](../config/multirom-inputs.json) ·
[Previous kit](gba-alpha-2-0-0-release-evidence.md) ·
[Reproduction commands](build-and-release.md#build-offline-with-docker)

## Changes since the previous kit

- **Patcher and release checks** (`1dd0d3f`). Both browser patchers read
  one cartridge at a time during assembly, detect ZIPs early and accept
  .sav and .srm battery saves. The release tag must match the manifest.
  Both archives include LICENSE and the expanded CREDITS.md.
- **M17.1** (`c7ba21d`). Trainer Hill is closed and upper floors return
  visitors to the lobby. Replacement gift fossils and Odd Keystones plus
  repeatable Incense and Ice Stone purchases protect the 484/484 route.
  Eevee’s Moss Rock and Ice Rock evolutions take priority over friendship.
  Johto and Sinnoh dialogue now reflects the available events.
- **M17.2** (`4dba33c`). At 32 badges the target rises from 66 to 70, 74
  and 78 with successive qualifications. Gym rematches reach Lv. 76 and
  regional Champions reach Lv. 85. Ho-Oh starts at Lv. 45 after Goldenrod
  Radio Tower. Lugia starts at Lv. 70 after the additional Indigo League
  win. Guest professors explain Exp. Share. Barry and Silver use scaled
  counterstarters, Mars and Jupiter each keep one signature ace, and
  Silver’s late battles have revised AI.

The [player guide](player-guide.md) covers the single-save goals of
484/484 National and 209/209 Hoenn entries. Nine Mythical Island quests
remain on the [v2.1 backlog](milestones.md). The six showcase screenshots
retain their original [M16.8 provenance](gba-alpha-2-0-0-release-evidence.md).

## Local builds and offline Docker reproduction

All three builds used `python3 tools/gba_build.py build --clean --profile m5`.
The existing M17.2 R2 control A (`db9bde9efa714baea4867671c86c2881`) and
fresh local control B (`a61a74888a6848e9890d177329856f20`) matched the
offline Docker build (`401ded777ba449f1a8b21867ceb10773`). Both ROM and
ELF passed byte comparison and SHA-256 verification. All three receipts
agree on the measurements, compiler, upstream revision and five donor pins.

The Linux/amd64 image `horizon-release:v1.1.0` had digest
`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`.
Docker ran with `--network=none --pull=never`, a read-only checkout at
`/workspace` and a separate writable `/horizon-build`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `5fda5e113422af2cdee9bd20d6bcc7455fee2aaaf37064975a21e9f0f43b1ca5` |
| ELF | 32,506,916 | `43f91e66e4f5b43f3ee7dff5694a9ec462e38394765b2c9ec0fed6dd186bea71` |
| Official HZMP1 (historical) | 9,504,294 | `faa11755a57c2eeb24234ab7b1f42072e3bcbcaa8f0ef0c71bdc0c2c20590a17` |

| Resource | Used (bytes) | Ceiling (bytes) |
| --- | ---: | ---: |
| Linked ROM | 22,154,456 | 31,457,280 |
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
| Emerald | BPEE | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` | 4,019,082 |
| FireRed | BPRE | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` | 750,742 |
| HeartGold | IPKE | `30793e274fb4c7ba070ae226edbdfe355504b1f5` | 237,374 |
| Platinum | CPUE | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` | 106,869 |

The DSi-signed Platinum image (`ce81046eda7d232513069519cb2085349896dec7`)
produced the same output as the NTR image above. TargetCopy contributed
16,062,454 bytes and TargetInsert 12,377,911 bytes. The
13,280,196-byte action stream compressed to 9,502,876 bytes with zlib.
The [asset policy](multirom-patcher.md#asset-policy) describes the literal
data in the patch and the distribution review it requires.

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
confirmed one live full ROM buffer at a time in slot order during assembly.
These tests cover the browser code without measuring a physical phone.

## Live save and cold Continue

The NTR reconstruction booted at frame zero under libmGBA 0.10.2. Controller
input advanced through the title screen and Oak’s introduction to a Kanto
start with Bulbasaur. The native Save command wrote 131,072 bytes of FLASH1M
plus a 16-byte RTC footer. A fresh process resumed in Pallet Town, tile
(16, 14), with save counter 1 and HZSV CRC32 `ab9cf1d5`. Trainer identity,
party, location and the entire HZSV record matched. A separate cold Continue
also restored a copy of the previous alpha-2.0.0 Pallet Town save.

The earlier M17.2 R2 control separately passed 745/745 M5 release checks
and 35/35 historical cold Continues from v1.0.0 through alpha-1.5.0.

## Release assets and checks

The [packaging commands](build-and-release.md#verify-the-playtest-kit)
produce eight public assets. Only the single-file HTML download embeds
the patch. Both archives include the original source HTML and the separate
bundle under `docs/patches/`.

- `pokemon-horizon-world-champion-alpha-2.1.0.hzmp`
- `horizon-patcher.html`
- `multirom-inputs.json`
- `release-alpha-2.1.0.json`
- `pokemon-horizon-world-champion-alpha-2.1.0-tools.zip`
- `pokemon-horizon-world-champion-alpha-2.1.0-tools.tar.gz`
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
| `release_ci.py prepare` | alpha-2.1.0 accepted, v2.0.0 rejected |
| `release_ci.py package` | Eight assets, 7/7 checksums, 146/146 files in each archive matched the checkout |
| `make patcher-check` | 32/32 passed, no skips |
| Linked `make check` | 677/677 passed, no skips |
| `python3 tools/gba_check.py` | 62 Markdown files, 613 local links, manifest and pins validated |
| `git diff --check` | Pass |
