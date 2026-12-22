# beta-3.3.0 Public Beta verification

**Spoiler warning.** The stack probes include late-game locations and opponents.

M20.4A verified game source `99575f3bb0967250a080c0a06a36553413ef7fe2` on 22 December 2026. The release packaging uses the resulting immutable binaries. A continuous human playthrough across all four regions and a subjective listening pass remain open.

[Release manifest](../config/release-beta-3.3.0.json) · [Previous verification](gba-beta-3-2-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Screenshot provenance](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.3.0/docs/images/screenshots/README.md)

## Clean builds and budgets

Each language reproduced its ROM and ELF byte for byte across Local A, Local B and offline Docker (6/6 builds, three per language). Each m5 build used a fresh root. German used `--lang de --strict-l10n`. The table identifies each build receipt separately because bundle IDs and environment metadata differ. The ROM and ELF hashes below apply to all three runs of the corresponding language. Linker maps differ across runs.

| Language | Run | Bundle ID | Receipt SHA-256 |
| --- | --- | --- | --- |
| EN | Local A | `93db0bed4a854d60bd4b110bee3c27c5` | `33076cdc60a8d092a439ec5474e417f52871cfc2af6fd58ccea14f6e5aa4f17b` |
| EN | Local B | `e3aba2e532644451b10334198cc71c14` | `9b188be9063fd27baf13195bcdd4b6ad4b5832e03863b38e33a99f57dccaf86c` |
| EN | Offline Docker | `a081c067aac64a728e541a43bcb2eac1` | `4929ecc37ab321e8d16511bc545e2c462bcb42f436a7b9d1bb51f8b853d3b9aa` |
| DE | Local A | `08a6ef2a7488493a881e61d478f22999` | `8d7c35c8aa7e37ff869c5e685aa3eb3c008d50c687733951cc169014aa806513` |
| DE | Local B | `551ce39f39f1489d8b16668942d90de7` | `37fdbcd25c79d40a53d34ff7d36a78ba93e7dd5ca82b1259b9890abb4d0536e6` |
| DE | Offline Docker | `33867fdd2d00411eb8279e62329f4693` | `2eb75c0ac46dfb81937812bf9ea34fab1d87412bd6fcd2129c21c50e53b54c5c` |

Both Docker runs used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`, linux/amd64, `--network=none --pull=never`). All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Each log had zero C/LTO/script warnings, 212 known upstream PNG diagnostics and four newlib diagnostics. Each local run also recorded four pkg-config lookup messages during libpng detection. Host tools linked successfully.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `pokemon-horizon-world-champion-beta-3.3.0-de.elf` | 35,171,036 | `a4c44aad890a70a548be14febd83d66d8786b76e85a3a0cae21df0ffa85cbe57` |
| `pokemon-horizon-world-champion-beta-3.3.0-de.gba` | 33,554,432 | `cf154d80d3b3fa0ddb71c7f032c851f9a5155666a107870cae9466b05bc64f87` |
| [pokemon-horizon-world-champion-beta-3.3.0-de.hzmp](patches/pokemon-horizon-world-champion-beta-3.3.0-de.hzmp) | 10,281,580 | `7ab1b673cb39c151857700716abcaf61628b7e5382e6f6cf6278c5af6a190d2e` |
| `pokemon-horizon-world-champion-beta-3.3.0-de.map` | 6,990,561 | `a8609f678cd192168abaaed9041d6f93d5b6a92302499c118eade62690ed821b` |
| `pokemon-horizon-world-champion-beta-3.3.0-en.elf` | 35,077,000 | `7aa63bd7fc19b542bcfbd4ed78b99d09396564d7e96d33393e82f7041e1235cc` |
| `pokemon-horizon-world-champion-beta-3.3.0-en.gba` | 33,554,432 | `e43afcb8a301cf104d111453f3b8caf6615664b790d92131d5f73ed4246d5b75` |
| [pokemon-horizon-world-champion-beta-3.3.0-en.hzmp](patches/pokemon-horizon-world-champion-beta-3.3.0-en.hzmp) | 9,807,913 | `d80247244455159c317fdd743e38c8b0ec757a2b4033c3dec2315f15a149d38b` |
| `pokemon-horizon-world-champion-beta-3.3.0-en.map` | 6,991,927 | `7cd94b92594dd838286c50afbed00e7873cb519c1e139b976cebaccc6d1f5546` |
| `receipt-de.json` | 10,433,539 | `8d7c35c8aa7e37ff869c5e685aa3eb3c008d50c687733951cc169014aa806513` |
| `receipt-en.json` | 10,417,552 | `33076cdc60a8d092a439ec5474e417f52871cfc2af6fd58ccea14f6e5aa4f17b` |

| Resource (bytes unless noted) | EN | DE | Budget or ABI |
| --- | --- | --- | --- |
| box_pokemon_bytes | 80 | 80 | 80 |
| ewram_used_bytes | 224526 | 224526 | 262144 |
| hzsv_v3_bytes | 1024 | 1024 | 1024 |
| hzsv_v3_trainer_defeat_bits | 4096 | 4096 | 4096 bits |
| iwram_used_bytes | 27240 | 27240 | 28224 |
| pokemon_storage_bytes | 34144 | 34144 | 35712 |
| rom_file_bytes | 33554432 | 33554432 | 33554432 |
| rom_used_bytes | 23138216 | 23232416 | 31457280 |
| save_block1_bytes | 14144 | 14144 | 15872 |
| save_block1_headroom_after_hzsv_bytes | 1728 | 1728 | ≥512 |
| save_block2_bytes | 2544 | 2544 | 3968 |
| save_block3_bytes | 4 | 4 | 1624 |

Static IWRAM fell from **27,996 B → 27,240 B** (+756 B of relief), leaving **984 B** below the static ceiling. Six buffers moved to EWRAM (+752 B). Both builds start with 5,080 B between static IWRAM and the system stack at offset 32,320. Instruction tracing and the boot sentinel passed **48/48 stack probes** (24 per language). The one-slot Continue with follower reached SP `0x030072fc`, depth 2,884 B. The minimum untouched margin was **2,196 B**, exceeding the 1,024 B guard by 1,172 B. These are sampled paths in libmGBA 0.10.2. Hardware interrupt timing may differ.

| Probe | EN depth | DE depth | EN untouched | DE untouched |
| --- | --- | --- | --- | --- |
| cold Continue | 1880 | 1880 | 3200 | 3200 |
| START and World Map | 1484 | 1484 | 3200 | 3200 |
| World Map journal through Distortion World | 1188 | 1188 | 3200 | 3200 |
| Trainer Card | 2348 | 2348 | 2732 | 2732 |
| Save | 1204 | 1144 | 2732 | 2732 |
| reload with HZSV v3 options and flags | 1880 | 1880 | 3200 | 3200 |
| battle | 2372 | 2372 | 2708 | 2708 |
| Distortion World | 2664 | 2664 | 2416 | 2416 |
| Origin Giratina | 2372 | 2372 | 2416 | 2416 |
| one-slot Continue with follower | 2884 | 2884 | 2196 | 2196 |
| Sinnoh Cynthia on Expert, 10 music tracks | 2560 | 2560 | 2196 | 2196 |
| Day Care deposit and growth | 2744 | 2744 | 2336 | 2336 |
| Day Care withdrawal and evolution | 2660 | 2660 | 2336 | 2336 |
| Day Care Move Reminder and field return | 2444 | 2444 | 2336 | 2336 |
| PC Move Items, icon load and Take | 2396 | 2396 | 2336 | 2336 |
| 32 badges and three qualifications | 2484 | 2484 | 2596 | 2596 |
| Cynthia battle through north exit | 2408 | 2408 | 2596 | 2596 |
| Red battle through north exit | 2560 | 2560 | 2520 | 2520 |
| full-Bag Hall of Fame save | 2344 | 2344 | 2520 | 2520 |
| cold Continue after the Hall save | 2328 | 2328 | 2752 | 2752 |
| late-game Career options | 2272 | 2272 | 2752 | 2752 |
| late-game Trainer Card and career summary | 2348 | 2348 | 2732 | 2732 |
| late-game Trainer Card and World Map help | 2348 | 2348 | 2732 | 2732 |
| late-game World Map and landmark status | 2272 | 2272 | 2732 | 2732 |

## Dual-language (EN and DE) localization checks

- **267/267 native ARM tests** passed (256 Horizon, 11 HZSV) on a separate clean EN m5 test tree. An earlier attempt reused a converted release tree missing test-only trainer fixtures and was excluded.
- Strict DE applied **33,793/33,793** entries and 85 localized graphics. Strict glossary lint found zero errors and warnings. Linked German DIN 5007-1 A–Z order covered 493 National and 211 Hoenn entries. Both begin with Aalabyss, Abra, Absol and end with Zwirrlicht.
- Both ROMs reached **493/493 National** and **211/211 Hoenn** on all 162 paths (81 starter combinations × two Dojo choices). Both passed 31/31 PC family release checks.
- **168/168** regional tracks per ROM passed two cycles with 1,521 parts, 1,497 recurring parts and 237,586 attacks per pass. Peak simultaneous direct-sample attacks were six. All 634 Johto and Sinnoh map headers plus Route 28 used regional music or intentional silence.
- Six live 720×480 frames show controlled verification states, scaled 3× with nearest-neighbor filtering.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `13-trainer-card-32-badges.png` | 12,686 | `70ec4c9e05ddf4b9452c85bc980a3028c48b8bea46b5b81932a40318894326e5` |
| `43-sunset-main-menu.png` | 6,421 | `58f578ac124c48cc6fc7fa45e1a429fb018e2a58bf2a5d2d25d16540248143b9` |
| `44-world-map-journal.png` | 14,386 | `d236d5a25c202961db1bed7069adf433b497522bbb72b36560b6a316d86d7577` |
| `45-de-trainer-card-32-badges.png` | 12,734 | `3eecccba614a367b358a82ee170a7629521000197c354e14c8a0ae44518290f9` |
| `46-de-sunset-main-menu.png` | 6,447 | `02b2b999f007421ded8aaf496d9d73df1dc309a0b0becdbf91a85c3a4d8adb6a` |
| `47-de-world-map-journal.png` | 14,519 | `d3308f0fc9c769c086c7a564e7b51c2b6835bff18cc63632c498ab2a1cb0cd77` |

## Four-ROM HZMP1

Both [official bundles](multirom-patcher.md) use the same [US Rev 0 inputs](../config/multirom-inputs.json) with `custom_inputs=false`. The following SHA-256 values precede normalization. The final two rows are Platinum NTR and DSi-signed respectively. The encoder used NTR. The alternate SHA-1 pin permits normalization of the DSi signature.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `pokeemerald.gba` | 16,777,216 | `a9dec84dfe7f62ab2220bafaef7479da0929d066ece16a6885f6226db19085af` |
| `firered_us_rev0.gba` | 16,777,216 | `3d0c79f1627022e18765766f6cb5ea067f6b5bf7dca115552189ad65a5c3a8ac` |
| `Pokemon HeartGold.nds` | 134,217,728 | `2767e2cb80acc206074232c10a3b74a479e45a472f2ef9f84bbfc55e36ad962d` |
| `platinum.nds` | 134,217,728 | `67de86a1bc8e7eb6479dbbbd6e8f5edfc2fa160576a38e40e06d2180ed63b110` |
| `platinum_us_rev0.nds` | 134,217,728 | `ede62292aa7f7014ff27d42097e769753380531739889c29b968b67b80f80678` |

| HZMP1 bytes | EN | DE |
| --- | --- | --- |
| Emerald SourceCopy | 5314170 | 4457094 |
| FireRed SourceCopy | 628985 | 577438 |
| HeartGold SourceCopy | 177672 | 179686 |
| Platinum SourceCopy | 24256 | 24016 |
| target_copy_bytes | 16325321 | 16677992 |
| insert_bytes | 11084028 | 11638206 |
| action_bytes | 12531830 | 13290104 |
| payload_bytes | 9806494 | 10280162 |
| Stored patch bytes | 9807913 | 10281580 |

All four [literal audits](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) returned `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This test covers individual inserts. Shorter matches and runs split across actions remain possible.

**16/16 reconstructions** matched the target bytes and hashes (EN and DE × NTR and DSi × Python CLI, hosted JS, offline JS and embedded kit). M20.4A used temporary candidate pins and Node v26.13.0. The kit embedded EN and read DE separately. **52/52 tamper checks** rejected 8 CLI and 32 Node one-bit donor changes at offset `0x10000` plus 12 Node header, manifest or payload mutations.

## Cold Continue and cross-language save compatibility

**10/10 legacy cold Continues** passed in libmGBA 0.10.2. Controller input generated fresh Johto saves on the five source versions below (EN for beta-3.2.0). Both targets restored control and preserved the 1,024-byte HZSV v3 record and all 131,072 battery bytes. RTC footers are outside that payload.

| Source | Target | Map, x, y | Counter | Party | Badges J/K/H/S | CRC32 | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| alpha-2.2.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.0.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.0.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.1 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.1 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.2.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.2.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |

**3/3 EN ↔ DE round trips** used in-game saves. Controlled setup supplied nonzero badge masks and the evolution party. Both level-15 Chikorita evolved in German using Rare Candy.

| Fixture | EN → DE | DE → EN |
| --- | --- | --- |
| Johto | 0/0/0/0, counter 1 | 0/0/0/0, counter 2 |
| Kanto | 3/5/1/7, counter 1 | 3/5/1/7, counter 2 |
| Evolution | Chikorita → Lorblatt, Leafy → Leafy | Lorblatt and Leafy preserved |

**4/4 native P2 player-name checks** passed. The newer slot had valid checksums and eight unterminated name bytes. `CheckSaveSlot` excluded it before counter comparison. With a valid older generation, status 255 restored counter 1, one party member, 3/5/1/7 badges and HZSV SHA-256 `8199efb152f5939769890436c95852422c574dc632d0ee436ca0d814ddce680e`. With only the damaged slot, status 2 suppressed Continue. Flash remained unchanged.

| Case | Status | Counter | Menu type | Field CRC | Flash unchanged |
| --- | --- | --- | --- | --- | --- |
| en-fallback | 255 | 1 | 1 | a6c2fda5 | True |
| en-single | 2 | 0 | 0 | No Continue | True |
| de-fallback | 255 | 1 | 1 | a6c2fda5 | True |
| de-single | 2 | 0 | 0 | No Continue | True |

The separate slot suites covered 289 battery images per language (7 + 25 + 257). The recorded layout and music counts below are per language, counting 95 slot cases specifying a layout and 15 restored savedMusic values. M20.4A did not run the optional exhaustive sweep. [Back up the original before upgrading](save-compatibility.md#bring-an-older-horizon-save-forward).

## Recorded native checks

```json
{
  "game_source_sha": "99575f3bb0967250a080c0a06a36553413ef7fe2",
  "rom_sha256": "e43afcb8a301cf104d111453f3b8caf6615664b790d92131d5f73ed4246d5b75",
  "elf_sha256": "7aa63bd7fc19b542bcfbd4ed78b99d09396564d7e96d33393e82f7041e1235cc",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 267,
  "stack_probes": 48,
  "stack_top_offset_bytes": 32320,
  "maximum_stack_depth_bytes": 2884,
  "stack_guard_bytes": 1024,
  "minimum_stack_margin_bytes": 2196,
  "battery_images": 289,
  "map_layout_probes": 95,
  "saved_music_ids": 15,
  "music_tracks": 168,
  "music_loops": 2,
  "resolved_sample_peak": 6,
  "patch_sha256": "d80247244455159c317fdd743e38c8b0ec757a2b4033c3dec2315f15a149d38b",
  "reconstructions": 16,
  "tamper_rejections": 52,
  "cold_continues": 10,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "languages": {
    "en": {
      "rom_sha256": "e43afcb8a301cf104d111453f3b8caf6615664b790d92131d5f73ed4246d5b75",
      "elf_sha256": "7aa63bd7fc19b542bcfbd4ed78b99d09396564d7e96d33393e82f7041e1235cc",
      "patch_sha256": "d80247244455159c317fdd743e38c8b0ec757a2b4033c3dec2315f15a149d38b",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "cf154d80d3b3fa0ddb71c7f032c851f9a5155666a107870cae9466b05bc64f87",
      "elf_sha256": "a4c44aad890a70a548be14febd83d66d8786b76e85a3a0cae21df0ffa85cbe57",
      "patch_sha256": "7ab1b673cb39c151857700716abcaf61628b7e5382e6f6cf6278c5af6a190d2e",
      "iwram_used_bytes": 27240
    }
  },
  "language_swaps": 3,
  "player_checks": 4
}
```

## Verification fingerprints

The following digests identify the legacy sources, controlled saves and supporting M20.4A records. Only the fingerprints are published. Repeated digests are listed once. Verification copies of configuration files and codecs predate the final packaging changes.

| Record | SHA-256 |
| --- | --- |
| legacy sources · `pokemon-horizon-world-champion-alpha-2.2.0.gba` | `1b5448ee90b1c36f100f544ae63edac08c6689be99cc8c0d0a7fbc22f572b9ad` |
| legacy sources · `pokemon-horizon-world-champion-beta-3.0.0.gba` | `ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a` |
| legacy sources · `pokemon-horizon-world-champion-beta-3.1.0.gba` | `2e8c965a72841bf952c024942f3f85c884e196ae3f7bdd1e0f062311097942d1` |
| legacy sources · `pokemon-horizon-world-champion-beta-3.1.1.gba` | `4443f94ddfc6f9004d8a2b1b3190b4074bf40be297b4cc0171bb274ea98d3bb1` |
| legacy sources · `pokemon-horizon-world-champion-beta-3.2.0-en.gba` | `08e981dcd2f29ffbf9ee9f043815c16df704705e2498fff260b7c80da80db92c` |
| fixtures · `alpha-2.2.0-johto.sav` | `8268936bbb57ac7755b6ab714150d923eea151c8531d434072683c7d599e0544` |
| fixtures · `beta-3.0.0-johto.sav` | `aa8940518b5f4c4376b0b27b0ba9f4828b50d0ff14d99933e56a4d2e63528197` |
| fixtures · `beta-3.1.0-johto.sav` | `7940a494edd898240990f80417d8cf28899abcdaae926c322fec1ec7db5eb577` |
| fixtures · `beta-3.1.1-johto.sav` | `2c5b5013eafc68eefa7bf58412c6c771ccee63f00b2b6ec030852aedd494cc32` |
| fixtures · `beta-3.2.0-johto.sav` | `19d254d8c0456e56cc3cf6f75be53dbfbede76717a7242bd7e3e88a0658b85c8` |
| fixtures · `sav_de.sav` | `03e20ba94079c238fe0e7d386bb9413158b0583dcf6d1a4d127bde987d83f803` |
| fixtures · `sav_en1.sav` | `6384a1631f0ce8c1d8fa399071510c1033adeeb7932aa03eafbd6823dcda85cb` |
| fixtures · `sav_evo_de.sav` | `94d1dfaaaaf30d3529915ceca2bb50ea9f218d29b5deb9533a33baa5e0da6eae` |
| fixtures · `sav_evo_en.sav` | `53eeea5db14bf26662c74aa3efecf7d109e386b7f3cecce8549a99cea55a960d` |
| fixtures · `sav_k_de.sav` | `4fc3d460fcbc1c08a858849d8d2fb6cfcb3e389e0ec54f05ea43a9d6f2e88229` |
| fixtures · `sav_k_en1.sav` | `52a4f65e53eacec0fe20337882918856d66bb37ef61a66208dfcf461c81d9167` |
| evidence · `audits.log` | `d6b216dc7456be6f7989d956f4b1d761d6bc654f4a18e49e1f22461df039ade3` |
| evidence · `check.log` | `1862830e54e68795a553bf2828bf3d23e1383730e71b4b0a78430fc86bab8708` |
| evidence · `de_docker.log` | `174a32e86fc347a61c592ffc1d894f0acec705635e4315355df87b7469682e25` |
| evidence · `de_local_a.log` | `5c0633898799b0188e6ad2482ff3a1905f9af7f05f047f3054e8085ab7c1d8fc` |
| evidence · `de_local_b.log` | `c897c7fb0666fb184ec7d718b160fffce1ee5cf1d376f16797efee0ec9487512` |
| evidence · `dex-de.log` | `254ca35b9afb49d17f70f95695039c38572e76a63f01f8054e094ebfb0977c78` |
| evidence · `docker-de.txt` | `0a23f4335415d2034eb6e486611708fc40a7b3c3df3a1b476707ac46f8a830bf` |
| evidence · `en_docker.log` | `8bec5a5f699e210d76ae3f43d7b25ae493768aef22f1362637c918e6ffd2ee1b` |
| evidence · `en_local_a.log` | `932d041174ac06274f739ee2da26caf4d123b90a1979e0a0fc1b4960d73fd6f7` |
| evidence · `en_local_b.log` | `52da90eace437262b3859d6a8ece619a29c01a816a8b9700f6aaefc6d634a66a` |
| evidence · `lint.log` | `40999e82c672190200959e58b095b1744a7d3c8f6e9b12b87087004b3e5370a3` |
| evidence · `matrix.log` | `3e274eb4da477613f272b502223e2549473426e26f47fdc91d9024298324d998` |
| evidence · `music-de.log` | `47c1081bd0c19006f48db648655dbbea1bd7ca16db61a8592054518c55545dcc` |
| evidence · `music-en.log` | `20bec180a78e251ffb6c63b83d6d63c963404eb21f188ecda8709b591c529ee1` |
| evidence · `native-invalid-preparation.log` | `acd510002a3e3f6c4d49f117c80ea1fbcf9c68a2903fb29c0583f5d8ae6aadea` |
| evidence · `native.log` | `1f47f49e7629b9b52ae58d0c576fcfedcff27e94a8286879e6462e7252faccdc` |
| evidence · `p2.log` | `e45cff062b0d0849924f9aba07a636436b6aad0a4eea82018eab0c3ba0ea509e` |
| evidence · `parity.log` | `954fa9b075aecd62357b33389fa6779d989e7705e4f25cd67b472c3c0b6142d3` |
| evidence · `patches.log` | `35c64f57c0df254b0df90522a1bfb7651c959c0feb983de3e06a09c6d2e38b46` |
| evidence · `pc-de.log` | `aa89965875db020d57ab2ef12eeb6bf4d89a997a9d35f2f36559d4ad196ffad2` |
| evidence · `prepare.log` | `96c04093e67758176620b23b027d3fcbd3a19f17478f378472f1a1b205e45079` |
| evidence · `screens.log` | `cc33c039c5a08f16f10986c3e95652bbc9d236d579708753ec7ea737ceb1ace5` |
| evidence · `serial.log` | `56b064c6f60008af95769b65a3cfd9e3402d30d988039d2144d340a26885ac8e` |
| evidence · `sort.log` | `e0a097f8ec5e176e9450f86ab4faf7027a5ca9d7a81a99a6850469244796ad61` |
| evidence · `stack-de.log` | `0ae2dbbb4ed8460d895c04f68a3d5f6ca24a95102cca9b55f50623073a29c582` |
| evidence · `stack-en.log` | `400a5fd2a62e73359dd200a0d8aff58a1f9a8f940d552389c24fafcd362a1b6f` |
| evidence · `gba-engine.lock.json` | `f905c066d08e389305f7f1012be79714f580acba2ce8397c65f8d14c95860e66` |
| evidence · `multirom-inputs.json` | `f4984824393e9b053aef114196ba017313f9fd50a319718cf988aaf45ec5592e` |
| evidence · `release-beta-3.3.0.json` | `b342be9019e9d122572e649c78852fa8cfce51b9ac95c140c74d8fa71ed1b419` |
| evidence · `patcher-app.mjs` | `216226e12160c25ccc1e03f6da82691dc2fad64c2d1af4e503b29a8d2974e0ad` |
| evidence · `embedded horizon-patcher.html` | `447cd13e554a17c4bfed1d8ddbaa2b7372c8124370deb77e43c35c3a494efb88` |
| evidence · `patcher horizon-patcher.html` | `d5e978f438f8027a3324dc79787897930c9f4ae91136b516dc483d89e9f9e403` |
| evidence · `sources.json` | `7f511f03daac75a32f7df05e9295c128a0c77b584f9a2c3f598ed20d59a348de` |
| evidence · `gba_release.py` | `aba559956030243cb6bd8f54735358ac5de13a6ffc4ef78d214e640eee5408e8` |
| evidence · `hzmp.py` | `8a29a9ca05bcd2b6c95e7e13916970886b560601d60b56c3dc31daad90ba7a9e` |
| evidence · `multirom_patcher.py` | `99d6fa747123f8542a6e528aae6ab72448c00f9041069e5e063dd3724f7f35fa` |
| auxiliary · `de-dsi.literal.log` | `bcd421cf88a712748696acf8289ca50f491aeae46649702a31127d2ad2a20de8` |
| auxiliary · `de-fallback.sav` | `8488b8399e09c6711e6b6316bf91e14a7b9ab977938de04f935e1d790b53b5c7` |
| auxiliary · `de-single.sav` | `ffc2cf6aff38b886f568c5be646390b600babd00a49682f9365a4a056b0e0809` |
| auxiliary · `p2.json` | `b39a21dc48df85017e6419014192c50b93a7d9eea9ecf08d4758f7914d385add` |
| auxiliary · `save_matrix_results.json` | `f096d8427d9e649de5cd648d08e2df8cf0f89261c1a4ec3b2cf444beac33ab10` |
| auxiliary · `de-journal-1.png` | `f7406d7d555b8490722c5f34e0d4c2b1dfe89ebeb0660850ae81c521f21d9085` |
| auxiliary · `de-journal-2.png` | `5323f6b02a8f52a76aadeb7328caaf850fdebcade98dcdd1a064af5a6e0c0f15` |
| auxiliary · `de-journal-3.png` | `26acbfc05d8992f6cb7c18e775cab80bcc1bcb6ea466fe344e7d36519bf428b0` |
| auxiliary · `de-journal-4.png` | `2668b2f48d8020fe792c076315815d7e1102b378bd0da05f69f51c3cc821c372` |
| auxiliary · `de-journal-5.png` | `e7ac9881bd18eb4b86b1dd52c004270d8f9dd03f7d37ee3f6adfb4760f0a1cf6` |
| auxiliary · `en-journal-1.png` | `a1d334aacc1c5dc9b5f0a5d4c0dfbe9bcc88c569c910e8aa110572d61315455f` |
| auxiliary · `en-journal-2.png` | `4c053e5e42102b1638198ac33ab5c4a9b3d8ebcc8142a51b022b3c458555538c` |
| auxiliary · `en-journal-3.png` | `634466f3dda9360bbbde30a90d1b661b45e3438c3ccad72d7419023783df2737` |
| auxiliary · `en-journal-4.png` | `beb30ecce0476d36b896f2069390c78c5b3c961a80f24594a0965b986d05d894` |
| auxiliary · `en-journal-5.png` | `113927dcec38aeecad9ccc4c43686fe1b93734386937b8db1d589c85bd75b81d` |
| auxiliary · `check.py` | `2af48e12b0e5749787c3d2f88fcb90d0c86c74ab763662742baa914248915076` |
| auxiliary · `dex.py` | `5502a80ec460984e38bb9c143e82dd4e463cb1fa32a12e08245c751b1de3b795` |
| auxiliary · `matrix.py` | `85c6ab5c10e7f260f2129674e78c6d067491410248193bf2c5ef50854a154bd8` |
| auxiliary · `native-invalid-preparation.py` | `7a15e8cbc9efcb4d0b4c4042230fdd9d94ecc0f3553c480ecf53019cbcaf7978` |
| auxiliary · `native.py` | `6c8e00623e39d36556c9b89232d196e7f53549177077329d051713cf71499e56` |
| auxiliary · `p2.py` | `7c33d3a7c9c9c70c779c232465f02aeeab03ec24bdd3599af12f94a3076c0c39` |
| auxiliary · `patches.py` | `5d9006a7b4e98d4357a554373d51f70f0bfd5eb8f5e0568207049f93e97b70ad` |
| auxiliary · `report.py` | `b120e8adc852278f28e86c7eba455c03ebc62642e4ea9e5922c91801f6228bc8` |
| auxiliary · `screens.py` | `5311f1026d85a0f38bf333b0c922d0b1c06075f03899ec7a80bee532a94cdb25` |
| auxiliary · `setup.py` | `58f82a121471add730521ee116c0a6913cf2a760425782f38bff30c8e9fdf66a` |
| auxiliary · `audit.sh` | `ad7f60a693cf587d979e7e6b31bf47a0c91378ec4bb934e4990c06177ffb7125` |
| auxiliary · `build.sh` | `64f3eec03be29c041316143acb834886f7d88387aa622e428105ca92b7dd22dd` |
| auxiliary · `resume.sh` | `df2b64903f4adab5bf5ae2efbb8caa50cc33d39f82b08538fc836d1595a44050` |
| auxiliary · `parity.mjs` | `b462055ab87c49daf3fd59c107a815c5cbd6c168c7d4c8973147877638fccba6` |
| Linker map · en_local_b | `20da7688f74a600ccdf9d69e20869641638fcc51fbbec7beb5b4e93536e1c2a8` |
| Linker map · en_docker | `35267520bc548541993a8139ceb1bf06739877020d6ee72221eb2203895a6a38` |
| Linker map · de_local_b | `db32d1eb4fe20da2588457696aaaa7893fb0a72a7a9ba92ed166c3d5a29f8c11` |
| Linker map · de_docker | `32c2f23f325d60d3b5fbf7109660c48fc59ef783bb9edbe94202b481beeb08ae` |
