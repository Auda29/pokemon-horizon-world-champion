# M8.1 & M8.2 Opening Sequences, Title Screen & Starter Ceremonies Evidence

> **Status:** **PASS / Complete** (independently approved by `gpt-6.2-astra` for both `M8.1` and `M8.2`) under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `#ifdef HORIZON_M5_WORLD` / `.ifdef HorizonM5Enabled`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

### M8.1 — Custom Title Screen, Horizon Intro, Truck-Fix & Native FireRed Kanto Starting House
- **Custom GBA Title Screen (`tools/ds_to_gba/title_m8_m5.py`, `src/title_screen.c`):** 100% original clean-room 240×160 two-layer 4bpp GBA pixel-art title screen (`POKÉMON HORIZON — WORLD CHAMPION`) with custom native-pixel typography, Poké Ball crest medallion, layered twilight clouds and coastal sunrise, and live palette-driven animation across `PRESS START`, stars, and ocean reflections (zero stock Emerald Rayquaza remnants).
- **Expanded Professor Oak Intro (`src/main_menu.c`):** Warm, multi-beat Horizon introduction featuring Professor Oak with **Pikachu** (`SPECIES_PIKACHU`, native cry — replacing Birch's Lotad), framing the four-region journey (Johto, Kanto, Hoenn, Sinnoh) and World Championship within `<= 208 px` GBA dialogue lines.
- **`CB2_NewGame()` Truck-Sequence Fix (`src/overworld.c`):** Replaced `ExecuteTruckSequence` with `FieldCB_WarpExitFadeFromBlack` under `#ifdef HORIZON_M5_WORLD`, eliminating both bedroom camera shaking and `(4,1..3)` `METATILE_InsideOfTruck_ExitLight_*` tile corruption in both Kanto 2F and Johto 2F across 14 visible mid-fade frames and 120 settled frames.
- **Native FireRed Kanto Starting House (`tools/ds_to_gba/kanto_home_m5.py`, `tools/ds_to_gba/world_championship_m5.inc`):** Rebuilt `Kanto_PalletTown_HorizonHouse_1F` and `2F` on pinned FireRed `PalletTown_PlayersHouse_1F/2F` layouts/tilesets (retiring the M3 procedural `sinnoh_interiors` rooms), wired interactive home fixtures (TV, PC, SNES, bookshelves, bed, table, and the `(11,1)` 4-region travel wall sign), and preserved `v1.0.0` `HZSV` v3 cold-Continue safety via `HorizonM5_TryRelocateLegacyContinue()` (verified across 6 legacy 1F/2F walkable, solid, and out-of-bounds cases).

### M8.2 — Polished Opening Sequences & Starter Ceremonies (All 4 Regions)
- **Kanto Opening (`tools/ds_to_gba/opening_m8_m5.py`, `tools/ds_to_gba/opening_m8_m5.inc`):**
  - Distinct Home Mother vs. Guest Trainer Host dialogues in `Kanto_PalletTown_HorizonHouse_1F` (honoring the One Home / Guest Trainer rule and Regional/World Champion recognition).
  - Dedicated M5 scripts and `HZSV`-synced hide-flags (`MAP_SCRIPT_ON_TRANSITION`) for all **3 Starter Poké Balls** (`Bulbasaur`, `Charmander`, `Squirtle`) on Oak's table: direct ball inspection & YES/NO selection alongside Oak's menu, immediate removal on pickup, clean lab inspection text on remaining balls (zero Vermilion Harbor / "Ports" bleed), and exact table restoration on revisit and `v1.0.0` cold Continue.
  - Authentic **HGSS Silver overworld sprite** (`OBJ_EVENT_GFX_HORIZON_SILVER`) and contextual starter-theft choreography on Kanto start only (approaching the counter-starter ball cleanly without player/table clipping, snatching & hiding the counter-starter ball, striding out, and never replaying when visiting Kanto as a Johto-start guest).
  - Friendly opening Pallet Town NPCs and signs (no `"Welcome to KANTO!"` on Pallet Town's opening interactions).
- **Johto Opening (`Johto_NewBarkTown`, `ElmsLab`, `ElmsHouse`, `NeighborsHouse`):**
  - Placed all **3 visible Starter Poké Balls** (`Chikorita`, `Cyndaquil`, `Totodile`) on Elm's native HnS starter machine/table with direct inspection/YES-NO selection, Elm menu parity, `HZSV`-synced hide-flags (including stolen counter-starter persistence on fresh & upgraded `v1.0.0` saves), and clean remaining-ball text.
  - Expanded Home Mother vs. Guest Host, Prof. Elm (first-time Mystery Egg ceremony & guest-trainer World Championship framing), and Lab Aide dialogues.
  - Retired the triple `WOMAN_1` clones across New Bark Town and houses (`CAMPER`, `WOMAN_3`, `OLD_MAN` with natural idle/wander movement) and added 4 working New Bark signs.
- **Sinnoh & Hoenn Guest Openings:**
  - Polished Twinleaf Guest Host, Jubilife TV report, Barry's M5 Twinleaf 2F stair entrance/exit choreography (standing cleanly on the open aisle facing the player with zero bed clipping and clean follower restoration), Lake Verity briefcase (`OBJ_EVENT_GFX_BIRCHS_BAG`), Barry duel, and Prof. Rowan debrief.
  - Polished Hoenn truck arrival, Littleroot Guest Host (gating Route 101 directions on starter/rescue progress and switching to Rustboro Gym advice afterward), and Prof. Birch handoff, with Regional & World Champion recognition verified across all four guest hosts.

## 2. Reproducible Build & Budget Measurements

Dual sequential clean `--profile m5` builds (`python3 tools/gba_build.py build --profile m5`) matched byte-for-byte:

- **Linked ROM size:** `20,835,604 B` (`19.87 MiB / 30 MiB` private CI ceiling; 32 MiB padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `14/16` (Pallet Home `1F: 7/16`, `2F: 6/16`)
- **Widest M8 opening dialogue line:** `186 px` (`<= 208 px` GBA dialogue box limit across 62 opening strings)
- **ROM SHA-256:** `7e49debe128dcd6be1490892788e04926ab8cba5fcf2571bef9b1f4e6eab6d06`
- **ELF SHA-256:** `d39f7369e876325332cfb2114b24078838f8d0fae7ab90646a3bbfc611d48d31`

## 3. Verification Matrix

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM 7e49debe…`, `ELF d39f7369…` |
| `make check` (default `python3`) | **406 passed, 0 failed, 5 skipped** | Links, hygiene, locks, host & opening unit tests |
| `python3 -B -S -m unittest discover -s tests` | **302 passed, 0 failed, 109 skipped** | Stdlib-only CI parity |
| Native mGBA `Horizon` + `HZSV` suites | **165 + 9 passed, 0 failed** | Includes M5 Pallet 2-tile doormat & host tests |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Real Frame-0 controller-driven Kanto & Johto starts, controller-only Sinnoh & Hoenn guest routes, mid-fade bedroom sampling, 8 guest Champion-tier checks, `v1.0.0` legacy Continue & table-sync checks |
| `tools/gba_m5_verify.py` (with `--pinned`) | **654 passed, 0 failed** | Includes 67 historical FLASH1M saves & all 4 frozen `m2a`–`m4` pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_1/` and `.local/artifacts/m8_2/`.

## 4. Independent Sign-Off

- **M8.1:** Independently reviewed by `gpt-6.2-astra` (`high`, read-only) — Re-Review verdict: **`approve`** (`0` blocker, `0` major, `0` nit).
- **M8.2:** Independently reviewed by `gpt-6.2-astra` (`high`, read-only) — Re-Review verdict: **`approve`** (`0` blocker, `0` major, `0` nit).

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)
