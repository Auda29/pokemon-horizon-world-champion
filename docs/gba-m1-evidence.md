# M1 Evidence — Horizon Core on GBA

**PASS / Complete** on 2026-11-25 · Combined M1 commit `d4d365d` · [Engine lock](../config/gba-engine.lock.json)

## 1. Environment & Ordered Patch Stack

- Upstream `rh-hideout/pokeemerald-expansion` at tag `expansion/1.17.2`, commit `79dd436920845ebc145577649de624f65298c209`.
- Compiler `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`.
- `python3 tools/gba_build.py --check-patches` verified **4 / 4** patches applied cleanly in the order below. `git status --short` was empty in `.local/pokeemerald-expansion` after verification.

| Ordered Patch | SHA-256 |
| --- | --- |
| `00_horizon_config.patch` | `31112ce6ad842e4622f1f8a4402d25884d6c904b26a2aa2f4adc5eba78737126` |
| `01_save_and_world.patch` | `b9e3477e5ae96ef5fc6fbcbd40b800a436591a4bc57f8b9f82abe4a29ca47929` |
| `02_progression_rules.patch` | `df0ac28ceac9cfdc2241ce2c4c9b414b659e5f0daa5ae60d671cf1e070612470` |
| `03_field_actions_and_mapsec.patch` | `1f57b58c8b570997e1323e04ca80f913033b5beb242d8aaf4b7a0c1e815aa7ff` |

## 2. Completed Deliverables

| Milestone | Verified Scope | Status |
| --- | --- | --- |
| **M1.1 — Save & World** | Live `HZSV` v3 in `SaveBlock1`, four regional trainer defeat banks, native badge and flag routing, Flash save slot fallback and version protection, regional entry and transfer gates, starter delivery retry, and cross-region gym-leader rematch tracking. | **PASS / Complete** |
| **M1.2 — Progression Rules** | GBA port of the `T` curve and trainer scaling, per-level EXP catch-up and damping, party Exp. Share, Day Care step training and move protection, Move Reminder integration, reusable TMs, and Gen IV form gates. | **PASS / Complete** |
| **M1.3 — Field Actions & MAPSEC** | Eleven team-slot-free field actions with permanent global acquisition and regional badge authorization, Hoenn HM gift retries, 16-bit `MAPSEC`, and four extra checksum-protected met-location bits in the 80-byte `BoxPokemon`. | **PASS / Complete** |

## 3. Measured Release Build

Both clean release build receipts (`receipt.json`) reported the same measurements. The ROM delta is relative to the [M0 release build](gba-m0-evidence.md).

| Metric | Measured | Ceiling or Result |
| --- | ---: | --- |
| Unpadded ROM used | 16,579,804 B (15.81 MiB, 49.41% of 32.00 MiB) | 14.19 MiB below the 30 MiB private build ceiling. Up 20,916 B (20.43 KiB) since M0. |
| Padded ROM file | 16,777,216 B (16.00 MiB) | |
| `SaveBlock1` | 14,144 B / 15,872 B | **1,728 B headroom** after `HZSV` v3, above the 512 B minimum. |
| `SaveBlock2` | 2,544 B / 3,968 B | 1,424 B headroom. |
| `SaveBlock3` | 4 B / 1,624 B | Untouched reserve. |
| `PokemonStorage` | 34,144 B / 35,712 B | 1,568 B headroom. |
| `BoxPokemon` | 80 B | Same size as M0 with four extra met-location bits under the checksum. |
| EWRAM | 223,766 B / 262,144 B | 85.36% used. |
| IWRAM | 28,292 B / 32,768 B | 86.34% used. |
| `HZSV` v3 | 1,024 B | 4,096 trainer defeat bits across four regional banks of 1,024 slots each. |

## 4. Reproducibility & Verification

Two runs of `python3 tools/gba_build.py build --clean` produced byte-identical `pokeemerald-release.gba` files (**PASS**).

| Build | ROM SHA-256 |
| --- | --- |
| 1 · `builds/e32d1cddd4124692bf4da26af2d9ef5b` | `c0ad3741a7a15cd4196772a7b5e6d7fde2729408a561f4f14018b9e44465df9c` |
| 2 · `builds/5a84c3a8a961469ea57440537d4c0b06` | `c0ad3741a7a15cd4196772a7b5e6d7fde2729408a561f4f14018b9e44465df9c` |

| Suite | Result | Coverage |
| --- | --- | --- |
| Host and contract checks · `make check` | **21 / 21 PASS** | Markdown links, lock and data checks, host tests including all 132 `T` inputs, build contracts, and asset-free restart-runner parser and CRC tests. |
| Native mGBA · `python3 tools/gba_build.py test --filter "Horizon"` | **28 / 28 PASS** | 19 progression, EXP, Day Care, and Gen IV gate tests, eight field-action, MAPSEC, and HM retry tests, and one cross-region gym-leader rematch test. |
| Native mGBA · `python3 tools/gba_build.py test --filter "HZSV"` | **6 / 6 PASS** | Live v3 mutations and all four trainer banks, native badge/trainer/ordinary flag routing, Flash CRC fallback and unsupported-version protection, entry gates and transfer capacity, starter retry with full party and PC, and cross-region rematch counting and invalid trainer ID rejection. |
| Native mGBA · `python3 tools/gba_build.py test --filter "Effectiveness"` | **2 / 2 PASS** | Battle type effectiveness. |
| Headless release boot · `/usr/games/mgba` | **PASS** | Clean boot without a crash during the two-second smoke check with dummy SDL video and audio. |

### Full mGBA battery-save restart

Run `python3 tools/gba_save_restart_test.py` with the verified release bundle selected by `.local/artifacts/gba/latest.json`. This run used mGBA 0.10.2 and ROM SHA-256 `c0ad3741a7a15cd4196772a7b5e6d7fde2729408a561f4f14018b9e44465df9c`.

| Step | Result |
| --- | --- |
| First mGBA process | **PASS.** Real controller inputs advanced New Game through Birch's intro and the moving truck, named the player `A`, and selected **SAVE** in the Start menu in Brendan's house. The game reported save success (`SAVE_STATUS_OK`). |
| Battery save after exit | **PASS.** The core closed after save success, before mGBA added its optional RTC footer. The resulting `.sav` was exactly **131,072 B** (FLASH1M). The slot at save counter `1` contained the live `HZSV` record with magic `HZSV`, version `3`, length `1,024`, and IEEE CRC32 `e8d66513`. |
| Second mGBA process | **PASS.** A fresh process opened the same temporary ROM and `.sav`, found `gSaveFileStatus == SAVE_STATUS_OK` (`1`), and entered the overworld through **CONTINUE**. It restored player `A` in Brendan's house, first floor, at map group `1`, map `0`, saved warp `(8, 8)`, and player tile `(8, 7)`. The save counter and all 1,024 live `HZSV` bytes matched the first process and the record on disk. |

## 5. Deferred P2 Polish

1. **M2a — HM gift retry cutscene movement.** After a full 64-slot TM/HM pocket blocks a gift, retrying from specific adjacent tiles in Rusturf Tunnel or on Route 119 can produce a cosmetic walk-through. The item grant, story flag, field-action unlock, and cutscene completion all succeed.
2. **M3/M4 — Kanto VS Seeker rematches.** The pinned upstream `src/gym_leader_rematch.c:58–59` assigns `j = maxLevel;` where `GetCurrentGymLeaderRematchLevel()` should assign `maxLevel = j;`. Only the VS Seeker gym-leader branch calls this function. Horizon uses Emerald Match Call with `FREE_MATCH_CALL == FALSE`. Revisit if Kanto enables the VS Seeker.
