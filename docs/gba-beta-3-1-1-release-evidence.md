# beta-3.1.1 Public Beta verification

**Spoiler warning.** This report reveals late-game locations, encounters, story events and Championship opponents.

Game source `548d5865221397f440dd0dc2178e3631d10f4cce` was verified on 21 December 2026. The release manifest, patch, site and packaging changes follow that revision. The archive summary records the packaging checkout separately. A full uninterrupted human playthrough across all four regions and a subjective listening pass remain pending.

[Release manifest](../config/release-beta-3.1.1.json) · [Previous verification](gba-beta-3-1-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Screenshot provenance](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.1.1/docs/images/screenshots/README.md)

## Cold-Eyes audit and PT-01

- **Opening and controls.** PT-01 clears Oak’s entire window after region selection. A replay of 4,580 controller frames changed only the 114 stale greeting pixels. The World Map highlights just the selected label at all six positions. Career Options has a DONE row and a save reminder. Measured contrast reached 6.47∶1 for hints, 7.11∶1 for the Trainer Card heading and 4.89∶1 in battle.
- **Scenery.** Ruins frame Spear Pillar. Cynthia leads into the shifted summit, and Barry can guide older saves after the tag battle. The Distortion World, Jubilife paving, Lake Verity and Newmoon water, Snowpoint resident, Stadium and Hall reflections changed. Large followers and their shadows shift together. The game retains the same collision and elevation on 1,039,275 tiles across 1,358 maps, 3,876 warps, 419 triggers and 6,523 actor slots.
- **Story and presentation.** Dialogue uses more consistent names and casing. Mew turns and jumps, and the Birth Island triangle reveals Deoxys. A beta-3.1.0 save with the encounter already visible passed escape, return, catch and re-save. Both Grand Final captures now show the sunset arena. The Snowpoint frame uses 22:00 on the emulated game clock. Twelve gallery frames were refreshed.
- **Progression.** Regional Marts, Day Care and guest starters use base progress. Home starters stayed at Lv. 5 and guests joined at 17, 27 and 30. A guest Turtwig registered all three stages at 30, 31 and 32. Lugia and Mewtwo start at 45 and 53 respectively and cap at 70 across all four difficulties. Both passed escape, knockout, retry and capture.
- **Teams.** 128 battle setups covered 16 trainers and 100 tailored sets, including held items, moves, PP and coverage. Both Championship brackets passed. Cynthia and Red change tactics in the Blue and Wallace defense. Both exits, stored gifts and the Hall save worked.
- **Music.** Across 634 regional maps, all 168 tracks played for two loops with active, voiced parts. The arrangements dropped 439 supporting notes while preserving first-part and bass attacks. No score exceeded six simultaneous direct-sample attacks. Sustained notes can still overlap.
- **Player tools.** Both inspectors name the file, size and slot counters and warn before showing recovered progress. The bilingual patchers protect loaded files on language changes and check the selected patch. The guides add emulator instructions, individual Mythical hints and clearer save recovery steps. The patchers explain accepted DS variants, validate offline files before use and let players reset their selections. The gallery supports mobile zoom and separate captions and descriptions. The German preview, accessibility labels and page security policies were updated.
- **Release process.** Public tests pin Pillow. Publication checks tag ancestry, the successful push workflow at the same revision and release environment protection. The tools archives include a sanitized summary. Security guidance, a code of conduct and a pull request template are available in the repository. The previous evidence links to its tagged patch and records both HeartGold pins. The GBA rules guide replaces obsolete DS test commands. These local checks do not establish live deployment settings.

## Clean builds and budgets

Control A (`d8d939cea32f4d4cbcc92f4725593e94`), clean local B (`141ada5a37bd4b14abcc1198ec51df43`) and offline Docker C (`5357dae4617e45f0a33137c0d2a84a0b`) matched byte for byte. All three pairwise `cmp` checks passed for the ROM and again for the ELF. The fresh logs passed the compiler, script and LTO warning audit.

The two fresh runs use `python3 tools/gba_build.py build --clean --profile m5` with independent work roots. Docker uses linux/amd64, `--network=none --pull=never`, a read-only checkout and a writable build mount. Image `horizon-release:v1.1.0` has ID `sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`. The compiler is `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Control A matched the build runner, 12 patches, 31 overlays, 129 converter inputs and four data and generator inputs in this checkout.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| ROM | 33,554,432 | `3ac530669a3d50de77c68442f26371ddcd4dcf9ebfd50b09d7558e0ae58a9d2e` |
| ELF | 35,064,856 | `c39f5de4ba2b75bddb391b08a3157ce5d8fcf339e7be60114318efc1a4f1dc9c` |
| [HZMP1](patches/pokemon-horizon-world-champion-beta-3.1.1.hzmp) | 9,801,183 | `a10238b33480e207e977092d3112fb090338918064b946a7419c0dfe8668fcb4` |

| Resource | Bytes used | Limit |
| --- | ---: | ---: |
| Linked ROM | 23,141,816 | 31,457,280 |
| EWRAM | 223,774 | 262,144 |
| Static IWRAM | 27,996 | 28,224 |
| SaveBlock1 | 14,144 | 15,872 |
| SaveBlock2 | 2,544 | 3,968 |
| SaveBlock3 | 4 | 1,624 |
| Pokémon storage | 34,144 | 35,712 |

The hardware has 32,768 IWRAM bytes. The build, manifest and linked checks reserve 4,096 bytes below the initial stack pointer at offset 32,320. Static data leaves 4,324 bytes. Instruction tracing and the memory sentinel measured a minimum untouched margin of **1,440 bytes across 23 probes**. One-slot Continue with a follower reached SP `0x030072fc`, 2,884 bytes below the initial SP. The measured margin exceeds the 1,024-byte guard by 416 bytes. Hardware timing and untested paths can differ.

## Four-ROM HZMP1

The [retail pins](../config/multirom-inputs.json) cover Emerald BPEE, FireRed BPRE, HeartGold IPKE and Platinum CPUE, all US Rev 0. The official encoder used both NTR inputs and `custom_inputs=false`. The 12,526,800 action bytes compressed to 9,799,767 bytes with zlib.

| SourceCopy by cartridge | Output bytes |
| --- | ---: |
| Emerald | 5,361,922 |
| FireRed | 636,838 |
| HeartGold | 171,793 |
| Platinum | 24,519 |

TargetCopy contributed 16,286,182 bytes and TargetInsert contributed 11,073,178. The [literal audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) ran `python3 tools/multirom_patcher.py audit-literals --min-bytes 16` with the four donors and this patch. It reported `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. Shorter matches, sequences spanning actions and adapted material remain possible.

The CLI, hosted JavaScript and checkout HTML each reconstructed the exact ROM with NTR HeartGold and both Platinum variants. Each decoder rejected a one-bit change in each of the four donors for each variant. JavaScript ran in Node with a local response for the hosted module. The kit HTML used the embedded bundle and passed both reconstructions and eight more mutations. In total, all eight reconstructions matched the clean ROM and all 32 donor mutations failed. A DSi-signed HeartGold dump was unavailable for retail replay. Its alternate SHA-1 pin remains supported.

| Retail input | SHA-1 |
| --- | --- |
| Emerald | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` |
| FireRed | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` |
| HeartGold NTR | `30793e274fb4c7ba070ae226edbdfe355504b1f5` |
| HeartGold DSi-signed (pin only) | `4fcded0e2713dc03929845de631d0932ea2b5a37` |
| Platinum NTR | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` |
| Platinum DSi-signed | `ce81046eda7d232513069519cb2085349896dec7` |

## Single-save completion

All 81 starter combinations and both Dojo choices reached 493/493 National and 211/211 Hoenn entries in the linked audit. There were 53 PC checks across 27 families. The release prompt now refers to the last member of the line. Reviving Aerodactyl completes its single-species family. The price audit covers 36 adjusted prices and nine unchanged Incenses. [Player guide](player-guide.md#completing-the-pokédex)

## Cold Continue

The DSi-signed Platinum reconstruction and matching ELF ran in libmGBA 0.10.2. Two fresh careers saved through the game menu, one in Johto before choosing a starter and one in Kanto with Bulbasaur. The pinned beta-3.1.0, beta-3.0.0 and alpha-2.2.0 ROMs each wrote a Johto battery save from blank Flash using controller input. A separate process cold-booted the candidate with each save. All five retained the name, map, position, party, badges, counter and full HZSV v3 record. The 131,072-byte battery payloads stayed unchanged. SaveBlock1 retains 1,728 free bytes. [Back up the original before upgrading](save-compatibility.md#bring-an-older-horizon-save-forward).

The linked ARM checks and both inspectors agreed across 296 battery images, 2,277,792 map/layout probes and all 65,536 saved music values. They accept 1,376 map/layout pairs and retain 357 nonzero music overrides.

## Recorded native checks

```json
{
  "game_source_sha": "548d5865221397f440dd0dc2178e3631d10f4cce",
  "rom_sha256": "3ac530669a3d50de77c68442f26371ddcd4dcf9ebfd50b09d7558e0ae58a9d2e",
  "elf_sha256": "c39f5de4ba2b75bddb391b08a3157ce5d8fcf339e7be60114318efc1a4f1dc9c",
  "libmgba_version": "0.10.2",
  "stack_probes": 23,
  "stack_top_offset_bytes": 32320,
  "maximum_stack_depth_bytes": 2884,
  "stack_guard_bytes": 1024,
  "minimum_stack_margin_bytes": 1440,
  "battery_images": 296,
  "map_layout_probes": 2277792,
  "saved_music_ids": 65536,
  "music_tracks": 168,
  "patch_sha256": "a10238b33480e207e977092d3112fb090338918064b946a7419c0dfe8668fcb4",
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true
}
```
