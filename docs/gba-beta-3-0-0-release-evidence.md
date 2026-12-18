# beta-3.0.0 Public Beta verification

This unpublished M18.8 refresh builds on `7961570` and includes M18.1–M18.6. The English game spans 1,358 maps across four regions. Publication awaits the M18.8 three-way re-review and owner approval. A complete four-region human playthrough remains pending.

[Release manifest](../config/release-beta-3.0.0.json) · [Retail input pins](../config/multirom-inputs.json) · [Previous release](gba-alpha-2-2-0-release-evidence.md) · [Reproduction commands](build-and-release.md#build-offline-with-docker)

## Changes since alpha-2.2.0

- **M18.1** updated onboarding, the social preview, favicon and bug form. CI verifies the release tag, asset list and checksums. The beta workflow attaches all assets at draft creation and rechecks the remote tag before publication.
- **M18.2** validates Continue locations, layouts and party counts. The inspectors use the linked map tables. Browser downloads have size bounds and official HZMP1 checks use content and hashes independently of the local filename.
- **M18.3** adds [Career Options](player-guide.md#career-options) under START → OPTION → SELECT. Story, Normal, Hard and Expert adjust the target by −3, 0, +4 and +8. The Exp. Share All setting is shared with the Bag. Follower visibility persists across saves.
- **M18.4** rebalances [shop prices](player-guide.md#shopping), adds PC release protection and clarifies evolutions, trades and diploma choices.
- **M18.5** smooths first-clear Gym scaling after badge 24 up to Lv. 72 on Normal. The Distortion World uses an indigo and cyan battle scene. The Grand Final uses gold and navy. The first coronation and Hall save proceed with a full Bag. The Lobby registrar holds both gifts together. Pallet exits and travel clues were also corrected.
- **M18.6** adds all nine [solo Mythicals](player-guide.md#mythical-quests), four new rooms and a quest ledger within HZSV v3.
- **M18.8** defers libmGBA loading until a core opens and extends the [PC release guard](progression-rules.md) to 27 rows covering the 12 starter families, seven fossil families and the Porygon, Riolu, Togepi, Tyrogue, Beldum, Drifloon and Eevee lines, plus Manaphy until Phione is registered. A Phione Egg cannot replace Manaphy.

## Clean builds and budgets

Controls A and B each ran `python3 tools/gba_build.py build --clean --profile m5` in separate fresh work roots. The third clean build ran in `horizon-release:v1.1.0` on linux/amd64 with `--network=none --pull=never`, a read-only `/workspace` and an independent writable build root.

Docker image ID `sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`. Compiler `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. The [engine lock](../config/gba-engine.lock.json) and frozen M2a–M4 pins are unchanged.

The ROM and ELF from Control B and Docker each matched Control A byte for byte.

| Build | ROM SHA-256 (33,554,432 bytes) | ELF SHA-256 (32,550,828 bytes) |
| --- | --- | --- |
| A | `891bfcf8b0da69a90e9c72dc7ae2e19d4452be3f058a2fb9cb555fa101bb4eb7` | `bc59f5a617ef8078b39373a21702a7331f919608c3b3c4e00ba6bade7dee9690` |
| B | `891bfcf8b0da69a90e9c72dc7ae2e19d4452be3f058a2fb9cb555fa101bb4eb7` | `bc59f5a617ef8078b39373a21702a7331f919608c3b3c4e00ba6bade7dee9690` |
| Offline Docker | `891bfcf8b0da69a90e9c72dc7ae2e19d4452be3f058a2fb9cb555fa101bb4eb7` | `bc59f5a617ef8078b39373a21702a7331f919608c3b3c4e00ba6bade7dee9690` |

| Resource | Used (bytes) | Ceiling (bytes) |
| --- | ---: | ---: |
| Linked ROM | 22,190,040 | 31,457,280 |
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

## Four-ROM HZMP1

The [official patch](patches/pokemon-horizon-world-champion-beta-3.0.0.hzmp) is 9,323,173 bytes. SHA-256 `487870159cc52ffb70eea3b3d39a47ac1471b6386ecd8fb078e1afa5b3e26de2`. The Python CLI created it with `custom_inputs=false` and verified the reconstructed target. The following US Rev 0 inputs passed before normalization.

| Cartridge | Code | SHA-1 |
| --- | --- | --- |
| Emerald | BPEE | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` |
| FireRed | BPRE | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` |
| HeartGold | IPKE | `30793e274fb4c7ba070ae226edbdfe355504b1f5` |
| Platinum NTR | CPUE | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` |
| Platinum DSi-signed | CPUE | `ce81046eda7d232513069519cb2085349896dec7` |

`SourceCopy` contributed 5,335,029 from Pokémon Emerald, 631,582 from Pokémon FireRed, 172,982 from Pokémon HeartGold, 22,921 from Pokémon Platinum (bytes). `TargetCopy` supplied 17,012,809 bytes and `TargetInsert` supplied 10,379,109 bytes.

The [retail audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) ran `python3 tools/multirom_patcher.py audit-literals --min-bytes 16` with the four cartridge arguments and the candidate patch. It returned `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This tests exact runs within individual inserts. Shorter matches, runs across action boundaries and adapted material remain possible. Review distribution rights separately.

| Decoder | Exact target, both Platinum editions | One flipped bit in each input |
| --- | ---: | ---: |
| Python CLI | 2/2 | 4/4 rejected |
| Hosted module in Node | 2/2 | 4/4 rejected |
| Source standalone HTML in Node | 2/2 | 4/4 rejected |
| Kit HTML with embedded patch in Node | 2/2 | 4/4 rejected |

The Node harness streamed the hosted patch from a local response and decoded the embedded copy directly from the kit. Each run read donors in slot order and detached the previous file buffer before the next read. Peaks were one live donor, 128 MiB of donor file data and one concurrent read. These figures exclude codec storage, the output ROM and runtime overhead.

## Single-save completion

The linked M16.4 reachability audit covered **162/162** combinations (81 starter sets × two Dojo choices), reaching **493/493 National** and **211/211 Hoenn**. The National diploma still needs 484 non-Mythical entries. All 493 earn additional recognition in Lilycove.

The M18.6 driver staged prerequisites and exercised seven wild encounters, retry after defeat or escape, capture and retirement, the Manaphy Egg, Manaphy × Ditto breeding and Phione hatching. It used native specials to advance Egg checks. The Hall of Origin test saved and reloaded after capture. These are targeted emulator checks and a reachability analysis. They do not establish a continuous human playthrough.

### PC release protection

The host audit derived 26 multi-member finite families from the linked wild tables, gifts, static encounters, trades, evolutions and breeding rules. All 26 matched the compiled table. Aerodactyl accounts for the remaining row. The wider table adds 240 bytes to linked ROM. Static IWRAM, EWRAM and save sizes are unchanged.

In libmGBA the PC refused the sole boxed, party and cursor-held Beldum, Drifloon and Eevee. It also refused a lone Metang, Drifblim or Vaporeon with the family incomplete. For each line, a spare Egg, a Day Care alternate or a complete National Dex record (3/3, 2/2 and 8/8 respectively) allowed release. A Phione Egg did not allow release of the last Manaphy.

## Save and kit checks

The reconstructed cartridge booted from frame zero in libmGBA 0.10.2. A new Kanto career took a starter, used native Save and restored its snapshot on cold Continue. The pinned alpha-2.2.0 cartridge loaded an archived alpha-1.3.0 Kanto save and wrote a new generation through the in-game Save command. A separate cold Continue on the beta restored that generation with **Difficulty = Normal**, **Follower = ON** and **mythicalFlags = 0**. Keep the original battery save before upgrading. Older versions can reject newly populated beta fields.

The [packaging commands](build-and-release.md#verify-the-playtest-kit) accept only the exact manifest tag. Both `v3.0.0` and `v2.0.0` were rejected. The eight public assets include seven verified checksum entries and the checksum list. Both archives include `LICENSE`, `CREDITS.md`, the source patcher and the separate bundle. The single-file download embeds the bundle. Neither archives nor loose assets contain ROMs, ELF files, saves or BPS patches.
