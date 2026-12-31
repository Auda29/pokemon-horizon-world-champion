# beta-3.4.0 Public Beta verification

**Spoiler warning.** The stack probes include late-game locations and opponents.

M21.1A verified game source `6d8fc87d0913e7cfe7be7fc0aeeaaf751f2fe5e8` on 28 December 2026. The release packaging uses the resulting immutable binaries. A continuous human playthrough across all four regions and a subjective listening pass remain open.

[Release manifest](../config/release-beta-3.4.0.json) · [Previous verification](gba-beta-3-3-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Screenshot provenance](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.0/docs/images/screenshots/README.md)

## Clean builds and budgets

Each language reproduced its ROM and ELF byte for byte across Local A, Local B and offline Docker (6/6 builds, three per language). Each m5 build used a fresh root. German used `--lang de --strict-l10n`. The table identifies each build receipt separately because bundle IDs and environment metadata differ. The ROM and ELF hashes below apply to all three runs of the corresponding language. Linker maps differ across runs.

| Language | Run | Bundle ID | Receipt SHA-256 |
| --- | --- | --- | --- |
| EN | Local A | `84d5ff88bf204966823193a67d6fa20e` | `93c0304439668bd64173c8a3e9e9c7c4ec8757fee63a3551e0e90ff26db1e421` |
| EN | Local B | `21b9814d9ddf4816b5af0c5399de4807` | `d0c80aacd094afbbd0e5498fb189d56cec5a826603c52cae5a0db9104aa8f4e5` |
| EN | Offline Docker | `336222f268da466fa4a7b39a8cf5171e` | `4c91f337b3b4540d6a575e54547fb884bba69851dd2f85ab82f49ce65d2fa840` |
| DE | Local A | `7b9703d584c24ab8a06195cc718fc250` | `2a022a3d77097bc28d65cc29bdc0c7ad714126b8efcbd2541035b15b912eed0d` |
| DE | Local B | `7f459c4e907d4bcd951c234df1774a81` | `18d72c189ed7a0ef10fa4dd47ffe79f14aa1e3a4a6406905650f08bf037c1fcb` |
| DE | Offline Docker | `c808908e78ee4f73a37d9be49e0bde32` | `8a698d03c15d539b920a67ca6c924eb8af8b7fd176be04cceceed0b4d4f98756` |

Both Docker runs used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`, linux/amd64, `--network=none --pull=never`). All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Each log had zero C/LTO/script warnings, 212 known upstream PNG diagnostics and four newlib diagnostics. Each local run also recorded four pkg-config lookup messages during libpng detection. Host tools linked successfully.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `pokemon-horizon-world-champion-beta-3.4.0-de.elf` | 35,262,164 | `40276572441125c9f94d20288698e7a12ff936f04a4abc39f905b75f696c80ad` |
| `pokemon-horizon-world-champion-beta-3.4.0-de.gba` | 33,554,432 | `aa84fc2a6f5d779dff2a58b890a834869fbb3c638268d818aefc5d656cde58bf` |
| [pokemon-horizon-world-champion-beta-3.4.0-de.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.0/docs/patches/pokemon-horizon-world-champion-beta-3.4.0-de.hzmp) | 10,318,214 | `7c94c239a48157553e13db1033d52c6575905a3c60c1089e2a1211250c8ba169` |
| `pokemon-horizon-world-champion-beta-3.4.0-de.map` | 7,124,777 | `f6ffda0e20e5ac5ce371c89e288124c456f51736eac3b8b36e336c6631adecd0` |
| `pokemon-horizon-world-champion-beta-3.4.0-en.elf` | 35,168,152 | `b7c28769b6471211fbd708cad9dcfbb8fcc99aa84d266d88a74874016dc4bb59` |
| `pokemon-horizon-world-champion-beta-3.4.0-en.gba` | 33,554,432 | `7576deb257bd2bd44354bda727f843b4c360730fee6b6eb79da487e58cecb0bb` |
| [pokemon-horizon-world-champion-beta-3.4.0-en.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.0/docs/patches/pokemon-horizon-world-champion-beta-3.4.0-en.hzmp) | 9,846,078 | `74c6d53bc3dbd120a0ff5834b97cf44b6a11f93b36eccc07a75fdeb3f8515894` |
| `pokemon-horizon-world-champion-beta-3.4.0-en.map` | 7,126,284 | `f7507ec42c46ccb9ab3a6594802e1cb864543a34033bd11e656473b589fbeb82` |
| `receipt-de.json` | 10,433,956 | `2a022a3d77097bc28d65cc29bdc0c7ad714126b8efcbd2541035b15b912eed0d` |
| `receipt-en.json` | 10,417,969 | `93c0304439668bd64173c8a3e9e9c7c4ec8757fee63a3551e0e90ff26db1e421` |

| Resource (bytes unless noted) | EN | DE | Budget or ABI |
| --- | --- | --- | --- |
| box_pokemon_bytes | 80 | 80 | 80 |
| ewram_used_bytes | 224534 | 224534 | 262144 |
| hzsv_v3_bytes | 1024 | 1024 | 1024 |
| hzsv_v3_trainer_defeat_bits | 4096 | 4096 | 4096 bits |
| iwram_used_bytes | 27240 | 27240 | 28224 |
| pokemon_storage_bytes | 34144 | 34144 | 35712 |
| rom_file_bytes | 33554432 | 33554432 | 33554432 |
| rom_used_bytes | 23227736 | 23321908 | 31457280 |
| save_block1_bytes | 14144 | 14144 | 15872 |
| save_block1_headroom_after_hzsv_bytes | 1728 | 1728 | ≥512 |
| save_block2_bytes | 2544 | 2544 | 3968 |
| save_block3_bytes | 4 | 4 | 1624 |

The linked EWRAM extent of **224,534 B** includes alignment (707 sized symbols, 224,213 B). It leaves 37,610 B free. Static IWRAM leaves **984 B** below its ceiling. SaveBlock1 retains **1,728 B** of headroom. There was no change in these allocations from the previous release.

Each language started with 5,080 B between static IWRAM and the system stack at offset 32,320. Instruction tracing and the boot sentinel passed **48/48 stack probes** (24 per language). One-slot Continue with a follower reached SP `0x030072fc`, depth 2,884 B. The minimum untouched margin was **2,196 B**, exceeding the 1,024 B guard by 1,172 B. These are sampled paths in libmGBA 0.10.2. Hardware interrupt timing may differ.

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

- **272/272 native ARM tests** passed (261 Horizon, 11 HZSV) on a separate clean EN m5 test tree.
- Strict DE applied **33,797/33,797** entries and 85 localized graphics. Strict glossary lint found zero errors and warnings. Linked German DIN 5007-1 A–Z order covered 493 National and 211 Hoenn entries. Both begin with Aalabyss, Abra, Absol and end with Zwirrlicht.
- Both ROMs reached **493/493 National** and **211/211 Hoenn** on all 162 paths (81 starter combinations × two Dojo choices). Both passed 31/31 PC family release checks.
- **168/168** regional tracks per ROM passed two cycles with 1,521 parts, 1,497 recurring parts and 237,586 attacks per pass. Peak simultaneous direct-sample attacks were six. All 634 Johto and Sinnoh map headers plus Route 28 used regional music or intentional silence.
- In each language, Kanto and Johto passed 13 opening checks, 22 ceremony checks and all 24 Oak and lab combinations. The linked German sorting table matched all 1,025 positions.

## Pre-title intro and World Stadium Plaza

Both ROMs completed **930 ticks** and **28/28 skips** each (A, START, B and SELECT at seven points), idle replay and clean title handoff. The separate intro probe left 2,684 B untouched in each language.

At the frame-175 dusk transition, pixel (120, 72) followed palette entry 19 after accounting for the incremented task counter and one display tick. No RGB channel decreased across frames 172–188. Frames 174 and 175 showed (156, 115, 107), then frame 176 brightened to (156, 123, 115).

After staged progress, the Olivine Harbor Envoy charter put the player on foot at map `0x5306`, (14, 24), facing north at elevation 3. S.S. Tidal appeared at (20, 25). Holding UP on either side of the arch (x = 13 and 15) took the player from y = 24 to y = 14 in ten uninterrupted steps, 16 frames apart. The central plaque at (14, 17) blocked 48 frames of UP from (14, 18). A displayed the inscription and closing it returned control.

Both live English captures match the 240×160 framebuffer pixel for pixel at 3× nearest-neighbor scale. The stadium appears at frame 830 and the flight at frame 234.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `50-intro-stadium-panorama.png` | 18,688 | `be1c34558a468f3abd77e775d73c23f44966043f41f9e5737adc8373d990769a` |
| `51-intro-four-regions-flight.png` | 10,886 | `ca4590f129972c6ca0197f9c5105bace07183d733d01353d42a54b3758ef788b` |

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
| Emerald SourceCopy | 5363398 | 4451702 |
| FireRed SourceCopy | 628535 | 573257 |
| HeartGold SourceCopy | 195015 | 197250 |
| Platinum SourceCopy | 26769 | 27899 |
| target_copy_bytes | 16225464 | 16633763 |
| insert_bytes | 11115251 | 11670561 |
| action_bytes | 12587870 | 13347091 |
| payload_bytes | 9844659 | 10316795 |
| Stored patch bytes | 9846078 | 10318214 |

All four [literal audits](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) returned `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This test covers individual inserts. Shorter matches and runs split across actions remain possible.

**16/16 reconstructions** matched the target bytes and hashes (EN and DE × NTR and DSi × Python CLI, hosted JS, offline JS and embedded kit). M21.1A used temporary candidate pins and Node v26.13.0. The kit embedded EN and read DE separately. **52/52 tamper checks** rejected 8 CLI and 32 Node one-bit donor changes at offset `0x10000` plus 12 Node header, manifest or payload mutations.

## Cold Continue and cross-language save compatibility

**12/12 legacy cold Continues** passed in libmGBA 0.10.2. The first five Johto fixtures came from prior verification. An in-game save on the English beta-3.3.0 ROM supplied the sixth. Both JS inspectors passed all 20 checks across the ten fixtures. Both targets restored control and preserved the 1,024-byte HZSV v3 record and all 131,072 battery bytes. RTC footers are outside that payload.

| Source | Target | Map, x, y | Counter | Party | Badges J/K/H/S | CRC32 | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.4.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| alpha-2.2.0 | beta-3.4.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.0.0 | beta-3.4.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.0.0 | beta-3.4.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.0 | beta-3.4.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.0 | beta-3.4.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.1 | beta-3.4.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.1 | beta-3.4.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.2.0 | beta-3.4.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.2.0 | beta-3.4.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.3.0 | beta-3.4.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.3.0 | beta-3.4.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |

**3/3 EN ↔ DE round trips** used in-game saves. Controlled setup supplied nonzero badge masks and the evolution party. Both level-15 Chikorita evolved in German using Rare Candy.

| Fixture | EN → DE | DE → EN |
| --- | --- | --- |
| Johto | 0/0/0/0, counter 1 | 0/0/0/0, counter 2 |
| Kanto | 3/5/1/7, counter 1 | 3/5/1/7, counter 2 |
| Evolution | Chikorita → Lorblatt, Leafy → Leafy | Lorblatt and Leafy preserved |

**4/4 native P2 player-name checks** passed. The newer slot had valid checksums and eight unterminated name bytes. `CheckSaveSlot` excluded it before counter comparison. With a valid older generation, status 255 restored counter 1, one party member, 3/5/1/7 badges and HZSV SHA-256 `6a38154d27efda7dbcf016aecb8c513a4cb08300954d0fa941c3ae784c8eb741`. With only the damaged slot, status 2 suppressed Continue. Flash remained unchanged.

| Case | Status | Counter | Menu type | Field CRC | Flash unchanged |
| --- | --- | --- | --- | --- | --- |
| en-fallback | 255 | 1 | 1 | ce5c4a35 | True |
| en-single | 2 | 0 | 0 | No Continue | True |
| de-fallback | 255 | 1 | 1 | ce5c4a35 | True |
| de-single | 2 | 0 | 0 | No Continue | True |

The M21.1B slot suites covered 289 battery images per language (7 + 25 + 257). The recorded layout and music counts below are per language, counting 95 slot cases specifying a layout and 15 restored savedMusic values. The optional exhaustive sweep was outside this verification. [Back up the original before upgrading](save-compatibility.md#bring-an-older-horizon-save-forward).

## Title-Screen Career Options

**4/4 live checks** passed. In both languages, OPTION → SELECT on blank Flash applied Expert and Follower OFF to New Game with Exp. Share locked. With a Johto save, Continue applied Hard and Follower OFF. Existing Flash stayed unchanged until an in-game save. A second cold boot restored the chosen settings in all four cases.

## Recorded native checks

```json
{
  "game_source_sha": "6d8fc87d0913e7cfe7be7fc0aeeaaf751f2fe5e8",
  "rom_sha256": "7576deb257bd2bd44354bda727f843b4c360730fee6b6eb79da487e58cecb0bb",
  "elf_sha256": "b7c28769b6471211fbd708cad9dcfbb8fcc99aa84d266d88a74874016dc4bb59",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 272,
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
  "patch_sha256": "74c6d53bc3dbd120a0ff5834b97cf44b6a11f93b36eccc07a75fdeb3f8515894",
  "reconstructions": 16,
  "tamper_rejections": 52,
  "cold_continues": 12,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "languages": {
    "en": {
      "rom_sha256": "7576deb257bd2bd44354bda727f843b4c360730fee6b6eb79da487e58cecb0bb",
      "elf_sha256": "b7c28769b6471211fbd708cad9dcfbb8fcc99aa84d266d88a74874016dc4bb59",
      "patch_sha256": "74c6d53bc3dbd120a0ff5834b97cf44b6a11f93b36eccc07a75fdeb3f8515894",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "aa84fc2a6f5d779dff2a58b890a834869fbb3c638268d818aefc5d656cde58bf",
      "elf_sha256": "40276572441125c9f94d20288698e7a12ff936f04a4abc39f905b75f696c80ad",
      "patch_sha256": "7c94c239a48157553e13db1033d52c6575905a3c60c1089e2a1211250c8ba169",
      "iwram_used_bytes": 27240
    }
  },
  "language_swaps": 3,
  "player_checks": 4,
  "title_options_checks": 4
}
```

## Verification fingerprints

M21.1A checked the installed English files against the checkpoint. An interrupted German preparation produced no binary and was excluded before the three clean runs. The German maps agree after normalizing temporary GCC LTO paths. M21.1B reused the verified outputs without rebuilding. The following SHA-256 values identify the other maps, logs, fixture bytes and private verification records.

| Record | SHA-256 |
| --- | --- |
| en_local_a build log | `1cc2384f6b7b4eacb28436087499b821cdf315435f50c71a08805a5fcf59fd5b` |
| en_local_b linker map | `161b3b42ec1412031e55c3234a2d10530ababcfc2b9242eef80ff0833f941337` |
| en_local_b build log | `2811f69dc161e63d016fc82ab83121cdf9e230b72c24a883f1ef0b0a638514a0` |
| en_docker linker map | `998643c10b2fbc05a1e4a94b003a5719b0975d775858a95519a25d04bf22233f` |
| en_docker build log | `62ac25c20b4371cb28e55d4b2984e67ac93190924acbb16c0b1230cfb83f1db8` |
| de_local_a build log | `ee2c76d76aee232289cc57d06190e23a28420470bf073db3f0ba014543ecf8de` |
| de_local_b linker map | `f3d4bf4de9aa75de2ab9a4df5ae668da8b4be4bd1eec4378d961a4901cea44bd` |
| de_local_b build log | `b113345e3927fdf794ad63d6f164b27c0aa6421a24ba8bdaca708aa93dd62f28` |
| de_docker linker map | `42b74f441912f56864930142fbde381f1cdf825dc762a26c31b8e653ecd8ae64` |
| de_docker build log | `baa5499a93341a0b982ea6c6f0c2751de1860c4a9f5d996265674dcc6207e146` |
| alpha-2.2.0.sav | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` |
| beta-3.0.0.sav | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` |
| beta-3.1.0.sav | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` |
| beta-3.1.1.sav | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` |
| beta-3.2.0.sav | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` |
| beta-3.3.0.sav | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` |
| de-fallback.sav | `86a212f4bf7ef625fe6a71b549450d5556cf30abf57a1f3d26367abb497afc7d` |
| de-single.sav | `ab255583b7208a263efd1ac9beb13bbb44aa396b1da1d02a8b5629ba8de2bb9a` |
| en-fallback.sav | `86a212f4bf7ef625fe6a71b549450d5556cf30abf57a1f3d26367abb497afc7d` |
| en-single.sav | `ab255583b7208a263efd1ac9beb13bbb44aa396b1da1d02a8b5629ba8de2bb9a` |
| checkpoint-en.json | `ab86e47c66e2802bca7fa06d660b9a35d26733729838319003692a1d43433a02` |
| m21_1a_report.json | `5607dc8ca862babee520b030fe5efe0cefa9fab39169c91907f4b72831de02fc` |
| m21_1a_report.md | `1fd980cae28581f130a2eb81464c530981f0b17a276e12bfa16f192a2d120986` |
