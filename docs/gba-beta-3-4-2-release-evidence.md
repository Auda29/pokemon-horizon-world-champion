# beta-3.4.2 Public Beta verification

**Spoiler warning.** This report names opponents and championship goals.

On 1 January 2027, M22 verified game source `0b799ca535a57b0ad030e3dad8ba4da295cd2148`. The release kit reuses those binaries. The [manifest](../config/release-beta-3.4.2.json) records the game revision. The tools archives identify the packaging checkout separately.

[Previous verification](gba-beta-3-4-1-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Save upgrades](save-compatibility.md#bring-an-older-horizon-save-forward)

## Clean builds and budgets

Both languages reproduced the same ROM and ELF bytes across two independent clean local m5 builds and one offline Docker run each. All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. German builds used `--lang de --strict-l10n`. The two containers used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`) with networking disabled. Each log had zero C, LTO or script warnings, 212 known PNG metadata warnings and four newlib stub warnings.

| Language | Build | Build ID | Receipt SHA-256 |
| --- | --- | --- | --- |
| EN | Local A | `2ba598b5def94aacbe18124de87eb7e5` | `fdfe07e15e540997ff1d96322cdbe28ab9c316f2ea8507f490cfc190e9c78ceb` |
| EN | Local B | `d40334d1cb3746409413e93f03985f2c` | `aad70eb2f508dd1113ec9daf2fa44b93958bf7c7a4a0bc3e1098a86e293cd461` |
| EN | Docker | `a3bb0ec9ee0848489cacbbcd7a161a87` | `5759047e6aed19abb00cf48a9ac829433b5c33ddd570eadfeef4011380d81c07` |
| DE | Local A | `9f4e93614afb46cb85cd7dc581b6a282` | `4048c53926b838f2c87bfe763eda7e32940741f27dde13d17f883ca26c95d23d` |
| DE | Local B | `3cc7c06e375848cb89e356dba80db9cc` | `354cbe46786ebf7764e93dc71a1588edfd8bfb75280ab851d09fbc2c73f672e0` |
| DE | Docker | `00f437c44d5b431aa1b3c08cf188a0a9` | `e731a0b84f98f9b96554f92e155a925a479e2a2e404a4646753c51b337ecb25e` |

| Local A file | Bytes | SHA-256 |
| --- | --- | --- |
| `pokemon-horizon-world-champion-beta-3.4.2-en.gba` | 33,554,432 | `ddb14cb45bb7b79818fa027c7ff5b6a2393ce2dae2dfa07ea6bb0a52de157f7b` |
| `pokemon-horizon-world-champion-beta-3.4.2-en.elf` | 35,168,152 | `c3df936e1f86fc08e1d2cb2caa3faabcf70ed311feb158d7489aea9cd8d4cd89` |
| `pokemon-horizon-world-champion-beta-3.4.2-en.map` | 7,866,976 | `0b8c9312814c95530eef3894a6be88b807d55d027ed7e2f5b360980fad7cbaa3` |
| [pokemon-horizon-world-champion-beta-3.4.2-en.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.2/docs/patches/pokemon-horizon-world-champion-beta-3.4.2-en.hzmp) | 9,841,865 | `cc6960b3c77751a7f20d6ea400c22fffc959bd66896d2b5fcc90315ef4190988` |
| `pokemon-horizon-world-champion-beta-3.4.2-de.gba` | 33,554,432 | `255d49234d92411f60d324a23dd75e182a4e4d726b8d7c823b8d7c400330974a` |
| `pokemon-horizon-world-champion-beta-3.4.2-de.elf` | 35,262,164 | `43dba5d138763649b7499147b61dc39df92029f9675acfc2b8298befbc205a43` |
| `pokemon-horizon-world-champion-beta-3.4.2-de.map` | 7,864,888 | `145fdd082f7b6bc7862566f9f7a8edf1badc815780ae430ac6c9563bd557abf8` |
| [pokemon-horizon-world-champion-beta-3.4.2-de.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.4.2/docs/patches/pokemon-horizon-world-champion-beta-3.4.2-de.hzmp) | 10,316,316 | `c59ef49ef84b3e6724f35222c836f073be00634388d55472b6b3f3138eb6589d` |

The linked images occupy 23,227,752 B in English (+4 B) and 23,321,896 B in German (−4 B) compared with beta-3.4.1. Both fit under 30 MiB before padding. Normalizing temporary GCC and LTO names reconciled all three maps per language. The table gives raw map hashes.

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

At zero seals the journal shows **0 seals · Card: A → SELECT** and **Red on Mt. Silver, Hoenn & Sinnoh Leagues**. German shows **0 Siegel · Pass: A → SELECT** and **Rot am Silberberg, Hoenn- und Sinnoh-Liga**. Both lines fit without clipping in each language. The status cleared START by 44 pixels in English and 30 in German.

Both languages passed the 930-tick intro, 28/28 skips each, idle replay and title handoff with 2,684 B of intro stack clearance. After the Olivine charter, both Plaza arch lanes allowed ten uninterrupted steps. The central plaque blocked movement, displayed its inscription and returned control. Each ROM passed 13 opening, 22 ceremony and 24 Oak and lab checks.

## Four-ROM HZMP1

Both [patches](multirom-patcher.md) use the [four US Rev 0 inputs](../config/multirom-inputs.json) with `custom_inputs=false`. Encoding used Platinum NTR. Four literal audits found zero retail matches of at least 16 bytes within individual TargetInsert actions. Shorter or split matches remain possible.

| HZMP1 bytes | EN | DE |
| --- | --- | --- |
| emerald | 5,323,620 | 4,440,310 |
| firered | 629,075 | 567,715 |
| heartgold | 200,688 | 196,803 |
| platinum | 26,965 | 27,115 |
| target_copy_bytes | 16,256,495 | 16,648,954 |
| insert_bytes | 11,117,589 | 11,673,535 |
| action_bytes | 12,583,109 | 13,344,894 |
| payload_bytes | 9,840,448 | 10,314,898 |

**16/16 reconstructions** matched the installed binaries and hashes across EN and DE, NTR and DSi Platinum, Python CLI, hosted JS, offline JS and an embedded HTML fixture. Slice 2 used temporary version and digest pins with unchanged codecs. **72/72 tamper rejections** covered 16 CLI and 32 JavaScript donor mutations plus 12 CLI and 12 JavaScript header, manifest or payload mutations. The encoder also rejected a one-bit change in every donor for each language.

## Cold Continue and cross-language save compatibility

**16/16 legacy cold Continues** restored Johto at map `0x4b00`, (5, 6), counter 1, no party or badges and CRC32 `ad541970`. The HZSV record and all 131,072 Flash bytes stayed unchanged. The comparison excludes RTC footers.

| Source | Target | Battery SHA-256 | Cold Continue |
| --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.4.2-en | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| alpha-2.2.0 | beta-3.4.2-de | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| beta-3.0.0 | beta-3.4.2-en | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.0.0 | beta-3.4.2-de | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.1.0 | beta-3.4.2-en | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.0 | beta-3.4.2-de | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.1 | beta-3.4.2-en | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.1.1 | beta-3.4.2-de | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.2.0 | beta-3.4.2-en | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.2.0 | beta-3.4.2-de | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.3.0 | beta-3.4.2-en | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.3.0 | beta-3.4.2-de | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.4.0 | beta-3.4.2-en | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.0 | beta-3.4.2-de | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.1 | beta-3.4.2-en | `7387313af8b71a40f10d07ddaa06d27d3c3f16633c4a840f58be05408a8c2516` | Pass |
| beta-3.4.1 | beta-3.4.2-de | `7387313af8b71a40f10d07ddaa06d27d3c3f16633c4a840f58be05408a8c2516` | Pass |

**12/12 advanced multi-region cold Continues passed**, including **6/6 corruption recoveries**. Each source was saved twice in game. Both generations preserve 32 badges, four discovered piers with travel enabled, three seals and the World Championship bracket. Gen 2 has six party members, five titles and bracket state 3. Corrupting the newer party sector selects Gen 1, with four party members, three titles and bracket state 2. Both retain seed 1. Every cold load reproduced the source snapshot and left Flash unchanged.

| Writer | Reader | Gen 2 | Gen 1 fallback |
| --- | --- | --- | --- |
| beta-3.4.1-en | beta-3.4.2-en | Pass · status 1 | Pass · status 255 |
| beta-3.4.1-en | beta-3.4.2-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.1-de | beta-3.4.2-en | Pass · status 1 | Pass · status 255 |
| beta-3.4.1-de | beta-3.4.2-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.2-en | beta-3.4.2-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.2-de | beta-3.4.2-en | Pass · status 1 | Pass · status 255 |

**48/48 live ferry departures passed.** Each of the 12 advanced loads completed Johto → Kanto → Hoenn → Sinnoh → Johto. The six intact loads accounted for 24 departures and the six recoveries for another 24. Each crossing reached the expected pier and restored field control with travel enabled. Flash remained unchanged through the circuit.

The two JS save inspectors passed **40/40 checks** across 20 batteries, including 16/16 checks on the advanced saves. Three EN → DE → EN round trips, four invalid-name slot tests and four title-option tests passed.

The six fallback loads used a single changed byte in the newer party sector with intact generation footers. The older generation restored its own party and titles.

Separate slot-selection suites checked 289 battery images per language (7 mixed, 25 Hoenn and 257 general), including 95 explicit layouts and 15 saved music IDs. The optional exhaustive sweep was outside this run.

## Evaluation limits

Advanced tests staged regional progress, saved twice in game and cold-booted independent emulator processes. The driver positioned the player at each captain and used the in-game ferry menu for every crossing. A full continuous human four-region playthrough, real GBA hardware tests and a subjective soundtrack listening pass remain open. Emulator stack probes cover selected paths and interrupt timing can differ on hardware.

## Recorded native checks

```json
{
  "game_source_sha": "0b799ca535a57b0ad030e3dad8ba4da295cd2148",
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
  "cold_continues": 16,
  "advanced_continues": 12,
  "advanced_fallback": 6,
  "ferry_departures": 48,
  "post_recovery_departures": 24,
  "save_inspections": 40,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "language_swaps": 3,
  "player_checks": 4,
  "title_options_checks": 4,
  "languages": {
    "en": {
      "rom_sha256": "ddb14cb45bb7b79818fa027c7ff5b6a2393ce2dae2dfa07ea6bb0a52de157f7b",
      "elf_sha256": "c3df936e1f86fc08e1d2cb2caa3faabcf70ed311feb158d7489aea9cd8d4cd89",
      "patch_sha256": "cc6960b3c77751a7f20d6ea400c22fffc959bd66896d2b5fcc90315ef4190988",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "255d49234d92411f60d324a23dd75e182a4e4d726b8d7c823b8d7c400330974a",
      "elf_sha256": "43dba5d138763649b7499147b61dc39df92029f9675acfc2b8298befbc205a43",
      "patch_sha256": "c59ef49ef84b3e6724f35222c836f073be00634388d55472b6b3f3138eb6589d",
      "iwram_used_bytes": 27240
    }
  },
  "rom_sha256": "ddb14cb45bb7b79818fa027c7ff5b6a2393ce2dae2dfa07ea6bb0a52de157f7b",
  "elf_sha256": "c3df936e1f86fc08e1d2cb2caa3faabcf70ed311feb158d7489aea9cd8d4cd89",
  "patch_sha256": "cc6960b3c77751a7f20d6ea400c22fffc959bd66896d2b5fcc90315ef4190988"
}
```
