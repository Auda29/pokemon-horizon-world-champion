# M0 Evidence: GBA Feasibility & Resource Budget Spike

**Date:** 2026-11-25 · **Status:** **PASS (GO)** · **Lock:** [gba-engine.lock.json](../config/gba-engine.lock.json)

## 1. Environment & Upstream Pin

- **Upstream:** `rh-hideout/pokeemerald-expansion` tag `expansion/1.17.2`, commit `79dd436920845ebc145577649de624f65298c209` (detached private checkout at `.local/pokeemerald-expansion`).
- **Host OS:** Ubuntu 24.04.5 LTS (`amd64`, 4 cores).
- **Toolchain:** `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`, `binutils-arm-none-eabi`, `libnewlib-arm-none-eabi`, `libpng-dev`, `mgba-sdl` (`/usr/games/mgba`), plus upstream bundled `tools/mgba/mgba-rom-test` & `tools/mgba-rom-test-hydra`.

## 2. Measured Build & Memory Comparison

| Metric | Upstream Baseline (Gen 1–9) | Horizon M0 Profile (Gen 1–4 / 493) | Ceiling / Target | Result |
| --- | ---: | ---: | ---: | --- |
| **Unpadded ROM used** | 26,864,220 B (25.62 MiB) | **16,558,888 B (15.79 MiB)** | ≤ 24.00 MiB M0 target / 32.00 MiB max | **PASS (16.21 MiB free)** |
| **EWRAM used** | 226,406 B (86.37%) | **222,634 B (84.93%)** | 256 KiB | **PASS** |
| **IWRAM used** | 28,312 B (86.40%) | **28,296 B (86.35%)** | 32 KiB | **PASS** |
| **`SaveBlock1`** | 15,568 B (304 B free) | **13,120 B (2,752 B free)** | 15,872 B (need 1,024 B `HZSV` v3 + ≥ 512 B reserve) | **PASS (1,728 B headroom after `HZSV` v3)** |
| **`SaveBlock2`** | 3,884 B (84 B free) | **2,544 B (1,424 B free)** | 3,968 B | **PASS** |
| **`PokemonStorage`** | 34,144 B (1,568 B free) | **34,144 B (1,568 B free)** | 35,712 B | **PASS** |
| **`SaveBlock3`** | 4 B (1,620 B free) | **4 B (1,620 B free)** | 1,624 B | **PASS (untouched reserve)** |
| **`BoxPokemon` / `Pokemon`** | 80 B / 100 B | **80 B / 100 B** | 80 B / 100 B | **PASS** |
| **`NATIONAL_DEX_COUNT`** | 1,025 | **493** | 493 | **PASS** |

### Horizon M0 ROM Breakdown (Linker Map)

- **Audio (`data/sound_data.o` — music + Gen 1–4 cries + SFX):** 3.35 MiB (`3,514,052 B`)
- **Hoenn Maps & Events (`data/maps.o` + `data/event_scripts.o`):** 1.60 MiB (`1,674,813 B`)
- **Battle Anims (`data/battle_anim_scripts.o`):** 0.23 MiB (`241,935 B`)
- **LTO-linked Engine Code, Species Data, Sprites & UI:** ~10.61 MiB
- **Total linked unpadded ROM:** **15.79 MiB** (`16,558,888 B`)

## 3. Reproducibility, Species Audit & Runtime Checks

1. **Dual clean release build reproducibility:**
   - Upstream baseline SHA-256: `f1da1f1c6d0325bf94edca57a23c6befd46b8688099ed27baa5e9dd2c2a4d388`
   - Horizon M0 Build 1 SHA-256: `faaa7fe719efb16ebcf3b35185fb36210010a25d420545b1c425d60400bf3b06`
   - Horizon M0 Build 2 (`make tidyrelease && make -j4 release`) SHA-256: `faaa7fe719efb16ebcf3b35185fb36210010a25d420545b1c425d60400bf3b06`
   - **Result:** Byte-identical (**PASS**).
2. **Exact 493-species & forms audit (`species_info/gen_*_families.h`):**
   - Distinct National Dex numbers covered: **493 / 493** (`missing = []`, `out_of_range = []`).
   - Total enabled entries: 564 (493 base + 71 forms).
   - **Action item caught for M1:** 5 post-Gen-4 forms within Gen 1–4 families remain enabled by family flags and must be explicitly gated in M1's allowlist: `SPECIES_PIKACHU_STARTER`, `SPECIES_EEVEE_STARTER`, `SPECIES_DIALGA_ORIGIN`, `SPECIES_PALKIA_ORIGIN`, and `SPECIES_ARCEUS_FAIRY`.
3. **Headless mGBA test runner (`make check`):**
   - `make -j4 check TESTS="Effectiveness"` compiled and passed **2 / 2** tests via `tools/mgba-rom-test-hydra` on `tools/mgba/mgba-rom-test` in ~6 seconds.
   - `TESTS="Type"` confirmed `GEN_LATEST = GEN_4` is active in battle logic (Gen-5+ Storm Drain Water-immunity tests behaved as Gen IV as expected).
4. **Release ROM boot check:**
   - `/usr/games/mgba -f pokeemerald-release.gba` (headless dummy SDL video/audio) ran cleanly without crash or early exit.
   - Full interactive battery-save/Continue script automation (`libmgba` Lua harness) is scheduled as the opening verification task of **M1** alongside `HZSV` v3.

## 4. M0 Config Summary Applied in Private Checkout

- `include/config/general.h`: `GEN_LATEST = GEN_4`
- `include/config/species_enabled.h`: `P_GEN_5..9_POKEMON = FALSE`, `P_MEGA_EVOLUTIONS` / `P_PRIMAL_REVERSIONS` / `P_ULTRA_BURST_FORMS` / `P_GIGANTAMAX_FORMS` / `P_TERA_FORMS` / `P_FUSION_FORMS` / `P_REGIONAL_FORMS` / `P_PIKACHU_EXTRA_FORMS` / `P_GEN_6/8/9_CROSS_EVOS = FALSE`
- `include/config/overworld.h`: `OW_DEFOG_FIELD_MOVE = TRUE`, `OW_ROCK_CLIMB_FIELD_MOVE = TRUE`, `OW_FOLLOWERS_ENABLED = TRUE`, `OW_BATTLE_ONLY_FORMS = FALSE`
- `include/config/item.h`: `I_USE_EVO_HELD_ITEMS_FROM_BAG = TRUE`, `I_REUSABLE_TMS = TRUE`, `I_EXP_SHARE_FLAG = FLAG_UNUSED_0x264`, `I_EXP_SHARE_ITEM = GEN_6`
- `include/config/save.h`: `FREE_EXTRA_SEEN_FLAGS_SAVEBLOCK1/2`, `FREE_TRAINER_HILL`, `FREE_MYSTERY_EVENT_BUFFERS`, `FREE_UNION_ROOM_CHAT`, `FREE_ENIGMA_BERRY`, `FREE_LINK_BATTLE_RECORDS`, `FREE_MYSTERY_GIFT`, `FREE_BATTLE_TOWER_E_READER`, `FREE_POKEMON_JUMP`, `FREE_RECORD_MIXING_HALL_RECORDS` all `TRUE`.
