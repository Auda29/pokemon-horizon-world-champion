# beta-3.2.0 Public Beta verification

**Spoiler warning.** This report reveals late-game locations, encounters, story events and Championship opponents.

Game source `2dd9cd1ac630f2314c5bcc68ba8ceddf69a67d4d` was verified on 22 December 2026. Both English (`en`) and German (`de`, built with `--lang de --strict-l10n`) ROMs were verified independently across three clean builds each. The release manifest, dual HZMP1 patches, bilingual site updates and packaging changes follow that revision. A full uninterrupted human playthrough across all four regions and a subjective listening pass remain pending.

[Release manifest](../config/release-beta-3.2.0.json) · [Previous verification](gba-beta-3-1-1-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Screenshot provenance](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.2.0/docs/images/screenshots/README.md)

## Dual-language (EN and DE) localization checks

- **Complete German overlay.** The strict German build applied **33,488 / 33,488 (100.0%)** translated entries across all 19 buckets (`0` drift, `0` errors, `0` warnings under `tools/l10n_lint.py l10n/de --strict-glossary`) and **85** localized GBA UI graphics (`DRÜCKE START`, `WELTKARTE` / `STADION`, `KP`/`EP`, battle HUD, summary sheets, options and menus).
- **German Pokédex A–Z.** Linked ROM verification against `gSpeciesInfo` and `gPokedexOrder_Alphabetical` confirmed exact German alphabetical sorting across all **493/493** National entries (`Aalabyss`, `Abra`, `Absol`, `Aerodactyl`…`Zwirrlicht`) and **211/211** Hoenn entries (`Aalabyss`, `Abra`, `Absol`, `Altaria`…`Zwirrlicht`).
- **Linked Wish battle string.** Direct ROM inspection confirmed the exact German battle string at `0x084ad396`: `Der Wunsch von\n{B_BUFF1}\lgeht in Erfüllung!`.
- **Native ARM tests.** The final candidate passed **254/254 native ARM tests** (243 Horizon including the `EvolutionRenameMon` cross-language nickname test and 11 HZSV).
- **Single-save completion & PC release (DE).** All 81 starter combinations × both Dojo choices (162/162 paths) reached **493/493 National** and **211/211 Hoenn** entries in the linked DE audit. All **31/31** live PC family release checks passed with the German refusal string (`Letztes seiner Art! Behalte es.`).
- **Regional music (DE).** All **168** regional tracks passed the linked two-cycle decoder audit (`1,521` parts, `1,497` recurring, `237,586` attacks per pass, peak `6` simultaneous direct-sample attacks, `0` violations across all `634` Johto and Sinnoh maps).
- **Live German screenshots.** Four unedited `720×480` (3× nearest-neighbor) live libmGBA frames were captured directly from `beta-3.2.0-de.gba` (`39-de-title.png`, `40-de-world-map.png`, `41-de-battle.png`, `42-de-pokedex-az.png`).

## Clean builds and budgets

Both **English (`en`)** and **German (`de`)** passed independent 3-way byte-identical reproduction (Local A == Local B == Offline Docker `horizon-release:v1.1.0` with `--network=none --pull=never`):

- **EN:** Local A (`001ea94445d64249996f575fbe5f9e6b`), Local B (`7fcd98ba29644a76be47cff8d812949d`), Offline Docker (`c0313599e2574992b483ef7cd2c2d25a`) — 3/3 byte-identical ROM and ELF.
- **DE (`--lang de --strict-l10n`):** Local A (`ebf455428aae4cab83c3c91d34616b8c`), Local B (`3a828618ba4b4ef28d99b5f9b692c160`), Offline Docker (`705aed01b51e4c4ba8826fcb460a41e4`) — 3/3 byte-identical ROM and ELF.

Image `horizon-release:v1.1.0` has ID `sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`. The compiler is `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Both EN and DE build logs passed the warning audit with **0 C/LTO/script warnings** (`212` known upstream PNG and `4` newlib stub diagnostics).

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| EN ROM | 33,554,432 | `08e981dcd2f29ffbf9ee9f043815c16df704705e2498fff260b7c80da80db92c` |
| EN ELF | 35,042,352 | `be91be9732219491837bb751d9b48838aa67e8d2a68cb10d8dca6929ea21bca3` |
| [EN HZMP1](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.2.0/docs/patches/pokemon-horizon-world-champion-beta-3.2.0-en.hzmp) | 9,798,053 | `e6516fa9ce16a7b701e2857d8b22aa1a92773e78c52f4578f69430db6fa0c104` |
| DE ROM | 33,554,432 | `bd424c85bd60a840291f85de9dbc066712b779c36052deced56dc0c26b27b2b9` |
| DE ELF | 35,136,364 | `673f764f15592470696be01400105d50232e3f892a98bf5efa5ac69b319ecfad` |
| [DE HZMP1](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.2.0/docs/patches/pokemon-horizon-world-champion-beta-3.2.0-de.hzmp) | 10,272,663 | `26f017e8220ba03bc6087af1bc7fd558127d7cf857f6072554b44bc999706f9a` |

| Resource | EN bytes | DE bytes | Limit |
| --- | ---: | ---: | ---: |
| Linked ROM | 23,116,980 | 23,210,744 | 31,457,280 |
| EWRAM | 223,774 | 223,774 | 262,144 |
| Static IWRAM | 27,996 | 27,996 | 28,224 |
| SaveBlock1 | 14,144 | 14,144 | 15,872 |
| SaveBlock2 | 2,544 | 2,544 | 3,968 |
| SaveBlock3 | 4 | 4 | 1,624 |
| Pokémon storage | 34,144 | 34,144 | 35,712 |

Static IWRAM (`27,996 B`, `0 B` growth) and EWRAM (`223,774 B`, `0 B` growth) are identical between EN and DE. Instruction tracing and the memory sentinel measured a minimum untouched stack margin of **1,440 bytes across 23/23 probes** on **both** EN and DE (`one-slot Continue with follower`, SP `0x030072fc`, depth `2,884 B`), exceeding the 1,024-byte guard by 416 bytes.

## Four-ROM HZMP1

The [retail pins](../config/multirom-inputs.json) cover Emerald BPEE, FireRed BPRE, HeartGold IPKE and Platinum CPUE, all US Rev 0. Both official EN and DE patches use the exact same four retail cartridges with `custom_inputs=false`.

| Metric | EN HZMP1 | DE HZMP1 |
| --- | ---: | ---: |
| Emerald SourceCopy | 5,361,158 | 4,458,550 |
| FireRed SourceCopy | 632,357 | 573,181 |
| HeartGold SourceCopy | 171,965 | 175,098 |
| Platinum SourceCopy | 24,618 | 23,654 |
| TargetCopy | 16,301,171 | 16,707,095 |
| TargetInsert | 11,063,163 | 11,616,854 |
| Action bytes | 12,516,753 | 13,269,816 |
| Payload (zlib) | 9,796,634 | 10,271,245 |
| Stored patch bytes | 9,798,053 | 10,272,663 |

The [literal audit](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) ran `python3 tools/multirom_patcher.py audit-literals --min-bytes 16` on **both** EN and DE patches across both NTR and DSi-signed Platinum (`4/4` runs). Every run reported `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`.

Across the Python CLI, hosted Web JS module (`docs/patcher-app.js`), offline HTML codec (`patcher/horizon-patcher.html`) and embedded kit codec, **16/16** ROM reconstructions (EN & DE × NTR & DSi Platinum) matched the verified ROMs byte for byte, and **44** Node tamper probes (32 one-bit donor mutations + 12 header/manifest/payload corruptions) plus **8** Python CLI donor mutation checks were rejected (`52` total rejections).

## Cold Continue and cross-language save compatibility

In libmGBA 0.10.2, fresh battery saves generated on `alpha-2.2.0`, `beta-3.0.0`, `beta-3.1.0` and `beta-3.1.1` passed **8/8 legacy cold Continues** on **both** `beta-3.2.0-en.gba` and `beta-3.2.0-de.gba` with unchanged 131,072-byte battery payloads and intact HZSV v3 records. Bidirectional EN ↔ DE `.sav` swaps passed for Johto 0-badge, Kanto nonzero-badge (`3/5/1/7` across Johto/Kanto/Hoenn/Sinnoh) and live evolution (`Chikorita` in EN → `Lorblatt` in DE via `EvolutionRenameMon`, while custom nickname `Leafy` remained unchanged and round-tripped back to EN). [Back up the original before upgrading](save-compatibility.md#bring-an-older-horizon-save-forward).

## Recorded native checks

```json
{
  "game_source_sha": "2dd9cd1ac630f2314c5bcc68ba8ceddf69a67d4d",
  "rom_sha256": "08e981dcd2f29ffbf9ee9f043815c16df704705e2498fff260b7c80da80db92c",
  "elf_sha256": "be91be9732219491837bb751d9b48838aa67e8d2a68cb10d8dca6929ea21bca3",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 254,
  "stack_probes": 23,
  "stack_top_offset_bytes": 32320,
  "maximum_stack_depth_bytes": 2884,
  "stack_guard_bytes": 1024,
  "minimum_stack_margin_bytes": 1440,
  "battery_images": 289,
  "map_layout_probes": 2277792,
  "saved_music_ids": 65536,
  "music_tracks": 168,
  "music_loops": 2,
  "resolved_sample_peak": 6,
  "patch_sha256": "e6516fa9ce16a7b701e2857d8b22aa1a92773e78c52f4578f69430db6fa0c104",
  "reconstructions": 16,
  "tamper_rejections": 52,
  "cold_continues": 11,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "languages": {
    "en": {
      "rom_sha256": "08e981dcd2f29ffbf9ee9f043815c16df704705e2498fff260b7c80da80db92c",
      "elf_sha256": "be91be9732219491837bb751d9b48838aa67e8d2a68cb10d8dca6929ea21bca3",
      "patch_sha256": "e6516fa9ce16a7b701e2857d8b22aa1a92773e78c52f4578f69430db6fa0c104",
      "iwram_used_bytes": 27996
    },
    "de": {
      "rom_sha256": "bd424c85bd60a840291f85de9dbc066712b779c36052deced56dc0c26b27b2b9",
      "elf_sha256": "673f764f15592470696be01400105d50232e3f892a98bf5efa5ac69b319ecfad",
      "patch_sha256": "26f017e8220ba03bc6087af1bc7fd558127d7cf857f6072554b44bc999706f9a",
      "iwram_used_bytes": 27996
    }
  }
}
```
