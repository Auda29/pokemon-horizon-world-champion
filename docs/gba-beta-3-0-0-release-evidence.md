# beta-3.0.0 Public Beta verification

**Spoiler warning.** This technical report reveals late-game locations, encounters and story events.

The published beta-3.0.0 release contains the English game with 1,358 maps across four regions. The checks below used game sources at `a451aafa7b9dcd74c048b86216ed7d0351f4ca72`. Packaging, release pins and documentation followed that source revision. The ROM and patch hashes below match the [published manifest](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.0.0/config/release-beta-3.0.0.json). A continuous human playthrough across all four regions remains pending.

[Release manifest](../config/release-beta-3.0.0.json) · [Retail input pins](../config/multirom-inputs.json) · [Previous release](gba-alpha-2-2-0-release-evidence.md) · [Reproduction commands](build-and-release.md#build-offline-with-docker)

## Changes since alpha-2.2.0

- **M18.1** updated onboarding, the social preview, favicon and bug form. CI verifies the release tag, asset list and checksums. The beta workflow attaches all assets at draft creation and rechecks the remote tag before publication.
- **M18.2** validates Continue locations, layouts and party counts. The inspectors use the linked map tables. Browser downloads have size bounds and official HZMP1 checks use content and hashes independently of the local filename.
- **M18.3** adds [Career Options](player-guide.md#career-options) under START → OPTION → SELECT. Story, Normal, Hard and Expert adjust the target by −3, 0, +4 and +8. The Exp. Share All setting is shared with the Bag. Follower visibility persists across saves.
- **M18.4** rebalances [shop prices](player-guide.md#shopping), adds PC release protection and clarifies evolutions, trades and diploma choices.
- **M18.5** smooths first-clear Gym scaling after badge 24 up to Lv. 72 on Normal. The Distortion World uses an indigo and cyan battle scene. The Grand Final uses gold and navy. The first coronation and Hall save proceed with a full Bag. The Lobby registrar holds both gifts together. Pallet exits and travel clues were also corrected.
- **M18.6** adds all nine [solo Mythicals](player-guide.md#mythical-quests), four new rooms and a quest ledger within HZSV v3.
- **M18.8** defers libmGBA loading until a core opens and extends the [PC release guard](progression-rules.md) to 27 rows covering the 12 starter families, seven fossil families and the Porygon, Riolu, Togepi, Tyrogue, Beldum, Drifloon and Eevee lines, plus Manaphy until Phione is registered. A Phione Egg cannot replace Manaphy.
- **M18.9** brings [31 authentic Johto and Sinnoh signature tracks](player-guide.md#regional-music) to the native GBA soundfont. See the [arrangement credits](../CREDITS.md).
- **M18.10** rebuilds the cartridge, four-ROM patch and eight public beta assets.

## Clean builds and budgets

Control A reuses the clean M18.9 build `2b2e1ee1877b43c08740ea86e660074a`. All 173 input digests matched `a451aaf` (12 patches, 31 overlay files, 126 converter files, three M5 data and generator files and the build runner). The compiler, engine, five donor commits and budgets also matched. Control B ran `python3 tools/gba_build.py build --clean --profile m5` in a fresh work root. The third clean build ran in `horizon-release:v1.1.0` on linux/amd64 with `--network=none --pull=never`, a read-only `/workspace` and an independent writable build root.

Docker image ID `sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`. Compiler `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. The [engine lock](../config/gba-engine.lock.json) and frozen M2a–M4 pins are unchanged.

The ROM and ELF from Control B and Docker each matched Control A byte for byte. Temporary compiler object paths vary in the linker maps, so the map hashes in the build receipts differ.

| Build | ROM SHA-256 (33,554,432 bytes) | ELF SHA-256 (33,057,980 bytes) |
| --- | --- | --- |
| A | `ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a` | `14646729cd1f2c5830d66282a94058d5d5692afa1fbdcad0bfee321eeed883ff` |
| B | `ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a` | `14646729cd1f2c5830d66282a94058d5d5692afa1fbdcad0bfee321eeed883ff` |
| Offline Docker | `ef50c55889c0e26194f0ae9315bd76702a105ad19140d2b09ca1d13a9b141e1a` | `14646729cd1f2c5830d66282a94058d5d5692afa1fbdcad0bfee321eeed883ff` |

| Resource | Used (bytes) | Ceiling (bytes) |
| --- | ---: | ---: |
| Linked ROM | 22,392,128 | 31,457,280 |
| EWRAM | 223,770 | 262,144 |
| Static IWRAM | 28,388 | 32,768 |
| SaveBlock1 | 14,144 | 15,872 |
| SaveBlock2 | 2,544 | 3,968 |
| SaveBlock3 | 4 | 1,624 |
| Pokémon storage | 34,144 | 35,712 |

SaveBlock1 has **1,728 bytes free** after HZSV v3 (1,024 bytes). The record includes 4,096 trainer bits, 1,216 item flags and 61 reserved zero bytes. Each boxed Pokémon occupies 80 bytes. See the [allocation table](save-compatibility.md#hzsv-v3-allocation).

### IWRAM stack measurement

The M18.2 libmGBA probe tracks the system stack pointer at instruction granularity and independently checks a memory sentinel. Static allocation ends at `0x03006ee4`. The initial system SP is `0x03007e40`. The lowest observed SP, `0x030074f8` in battle, gives a depth of 2,376 bytes and a remaining margin of **1,556 bytes**. The sentinel agrees. That clears the 1,024-byte guard by 532 bytes on these paths.

| Path | Minimum SP | Untouched bytes |
| --- | --- | ---: |
| Continue, START and World Map, reload with options and flags | `0x030076e8` | 2,052 |
| Trainer Card and Save | `0x03007510` | 1,580 |
| Battle | `0x030074f8` | 1,556 |

The same driver checked 85 groups, 1,358 maps, 226 holes and 1,232 live layouts among 1,435 entries against both browser tables. Invalid map, layout and party fixtures exercised slot fallback and unsupported-version handling.

### Regional music and stack margin

M18.9 adds **202,088 bytes** of linked ROM over M18.8 and **0 bytes** of static EWRAM, IWRAM or save data. Songs 610–640 use the existing GBA mixer. Sixteen arrangements combine parts to fit its ten-track limit. All 298 parts have in-track loop targets.

On the reconstructed ROM, libmGBA checked 21 daytime and eight nighttime map arrivals, 17 trainer battles and five legendary encounters. All 31 songs played with their expected headers, active parts, a nonzero BGM-owned Direct Sound envelope and looping cursors. The M5 night lookup returns tracks outside `[START_MUS, END_MUS)` unchanged before indexing the table. The Hall of Origin kept song 640 at noon and 22:00. Arceus used song 639. These checks do not assess the mix by ear.

A separate one-slot Continue through Cynthia’s ten-part battle reached SP `0x030072f8` (2,888 bytes deep). The sentinel confirmed **1,044 bytes** untouched, just 20 above the 1,024-byte guard. The M18.2 result of 1,556 bytes applies to its standard battle fixture. Neither probe establishes a worst-case bound.

## Four-ROM HZMP1

The [official beta-3.0.0 patch](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.0.0/docs/patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp) is 9,438,252 bytes. SHA-256 `30dd532b09e344e3131fd9f57e6181eb3413315db2998670aec6d82aef0342e9`. The Python CLI created it with `custom_inputs=false` and verified the reconstructed target. The 11,947,091 action bytes compressed to a 9,436,838-byte zlib payload.

<details>
<summary>Original checksum record from the beta-3.0.0 kit</summary>

This Markdown refers to the patch inside the original archive. On the web, use the tagged link above.

```markdown
The [official patch](patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp) is 9,438,252 bytes. SHA-256 `30dd532b09e344e3131fd9f57e6181eb3413315db2998670aec6d82aef0342e9`.
```

</details>

The following US Rev 0 inputs passed before normalization.

| Cartridge | Code | SHA-1 |
| --- | --- | --- |
| Emerald | BPEE | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` |
| FireRed | BPRE | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` |
| HeartGold | IPKE | `30793e274fb4c7ba070ae226edbdfe355504b1f5` |
| Platinum NTR | CPUE | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` |
| Platinum DSi-signed | CPUE | `ce81046eda7d232513069519cb2085349896dec7` |

`SourceCopy` contributed 5,309,272 from Pokémon Emerald, 625,160 from Pokémon FireRed, 167,819 from Pokémon HeartGold, 23,263 from Pokémon Platinum (bytes). `TargetCopy` supplied 16,881,991 bytes and `TargetInsert` supplied 10,546,927 bytes.

The [retail audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) ran `python3 tools/multirom_patcher.py audit-literals --min-bytes 16` with the four cartridge arguments and the candidate patch. It returned `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This tests exact runs within individual inserts. Shorter matches, runs across action boundaries and adapted material remain possible. Review distribution rights separately.

| Decoder | Exact target, both Platinum editions | One flipped bit in each input |
| --- | ---: | ---: |
| Python CLI | 2/2 | 4/4 rejected |
| Hosted module in Node | 2/2 | 4/4 rejected |
| Source standalone HTML in Node | 2/2 | 4/4 rejected |
| Kit HTML with embedded patch in Node | 2/2 | 4/4 rejected |

The Node harness streamed the hosted patch from a local response and decoded the embedded copy directly from the kit. Each run read donors in slot order and used weak references and forced garbage collection to verify that the previous file buffer was collectible before the next read. Peaks were one live donor, 128 MiB of donor file data and one concurrent read. These figures exclude codec storage, the output ROM and runtime overhead.

## Single-save completion

The linked M16.4 reachability audit covered **162/162** combinations (81 starter sets × two Dojo choices), reaching **493/493 National** and **211/211 Hoenn**. The National diploma still needs 484 non-Mythical entries. All 493 earn additional recognition in Lilycove.

The M18.6 driver staged prerequisites and exercised seven wild encounters, retry after defeat or escape, capture and retirement, the Manaphy Egg, Manaphy × Ditto breeding and Phione hatching. It used native specials to advance Egg checks. The Hall of Origin test saved and reloaded after capture. These are targeted emulator checks and a reachability analysis. They do not establish a continuous human playthrough.

### PC release protection

The host audit derived 26 multi-member finite families from the linked wild tables, gifts, static encounters, trades, evolutions and breeding rules. All 26 matched the compiled table. Aerodactyl accounts for the remaining row. The wider table adds 240 bytes to linked ROM. Static IWRAM, EWRAM and save sizes are unchanged.

In libmGBA the PC refused the sole boxed, party and cursor-held Beldum, Drifloon and Eevee. It also refused a lone Metang, Drifblim or Vaporeon with the family incomplete. For each line, a spare Egg, a Day Care alternate or a complete National Dex record (3/3, 2/2 and 8/8 respectively) allowed release. A Phione Egg did not allow release of the last Manaphy.

## Save and kit checks

The reconstructed cartridge booted from frame zero in libmGBA 0.10.2. A new Kanto career took a starter, used native Save and restored its snapshot on cold Continue. The pinned alpha-2.2.0 cartridge loaded an archived alpha-1.3.0 Kanto save and wrote a new generation through the in-game Save command. A separate cold Continue on the beta restored that generation with **Difficulty = Normal**, **Follower = ON** and **mythicalFlags = 0**. Keep the original battery save before upgrading. Older versions can reject newly populated beta fields.

The [packaging commands](build-and-release.md#verify-the-playtest-kit) accept only the exact manifest tag. Both `v3.0.0` and `v2.0.0` were rejected. The eight public assets include seven verified checksum entries and the checksum list. Both archives include `LICENSE`, `CREDITS.md`, the source patcher and the separate bundle. The single-file download embeds the bundle. Neither archives nor loose assets contain ROMs, ELF files, saves or BPS patches.
