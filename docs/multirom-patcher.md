# Multi-ROM patcher · Public Beta

Build the English or German **beta-3.6.0** game in a desktop browser from the exact same four US Rev 0 cartridges. Your ROMs and saves
stay on your device. Both patchers check your files and the finished game locally.

## Web Patcher and offline browser patcher

Unzip four legally obtained **US Rev 0** dumps of your own cartridges.
Use **Emerald** and **FireRed** (`.gba`) plus full, untrimmed **HeartGold** and
**Platinum** (`.nds`). Each slot checks size, game code, revision and SHA-1.

### Hosted Web Patcher

1. Open the [Web Patcher](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html)
   or [Web-Patcher auf Deutsch](https://auda29.github.io/pokemon-horizon-world-champion/patcher-de.html).
2. Choose or drop one file in each matching slot. Wait for all four checks.
3. Select **Build my GBA game** (**GBA-Spiel erstellen** in German). The page
   downloads the official bundle and checks its size and SHA-256 automatically.
   Choose **Download verified .gba** (**Geprüfte .gba herunterladen**).

The hosted EN and DE links open a new page. When files or results are present,
the browser asks before clearing them. Cancel to stay on the current page. Use **Clear selected ROMs**, **Clear save** and, if needed, **Use official patch** to switch without a warning.

The hosted patcher counts successful builds and save checks without cookies. External referrals include only the origin. The offline download sends no analytics.

### Standalone offline HTML5 patcher

1. Download [horizon-patcher.html from beta-3.6.0](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.6.0/horizon-patcher.html)
   and open it directly in an up-to-date desktop browser. The English patch is included.
   For the German ROM, also download [pokemon-horizon-world-champion-beta-3.6.0-de.hzmp](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp),
   open **Use a separate patch → Choose patch**, and leave **Custom HZMP** unchecked.
   Switch the interface between English and German without losing your files.
2. Keep **Multi-ROM (.hzmp)** selected. Choose or drop each unzipped dump in its slot.
3. Choose **Build my GBA game**, then **Download verified .gba**.

If you choose a separate patch by mistake, select **Use included patch**
(**Mitgelieferten Patch verwenden**). This returns to the official four-ROM
bundle and keeps your cartridge selections. Both patchers check the header and declared manifest and payload lengths when you select an HZMP file. If the file is truncated, download a fresh copy. Full integrity and ROM
checks run when you build.

The [standalone template](../patcher/horizon-patcher.html) in the checkout and tools
archives uses the same controls. Select the separate patch from `docs/patches/`.

### Open your game

Open the verified 32 MiB file in
**mGBA** (tested), Delta on iOS or RetroArch with the mGBA core.
Choose **New Game** and save in-game. [Emulator setup](player-guide.md#emulator-settings)

Upgrading from v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0, alpha-1.4.0, alpha-1.5.0, alpha-2.0.0, alpha-2.1.0, alpha-2.2.0, beta-3.0.0, beta-3.1.0, beta-3.1.1, beta-3.2.0, beta-3.3.0, beta-3.4.0, beta-3.4.1, beta-3.4.2 or beta-3.5.0?
Save in-game, close the emulator and back up your battery save. Use the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves)
or the offline inspector. Select the `.sav` or `.srm` without a ROM. Check both
regions, badges, qualifications and World titles. If you see a warning, compare the selected older save with your backup before saving in-game. Download the unchanged copy,
pair it with the game or import it and choose **Continue**.
[Save compatibility](save-compatibility.md)

The [player guide](player-guide.md#completing-the-pokédex) covers the single-save
493/493 National and 211/211 Hoenn goals and all nine solo Mythicals.

### File verification

Check the standalone `horizon-patcher.html` against its entry in `SHA256SUMS.txt`.
The download embeds the exact bundle listed below.

The patcher assembles beta-3.6.0 from your own cartridge dumps. The English output is `pokemon-horizon-world-champion-beta-3.6.0-en.gba` (33,554,432 bytes, SHA-256 `b7a3d6aecdacce8c1c01cbf74e4b0375e45c647f15800971a7d6353858c18e5e`), and the German output is `pokemon-horizon-world-champion-beta-3.6.0-de.gba` (33,554,432 bytes, SHA-256 `fbb2a6c0089239f98d28dc58377a4178bdebc3775a67d618063252635646be5f`). [Release manifest](../config/release-beta-3.6.0.json)

The official `pokemon-horizon-world-champion-beta-3.6.0-en.hzmp` bundle is
**9,888,949 bytes** (SHA-256 `8f08e1b3eab931c676d06d16572217773c572bb5815b4f99c2c9d3213c360a4b`), and
`pokemon-horizon-world-champion-beta-3.6.0-de.hzmp` is **10,359,383 bytes** (SHA-256 `17126121305617f3096a008df23a44a6b7fbff9957e2b20cfc561ffb67d849b5`).
[Download the EN bundle](patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp) · [Download the DE bundle](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp)

The standalone browser and HZMP1 CLI cap stored patch files at 64 MiB (67,108,864 bytes), including metadata and checksums. The browser applies the same limit to both `.hzmp` and `.bps` files. Files above the limit are rejected before their contents are read. The reconstructed GBA target is limited to 32 MiB.

## Retail input pins

All four inputs are untrimmed US revision 0 dumps. Multi-ROM mode uses the slots in the order shown. Single-ROM mode uses Emerald alone. [Machine-readable input pins](../config/multirom-inputs.json)

| Slot | Platform | Game code | Revision | Size (bytes) | SHA-1 |
| --- | --- | --- | ---: | ---: | --- |
| Pokémon Emerald | GBA | `BPEE` | 0 | 16,777,216 | `f3ae088181bf583e55daf962a92bb46f4f1d07b7` |
| Pokémon FireRed | GBA | `BPRE` | 0 | 16,777,216 | `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc` |
| Pokémon HeartGold | NDS | `IPKE` | 0 | 134,217,728 | `30793e274fb4c7ba070ae226edbdfe355504b1f5` (NTR decrypted) or `4fcded0e2713dc03929845de631d0932ea2b5a37` (DSi-signed No-Intro) |
| Pokémon Platinum | NDS | `CPUE` | 0 | 134,217,728 | `c5072bf51a5ecc51ade99d3506c023f5bac3eeb3` (NTR decrypted) or `ce81046eda7d232513069519cb2085349896dec7` (DSi-signed No-Intro) |

GBA stores the four ASCII game-code bytes at `0xAC–0xAF` and the revision at `0xBC`. NDS stores them at `0x0C–0x0F` and `0x1E`. For HeartGold and Platinum, both standard NTR decrypted dumps (with zeroed DSi signature header fields at `0x33C–0x34F`, `0x378–0x39F`, and `0xF80–0xFFF`) and DSi-signed No-Intro dumps are verified by full SHA-1 and normalized identically in memory before patching. A modified, translated, trimmed, or overdumped file fails its size or SHA-1 check.

## Troubleshooting

- On phones, the patcher reads one ROM at a time during assembly. If the tab runs out of memory, use a computer or the [Python CLI](#command-line-patcher).
- Compare the detected code and revision with the slot. For instance, BPED is the German edition. Use BPEE Rev 0 for Emerald. A file with extra bytes may be an overdump. Extract compressed files first and redump any trimmed file.
- The reported SHA-1 and CRC32 describe the actual bytes before any DSi normalization. A correct header alone cannot confirm a dump. If no approved SHA-1 matches, make a clean dump without patches or cheats. The diagnostic reads overdumps in 1 MiB slices. Oversized files never enter the patch decoder.
- A local file cannot load a hosted module in some browsers. Use the [standalone download](#standalone-offline-html5-patcher) offline. If the hosted patch fails verification, check for a stale version and reload. Never bypass a checksum.
- For a missing Continue option or a damaged save, see [save troubleshooting](save-compatibility.md#save-inspector-and-troubleshooting). The [walkthrough](player-guide.md) includes field actions and Legendary locations.

## Command-line patcher

In a checkout or extracted tools archive, the [source HTML](../patcher/horizon-patcher.html) needs the separate bundle from `docs/patches/`. Choose **Single-ROM (.bps)** only for a locally generated Emerald-only patch. Use the CLI for custom test bundles.

The CLI uses Python 3 and the standard library. Run these commands from the repository root, substituting paths to your private files. The shell's `"$@"` expands to the four input arguments set in the first command.

```sh
set -- --emerald emerald-us-rev0.gba --firered firered-us-rev0.gba \
  --heartgold heartgold-us-rev0.nds --platinum platinum-us-rev0.nds

python3 -B -S tools/multirom_patcher.py validate-inputs "$@"

python3 -B -S tools/multirom_patcher.py inspect \
  --patch docs/patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp

python3 -B -S tools/multirom_patcher.py apply "$@" \
  --patch docs/patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp \
  --out dist/patched/pokemon-horizon-world-champion-beta-3.6.0-en.gba

# After a verified source build, optionally generate a separate local patch (--lang en or --lang de).
python3 -B -S tools/multirom_patcher.py create "$@" --lang en \
  --target-rom dist/beta-3.6.0/pokemon-horizon-world-champion-beta-3.6.0-en.gba \
  --out dist/beta-3.6.0/horizon-beta-3.6.0-en.hzmp
```

- **Validate** prints the manifest path and a result for every slot. It exits unsuccessfully if any slot fails. `--manifest PATH` overrides the default pins for this command only. Successful checks against an override file are labeled as custom manifest verification unless the path resolves to the shipped manifest.
- **Create** takes an existing [verified source build](build-and-release.md), checks its release pins, and creates a deterministic, compressed HZMP1 bundle. It reconstructs the target and checks independent one-bit mutations in each input before publishing the local output.
- **Inspect** verifies the bundle checksums and action bounds without loading the input ROMs. It reports each slot and its digests, the bytes copied from each source, target-copy and literal byte totals, and compressed and uncompressed action sizes. It reports a match to the official retail pins only if the bundle declares `custom_inputs: false` and its source pins and target SHA-256 match the shipped manifest.
- **Apply** checks the retail pins and bundle integrity, verifies every source against the bundle, and reconstructs and verifies the beta-3.6.0 ROM before atomically replacing the output. A failure leaves any previous output intact.

For synthetic tests, pass `--allow-custom-inputs` explicitly to both `create` and `apply`. The inputs must have the pinned game codes and revisions and fit within their retail slot sizes. The bundle records the exact hashes of the test inputs and sets `custom_inputs: true`. Default CLI apply and both browser release modes enforce retail inputs. For compiler-free BPS CLI use, see the [M6 patch instructions](build-and-release.md#generate-and-apply-a-local-bps-patch).

### Audit patch literals in a development checkout

With the four cartridge arguments set above, repeat the literal audit on this beta at the release threshold of 16 bytes. The CLI default is 24 bytes.

```sh
python3 tools/multirom_patcher.py audit-literals "$@" --min-bytes 16 \
  --patch docs/patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp
python3 tools/multirom_patcher.py audit-literals "$@" --min-bytes 16 \
  --patch docs/patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp
```

The Public Beta result was `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This command checks the supplied ROMs against the retail pins and scans each validated `TargetInsert` independently, even for patches targeting other builds. It lists maximal matching target intervals per ROM with zero-based target and source offsets and a length. It reports one source occurrence per interval and exits unsuccessfully on matches or verification errors. This check cannot identify adapted assets or establish redistribution rights.

## HZMP1 wire format

Fixed-width integers are unsigned little-endian. The declared lengths must consume exactly the file before the 36-byte trailer.

| Order | Field | Encoding |
| --- | --- | --- |
| 1 | Magic | Six bytes `48 5a 4d 50 31 00` (`HZMP1\0`) |
| 2 | Version and compression | `u16`, low byte `1` for the version, high byte `0` for raw or `1` for zlib |
| 3 | Manifest length | `u32` byte count |
| 4 | Manifest | Canonical UTF-8 JSON with sorted object keys, compact separators, Unicode text and no BOM |
| 5 | Payload length | `u32` byte count for the stored payload |
| 6 | Payload | Raw action bytes or one RFC 1950 zlib stream (deflate with a zlib header and Adler-32) |
| 7 | Patch CRC32 | `u32` IEEE CRC32 of fields 1 through 6 |
| 8 | Patch SHA-256 | 32 raw digest bytes for fields 1 through 7, including the little-endian patch CRC32 |

The manifest has exactly these fields.

- `format` is the string `HZMP1`. `release_version` is the release string without the leading `v`, and `custom_inputs` is a boolean.
- `sources` is an ordered array of entries with `id`, `title`, `platform` (`gba` or `nds`), `game_code` (four uppercase ASCII letters or digits), `revision` (an unsigned byte), `size_bytes`, `sha1`, `sha256`, and `crc32`. IDs are unique, begin with a lowercase ASCII letter or digit, and may also contain hyphens and underscores after the first character.
- `target` has `filename` (a basename), `size_bytes`, `sha256`, and `crc32`. SHA digests are lowercase hex strings. Sizes and CRC32 values are JSON integers. Text fields exclude ASCII controls. Object fields cannot be duplicated.

Actions use canonical unsigned LEB128 for operands. Each byte contributes seven low bits, and the high bit indicates continuation. Use the shortest encoding and at most five bytes for a value in `0..4,294,967,295`. The opcode itself is one byte.

| Opcode | Action | Operands | Effect |
| --- | --- | --- | --- |
| `00` | TargetInsert | `length`, then `length` bytes | Append the literal bytes. |
| `01` | SourceCopy | `source_idx`, `offset`, `length` | Append a run from the indexed source, starting at its zero-based byte offset. |
| `02` | TargetCopy | `distance`, `length` | Copy bytes forward from `output_position - distance`. Bytes appended during this action can themselves be copied, so distance 1 repeats the preceding byte. |

Every action has a positive length and fits within the declared target size. Source indices and ranges must fit their source, and TargetCopy distance must be in `1..output_position`. The stream ends after exactly the declared number of output bytes. The reconstructed target must match its CRC32 and SHA-256. The implementations limit the manifest to 1 MiB, the array to 1–256 sources, and the target to 32 MiB. The decoded action stream can be at most nine bytes per target byte, allowing even a one-byte SourceCopy with a two-byte index and a five-byte offset. A zlib payload must end at the end of its first stream.

The current Python encoder indexes nine bytes every eight bytes in each source. Every 16-byte run contains such a window. The encoder checks up to 16 exact occurrences per window and extends matches in both directions within pending literals. It can reuse previously sourced short runs via `TargetCopy`. The beta-3.6.0 bundles use this index. `create` compresses the actions with zlib level 6. The browser decodes the same payload using `DecompressionStream("deflate")`. See [the Python codec](../tools/hzmp.py), [the browser implementation](../patcher/horizon-patcher.html), and the [verification evidence](gba-m7-patcher-evidence.md).

During assembly the browser validates the container and actions first. It
merges overlapping or adjacent source ranges and checks one cartridge at
a time, keeping only the referenced bytes for replay. This reduces peak memory use on phones in both the hosted and standalone patchers. A desktop browser or
the CLI is recommended on devices with limited memory.

## Asset policy

Use dumps you legally obtained from your own cartridges. Keep ROMs, local
patches, saves, donor checkouts and extracted assets outside Git and public CI.
The site and kit include the beta-3.6.0 EN and DE HZMP1 bundles. Their zlib streams have
no XOR obfuscation or encryption. Anyone can read `TargetInsert` bytes
after decompression. These include compiled changes and adapted third-party
map data. The audit cannot rule out shorter matches or sequences split
across actions. Requiring all four dumps for assembly does
not restrict access to these literals. Review their provenance and permissions
before distribution. The public tests use synthetic ROM fixtures.
Run `make patcher-check` with Node.js installed for Python and browser codec
parity. [beta-3.6.0 verification (gameplay spoilers)](gba-beta-3-6-0-release-evidence.md)
