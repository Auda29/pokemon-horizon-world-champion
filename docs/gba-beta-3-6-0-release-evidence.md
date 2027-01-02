# beta-3.6.0 Public Beta verification

**Spoiler warning.** This report names opponents and championship goals.

On 2 January 2027, M24 verified game source `f555d8fb3a3e333595610d56aa9a1872837ba941`. The release kit reuses those binaries. The [manifest](../config/release-beta-3.6.0.json) records the game revision. The tools archives identify the packaging checkout separately.

[Previous verification](gba-beta-3-5-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Save upgrades](save-compatibility.md#bring-an-older-horizon-save-forward)

## Clean builds and budgets

Both languages reproduced the same ROM and ELF bytes across two independent clean local m5 builds and one offline Docker run each. All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. German builds used `--lang de --strict-l10n`. The two containers used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`) with networking disabled. Each log had zero C, LTO or script warnings, 212 known PNG metadata warnings and four newlib stub warnings.

| Language | Build | UTC interval on 2 January | Build ID | Receipt SHA-256 | Raw MAP bytes | Raw MAP SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| EN | Local A | 00:27:54–00:47:44 | `fb3c902bd3294932aa95775951c38a02` | `1d28a865dd9b3e68cee1ea3c44ea99e3d49f9995dc2439752d4c7d9a0bbbb226` | 7,880,487 | `3e9b578344bd958bb22f22b14b95d04acd950f06dcea856e0e0af8daafddd19a` |
| EN | Local B | 00:56:58–01:21:07 | `f5cdc8ac28bd49c8b35020997e8aeb8a` | `3479cd123721436bd882653030493aa3f15abede5de7add8eeb823885f3d7643` | 7,880,487 | `e0003dada91f829288e12eb69e1b7256d256b577e50486c0af86fee070e94d4a` |
| EN | Docker | 01:21:12–01:37:09 | `e325eb7b97d449019257787976c1e8ad` | `b777ac919890b83dcb0b56377ec283b0a46b286731aaae32174c785cf7898fa9` | 7,050,369 | `7208bef9a755284fe13096f63f9a54c696b1e951f839bea380ef9180f92eb628` |
| DE | Local A | 00:27:54–00:48:38 | `fabff78b0c2a498ab5dc769d30f8a256` | `2fbeb310c82262b6cf36fde2f0878509d7f449b3ee70daff04e8fefda1408673` | 7,878,305 | `47c7df3c9a958287f6365a8cb569deb355332d57498a9554a3cb6896d4a59df1` |
| DE | Local B | 00:56:58–01:21:34 | `20c893b138764381acf1ed7b72807b5b` | `2e2f01185df7ba773410f6a90c62a2f7280b5259afad4c7ddba08b5f1e0dd038` | 7,878,305 | `7fd655732334a815b5b43b7fcc1e32a8e954096d8312633cd7aecbdd67c189c0` |
| DE | Docker | 01:21:37–01:37:56 | `37b9a22b13484842823ba69d6e214ed9` | `cb4edb8d9b172d129f595957c097b3ddbad51f61e3d2465914d853848d6e93fb` | 7,048,838 | `86b654e7b508aa84c10e2d54851a1703b194549a9a031a5dcc407bd7f2ad776c` |

| Local A file | Bytes | SHA-256 |
| --- | --- | --- |
| `pokemon-horizon-world-champion-beta-3.6.0-en.gba` | 33,554,432 | `b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e` |
| `pokemon-horizon-world-champion-beta-3.6.0-en.elf` | 35,286,540 | `2fbbae147bd5dc1c5f2a58cd043a20de47f91152108a8aa431c0fcca4ab3f012` |
| `pokemon-horizon-world-champion-beta-3.6.0-en.map` | 7,880,487 | `3e9b578344bd958bb22f22b14b95d04acd950f06dcea856e0e0af8daafddd19a` |
| `receipt-en.json` | 10,433,831 | `1d28a865dd9b3e68cee1ea3c44ea99e3d49f9995dc2439752d4c7d9a0bbbb226` |
| [pokemon-horizon-world-champion-beta-3.6.0-en.hzmp](patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp) | 9,888,949 | `8f08e1b3eab931c676d06d16572217773c572bb5815b4f99c2c9d3213c360a4b` |
| `pokemon-horizon-world-champion-beta-3.6.0-de.gba` | 33,554,432 | `fbb2a6c0089239f98d28dc58377a4178bdebc3775a67d618063252635646be5f` |
| `pokemon-horizon-world-champion-beta-3.6.0-de.elf` | 35,380,492 | `c4c6f17179c126bd7f0283f39de2e39615b06b94df450b42a4178449441fb47b` |
| `pokemon-horizon-world-champion-beta-3.6.0-de.map` | 7,878,305 | `47c7df3c9a958287f6365a8cb569deb355332d57498a9554a3cb6896d4a59df1` |
| `receipt-de.json` | 10,449,818 | `2fbeb310c82262b6cf36fde2f0878509d7f449b3ee70daff04e8fefda1408673` |
| [pokemon-horizon-world-champion-beta-3.6.0-de.hzmp](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp) | 10,359,383 | `17126121305617f3096a008df23a44a6b7fbff9957e2b20cfc561ffb67d849b5` |

The linked images occupy 23,334,648 B in English (+30,656 B) and 23,429,504 B in German (+30,888 B) compared with beta-3.5.0. Both fit under 30 MiB before padding. Replacing temporary GCC paths and LTO prefixes reconciled the three maps per language. The normalized SHA-256 values were `0095cef99082178747ca256d1c5944ed42a25c101bcc7a9337539c8550b3ad6e` (EN) and `991c060d6828aeefa5147a0845ef73b369bd42cbf8e25a0d069b01dd8d2a1a70` (DE).

The Docker runs used a read-only workspace with `--pull=never --network=none`. Four known pkg-config lookup messages appeared per build. The initial Local B conversions stopped with exit 143. Only fresh, completed runs count here.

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

- **281/281 native ARM tests** passed on a separate clean English m5 test tree, including 270 Horizon and 11 HZSV tests.
- Strict German localization applied 33,906/33,906 entries and 85 graphics with zero glossary warnings or errors. All 1,025 positions in the linked DIN 5007-1 table matched.
- Both ROMs reached 493/493 National and 211/211 Hoenn entries on 162/162 starter and Dojo paths. Each passed 31/31 PC family checks and 168/168 linked and live music checks across two loops. Peak simultaneous direct-sample attacks numbered six.

The unmodified M18.9 driver and M9.5 audit checked all 636 headers (219 Johto and 417 Sinnoh), Route 28 and seven surf routes. Johto used 34 daytime themes. Sinnoh used 48 day and 25 night themes. Each pass covered 1,521 parts, 1,497 recurring parts and 237,586 attacks. The DIN table included all 493 active National entries.

## Sinnoh postgame stories

The Platinum postgame driver passed **24/24 EN** and **24/24 DE** checks across four stories in each language. It checked 12 trainer names and 46 linked texts in each ROM. The widest lines measured 208 px in English and 197 px in German against a 208 px limit. All 35 captures per language preserved the native 240 × 160 pixels as uniform 3 × 3 blocks at 720 × 480.

| Story | Verified behavior |
| --- | --- |
| Fight Area | A short party could not enter. Cancellation, defeat, healing and a successful 2v2 retry alongside Barry against Flint and Volkner worked. |
| Survival Area | Barry offered two consecutive full-team rematches after the tag victory. |
| Stark Mountain | Buck joined the player against Mars and Jupiter. Looker arrested Charon. Returning the Magma Stone restored Heatran. An older save with the stone already returned restored an uncaught Heatran immediately. A prior capture stayed recorded. |
| Survival Area Battleground | Cheryl, Riley, Mira, Marley and Buck each fought two consecutive rematches. The German names are Raissa, Urs, Orisa, Charlie and Avenaro. |

Three native M24 tests covered chamber actors and a pushed boulder on Continue, parties, AI, music and scaling at every difficulty, and both new ledger bits with trainer defeat flags and all 61 reserved bytes preserved. Continue masks were `0x7000` for the Fight Area, `0x20` for the Survival Area, `0xf3` for the chamber and `0xf2` for the Battleground.

Both languages have 1,360 maps and 3,878 warps. The M9.5 verifier originally selected the Johto fingerprint for these builds. Eight new temporary flag owners and Buck’s switch from `0x3023` to `FLAG_TEMP_2` in the chamber account for the difference. Removing the new actors and restoring that flag in the audit data reproduced the exact M23 fingerprint in both languages. The verifier now selects the M24 SHA-256 `2547f405e134a459700601b3b370798b1060e24e186fd617afd29667feccd96a` for these ROMs. The linked dungeon, interior and finale checks passed with this pin.

The driver staged progression, teams, positions and stale actor origins, then wrote five successive native saves per language. All **10/10 same-language Continues** and **10/10 language swaps** restored the expected party, map, tile, object origins and templates in fresh processes. All **20/20 follower checks** passed after walking. Hosted and offline JavaScript matched the counters and CRCs in **20/20 inspections**. The first save has default options and no receipt. The initial test expected the extended flag there. After correcting that expectation, the full matrix passed with unchanged inspectors.

| Writer | Save | Counter | Ledger | HZSV CRC32 | Battery SHA-256 |
| --- | --- | --- | --- | --- | --- |
| EN | fight-area | 1 | `0x0` | `4248645e` | `303738796b7f2c8acc13a465786571de9692363ba7d18c36d0f05523514f3b6c` |
| EN | survival | 2 | `0x80000` | `32032ed9` | `458fbe45f5ee0d4c0580f2fa435a2c3c90f1ed4599923e3da6104c6a831e151e` |
| EN | stark | 3 | `0x80000` | `32032ed9` | `e8a2a62b461d9bfeec07b3f62d5f0c3a7e9c7f085bdeada5893fe0617b88b94d` |
| EN | heatran | 4 | `0x180000` | `d295bbd7` | `bce07bb9879cefa9a512771d95c19a1df3181e015a45f99b7f1605890a9228c0` |
| EN | battleground | 5 | `0x180000` | `d295bbd7` | `9ae9dfcfe3d6ac6e0a7c7039a93c75dabf6299da7d42e95f283d9757fc30c18f` |
| DE | fight-area | 1 | `0x0` | `4248645e` | `29e9fe6f7fcfbeca94b864578bb3c291c6b597954aa55b04f08c4e8cabbf0cca` |
| DE | survival | 2 | `0x80000` | `32032ed9` | `1c9fd907b348ad2c2e7b34e7d3f3460c1b52493cdd6497ee182e32bd8023fe22` |
| DE | stark | 3 | `0x80000` | `32032ed9` | `63d3e216e0ed7da97cd22a9bf9a3c9233246494afa142681f802213c38c72ccf` |
| DE | heatran | 4 | `0x180000` | `d295bbd7` | `638d5bc425925c01685d05afdfbcee69d1ae1e2726433ca231c9ebd3d61799c6` |
| DE | battleground | 5 | `0x180000` | `d295bbd7` | `ba589444020572eb4651eb04b5e6ffd2186f485edc1fdffe49f3ac7cb29300fa` |

## Johto postgame stories

The live driver passed **17/17 EN** and **17/17 DE** checks, including a linked text and map check in each language. Of 46 texts per language, the widest line reached 208 px in English and 204 px in German within the 208 px limit. Six native tests covered these events. All 16 captures retained the same 3× pixel scale.

| Story | Verified behavior |
| --- | --- |
| Dragon’s Den | Silver joins the player against Lance and Clair. Defeat heals the party. Victory unlocks rematches. |
| Indigo Plateau | Silver fought two consecutive rematches with his full team. |
| Ilex Forest and Tohjo Falls | The Celebi hint remained available after the Pichu gift. Giovanni wins and losses returned control without leaving actors behind. |
| Sinjoh Ruins | Full storage preserved the gift. Retry delivered to the PC. All three Lv. 1 choices carried their Orb. The temple, guide, revisit and cold Continue worked. |
| Spiky-eared Pichu | The gift had the expected moves and PP, followed the player and could not evolve. |

The driver staged progression, starting positions and parties before playing the events.

## Stadium journal and intro

At zero seals the journal shows **0 seals · Card: A → SELECT** and **Red on Mt. Silver, Hoenn & Sinnoh Leagues**. German shows **0 Siegel · Pass: A → SELECT** and **Rot am Silberberg, Hoenn- und Sinnoh-Liga**. Both lines fit without clipping in each language. The status cleared START by 44 pixels in English and 30 in German. The hints had 39 and 38 pixels of clearance respectively.

Both languages passed the 930-tick intro, 28/28 skips each, idle replay and title handoff with 2,684 B of intro stack clearance. After the Olivine charter to map `0x5306` (14, 24), both Plaza arch lanes (x = 13 and 15) allowed ten uninterrupted steps to y = 14 at 16-frame intervals. The central plaque blocked movement for 48 frames, displayed its inscription and returned control. Each ROM passed 13 opening, 22 ceremony and 24 Oak and lab checks.

## Four-ROM HZMP1

Both [patches](multirom-patcher.md) use the [four US Rev 0 inputs](../config/multirom-inputs.json) with `custom_inputs=false`. Encoding used Platinum NTR. Four literal audits found zero retail matches of at least 16 bytes within individual TargetInsert actions. Shorter or split matches remain possible.

| HZMP1 bytes | EN | DE |
| --- | --- | --- |
| emerald | 5,360,290 | 4,483,305 |
| firered | 631,993 | 578,129 |
| heartgold | 204,869 | 202,078 |
| platinum | 28,287 | 28,304 |
| target_copy_bytes | 16,150,572 | 16,549,978 |
| insert_bytes | 11,178,421 | 11,712,638 |
| action_bytes | 12,657,955 | 13,399,603 |
| payload_bytes | 9,887,530 | 10,357,964 |

**16/16 reconstructions** matched the installed binaries and hashes across EN and DE, NTR and DSi Platinum, Python CLI, hosted JS, offline JS and an embedded HTML fixture. Slice 3 used temporary version and digest pins with unchanged codecs. **72/72 tamper rejections** covered 16 CLI and 32 JavaScript donor mutations plus 12 CLI and 12 JavaScript header, manifest or payload mutations. The encoder also rejected 8/8 one-bit donor changes. The longest reported literal match was zero. JavaScript ran under Node v26.13.0.

## Cold Continue and cross-language save compatibility

**20/20 legacy cold Continues** restored Johto at map `0x4b00`, (5, 6), counter 1, no party or badges and CRC32 `ad541970`. The HZSV record and all 131,072 Flash bytes stayed unchanged. The comparison excludes RTC footers. Nine saves were archived batteries and the tenth came from beta-3.5.0 EN.

| Source | Target | Battery SHA-256 | Cold Continue |
| --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.6.0-en | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| alpha-2.2.0 | beta-3.6.0-de | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` | Pass |
| beta-3.0.0 | beta-3.6.0-en | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.0.0 | beta-3.6.0-de | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` | Pass |
| beta-3.1.0 | beta-3.6.0-en | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.0 | beta-3.6.0-de | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` | Pass |
| beta-3.1.1 | beta-3.6.0-en | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.1.1 | beta-3.6.0-de | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` | Pass |
| beta-3.2.0 | beta-3.6.0-en | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.2.0 | beta-3.6.0-de | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` | Pass |
| beta-3.3.0 | beta-3.6.0-en | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.3.0 | beta-3.6.0-de | `e12da1b206ff35e20e39e225819090b290ca8f5f8124a397706bce8aee8182d8` | Pass |
| beta-3.4.0 | beta-3.6.0-en | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.0 | beta-3.6.0-de | `c565789df3dfa4ae7998e21d232cb4bcd31c3f7bd6d21213c4165cb92f514697` | Pass |
| beta-3.4.1 | beta-3.6.0-en | `7387313af8b71a40f10d07ddaa06d27d3c3f16633c4a840f58be05408a8c2516` | Pass |
| beta-3.4.1 | beta-3.6.0-de | `7387313af8b71a40f10d07ddaa06d27d3c3f16633c4a840f58be05408a8c2516` | Pass |
| beta-3.4.2 | beta-3.6.0-en | `7c2adc035a8ecd310bb4cc5ed1a7aa3e99a06b4261511772567ae1236ac0d067` | Pass |
| beta-3.4.2 | beta-3.6.0-de | `7c2adc035a8ecd310bb4cc5ed1a7aa3e99a06b4261511772567ae1236ac0d067` | Pass |
| beta-3.5.0 | beta-3.6.0-en | `8b8dd3c1b7bcd68b992fa37f61f7f995fbeb275858d16bcd9801b09951cf5213` | Pass |
| beta-3.5.0 | beta-3.6.0-de | `8b8dd3c1b7bcd68b992fa37f61f7f995fbeb275858d16bcd9801b09951cf5213` | Pass |

**12/12 advanced multi-region cold Continues passed**, including **6/6 corruption recoveries**. Each source was saved twice in game. Both generations preserve 32 badges, four discovered piers with travel enabled, three seals and the World Championship bracket. Gen 2 has six party members, five titles and bracket state 3. Corrupting the newer party sector selects Gen 1, with four party members, three titles and bracket state 2. Both retain seed 1. Every cold load reproduced the source snapshot and left Flash unchanged.

| Writer | Reader | Gen 2 | Gen 1 fallback |
| --- | --- | --- | --- |
| beta-3.5.0-en | beta-3.6.0-en | Pass · status 1 | Pass · status 255 |
| beta-3.5.0-en | beta-3.6.0-de | Pass · status 1 | Pass · status 255 |
| beta-3.5.0-de | beta-3.6.0-en | Pass · status 1 | Pass · status 255 |
| beta-3.5.0-de | beta-3.6.0-de | Pass · status 1 | Pass · status 255 |
| beta-3.6.0-en | beta-3.6.0-de | Pass · status 1 | Pass · status 255 |
| beta-3.6.0-de | beta-3.6.0-en | Pass · status 1 | Pass · status 255 |

**48/48 live ferry departures passed.** Each of the 12 advanced loads completed Johto → Kanto → Hoenn → Sinnoh → Johto. The six intact loads accounted for 24 departures and the six recoveries for another 24. Each crossing reached the expected pier and restored field control with travel enabled. Flash remained unchanged through the circuit. Each origin accounted for 12 departures. The destination maps were `0x2304`, `0x0909`, `0x5256` and `0x4b68` in order.

**4/4 Sinjoh language swaps** passed in fresh processes. The driver staged Arceus and bits 15, 16 and 18, then earned bit 17 by choosing Giratina. Both directions restored the party, exact tile and HZSV v3 ledger `0x78000` (CRC32 `0075891b`) without changing Flash. Both inspectors passed all 8/8 checks.

| Map | Tile | Counter | EN → DE | DE → EN |
| --- | --- | --- | --- | --- |
| Mystri Stage `0x4E5B` | (18, 25) | 1 | Pass | Pass |
| Sinjoh Ruins exterior `0x4E5A` | (24, 9) | 2 | Pass | Pass |

The two JS save inspectors passed **72/72 checks** across 36 batteries, including 16/16 checks on the advanced saves and 20/20 on the Sinnoh postgame saves. Three EN → DE → EN round trips, four invalid-name slot tests and four title-option tests passed.

The six fallback loads used a single changed byte in the newer party sector with intact generation footers. The older generation restored its own party and titles.

Both locked builds had 85 map groups, 1,360 maps, 226 holes, 1,234 live layouts of 1,437 and seven off-map warp events. Separate Slice 4 slot-selection suites checked 289 battery images per language (7 mixed, 25 Hoenn and 257 general), including 95 explicit layouts and 15 saved music IDs. The optional exhaustive sweep was outside this run.

## Evaluation limits

Advanced tests staged regional progress, saved twice in game and cold-booted independent emulator processes. The driver positioned the player at each captain and used the in-game ferry menu for every crossing. A full continuous human four-region playthrough, real GBA hardware tests and a subjective 168-track listening pass remain open. Emulator stack probes cover selected paths and interrupt timing can differ on hardware.

## Recorded native checks

```json
{
  "game_source_sha": "f555d8fb3a3e333595610d56aa9a1872837ba941",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 281,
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
  "cold_continues": 20,
  "advanced_continues": 12,
  "advanced_fallback": 6,
  "ferry_departures": 48,
  "post_recovery_departures": 24,
  "save_inspections": 72,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "language_swaps": 3,
  "player_checks": 4,
  "title_options_checks": 4,
  "languages": {
    "en": {
      "rom_sha256": "b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e",
      "elf_sha256": "2fbbae147bd5dc1c5f2a58cd043a20de47f91152108a8aa431c0fcca4ab3f012",
      "patch_sha256": "8f08e1b3eab931c676d06d16572217773c572bb5815b4f99c2c9d3213c360a4b",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "fbb2a6c0089239f98d28dc58377a4178bdebc3775a67d618063252635646be5f",
      "elf_sha256": "c4c6f17179c126bd7f0283f39de2e39615b06b94df450b42a4178449441fb47b",
      "patch_sha256": "17126121305617f3096a008df23a44a6b7fbff9957e2b20cfc561ffb67d849b5",
      "iwram_used_bytes": 27240
    }
  },
  "rom_sha256": "b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e",
  "elf_sha256": "2fbbae147bd5dc1c5f2a58cd043a20de47f91152108a8aa431c0fcca4ab3f012",
  "patch_sha256": "8f08e1b3eab931c676d06d16572217773c572bb5815b4f99c2c9d3213c360a4b",
  "sinjoh_continues": 4,
  "sinjoh_inspections": 8,
  "m23_checks_en": 17,
  "m23_checks_de": 17,
  "m24_checks_en": 24,
  "m24_checks_de": 24,
  "m24_same_language_continues": 10,
  "m24_swaps": 10,
  "m24_followers": 20,
  "m24_inspections": 20
}
```
