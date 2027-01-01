# beta-3.4.1 Public Beta verification

**Spoiler warning.** This report names opponents and championship goals.

On 31 December 2026, M22 verified game source `0b6c488f42aee907454391402fbdb562c6670b69`. The release kit reuses those binaries. The [manifest](../config/release-beta-3.4.1.json) records the game revision. The tools archives identify the packaging checkout separately.

[Previous verification](gba-beta-3-4-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Save upgrades](save-compatibility.md#bring-an-older-horizon-save-forward)

## Clean builds and budgets

Both languages reproduced the same ROM and ELF bytes across two independent clean local m5 builds and one offline Docker run each. All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. German builds used `--lang de --strict-l10n`. The two containers used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`) with networking disabled. Each log had zero C, LTO or script warnings, 212 known PNG metadata warnings and four newlib stub warnings.

| Language | Build | Build ID | Receipt SHA-256 |
| --- | --- | --- | --- |
| EN | Local A | `5aa01b1270744f70bfa61250fb1d42bd` | `cb81ac8e7b874ff8a19e01e9766c098829add64b0a869b2a8b962b9423138357` |
| EN | Local B | `4df3cbb608cf456dad7c5805a077ac6a` | `34ea8b944c971927db1b516635f949d6afde1f5a0c689c9972e89599ee91a12d` |
| EN | Docker | `68087b2b1a0847eabafcc7f70057db94` | `03480e434bbca9f4bda2c89f3d6283bbcb9e9d5c534d07eeb73cc34299bbd87c` |
| DE | Local A | `9e39a3b3e8ab4f40b27511d384155391` | `b2e2dcfd48eb5be667bd2967d67a4ff82b2d415ff142efb6a705a50a248f367a` |
| DE | Local B | `55b9f21a001a404084d27081db39479e` | `0b3feda2a8f83ae324a99a4612701b8a3d7b0df5c8d90a14cc02af28595b13ca` |
| DE | Docker | `52ac8520ac0040239a78f6c2b1a6693e` | `59b2673948246d87d85300fa6b76dfb2db9fca38fa0fd5fd1c71faae15550171` |

| Local A file | Bytes | SHA-256 |
| --- | --- | --- |
| `pokemon-horizon-world-champion-beta-3.4.1-en.gba` | 33,554,432 | `e0e19f4c7a89582dbbb601fa3caf050ee215737f44e9fa32ad904757d8397861` |
| `pokemon-horizon-world-champion-beta-3.4.1-en.elf` | 35,168,152 | `77509bfc7f768bf55edee26be8433af63ef22c9cdfb12a2794dca7d695a98f93` |
| `pokemon-horizon-world-champion-beta-3.4.1-en.map` | 7,866,976 | `08edd1b77b2906d9714f493d24788131b280978d8be10ef189c06435cd097b6a` |
| [pokemon-horizon-world-champion-beta-3.4.1-en.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.1/docs/patches/pokemon-horizon-world-champion-beta-3.4.1-en.hzmp) | 9,847,316 | `799f4312805127a18ed5790778049e55edc619a6bde40281c457c42ca0a391e6` |
| `pokemon-horizon-world-champion-beta-3.4.1-de.gba` | 33,554,432 | `9cbafb9bd15201e27da8f655d67384dcde23930381a52fe30d46558caea380f5` |
| `pokemon-horizon-world-champion-beta-3.4.1-de.elf` | 35,262,164 | `bc0218ac0bae5f5c742be66bb575064c1135c7c76a4bca0e114c4066d2510b72` |
| `pokemon-horizon-world-champion-beta-3.4.1-de.map` | 7,864,841 | `3f94facfecf3f9a84d43a65e016ac938f4adbb2b879a8a4cf8e4cf6eb2c0488a` |
| [pokemon-horizon-world-champion-beta-3.4.1-de.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.1/docs/patches/pokemon-horizon-world-champion-beta-3.4.1-de.hzmp) | 10,319,070 | `94231b80f1bc6a1ac599af4faca3d79178291bcb53001b44a9c47f85e74daf43` |

The linked images occupy 23,227,748 B in English (+12 B) and 23,321,900 B in German (−8 B) compared with beta-3.4.0. Both fit under 30 MiB before padding. Normalizing temporary GCC and LTO names reconciled all three maps per language. The table gives raw map hashes.

Static RAM use stayed at **27,240 B** IWRAM and **224,534 B** EWRAM, leaving 984 B under the 28,224 B IWRAM ceiling. SaveBlocks 1, 2 and 3 use 14,144 B, 2,544 B and 4 B. The 1,024 B HZSV v3 record leaves 1,728 B free in SaveBlock1. Pokémon storage uses 34,144 B with 80 B per boxed Pokémon.

## Stack measurements

libmGBA 0.10.2 traced the stack pointer after each instruction and checked a sentinel installed at boot. All 48 probes left at least **2,196 B** untouched, 1,172 B above the guard. Depth is measured from offset 32,320. Values are bytes.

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

- **272/272 native ARM tests** passed on a separate clean English m5 test tree, including 261 Horizon and 11 HZSV tests.
- Strict German localization applied 33,797/33,797 entries and 85 graphics with zero glossary warnings or errors. All 1,025 positions in the linked DIN 5007-1 table matched.
- Both ROMs reached 493/493 National and 211/211 Hoenn entries on 162/162 starter and Dojo paths. Each passed 31/31 PC family checks and 168/168 linked and live music checks across two loops. Peak simultaneous direct-sample attacks numbered six.

## Stadium journal and intro

At zero seals the journal shows **0 seals · Trainer Card: SELECT** and **Red on Mt. Silver, Hoenn & Sinnoh Leagues**. German shows **0 Siegel · Trainerpass: SELECT** and **Rot am Silberberg, Hoenn- und Sinnoh-Liga**. Both lines fit without clipping in each language. The status cleared START by 27 pixels in English and 16 in German.

Both languages passed the 930-tick intro, 28/28 skips each, idle replay and title handoff with 2,684 B of intro stack clearance. After the Olivine charter, both Plaza arch lanes allowed ten uninterrupted steps. The central plaque blocked movement, displayed its inscription and returned control. Each ROM passed 13 opening, 22 ceremony and 24 Oak and lab checks.

## Four-ROM HZMP1

Both [patches](multirom-patcher.md) use the [four US Rev 0 inputs](../config/multirom-inputs.json) with `custom_inputs=false`. Encoding used Platinum NTR. Four literal audits found zero retail matches of at least 16 bytes within individual TargetInsert actions. Shorter or split matches remain possible.

| HZMP1 bytes | EN | DE |
| --- | --- | --- |
| emerald | 5,371,785 | 4,444,901 |
| firered | 647,204 | 573,980 |
| heartgold | 195,392 | 197,260 |
| platinum | 27,442 | 28,687 |
| target_copy_bytes | 16,200,435 | 16,630,314 |
| insert_bytes | 11,112,174 | 11,679,290 |
| action_bytes | 12,589,891 | 13,351,951 |
| payload_bytes | 9,845,897 | 10,317,651 |

**16/16 reconstructions** matched the installed binaries and hashes across EN and DE, NTR and DSi Platinum, Python CLI, hosted JS, offline JS and an embedded HTML fixture. Slice 2 used temporary version and digest pins with unchanged codecs. **72/72 tamper rejections** covered 16 CLI and 32 JavaScript donor mutations plus 12 CLI and 12 JavaScript header, manifest or payload mutations. The encoder also rejected a one-bit change in every donor for each language.

## Cold Continue and cross-language save compatibility

**14/14 legacy cold Continues** restored Johto at map `0x4b00`, (5, 6), counter 1, no party or badges and CRC32 `ad541970`. The HZSV record and all 131,072 Flash bytes stayed unchanged. The comparison excludes RTC footers.

| Source | Target | Battery SHA-256 | Cold Continue |
| --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.4.1-en | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| alpha-2.2.0 | beta-3.4.1-de | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| beta-3.0.0 | beta-3.4.1-en | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.0.0 | beta-3.4.1-de | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.1.0 | beta-3.4.1-en | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.0 | beta-3.4.1-de | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.1 | beta-3.4.1-en | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.1.1 | beta-3.4.1-de | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.2.0 | beta-3.4.1-en | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.2.0 | beta-3.4.1-de | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.3.0 | beta-3.4.1-en | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.3.0 | beta-3.4.1-de | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.4.0 | beta-3.4.1-en | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.0 | beta-3.4.1-de | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |

**12/12 advanced multi-region cold Continues passed**, including **6/6 corruption recoveries**. Each source was saved twice in game. Both generations preserve 32 badges, four discovered piers with travel enabled, three seals and the World Championship bracket. Gen 2 has six party members, five titles and bracket state 3. Corrupting the newer party sector selects Gen 1, with four party members, three titles and bracket state 2. Both retain seed 1. Every cold load reproduced the source snapshot and left Flash unchanged.

| Writer | Reader | Gen 2 | Gen 1 fallback |
| --- | --- | --- | --- |
| beta-3.4.0-en | beta-3.4.1-en | Pass · status 1 | Pass · status 255 |
| beta-3.4.0-en | beta-3.4.1-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.0-de | beta-3.4.1-en | Pass · status 1 | Pass · status 255 |
| beta-3.4.0-de | beta-3.4.1-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.1-en | beta-3.4.1-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.1-de | beta-3.4.1-en | Pass · status 1 | Pass · status 255 |

The two JS save inspectors passed **38/38 checks** across 19 batteries, including 16/16 checks on the advanced saves. Three EN → DE → EN round trips, four invalid-name slot tests and four title-option tests passed.

The six fallback loads used a single changed byte in the newer party sector with intact generation footers. The older generation restored its own party and titles.

Separate slot-selection suites checked 289 battery images per language (7 mixed, 25 Hoenn and 257 general), including 95 explicit layouts and 15 saved music IDs. The optional exhaustive sweep was outside this run.

## Evaluation limits

Advanced tests staged regional progress, saved twice in game and cold-booted independent emulator processes. They checked travel flags and pier discovery without replaying every ferry trip. A full continuous human four-region playthrough, real GBA hardware tests and a subjective soundtrack listening pass remain open. Emulator stack probes cover selected paths and interrupt timing can differ on hardware.

## Recorded native checks

```json
{
  "game_source_sha": "0b6c488f42aee907454391402fbdb562c6670b69",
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
  "reconstructions": 16,
  "tamper_rejections": 72,
  "cold_continues": 14,
  "advanced_continues": 12,
  "advanced_fallback": 6,
  "save_inspections": 38,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "language_swaps": 3,
  "player_checks": 4,
  "title_options_checks": 4,
  "languages": {
    "en": {
      "rom_sha256": "e0e19f4c7a89582dbbb601fa3caf050ee215737f44e9fa32ad904757d8397861",
      "elf_sha256": "77509bfc7f768bf55edee26be8433af63ef22c9cdfb12a2794dca7d695a98f93",
      "patch_sha256": "799f4312805127a18ed5790778049e55edc619a6bde40281c457c42ca0a391e6",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "9cbafb9bd15201e27da8f655d67384dcde23930381a52fe30d46558caea380f5",
      "elf_sha256": "bc0218ac0bae5f5c742be66bb575064c1135c7c76a4bca0e114c4066d2510b72",
      "patch_sha256": "94231b80f1bc6a1ac599af4faca3d79178291bcb53001b44a9c47f85e74daf43",
      "iwram_used_bytes": 27240
    }
  },
  "rom_sha256": "e0e19f4c7a89582dbbb601fa3caf050ee215737f44e9fa32ad904757d8397861",
  "elf_sha256": "77509bfc7f768bf55edee26be8433af63ef22c9cdfb12a2794dca7d695a98f93",
  "patch_sha256": "799f4312805127a18ed5790778049e55edc619a6bde40281c457c42ca0a391e6"
}
```
