# M11 · alpha-1.1.0 playtest verification

This private pre-release packages the [M9.7 Gold Candidate](gba-m9-7-consistency-evidence.md)
at `e63bed5`. It includes the [four-region expansion](gba-m9-world-expansion-evidence.md)
and 102 new maps for a total of 1,331. The published v1.1.0 remains separate.
The packaging run created no commit, tag or GitHub Release. Push publication
still matches only `v[0-9]*`. The alpha is for owner playtesting.

[Alpha manifest](../config/release-alpha-1.1.0.json) ·
[v1.1.0](../config/release-v1.1.0.json) · [v1.0.0](../config/release-v1.0.0.json) ·
[Input pins](../config/multirom-inputs.json) · [Patcher guide](multirom-patcher.md)

## Offline Docker reproduction

The verification root is `.local/artifacts/m11_alpha/release/`. The existing
Linux/amd64 image `horizon-release:v1.1.0` had image ID
`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`.
The [Docker recipe](../docker/Dockerfile.release) SHA-256 was
`4320ac640d964c11eed33e422b5f15ce6d5ff2f548a8ec1ba37e77755f782650`.
The invocation used `--network=none --pull=never`, a read-only workspace
including all donor checkouts and a separate writable `/horizon-build`.
The original terminal connection ended during conversion. The same container
continued. Its inspect record, output and final comparisons are in
`docker-repro.log`.

The clean `--profile m5` receipt is under
`docker/artifacts/gba/builds/52f60c4a8a3941429cd562937a3a9058/`.
Both files compared equal with `cmp` against
`.local/artifacts/gba/builds/59bb7f855b9046618c9b4981986aba0a/`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Padded ROM | 33,554,432 | `60a9413926c7a69a68aa52a312e84ef8342bccff2dd63f788485a1efbe9a4460` |
| ELF | 31,513,988 | `00bf3ecab2244dd534839e5d1431845f2b536acb8f8ac1aa128fa224bd893bbc` |
| Official HZMP1 (`pokemon-horizon-world-champion-alpha-1.1.0.hzmp`, superseded by [alpha-1.2.0](gba-alpha-1-2-0-release-evidence.md)) | 9,263,159 | `33a1e9ac41f1b8a1ed9edc3ef01862b20caabcc20c733a9940cd5da6815991ab` |

The linked size is 21,535,012 bytes. EWRAM uses 223,762 bytes and IWRAM
28,384. SaveBlock1, SaveBlock2 and SaveBlock3 use 14,144, 2,544 and 4 bytes.
The 1,024-byte HZSV v3 record leaves 1,728 bytes free in SaveBlock1.

## Four-ROM reconstruction

The initially supplied Emerald file failed the required SHA-1 check
(`4c743011d7f9af0fbc1ef1de7bff157dde718f56`, five differing bytes).
The M8.6 local Emerald reference under `.local/vanilla-emerald/pokeemerald/`
matched `f3ae088181bf583e55daf962a92bb46f4f1d07b7` and supplied the Emerald
slot instead. The original was left intact. The bundle uses strict retail pins,
with no custom-input override. See `emerald-mismatch.log` and `hzmp-cli.log`.

| US Rev 0 source | SourceCopy bytes |
| --- | ---: |
| Emerald BPEE | 4,007,615 |
| FireRed BPRE | 722,337 |
| HeartGold IPKE | 231,204 |
| Platinum CPUE | 85,553 |

TargetCopy contributed 16,558,098 bytes and TargetInsert 11,949,625 bytes.
The 12,797,495-byte action stream compressed to 9,261,741 bytes.
The CLI validated both sets of inputs, inspected the shared HZMP1 manifest,
applied the bundle and compared the full outputs. Separate one-bit mutations
of each of the four input files failed SHA-1 verification with no output.

| Platinum variant | Python CLI | Standalone Node | Hosted Node |
| --- | --- | --- | --- |
| NTR `c5072bf5…` | Identical, 1.762 s decode | Identical | Identical |
| DSi-signed No-Intro `ce81046e…` | Identical, 1.767 s decode | Identical | Identical |

All six reconstructions match the padded ROM above. Node.js v26.13.0 used
the actual bundle and both codecs. The hosted loader received the file
through a local same-origin response stub and verified size and SHA-256.
See `hzmp-node.log`.

## Cold Continue and browser inspection

The reconstructed NTR ROM started at frame zero under libmGBA 0.10.2.
New Game, Oak, Kanto selection, Bulbasaur and a native Save in Pallet Town
were followed by Continue in a second process. Identity, position (16, 14),
party, flags and counter 1 matched. Both processes read HZSV v3 CRC32
`ab9cf1d5` from FLASH1M. The legacy fixture harness was restarted with a
multiprocessing entry guard after its initial setup failed. The completed
run is in `libmgba-smoke.log`.

For each old release, the M9.5 live fixture writer started the hash-checked
old ROM, staged regional progress and wrote a native battery save. A fresh
process resumed each file in the reconstructed alpha and compared HZSV,
identity, location and party data before checking overworld control.

| Old release | Johto | Kanto | Hoenn | Sinnoh |
| --- | --- | --- | --- | --- |
| v1.0.0 | Pass | Pass | Pass | Pass |
| v1.1.0 | Pass | Pass | Pass | Pass |

Hoenn and Sinnoh home banks were staged for coverage. New Game offers Johto
and Kanto. These eight generated saves do not replace a human playtest.

Both JavaScript inspectors read these eight files and copies with a 16-byte
RTC footer. Independent in-memory fixtures cover rotated sectors, generation
parity and rollover, bad signatures, IDs, checksums and CRCs, invalid fields,
unsupported versions, retail Emerald, World Stadium, a full badge set and
title history. The download test compares raw bytes and the new basename.
The four cartridge slots have English and German tests for region, game,
revision, size, SHA-1 and CRC32. The site includes eight visually inspected
720 × 480 M9.6 frames across all four regions. No ROMs or saves enter the kit.

In a separate Node run, both interfaces rejected the actual mismatched
Emerald file and reported BPEE, Rev 0, 16,777,216 bytes, its SHA-1 and
CRC32 `5df70329` in English and German. Both inspectors also processed
the new alpha save and the eight legacy files, each with and without RTC.
All 36 blob downloads kept the original bytes and used
`pokemon-horizon-world-champion-alpha-1.1.0.sav`. The region lookup was
checked against all 1,331 linked map headers, stable transfer bindings and
127 heal indices. See `inspect-live.log`. These are Node checks of the
browser code, including local file selection and download handlers.

## Sequential verification

The private release kit is under `.local/artifacts/m11_alpha/release-kit/`.
The four-core host ran the following checks one at a time. The complete
run is recorded in `suites.log` in the verification root. The test counts
are per invocation and overlap. Every command exited successfully.

| Step | Passed | Skipped | Failed | Log |
| --- | ---: | ---: | ---: | --- |
| 1. Manifest against engine lock | 1 | 0 | 0 | `manifest.log` |
| 2. Standard-library prepare for `alpha-1.1.0` | 1 | 0 | 0 | `release-ci.log` |
| 3. Package, seven SHA-256 checks and two extracted archives | 10 | 0 | 0 | `release-ci.log` |
| 4. `make patcher-check` | 30 | 0 | 0 | `patcher-check.log` |
| 5. Release website | 17 | 0 | 0 | `release-site-tests.log` |
| 6. M6 release | 20 | 0 | 0 | `m6-tests.log` |
| 7. `make check` unit tests | 556 | 8 | 0 | `make-check.log` |
| 8. Standard-library discovery with local sources | 450 | 114 | 0 | `stdlib.log` |
| 9a. Asset-free repository check | 1 | 0 | 0 | `asset-free.log` |
| 9b. Asset-free standard-library discovery | 416 | 142 | 0 | `asset-free.log` |
| 9c. Asset-free patcher | 29 | 1 | 0 | `asset-free.log` |
| 9d. Asset-free manifest | 1 | 0 | 0 | `asset-free.log` |
| Supplemental linked-build tests from step 7 | 8 | 0 | 0 | `linked-tests.log` |

The eight optional tests from step 7 passed with explicit M5.7, M5.8,
M8.5 and M9.5 bundle variables pointing at the offline Docker build. The
M5.7 comparison also used the hash-checked M5.6 reference documented in
M9.7. This covers all 564 local tests. The standard-library and asset-free
runs omit checks that require optional dependencies or private inputs.

The snapshot included the proposed changes, excluded `.local/`, local agent
settings and private binaries, and was removed on exit. Its repository
check validated 363 files, 50 Markdown documents and 483 local links. Only
the private mGBA fixture case was skipped in its patcher suite.

The ZIP and TAR.GZ were each extracted into temporary storage. All 108
members matched their source files byte for byte. All 417 local links in
the 48 Markdown files resolved in each extracted archive. After recording
these results, the archives were rebuilt and checked again with the
completed evidence included.
