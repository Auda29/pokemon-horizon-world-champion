# beta-3.5.0 Public Beta verification

**Spoiler warning.** This report names opponents and championship goals.

On 1 January 2027, M23 verified game source `552927b396d50cd0e89ca44267077588203a48f1`. The release kit reuses those binaries. The [manifest](../config/release-beta-3.5.0.json) records the game revision. The tools archives identify the packaging checkout separately.

[Previous verification](gba-beta-3-4-2-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Save upgrades](save-compatibility.md#bring-an-older-horizon-save-forward)

## Clean builds and budgets

Both languages reproduced the same ROM and ELF bytes across two independent clean local m5 builds and one offline Docker run each. All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. German builds used `--lang de --strict-l10n`. The two containers used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`) with networking disabled. Each log had zero C, LTO or script warnings, 212 known PNG metadata warnings and four newlib stub warnings.

| Language | Build | Build ID | Receipt SHA-256 |
| --- | --- | --- | --- |
| EN | Local A | `7b5fd03647994fccaebe706e671c75cc` | `ed1743bd3c687b5f65a0b964ca3c75940548584d436d6f42879acf5efd8a1f00` |
| EN | Local B | `d9c971a495f046c9b3d0b4049b5067ed` | `6ffda30ac5ae27b63fec27512d2f6f4ef3bee746ae725559dbf4f2de6d05acd5` |
| EN | Docker | `865dae3b754b48e6be99a4b72fc5aa87` | `474a1707003e9e55be89ac160e81a8163b4986bcba36bd42df42f29a0bb9a685` |
| DE | Local A | `54d42d6412e94612b0ae82459d11a1d0` | `aad01bd4756014bff554beb1831da1630ebba07196a93b68075ff9be839bba7e` |
| DE | Local B | `767a0171dc7d43308ee0279ebe959e40` | `540b398138b6b60e74844db9f9d29e292c4eed53e2ab3450bbb82efd1190312d` |
| DE | Docker | `3dfa0c7b043d405d9acf673d164b5ae4` | `6041116eef9d74023d5f8eb42d0bff749b25066c1b00c186af9f90cdde856a0a` |

| Local A file | Bytes | SHA-256 |
| --- | --- | --- |
| `pokemon-horizon-world-champion-beta-3.5.0-en.gba` | 33,554,432 | `148690e0297a216a4807945cdf3c394536f50b784796755bdd7d073a1b1bec34` |
| `pokemon-horizon-world-champion-beta-3.5.0-en.elf` | 35,248,372 | `e707feb743ec9d61488289ff540570162bd77caaa96a03980e74e7c25d4f3e91` |
| `pokemon-horizon-world-champion-beta-3.5.0-en.map` | 7,873,816 | `5f6ac57cc0f01cbd166abeb7414897781293116056508dc05cbba6753b369382` |
| [pokemon-horizon-world-champion-beta-3.5.0-en.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.5.0/docs/patches/pokemon-horizon-world-champion-beta-3.5.0-en.hzmp) | 9,877,895 | `0d665ae62bcb5f84e0c0c4c44c26eb63b6b748b24a022e27209d66b52de8af3a` |
| `pokemon-horizon-world-champion-beta-3.5.0-de.gba` | 33,554,432 | `c1281116a56ef780c791541a7018d7a7fa14e3db33711bcedcc65da3b3317486` |
| `pokemon-horizon-world-champion-beta-3.5.0-de.elf` | 35,346,480 | `20da39e30e5c8c3ccfabe37d1728c9414eceb45c7a4facfaff8ceb37fbcfad05` |
| `pokemon-horizon-world-champion-beta-3.5.0-de.map` | 7,871,728 | `78010a30d72fdb0aa2556e19045fc019173a44e6fc77b0b3ed31069ff5e11603` |
| [pokemon-horizon-world-champion-beta-3.5.0-de.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.5.0/docs/patches/pokemon-horizon-world-champion-beta-3.5.0-de.hzmp) | 10,347,344 | `504df14122afc3add6a4df414cc00168708264ed97dd1209d46edfd040a0af72` |

The linked images occupy 23,303,992 B in English (+76,240 B) and 23,398,616 B in German (+76,720 B) compared with beta-3.4.2. Both fit under 30 MiB before padding. Normalizing temporary GCC and LTO names reconciled all three maps per language. The table gives raw map hashes.

Static RAM growth was 0 B. Usage stayed at **27,240 B** IWRAM and **224,534 B** EWRAM, leaving 984 B under the 28,224 B IWRAM ceiling. SaveBlocks 1, 2 and 3 use 14,144 B, 2,544 B and 4 B. The 1,024 B HZSV v3 record leaves 1,728 B free in SaveBlock1. Pokémon storage uses 34,144 B with 80 B per boxed Pokémon.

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

- **278/278 native ARM tests** passed on a separate clean English m5 test tree, including 267 Horizon and 11 HZSV tests.
- Strict German localization applied 33,849/33,849 entries and 85 graphics with zero glossary warnings or errors. All 1,025 positions in the linked DIN 5007-1 table matched.
- Both ROMs reached 493/493 National and 211/211 Hoenn entries on 162/162 starter and Dojo paths. Each passed 31/31 PC family checks and 168/168 linked and live music checks across two loops. Peak simultaneous direct-sample attacks numbered six.

The original music verifier expected 33 daytime themes in Johto. Mystri Stage adds Hall of Origin as the 34th. Slice 3 verified that count with an isolated correction. The checked-in verifier now uses 34. It checked all 636 headers (219 Johto and 417 Sinnoh), Route 28 and seven surf routes against both locked builds.

## Johto postgame stories

The live driver passed **17/17 EN** and **17/17 DE** checks, including a linked text and map check in each language. Of 46 texts per language, the widest line reached 208 px in English and 204 px in German within the 208 px limit. Six of the native tests cover the new events.

| Story | Verified behavior |
| --- | --- |
| Dragon’s Den | Silver joins the player against Lance and Clair. Defeat heals the party. Victory unlocks rematches. |
| Indigo Plateau | Silver fought two consecutive rematches with his full team. |
| Ilex Forest and Tohjo Falls | The Celebi hint remained available after the Pichu gift. Giovanni wins and losses returned control without leaving actors behind. |
| Sinjoh Ruins | Full storage preserved the gift. Retry delivered to the PC. All three Lv. 1 choices carried their Orb. The temple, guide, revisit and cold Continue worked. |
| Spiky-eared Pichu | The gift had the expected moves and PP, followed the player and could not evolve. |

The driver staged progression, starting positions and parties before playing the events.

## Stadium journal and intro

At zero seals the journal shows **0 seals · Card: A → SELECT** and **Red on Mt. Silver, Hoenn & Sinnoh Leagues**. German shows **0 Siegel · Pass: A → SELECT** and **Rot am Silberberg, Hoenn- und Sinnoh-Liga**. Both lines fit without clipping in each language. The status cleared START by 44 pixels in English and 30 in German.

Both languages passed the 930-tick intro, 28/28 skips each, idle replay and title handoff with 2,684 B of intro stack clearance. After the Olivine charter, both Plaza arch lanes allowed ten uninterrupted steps. The central plaque blocked movement, displayed its inscription and returned control. Each ROM passed 13 opening, 22 ceremony and 24 Oak and lab checks.

## Four-ROM HZMP1

Both [patches](multirom-patcher.md) use the [four US Rev 0 inputs](../config/multirom-inputs.json) with `custom_inputs=false`. Encoding used Platinum NTR. Four literal audits found zero retail matches of at least 16 bytes within individual TargetInsert actions. Shorter or split matches remain possible.

| HZMP1 bytes | EN | DE |
| --- | --- | --- |
| emerald | 5,368,644 | 4,468,255 |
| firered | 626,986 | 569,604 |
| heartgold | 202,977 | 198,843 |
| platinum | 27,836 | 27,786 |
| target_copy_bytes | 16,161,824 | 16,576,490 |
| insert_bytes | 11,166,165 | 11,713,454 |
| action_bytes | 12,640,761 | 13,384,676 |
| payload_bytes | 9,876,476 | 10,345,927 |

**16/16 reconstructions** matched the installed binaries and hashes across EN and DE, NTR and DSi Platinum, Python CLI, hosted JS, offline JS and an embedded HTML fixture. Slice 3 used temporary version and digest pins with unchanged codecs. **72/72 tamper rejections** covered 16 CLI and 32 JavaScript donor mutations plus 12 CLI and 12 JavaScript header, manifest or payload mutations. The encoder also rejected a one-bit change in every donor for each language.

## Cold Continue and cross-language save compatibility

**18/18 legacy cold Continues** restored Johto at map `0x4b00`, (5, 6), counter 1, no party or badges and CRC32 `ad541970`. The HZSV record and all 131,072 Flash bytes stayed unchanged. The comparison excludes RTC footers.

| Source | Target | Battery SHA-256 | Cold Continue |
| --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.5.0-en | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| alpha-2.2.0 | beta-3.5.0-de | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| beta-3.0.0 | beta-3.5.0-en | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.0.0 | beta-3.5.0-de | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.1.0 | beta-3.5.0-en | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.0 | beta-3.5.0-de | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.1 | beta-3.5.0-en | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.1.1 | beta-3.5.0-de | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.2.0 | beta-3.5.0-en | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.2.0 | beta-3.5.0-de | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.3.0 | beta-3.5.0-en | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.3.0 | beta-3.5.0-de | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.4.0 | beta-3.5.0-en | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.0 | beta-3.5.0-de | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.1 | beta-3.5.0-en | `7387313af8b71a40f10d07ddaa06d27d3c3f16633c4a840f58be05408a8c2516` | Pass |
| beta-3.4.1 | beta-3.5.0-de | `7387313af8b71a40f10d07ddaa06d27d3c3f16633c4a840f58be05408a8c2516` | Pass |
| beta-3.4.2 | beta-3.5.0-en | `7c2adc035a8ecd310bb4cc5ed1a7aa3e99a06b4261511772567ae1236ac0d067` | Pass |
| beta-3.4.2 | beta-3.5.0-de | `7c2adc035a8ecd310bb4cc5ed1a7aa3e99a06b4261511772567ae1236ac0d067` | Pass |

**12/12 advanced multi-region cold Continues passed**, including **6/6 corruption recoveries**. Each source was saved twice in game. Both generations preserve 32 badges, four discovered piers with travel enabled, three seals and the World Championship bracket. Gen 2 has six party members, five titles and bracket state 3. Corrupting the newer party sector selects Gen 1, with four party members, three titles and bracket state 2. Both retain seed 1. Every cold load reproduced the source snapshot and left Flash unchanged.

| Writer | Reader | Gen 2 | Gen 1 fallback |
| --- | --- | --- | --- |
| beta-3.4.2-en | beta-3.5.0-en | Pass · status 1 | Pass · status 255 |
| beta-3.4.2-en | beta-3.5.0-de | Pass · status 1 | Pass · status 255 |
| beta-3.4.2-de | beta-3.5.0-en | Pass · status 1 | Pass · status 255 |
| beta-3.4.2-de | beta-3.5.0-de | Pass · status 1 | Pass · status 255 |
| beta-3.5.0-en | beta-3.5.0-de | Pass · status 1 | Pass · status 255 |
| beta-3.5.0-de | beta-3.5.0-en | Pass · status 1 | Pass · status 255 |

**48/48 live ferry departures passed.** Each of the 12 advanced loads completed Johto → Kanto → Hoenn → Sinnoh → Johto. The six intact loads accounted for 24 departures and the six recoveries for another 24. Each crossing reached the expected pier and restored field control with travel enabled. Flash remained unchanged through the circuit.

**4/4 Sinjoh language swaps** passed in fresh processes. The driver staged Arceus and bits 15, 16 and 18, then earned bit 17 by choosing Giratina. Both directions restored the party, exact tile and HZSV v3 ledger `0x78000` (CRC32 `0075891b`) without changing Flash. Both inspectors passed all 8/8 checks.

| Map | Tile | Counter | EN → DE | DE → EN |
| --- | --- | --- | --- | --- |
| Mystri Stage `0x4E5B` | (18, 25) | 1 | Pass | Pass |
| Sinjoh Ruins exterior `0x4E5A` | (24, 9) | 2 | Pass | Pass |

The two JS save inspectors passed **50/50 checks** across 25 batteries, including 16/16 checks on the advanced saves. Three EN → DE → EN round trips, four invalid-name slot tests and four title-option tests passed.

The six fallback loads used a single changed byte in the newer party sector with intact generation footers. The older generation restored its own party and titles.

Separate Slice 4 slot-selection suites checked 289 battery images per language (7 mixed, 25 Hoenn and 257 general), including 95 explicit layouts and 15 saved music IDs. The optional exhaustive sweep was outside this run.

## Evaluation limits

Advanced tests staged regional progress, saved twice in game and cold-booted independent emulator processes. The driver positioned the player at each captain and used the in-game ferry menu for every crossing. A full continuous human four-region playthrough, real GBA hardware tests and a subjective soundtrack listening pass remain open. Emulator stack probes cover selected paths and interrupt timing can differ on hardware.

## Recorded native checks

```json
{
  "game_source_sha": "552927b396d50cd0e89ca44267077588203a48f1",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 278,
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
  "cold_continues": 18,
  "advanced_continues": 12,
  "advanced_fallback": 6,
  "ferry_departures": 48,
  "post_recovery_departures": 24,
  "save_inspections": 50,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "language_swaps": 3,
  "player_checks": 4,
  "title_options_checks": 4,
  "languages": {
    "en": {
      "rom_sha256": "148690e0297a216a4807945cdf3c394536f50b784796755bdd7d073a1b1bec34",
      "elf_sha256": "e707feb743ec9d61488289ff540570162bd77caaa96a03980e74e7c25d4f3e91",
      "patch_sha256": "0d665ae62bcb5f84e0c0c4c44c26eb63b6b748b24a022e27209d66b52de8af3a",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "c1281116a56ef780c791541a7018d7a7fa14e3db33711bcedcc65da3b3317486",
      "elf_sha256": "20da39e30e5c8c3ccfabe37d1728c9414eceb45c7a4facfaff8ceb37fbcfad05",
      "patch_sha256": "504df14122afc3add6a4df414cc00168708264ed97dd1209d46edfd040a0af72",
      "iwram_used_bytes": 27240
    }
  },
  "rom_sha256": "148690e0297a216a4807945cdf3c394536f50b784796755bdd7d073a1b1bec34",
  "elf_sha256": "e707feb743ec9d61488289ff540570162bd77caaa96a03980e74e7c25d4f3e91",
  "patch_sha256": "0d665ae62bcb5f84e0c0c4c44c26eb63b6b748b24a022e27209d66b52de8af3a",
  "sinjoh_continues": 4,
  "sinjoh_inspections": 8,
  "m23_checks_en": 17,
  "m23_checks_de": 17
}
```
