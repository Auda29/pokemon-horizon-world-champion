# M7 standalone patcher verification

## Gate disposition

| Gate | Result |
| --- | --- |
| Clean v1.0.0 source build | **Passed.** A clean `--profile m5` build matched the frozen Gold-Master ROM and ELF. |
| Full-size HZMP1 reconstruction | **Passed (synthetic & full retail US Rev 0 quartet).** All four slots contributed SourceCopy bytes. Both the synthetic run and the official 4-ROM retail quartet run reconstructed the clean Gold Master byte for byte. |
| End-to-end retail patch creation and application | **Passed.** Validated both standard NTR decrypted and DSi-signed No-Intro US Rev 0 retail sets (`Emerald f3ae0881…`, `FireRed 41cb23d8…`, `HeartGold 30793e27…` / `4fcded0e…`, `Platinum c5072bf5…` / `ce81046e…`), built the official `9,071,437`-byte `pokemon-horizon-world-champion-v1.0.0.hzmp` bundle (`SHA-256 339d66b9…`) in strict retail mode, verified one-bit mutation rejection on all four slots, and reconstructed the exact Gold Master from both retail sets in Python CLI (`1.719 s` / `1.743 s`) and the Node.js browser codec. |
| Default retail gates and wrong-base rejection | **Passed (synthetic & retail).** Default validation, creation, and application rejected all four synthetic SHA-1s, and strict retail creation/application rejected independent one-bit mutations in all four official US Rev 0 inputs. |
| Offline & Web HTML5 codec parity | **Passed (synthetic & full retail quartet).** Node.js executed both the standalone HTML5 codec and the hosted Web Patcher module (`docs/patcher-app.js`) on the official `9,071,437`-byte `.hzmp` bundle (for both NTR decrypted and DSi-signed No-Intro NDS dumps) and reconstructed the exact `v1.0.0` Gold Master (`61cf5049…`). |
| Fresh-start Save and Continue | **Passed.** Separate libmGBA processes exercised a fresh start and cold Continue on the HZMP1 reconstruction. |
| Public CI (`make check` & GitHub Pages) | **Passed.** Default Python, stdlib-only (`python3 -B -S`), asset-free checks, Node.js browser parity & hosted-patch SHA-256 checks, GitHub Actions `Public Checks`, `Package Release Kit` (`v1.0.1`), and `pages-build-deployment` all passed. |

No ROM build runner, engine source, patch stack, converter, frozen verifier, or private input was edited for M7. [Release manifest](../config/release-v1.0.0.json)

## Build identity

| Artifact | Size | SHA-256 |
| --- | --- | --- |
| Gold-Master ROM | 33,554,432 bytes padded, 20,879,408 bytes linked | `61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509` |
| Gold-Master ELF | Corresponding clean M5 ELF | `13676b4661eb9272092d48e5274d1fbc3564598361b7504ecee59ea2d08eecd5` |

The isolated build used the pinned ARM GCC 13.2.1 toolchain. The build receipt and both artifacts are retained with the private verification data.

## Official retail US Rev 0 quartet verification & Web Patcher

All four pinned US Rev 0 No-Intro retail bases (`Emerald BPEE f3ae0881…`, `FireRed BPRE 41cb23d8…`, `HeartGold IPKE 4fcded0e…`, `Platinum CPUE ce81046e…`, totaling 288 MiB) passed strict `validate-inputs`, `create`, `inspect`, and `apply` with default retail policy (no `--allow-custom-inputs`):

| Measurement | Result |
| --- | ---: |
| Official bundle (`pokemon-horizon-world-champion-v1.0.0.hzmp`) | 9,071,437 bytes (8.65 MiB) |
| Bundle SHA-256 | `339d66b9f26b3a85d16db34ce50edc6e079240504163eab68b96886cf00b10c9` |
| Stored zlib payload / uncompressed actions | 9,070,031 bytes / 12,310,093 bytes |
| HZMP1 encode (`create`, incl. digests) | 8.536 s |
| Python CLI decode (`apply`, NTR / No-Intro DSi-signed) | 1.719 s / 1.743 s |
| Browser JS codec (`docs/patcher-app.js` under Node.js) | 2.603 s |
| Per-slot 1-bit mutation checks | All 4 rejected (`emerald`, `firered`, `heartgold`, `platinum`) |
| Reconstructed target | 33,554,432 bytes, SHA-256 `61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509` |

| Official retail output action | Bytes |
| --- | ---: |
| Emerald SourceCopy (`f3ae0881…`) | 4,038,645 |
| FireRed SourceCopy (`41cb23d8…`) | 700,793 |
| HeartGold SourceCopy (`30793e27…` / `4fcded0e…`) | 235,095 |
| Platinum SourceCopy (`c5072bf5…` / `ce81046e…`) | 104,149 |
| TargetCopy | 16,958,143 |
| TargetInsert | 11,517,607 |
| **Total** | **33,554,432** |

This single official bundle is hosted at `docs/patches/pokemon-horizon-world-champion-v1.0.0.hzmp` for the English-default bilingual GitHub Pages Web Patcher ([patcher.html](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html) · [patcher-de.html](https://auda29.github.io/pokemon-horizon-world-champion/patcher-de.html)), which auto-loads and verifies the bundle by exact byte size and SHA-256 over same-origin `connect-src 'self'` while keeping all four player ROMs 100% local in the browser. Single-ROM `.bps` hosting is intentionally omitted from the website to preserve the four-ROM input requirement.

## Full-scale synthetic HZMP1 verification

The fixture set used 16 MiB Emerald, 16 MiB FireRed, 128 MiB HeartGold, and 128 MiB Platinum shapes, totaling 301,989,888 bytes (288 MiB). Each file used deterministic one-MiB SHAKE-256 chunks seeded with the ASCII string `Horizon M7 full-scale fixture v1 <slot> chunk <zero-based-chunk>`. The cartridge headers were set to the pinned game codes and revisions. Each fixture embedded a distinct 2 MiB slice of the clean ROM, starting at target offset `slot_index × 4 MiB + 256 KiB` and input offset `(2 + slot_index × 4) MiB`.

| Measurement | Result |
| --- | ---: |
| HZMP1 encode, including source digests | 6.364 s |
| Full create CLI, including self-verification and four mutation checks | 8.705 s |
| HZMP1 decode, including source and target digests | 1.592 s |
| Full apply CLI, including reads and atomic output | 1.857 s |
| Peak process RSS for the full verification run | 517,152 KiB |
| HZMP1 bundle | 6,125,123 bytes |
| Stored zlib payload | 6,123,733 bytes |
| Uncompressed action stream | 8,914,978 bytes |
| Reconstructed target | 33,554,432 bytes, identical to the clean Gold Master |

| Output action | Bytes |
| --- | ---: |
| Emerald SourceCopy | 2,115,233 |
| FireRed SourceCopy | 2,171,733 |
| HeartGold SourceCopy | 2,124,628 |
| Platinum SourceCopy | 2,292,351 |
| TargetCopy | 16,435,697 |
| TargetInsert | 8,414,790 |
| **Total** | **33,554,432** |

## Wrong-base rejection

Default `validate-inputs`, `create`, and `apply` all exited 1 and reported SHA-1 mismatches for every slot with the full-sized synthetic inputs. Default `apply` also refused the bundle's custom-input marker. No output file was created on rejection. Changing the final byte by one bit in each source, one source at a time, kept the header and size intact.

| Modified slot | CLI `apply --allow-custom-inputs` | Browser HZMP1 decoder under Node.js |
| --- | --- | --- |
| Emerald | Exit 1, SHA-1 mismatch, no output | Rejected by SHA-1 |
| FireRed | Exit 1, SHA-1 mismatch, no output | Rejected by SHA-1 |
| HeartGold | Exit 1, SHA-1 mismatch, no output | Rejected by SHA-1 |
| Platinum | Exit 1, SHA-1 mismatch, no output | Rejected by SHA-1 |

## Browser codec parity

Node.js v26.13.0 extracted the codec script directly from the HTML. The HZMP1 decoder reconstructed the 32 MiB Gold Master from the full-size bundle in 2.918 s. The BPS1 decoder reconstructed the same bytes in 0.837 s from the 16 MiB synthetic Emerald input and a 12,615,474-byte patch made by the M6 encoder. BPS1 rejected the one-bit Emerald mutation by source CRC32. The browser's official entry point refused the custom HZMP1 bundle and the synthetic Emerald used for BPS1. In Chrome, the standalone file opened directly from disk, accepted file picker and drop events, rejected all four synthetic SHA-1s, and changed to one Emerald slot in BPS mode. [Offline patcher](../patcher/horizon-patcher.html) · [Automated tests](../tests/test_gba_m7_multirom_patcher.py)

## libmGBA fresh-start smoke test

A clean libmGBA 0.10.2 process started New Game on the HZMP1-assembled Gold Master. Controller input advanced through Professor Oak's introduction, named the trainer A, selected Johto, and reached the player's house in New Bark Town 2F at `(5, 6)`. The driver used the in-game Save command and observed its success message at save generation 1.

A second libmGBA process loaded the resulting 131,072-byte FLASH1M battery and used Continue. It restored the same trainer, map, tile, save generation, and 1,024-byte HZSV v3 record. The battery CRC32 was `aba767c8` and the HZSV record CRC32 was `ad541970`. The two process reports, unchanged battery, and visually inspected 480×320 Continue frame (`m7_assembled_smoke.png`) are in the private verification directory.

## Host checks

| Command | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| `make check` | 384 | 0 | 5 |
| `make check PYTHON='python3 -B -S'` | 282 | 0 | 107 |
| `make check PYTHON='python3 -B -S'` in an asset-free checkout with the private upstream fallback disabled | 249 | 0 | 134 |
| `make patcher-check` | 25 | 0 | 0 |

The standalone checker validated 35 Markdown files, 279 local links, and 234 tracked files in the working checkout. It validated 241 indexed files in the asset-free checkout, including the seven new M7 files. Both runs checked the GBA engine pins and budgets, M5 roster data, release manifest, and M7 input pins. [Patcher guide](multirom-patcher.md)
