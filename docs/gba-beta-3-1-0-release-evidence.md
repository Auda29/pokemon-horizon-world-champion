# beta-3.1.0 Public Beta verification

**Spoiler warning.** This technical report reveals late-game locations, encounters and story events.

Git tag [beta-3.1.0](https://github.com/Auda29/pokemon-horizon-world-champion/releases/tag/beta-3.1.0) points to published commit `14ea07655a68c1abd6fae307f536d6da681dd167` (21 December 2026). The checks below used game sources at `2c75e9940400c03298905dfc4db84db34a90edc5`. Packaging, release pins and documentation followed that source revision. The ROM and patch hashes below match the [published manifest](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.1.0/config/release-beta-3.1.0.json). A continuous human playthrough across all four regions remains pending.

[Release manifest](../config/release-beta-3.1.0.json) · [Retail input pins](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.1.0/config/multirom-inputs.json) · [Previous verification](gba-beta-3-0-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker)

## Changes since beta-3.0.0

- The [regional soundtrack](player-guide.md#regional-music) spans all 634 Johto and Sinnoh maps. Johto has 63 tracks across 217 maps and Sinnoh has 105 across 417. Two intentionally silent maps retain their silence. The arrangements use existing GBA instruments and add zero WAV files.
- Sinnoh Gym Leaders, Giratina and the Distortion World have distinct themes. Sandgem and Pastoria use Platinum's day sequences. Occupation music follows story progress. In `m4a.c` the sound engine locks the mixer during the transition from six regional channels to five standard channels and detaches the retired channel before unlocking.
- First-clear Gym levels rise more gradually at 20–24 badges. With two seals on Normal the next ace reaches Lv. 63, 65, 66, 67 and 68. The Birth Island warning shows the exact Deoxys level for the selected difficulty. [Difficulty and scaling](progression-rules.md#difficulty)
- The game and both bilingual patchers use the same [Continue rules](save-compatibility.md). CI uses Node 24 actions and Node 22 for project tests. The release workflow tracks the draft by its creation ID.

## Clean builds and budgets

Control A reused clean build `50f74e64fe37499092176437880846ee`. Its receipt matched 175 build input digests at the tested source revision, comprising 12 engine patches, 31 overlay files, 128 converter files, three M5 data and generator files and the build runner. Compiler, [engine and five donor revisions](../config/gba-engine.lock.json) and budgets matched as well.

Control B ran `python3 tools/gba_build.py build --clean --profile m5` in a fresh work root. The offline Docker run used linux/amd64, `--network=none --pull=never`, a read-only `/workspace` and a separate writable `/horizon-build`. The image is `horizon-release:v1.1.0` with ID `sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`. The compiler is `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`.

Control B (`d4946f1b3b77492ebfc80bd39d39171e`) and Docker (`de1e908ea3284958949805fee361983e`) matched Control A byte for byte with `cmp` for both artifacts. Each fresh log passed the compiler and LTO warning audit. Each contained 212 known PNG metadata diagnostics and four unused newlib stub warnings.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| ROM | 33,554,432 | `2e8c965a72841bf952c024942f3f85c884e196ae3f7bdd1e0f062311097942d1` |
| ELF | 35,002,092 | `4587a40e1549d603f8457d5c333901023b1ed0cb7d4ecf9600de9b7558f976e4` |

| Resource | Used (bytes) | Ceiling (bytes) | Change from beta-3.0.0 |
| --- | ---: | ---: | ---: |
| Linked ROM | 23,080,812 | 31,457,280 | +688,684 |
| EWRAM | 223,774 | 262,144 | +4 |
| Static IWRAM | 27,996 | 32,768 | −392 |
| SaveBlock1 | 14,144 | 15,872 | 0 |
| SaveBlock2 | 2,544 | 3,968 | 0 |
| SaveBlock3 | 4 | 1,624 | 0 |
| Pokémon storage | 34,144 | 35,712 | 0 |

SaveBlock1 has 1,728 bytes free after the 1,024-byte HZSV v3 record. The record includes 4,096 trainer bits, 1,216 item flags and 61 reserved zero bytes. Each boxed Pokémon occupies 80 bytes. [Allocation table](save-compatibility.md#hzsv-v3-allocation)

## Four-ROM HZMP1

The [patch](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.1.0/docs/patches/pokemon-horizon-world-champion-beta-3.1.0.hzmp) requires four US Rev 0 inputs. The CLI uses the NTR Platinum dump at creation. HeartGold and Platinum each accept the two SHA-1 values below. The patcher verifies the supplied variant before normalizing it in memory.

| Cartridge | Code | SHA-1 |
| --- | --- | --- |
| Emerald | BPEE | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` |
| FireRed | BPRE | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` |
| HeartGold NTR | IPKE | `30793e274fb4c7ba070ae226edbdfe355504b1f5` |
| HeartGold DSi-signed | IPKE | `4fcded0e2713dc03929845de631d0932ea2b5a37` |
| Platinum NTR | CPUE | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` |
| Platinum DSi-signed | CPUE | `ce81046eda7d232513069519cb2085349896dec7` |

The official HZMP1 bundle is **9,775,330 bytes** with SHA-256 `13b51f94538730ff37327e6e66db32804b22cee2773fa357c03e7a91598cf171` and `custom_inputs=false`. The encoder compressed 12,493,680 action bytes to a 9,773,914-byte zlib payload. The CLI reconstructed the exact ROM with each Platinum variant.

| Action | Output bytes |
| --- | ---: |
| SourceCopy · Emerald | 5,349,047 |
| SourceCopy · FireRed | 621,809 |
| SourceCopy · HeartGold | 169,376 |
| SourceCopy · Platinum | 25,062 |
| TargetCopy | 16,332,095 |
| TargetInsert | 11,057,043 |

The [retail audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) ran `python3 tools/multirom_patcher.py audit-literals --min-bytes 16` with the four input files and the published patch. It returned `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This checks exact matches within individual inserts. Shorter matches, runs across action boundaries and adapted material remain possible.

| Decoder | Exact target with both Platinum variants | Single-bit changes rejected |
| --- | ---: | ---: |
| Python CLI | 2/2 | 4/4 |
| Hosted JavaScript | 2/2 | 4/4 |
| Checkout HTML | 2/2 | 4/4 |
| Kit HTML with embedded bundle | 2/2 | 4/4 |

The JavaScript checks ran in Node. The hosted module streamed a local response, the checkout HTML used the separate bundle and the kit HTML decoded its embedded copy. Each test flipped one bit in each donor in turn. Weak references and forced garbage collection showed that each donor buffer could be released before reading the next. The peak was one concurrent read and 128 MiB of donor data, excluding the codec, output ROM and runtime overhead.

The [previous verification](gba-beta-3-0-0-release-evidence.md#four-rom-hzmp1) describes its original patch at the beta-3.0.0 tag. This checkout and the new tools archives contain only the beta-3.1.0 bundle.

## Single-save completion

The [linked reachability audit](gba-beta-3-0-0-release-evidence.md#single-save-completion) covers 81 starter sets and two Dojo choices. The beta retains 493/493 National and 211/211 Hoenn entries on one save, 27 PC protection rules, 36 adjusted prices (45 audited total) and the four Career Options modes. [Player guide](player-guide.md#completing-the-pokédex)

## Reconstructed cartridge checks

The DSi-signed Platinum reconstruction and the matching clean-build ELF ran in libmGBA 0.10.2. The music verifier checked the linked regional headers and played all 168 songs through two loops with active, voiced parts. Coverage included 81 day arrivals, 25 night arrivals, 15 trainer approaches, 30 trainer battles, eight trainer victories, 21 legendary encounters and story transitions at the Valley Windworks, Eterna and the lakes. These checks do not assess the mix by ear.

The Continue verifier checked 85 groups, 1,358 maps, 226 holes, 1,232 live layouts among 1,435 entries and seven off-map warp events. The linked ARM routine and each inspector agreed on all 2,277,792 map/layout probes, accepting 1,376 pairs. Both inspectors matched the linked music rules for all 65,536 values. Continue retains 357 nonzero overrides and replaces invalid IDs with the map cue in memory. Slot tests covered 296 battery images across four batches, including rotated generations, retail saves, counter rollover, unsupported versions and recovery from invalid positions and auxiliary warps.

### IWRAM stack measurement

The instruction-level stack monitor and memory sentinel agreed on a minimum untouched margin of **1,440 bytes across 23 probes**. One-slot Continue with a follower reached SP `0x030072fc` from `0x03007e40`, a depth of 2,884 bytes above the static end at `0x03006d5c`. This clears the 1,024-byte guard by 416 bytes on the measured paths. Hardware interrupt timing and untested paths can differ.

### Cold Continue

The reconstructed ROM booted at frame zero and passed title graphics and animation checks. A Kanto career chose Bulbasaur and saved through the native menu. A separate emulator process restored the party, position, badges and HZSV record. The pinned beta-3.0.0 and alpha-2.2.0 cartridges each started from blank Flash and saved a fresh Johto career in the bedroom before choosing a starter. Independent cold boots of beta-3.1.0 restored both saves, including the player name, map, position, party count, badges and HZSV v3 record. Neither load changed the battery payload. Keep an original backup before upgrading.

## Recorded native checks

```json
{
  "game_source_sha": "2c75e9940400c03298905dfc4db84db34a90edc5",
  "rom_sha256": "2e8c965a72841bf952c024942f3f85c884e196ae3f7bdd1e0f062311097942d1",
  "elf_sha256": "4587a40e1549d603f8457d5c333901023b1ed0cb7d4ecf9600de9b7558f976e4",
  "patch_sha256": "13b51f94538730ff37327e6e66db32804b22cee2773fa357c03e7a91598cf171",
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
  "literal_minimum_bytes": 16,
  "literal_matches": 0
}
```

These counts summarize the private verification runs described above. The public workflow runs a separate suite without cartridge data.

## Release kit

The [packager](build-and-release.md#verify-the-playtest-kit) accepted `beta-3.1.0` and rejected `v3.1.0` and `v3.0.0`. The published beta-3.1.0 kit contains eight assets, including a checksum list covering the other seven. Both archives contain the same 156 files, including `LICENSE`, `CREDITS.md`, the four regional music and Flower Paradise modules, the source HTML and the separate patch. Neither archive contains ROMs, ELF files, battery saves or BPS patches. Removing the embedded patch from the standalone HTML reproduces the bilingual source template byte for byte.
