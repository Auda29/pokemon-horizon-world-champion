# M5.6 Cross-Region End-to-End Playtest & Pre-Release Sign-Off Evidence

**Status:** **PASS / Complete** (independently signed off by `gpt-6.2-astra` `high` on 2026-12-09).

Milestone `M5.6` executed a comprehensive end-to-end pre-release playtest across all four native handcrafted GBA regions (**Hoenn** Emerald, **Kanto** FireRed, **Johto** Heart & Soul `M5.5g`, **Sinnoh** FireRed/Jaizu `M5.5h` + Horizon 9-stage 2D Distortion World / `CanalaveHarbor` / 8-phase Valley Windworks rotors) and the **Horizon World Stadium**, covering both starting regions (**Johto** and **Kanto**), all four frozen legacy release pins (`m2a`–`m4`), `67` historical FLASH1M saves, native mGBA C suites, all 11 unified field actions (`D022`), Day Care, shared services, live active map-name popups & music, all `115` live heal/Fly landings, and a blind stratified `40`-map / `1,000`-step live walk.

Zero engine or ROM gameplay regressions were found; the final `--profile m5` ROM SHA-256 remained byte-identical to `M5.5h`.

---

## 1. Frozen Legacy Pins (`m2a`, `m2b`, `m3`, `m4`)

All four frozen historical release profiles matched their documented SHA-256 pins byte-for-byte, including a fresh clean `--profile m4` build proving zero drift from `M5.5g`, `M5.5h`, or `M5.6`:

| Profile | Verification Source | ROM SHA-256 | Linked ROM | Result |
| --- | --- | --- | ---: | --- |
| `m2a` | Archived pinned release bundle | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` | `16,579,604 B` | **EXACT MATCH** |
| `m2b` | Archived pinned release bundle | `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc` | `16,721,860 B` | **EXACT MATCH** |
| `m3` | Archived pinned release bundle | `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98` | `16,869,252 B` | **EXACT MATCH** |
| `m4` | Fresh clean `--profile m4` build | `d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1` | `20,597,820 B` | **EXACT MATCH** |

Additionally, stripping `#ifdef HORIZON_M5_WORLD` blocks from all 8 updated native test files (`tests/gba_native/test_horizon_*.c`) reproduced `HEAD` byte-for-byte (`8/8` PASS).

---

## 2. Dual Clean `--profile m5` Builds & Measured Budgets

Two clean `--profile m5` builds (`A` and `B`) produced byte-identical ROM and ELF outputs (`cmp` and SHA-256 verified):

- **`pokeemerald-release.gba` SHA-256 (`A == B`):** `ea86c23ba645142ce295fdb3763235607ecc97d66815335ed343c8ab25bb08c1`
- **`pokeemerald-release.elf` SHA-256 (`A == B`):** `186a3acefbbb3346bbd1856205cf6efe45f0602d232fa254a9623d7c144ddf42`

| Metric | Measured | Budget / Limit | Status |
| --- | ---: | ---: | --- |
| Linked ROM (`rom_used_bytes`) | `20,878,184 B` (`19.91 MiB`) | `< 31,457,280 B` (`30 MiB`) | PASS |
| Padded ROM (`rom_file_bytes`) | `33,554,432 B` (`32 MiB`) | `33,554,432 B` | PASS |
| EWRAM (`ewram_used_bytes`) | `223,786 B` (`85.37%`) | `262,144 B` | PASS |
| IWRAM (`iwram_used_bytes`) | `28,400 B` (`86.67%`) | `32,768 B` | PASS |
| `SaveBlock1` (`save_block1_bytes`) | `14,144 B` | `15,872 B` | PASS |
| `SaveBlock1` headroom after `HZSV` v3 | `1,728 B` | `>= 512 B` | PASS |
| `HZSV` v3 (`hzsv_v3_bytes`) | `1,024 B` (`4,096` trainer bits) | `== 1,024 B` | PASS |
| `PokemonStorage` (`pokemon_storage_bytes`) | `34,144 B` (`80 B` `BoxPokemon`) | `35,712 B` | PASS |

---

## 3. Full Verification Matrix

| Suite | Scope / Command | Passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: |
| Legacy native C byte-identity | `#ifndef HORIZON_M5_WORLD` check across all 8 modified native test files | `8` | `0` | `0` |
| Ordered patch stack | `python3 tools/gba_build.py --check-patches` (vs `79dd4369…`) | `12` | `0` | `0` |
| Static repo & budget validator | `python3 tools/gba_check.py` (docs, links, lock, rosters, hygiene) | PASS | `0` | `0` |
| Host unit tests (Pillow) | `make check` | `322` | `0` | `0` |
| Host unit tests (stdlib-only CI) | `python3 -B -S -m unittest discover -s tests` (incl. `gba_m56_playtest.py --help`) | `221` | `0` | `101` |
| Native mGBA C suite (`Horizon`) | `python3 tools/gba_build.py test --profile m5 --filter Horizon` | `165` | `0` | `0` |
| Native mGBA C suite (`HZSV`) | `python3 tools/gba_build.py test --profile m5 --filter HZSV` | `9` | `0` | `0` |
| Full M5 release + pinned legacy verify | `tools/gba_m5_verify.py --bundle A --compare B --pinned M2A M2B M3 M4` | `531` | `0` | `0` |
| Dedicated M5.6 cross-region playtest | `tools/gba_m56_playtest.py --bundle A` | `224` | `0` | `0` |

---

## 4. End-to-End Playtest Coverage Highlights

- **Both Starting Regions (`home=JOHTO` and `home=KANTO`):** Full New Game openings (`2F → 1F → Town → Lab starter`), World Map, Fly, two-way **Magnet Train** (`Saffron ↔ Goldenrod`), full **4-Harbor loop** (`Olivine → Vermilion → Slateport → Canalave`), and **Horizon World Stadium Plaza → Lobby → Charter**.
- **All 11 Unified Field Actions (`D022`):** Verified global permanent acquisition + local regional badge authorization (team-slot-free, `0` HM moves in party) with live observable in-game effects for all 11 actions (`Cut`, `Fly`, `Surf`, `Strength`, `Flash`, `Rock Smash`, `Waterfall`, `Dive`, `Whirlpool`, `Rock Climb`, `Defog` weather transition `6 → 0`), plus live engine verification of Johto `Rock Climb` authorized via Kanto's Earth Badge with Johto Badge 8 absent.
- **Shared Career Services:** Live **Day Care** (`160` verified 1-tile displacements, level `5 → 7`, EXP `135 → 295`, move protection & Move Relearner queue on withdrawal), free **Move Reminder** (level-up + egg move), uniform `¥4,000` **Move Tutors**, **Exp. Share** toggle, and **32-badge Trainer Card**.
- **Active Map-Name Popups & Music:** Live BGM header match + active `Task_MapNamePopUpWindow` observation (comparing rendered glyphs, uploaded VRAM tiles, and active tilemap) across `10` locations spanning Johto, Kanto, Hoenn, Sinnoh, and World Stadium.
- **Complete Heal/Fly Audit (`123` records):** Verified all `115` live settled landings in bounds with clear collision, and explicitly documented the `8` null-map-header exclusions by ID and index.
- **Historical Save & M4→M5 Upgrade Compatibility:** All `67` historical FLASH1M legacy saves (`m2a`–`m4.4a`), all `6` M4→M5 Envoy upgrades (including relocated Olivine `7` approach steps & Indigo `5` approach steps with immediate player/object agreement, follower separation, and post-approach collision), and all `6` Spear Pillar upgrades (`1` historical M4 relocation + `5` distinct occupancy/deferred-spawn/follower cases verifying live sprite tables via single 8-byte frame descriptors & OBJ VRAM for both leads `BARRY`/`MARS`/`GALACTIC_GRUNT_M` and companions `JUPITER`/`GALACTIC_GRUNT_F`).
- **Blind Stratified 40-Map / 1,000-Step Live Walk (`seed=20260560`):** `10` Johto HnS + `10` Sinnoh Morti (incl. `DistortionWorld_B5F`) + `10` Kanto FRLG + `8` Hoenn Emerald + `2` World Stadium × `25` genuine settled 1-tile cardinal displacements = **`1,000` live moves**, `0` crashes, `0` softlocks, `0` blank frames, plus visual inspection of the 16-panel 4-region pre-release showcase.

---

## 5. Harness & Test Files Updated in M5.6

- [tools/gba_m56_playtest.py](../tools/gba_m56_playtest.py) & [tests/test_gba_m56_playtest.py](../tests/test_gba_m56_playtest.py): Dedicated M5.6 cross-region playtest suite + stdlib-only CI unit & CLI subprocess tests.
- [tools/gba_m5_verify.py](../tools/gba_m5_verify.py): Updated M4→M5 Envoy & Spear Pillar upgrade harnesses for M5.5g/M5.5h overhauled maps with strict live sprite/VRAM/collision/step assertions.
- [tests/gba_native/](../tests/gba_native/): Scoped `#ifdef HORIZON_M5_WORLD` M5.5g/M5.5h coordinate/invariant updates across `8` native test files with verified `#ifndef HORIZON_M5_WORLD` byte-identity.
- [tests/test_gba_m55g_johto_hns.py](../tests/test_gba_m55g_johto_hns.py): Added stdlib-only Pillow skip guard on the local-donor tileset crop dry-run test.
