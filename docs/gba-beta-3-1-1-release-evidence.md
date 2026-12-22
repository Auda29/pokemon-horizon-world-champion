# beta-3.1.1 Public Beta verification

**Spoiler warning.** This report reveals late-game locations, encounters, story events and Championship opponents.

Game source `cc90bf98ff4368cdcd9d7134a487abeed5cfe2e1` was verified on 21 December 2026. The release manifest, patch, site and packaging changes follow that revision. The archive summary records the packaging checkout separately. A full uninterrupted human playthrough across all four regions and a subjective listening pass remain pending.

[Release manifest](../config/release-beta-3.1.1.json) · [Previous verification](gba-beta-3-1-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Screenshot provenance](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.1.1/docs/images/screenshots/README.md)

## Final candidate checks

- **Encounters.** The Johto Beasts now use base T + 5, bounded to Lv. 28–50. The Lilycove preview and Deoxys battle both use base T + 6, bounded to Lv. 52–70. In libmGBA, all three Beasts appeared at Lv. 28, 42 and 50 at three, eight and 16 badges respectively. At 12 badges and one seal, the sailor and Deoxys battle both showed Lv. 52. With all seals, the battle reached the Lv. 70 cap. These checks covered all four difficulties. All seven wild Mythical tiers use base progress. Mewtwo’s floor is 53.
- **Opening.** Elm and Oak rebuild the supply reminder from the home starter and outstanding gifts after Continue. After a cold restart in each lab, stepping on the doorway tile showed the reminder once and cleared the temporary variable. Johto used the uncollected supplies. The Oak fixture cleared the Ball receipt. The two controller walks covered all six starter balls and both first routes. Both regions point to the Running Shoes. The aide changes directions after the Mystery Egg, the Johto Egg handoff keeps the species a surprise and Birch explains when to return to Mr. Stone.
- **Music.** All 168 songs played for two loops. The linked decoder followed 1,521 parts and compared 237,586 recurring attacks per pass. It resolved key splits by pitch and drum kits by key before counting Direct Sound types 0 and 8 with nonzero velocity and track volume. The peak was six attacks per tick, with zero violations. The arranger removed 16,159 notes in 154 scores, giving priority to melody, bass and rhythm. Sustained notes and sound effects can still overlap.
- **Interface.** System Options shares the darker Career palette. Measured contrast reached 11.10∶1 for the Career prompt and 7.60∶1 for the inactive label. The gallery limits unzoomed frames to the available viewport height. Both save pickers wait for their event handlers. The current patcher link keeps local selections and the offline patcher marks custom bundles. The release workflow checks for a populated reviewer rule. The workflow tests used local fixtures. The web checks used Node and static markup checks. Mobile browser rendering was not rechecked on this revision.

## PT-02, PT-03 and the playtest bug hunt

The final candidate passed **253 native ARM tests** (242 Horizon and 11 HZSV).

The following playtest findings come from the preceding candidate. Controller checks covered both opening walks, all six lab balls, cold Continue before and after each Running Shoes handoff and shoe recovery from older saves. The dialogue audit measured 633 labels and 2,114 lines with a maximum width of 208 pixels. Thirteen live cases included supply retries, the Mystery Egg visit, Eterna and Birch’s lab.

- **H1–H2.** Oak and Elm now direct players to the table. The six balls and the Lake Verity case show the Pokémon, play its cry and wait for confirmation. Mom in Pallet Town and the Guide Gent in Cherrygrove City give Running Shoes once. A native variable preserves a pending handoff across Continue and guest starter choices without changing HZSV v3.
- **M1–M3.** Oak’s aide offers five Poké Balls. Both labs remind players about outstanding supplies. Guest starters and Kiyo’s Tyrogue report PC transfers. Shorter route signs keep directions with their destinations.
- **M4–M6.** Mr. Pokémon offers rest after the Egg and Pokédex presentations. Route 30 accounts for guests. Eterna explains the road closure and announces a Mach Bike only when issued. Birch gives the required survey instructions without a looping choice.
- **L1–L3.** Gifts, adoptions and revivals identify the Pokémon and its destination. Egg cues leave the hatchling a surprise. Violet’s call and Roost guidance, the bedroom map tip and the Route 2 Cut directions reflect the actual controls and requirements.
- **L4–L6.** Starter prompts use consistent species names. A fanfare marks Travel Pass registration with the home professor. Birch keeps the five Poké Balls available after a full Bag prevents delivery.

## Cold-Eyes audit and PT-01

These earlier checks and gallery captures used the preceding candidate. The capture log linked above retains the original build ID and ROM digest.

- **Opening and controls.** PT-01 clears Oak’s entire window after region selection. A replay of 4,580 controller frames changed only the 114 stale greeting pixels. The World Map highlights just the selected label at all six positions. Career Options has a DONE row and a save reminder. Measured contrast reached 6.47∶1 for hints, 7.11∶1 for the Trainer Card heading and 4.89∶1 in battle.
- **Scenery.** Ruins frame Spear Pillar. Cynthia leads into the shifted summit, and Barry can guide older saves after the tag battle. The Distortion World, Jubilife paving, Lake Verity and Newmoon water, Snowpoint resident, Stadium and Hall reflections changed. Large followers and their shadows shift together. The game retains the same collision and elevation on 1,039,275 tiles across 1,358 maps, 3,876 warps, 419 triggers and 6,523 actor slots.
- **Story and presentation.** Dialogue uses more consistent names and casing. Mew turns and jumps, and the Birth Island triangle reveals Deoxys. A beta-3.1.0 save with the encounter already visible passed escape, return, catch and re-save. Both Grand Final captures now show the sunset arena. The Snowpoint frame uses 22:00 on the emulated game clock. Twelve gallery frames were refreshed.
- **Progression.** Regional Marts, Day Care and guest starters use base progress. Home starters stayed at Lv. 5 and guests joined at 17, 27 and 30. A guest Turtwig registered all three stages at 30, 31 and 32. Lugia and Mewtwo start at 45 and 53 respectively and cap at 70 across all four difficulties. Both passed escape, knockout, retry and capture.
- **Teams.** 128 battle setups covered 16 trainers and 100 tailored sets, including held items, moves, PP and coverage. Both Championship brackets passed. Cynthia and Red change tactics in the Blue and Wallace defense. Both exits, stored gifts and the Hall save worked.
- **Player tools.** Both inspectors name the file, size and slot counters and warn before showing recovered progress. The bilingual patchers protect loaded files on language changes and check the selected patch. The guides add emulator instructions, individual Mythical hints and clearer save recovery steps. The patchers explain accepted DS variants, validate offline files before use and let players reset their selections. The gallery supports mobile zoom and separate captions and descriptions. The German preview, accessibility labels and page security policies were updated.
- **Release process.** Public tests pin Pillow. Publication checks tag ancestry, the successful push workflow at the same revision and release environment protection. The tools archives include a sanitized summary. Security guidance, a code of conduct and a pull request template are available in the repository. The previous evidence links to its tagged patch and records both HeartGold pins. The GBA rules guide replaces obsolete DS test commands. These local checks do not establish live deployment settings.

## Clean builds and budgets

Fresh local A (`14f955128f134e8b92228a3efd940dd4`), fresh local B (`c10408383e4b44b6836ee46f37775360`) and offline Docker C (`bb4ea43f3cec4c8f8e8e3baed8259ba2`) matched byte for byte. All three pairwise `cmp` checks passed for the ROM and again for the ELF. The fresh logs passed the compiler, script and LTO warning audit.

All three clean runs use `python3 tools/gba_build.py build --clean --profile m5` with independent work roots. Docker uses linux/amd64, `--network=none --pull=never`, a read-only checkout and a writable build mount. Image `horizon-release:v1.1.0` has ID `sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`. The compiler is `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. The receipts matched the build runner, 12 patches, 31 overlays, 129 converter inputs and four data and generator inputs in this checkout.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| ROM | 33,554,432 | `4443f94ddfc6f9004d8a2b1b3190b4074bf40be297b4cc0171bb274ea98d3bb1` |
| ELF | 35,019,052 | `4eb75e9ad6f88d9ea49c8b095ca4cca6f859849372b3daadf909c4812aa4828f` |
| [HZMP1](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.1.1/docs/patches/pokemon-horizon-world-champion-beta-3.1.1.hzmp) | 9,794,938 | `1de11d5ab306fa113230336562d633f7264a71a8b2d7b48dde2f5a61aa40d030` |

| Resource | Bytes used | Limit |
| --- | ---: | ---: |
| Linked ROM | 23,111,396 | 31,457,280 |
| EWRAM | 223,774 | 262,144 |
| Static IWRAM | 27,996 | 28,224 |
| SaveBlock1 | 14,144 | 15,872 |
| SaveBlock2 | 2,544 | 3,968 |
| SaveBlock3 | 4 | 1,624 |
| Pokémon storage | 34,144 | 35,712 |

The hardware has 32,768 IWRAM bytes. The build, manifest and linked checks reserve 4,096 bytes below the initial stack pointer at offset 32,320. Static data leaves 4,324 bytes. Instruction tracing and the memory sentinel measured a minimum untouched margin of **1,440 bytes across 23 probes**. One-slot Continue with a follower reached SP `0x030072fc`, 2,884 bytes below the initial SP. The measured margin exceeds the 1,024-byte guard by 416 bytes. Hardware timing and untested paths can differ.

## Four-ROM HZMP1

The [retail pins](../config/multirom-inputs.json) cover Emerald BPEE, FireRed BPRE, HeartGold IPKE and Platinum CPUE, all US Rev 0. The official encoder used both NTR inputs and `custom_inputs=false`. The 12,511,612 action bytes compressed to 9,793,522 bytes with zlib.

| SourceCopy by cartridge | Output bytes |
| --- | ---: |
| Emerald | 5,359,484 |
| FireRed | 636,768 |
| HeartGold | 171,786 |
| Platinum | 24,608 |

TargetCopy contributed 16,302,876 bytes and TargetInsert contributed 11,058,910. The [literal audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) ran `python3 tools/multirom_patcher.py audit-literals --min-bytes 16` with the four donors and this patch, once per Platinum variant. Both runs reported `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. Shorter matches, sequences spanning actions and adapted material remain possible.

The CLI, hosted JavaScript and checkout HTML each reconstructed the exact ROM with NTR HeartGold and both Platinum variants. Each decoder rejected a one-bit change in each of the four donors for each variant. Node ran the hosted module with a local patch response and executed the codecs from both HTML files. The kit HTML used the embedded bundle and passed both reconstructions and eight more mutations. In total, all eight reconstructions matched the clean ROM and all 32 donor mutations failed. A DSi-signed HeartGold dump was unavailable for retail replay. Its alternate SHA-1 pin remains supported.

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

The linked ARM checks covered 296 battery images, 2,277,792 map/layout probes and all 65,536 saved music values. Both JavaScript inspectors also agreed with native slot selection on all 296 images. They accept 1,376 map/layout pairs and retain 357 nonzero music overrides.

## Recorded native checks

```json
{
  "game_source_sha": "cc90bf98ff4368cdcd9d7134a487abeed5cfe2e1",
  "rom_sha256": "4443f94ddfc6f9004d8a2b1b3190b4074bf40be297b4cc0171bb274ea98d3bb1",
  "elf_sha256": "4eb75e9ad6f88d9ea49c8b095ca4cca6f859849372b3daadf909c4812aa4828f",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 253,
  "stack_probes": 23,
  "stack_top_offset_bytes": 32320,
  "maximum_stack_depth_bytes": 2884,
  "stack_guard_bytes": 1024,
  "minimum_stack_margin_bytes": 1440,
  "battery_images": 296,
  "map_layout_probes": 2277792,
  "saved_music_ids": 65536,
  "music_tracks": 168,
  "music_loops": 2,
  "resolved_sample_peak": 6,
  "patch_sha256": "1de11d5ab306fa113230336562d633f7264a71a8b2d7b48dde2f5a61aa40d030",
  "reconstructions": 8,
  "tamper_rejections": 32,
  "cold_continues": 5,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true
}
```
