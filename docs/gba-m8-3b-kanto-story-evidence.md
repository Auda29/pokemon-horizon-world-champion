# M8.3b Kanto Full Story, Characters & Cutscenes Overhaul Evidence

> **Status:** **PASS / Complete** (independently approved by `gpt-6.2-astra` with `0` findings) under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `#ifdef HORIZON_M5_WORLD` / `.ifdef HorizonM5Enabled`. `tools/gba_build.py`, patches `00_`–`11_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

- **All 8 Kanto Gym Leaders & Rematches (`tools/ds_to_gba/kanto_story_m5.py`, `tools/ds_to_gba/kanto_m83b_dialogue.py`):**
  - Replaced every M4 1-line stub across **Brock**, **Misty** (with active Cerulean Gym pool hint during the Machine Part quest), **Lt. Surge** (upgraded circuit-breaker lock, shutter audio & switch feedback), **Erika**, **Janine** (explicit HG/SS present-day successor to Elite Four Koga), **Sabrina**, **Blaine** (relocated Seafoam Islands Gym after Cinnabar eruption), and **Blue** (characterful `< 7` Kanto badges gate on both door and leader, Earth Badge + Mt. Silver/Red guidance, Indigo & World Champion rematch recognition).
  - Added `MUS_OBTAIN_BADGE` fanfare on badge awards, distinct TM + `D022` field-action explanations, and unique rematch defeat & aftermath lines across all 8 leaders.
- **Silver's Complete Kanto Rivalry (`977` & `978`) & Blue's Route 22 Mentor Scene:**
  - Added two full `T`-scaled Kanto Silver battles using decoupled slots `977` (Cerulean Cape, `Route25_Frlg`) and `978` (Indigo Road payoff, `Route23_Frlg`), with authentic HGSS Silver overworld sprite & battle portrait, distinct Kanto-start vs. Johto-start dialogue and post-battle revisits, **Rival scaling (`T+2` ace: Lv. 7 at 0 badges, Lv. 39 at 8 badges)**, and **Silver's stolen home-region counter-starter** (`engine/gba/horizon_gba_rules.c`, `engine/gba/horizon_gba_kanto_story.c`), plus `v1.0.0` overlap Continue safety on Route 23.
  - Upgraded Route 22 Blue (`HorizonKanto_Mentor`) with distinct Kanto-start mentor battle, Boulder-Badge-aware post-battle advice (`HorizonKanto_HasBoulderBadge`), Johto-start guest greeting, and post-Earth-Badge recognition in both starts.
- **Order-Aware 3-Stage Team Rocket Kanto Campaign (HG/SS Executives — Never Giovanni):**
  - Upgraded **Mt. Moon B2F (`Proton`)**, **Celadon Game Corner Poster + Rocket Hideout B4F (`Petrel`, Lift Key & dedicated locked-lift dialogue with zero `BorderRefusal` references)**, and **Silph Co. 5F Card Key + 11F (`Ariana` + Silph President)** with exclamation/retreat choreography and `MAP_SCRIPT_ON_TRANSITION` / `ON_RESUME` map-local `FLAG_TEMP_1` removal so defeated executives remain permanently gone on reload and on completed `v1.0.0` saves (`HorizonM5_RestoreContinueObjects`).
  - Verified both Silph-first (Ariana warns of Johto Radio Tower broadcast) and Radio-Tower-first (defiant Kanto holdouts concede the operation is over) climax branches.
- **Power Plant, Lavender Radio, Route 11 Snorlax, Copycat, S.S. Aqua, `D022` Gifts, Cerulean Cave & Mt. Silver Red:**
  - Upgraded Power Plant Director (generator startup audio on Machine Part repair), Cerulean pool discovery, Lavender Radio Tower 1F (in-character off-air refusal before repair + Radio Expansion Card handoff), Route 11 Snorlax (Poké Flute chime + camera shake + `!` wake-up + flee/loss retry + capture/defeat clear), Copycat & Magnet Train Pass, Vermilion Harbor / S.S. Aqua Captain, Bill & Nugget Bridge lookout, all 7 Kanto `D022` team-slot-free field-action gifts, Cerulean Cave 16-badge guard, and **Mt. Silver Summit Red** (snowfall weather, silent wind-swept turn/nod choreography, `HORIZON_QUALIFICATION_RED` & World Championship eligibility recognition).
  - Zero remaining M4 stubs and zero FireRed-timeline canon violations across all linked Kanto story strings (`<= 208 px` widest line).

## 2. Reproducible Build & Budget Measurements

Dual sequential clean `--profile m5` builds matched byte-for-byte:

- **Linked ROM size:** `20,878,484 B` (`19.91 MiB / 30 MiB` private CI ceiling; 32 MiB padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `14/16` overall (`<= 10/16` across Kanto; Route 25 `8/16`, Route 23 `10/16`)
- **Widest Kanto story dialogue line:** `<= 208 px`
- **ROM SHA-256:** `3179989ef365c3b82aedffbd0937bda452ac8573d9a32e6a512474042aaf9398`
- **ELF SHA-256:** `5c125d8828c632290ecce9a83f5aaf60950f11ed072031c2439255d787aec5b6`

## 3. Sequential Verification Matrix

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM 3179989e…`, `ELF 5c125d88…` |
| `make check` (default `python3`) | **422 passed, 0 failed, 5 skipped** | Links, hygiene, locks, host & Kanto story unit tests |
| Stdlib-only `python3 -B -S` unittest | **318 passed, 0 failed, 109 skipped** | Stdlib parity |
| Asset-free stdlib unittest | **285 passed, 0 failed, 136 skipped** | Public CI parity without `.local/` donors |
| Native mGBA `Horizon` + `HZSV` | **166 + 9 passed, 0 failed** | Includes all 6 home starter choices × both Kanto Silver slots (`977`/`978`) at Lv. 7 & Lv. 39 |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Opening regression pass |
| `tools/gba_m83_verify.py --m83b` (`M8.3a` + `M8.3b`) | **39 + 47 passed, 0 failed** | All 8 Gyms + rematches, Blue Route 22 (pre/post Boulder & Earth), Silver Cape + Route 23 (`T+2` counter-starter), both Silph branches, Proton/Petrel permanent removal & `v1.0.0` Continue, locked Rocket lift, Power Plant/Snorlax, Copycat/Magnet Train, 7 `D022` gifts, Cerulean Cave, Mt. Silver Red |
| `tools/gba_m5_verify.py` (with `--pinned`) | **655 passed, 0 failed** | Includes 67 historical FLASH1M saves & all 4 frozen `m2a`–`m4` pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_3b/`.

## 4. Independent Sign-Off

- Independently reviewed by `gpt-6.2-astra` (`high`, read-only) across initial review + two targeted fix re-reviews; final verdict: **`approve`** (`0` blocker, `0` major, `0` nit).

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)
