# M8.3a Kanto Living World Evidence

> **Status:** **PASS / Complete** under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `--profile m5`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

- **Zero Placeholder Gate Across 198 Linked Kanto Maps (`tools/ds_to_gba/kanto_living_m5.py`, `tools/ds_to_gba/kanto_m83a_content.py`):**
  - Retired `HorizonKanto_Neutral`, `"Welcome to KANTO!"`, and `"KANTO services are open."` across all **198** linked Kanto maps (`0` remaining bindings or strings).
  - Authored distinct, HG/SS-present-day consistent townfolk, indoor resident, and adapted-location dialogues for **355 NPCs** (including separate sign/plaque text across **348 signs**, distinct Silph Co. floor directories, Route 5 Day Care resident dialogue, Fuchsia Gym Janine disguises, Lavender Radio guard, Seafoam Gym guide/attendant, and Power Plant technician dynamically gated on `HORIZON_KANTO_POWER` before vs. after Machine Part repair).
  - Preserved all M8.2 Pallet Town opening NPCs/signs/Oak's Lab/HorizonHouse and M5.5a-3 authentic Gym Leader & story NPC sprites.
- **Diverse NPC Sprites & Natural Movement:**
  - Restored **40 civilian sprite classes** (retiring collapsed `MAN_1`/`WOMAN_1` clones, giving all 7 Route 23 badge guards the uniformed `MAN_4` sprite, and fixing the Fuchsia Warden's House boulder sprite) and enabled natural bypass-verified movement on **152 wandering NPCs**.
- **37 `T`-Scaled Kanto Route & Cave Trainers (`940–976`):**
  - Added **37** route and cave trainers across Kanto (from Route 1 through Viridian Forest, Mt. Moon, Rock Tunnel, Diglett's Cave, Cycling Road, Seafoam Islands, Routes 19–25, and Cerulean Cave) using decoupled Kanto `HZSV` v3 slots `940–976` (within `881–1903`), strict Gen 1–4 rosters, dynamic `T`-curve level & evolution scaling, and Swimmer trainers placed cleanly on water tiles (`Route19`, `Route20`, `Route21_South`).
- **45 Persistent Non-Colliding Field Pickups (`0x270–0x29C`):**
  - Added **45** field item balls across Kanto routes, caves, and towns (with Route 21 South's beach pickup reachable on foot from Cinnabar) using persistent flags `0x270–0x29C`, verified globally collision-free (appearing exactly once across all **1,229** linked maps) and two-way verified against Fly visit flags across cold Continue.
  - Extended `FirstAppendedObject()` (`engine/gba/horizon_gba_m5.c`) with `horizon_m83_kanto_objects.h` so `v1.0.0` saves positioned on newly added pickup or trainer tiles resume cleanly without trapping the player and spawn the object after stepping away.

## 2. Reproducible Build & Budget Measurements

Dual sequential clean `--profile m5` builds matched byte-for-byte:

- **Linked ROM size:** `20,860,052 B` (`19.89 MiB / 30 MiB` private CI ceiling; 32 MiB padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `14/16` across all regions (`<= 10/16` across Kanto maps)
- **Widest Kanto living-world dialogue line:** `<= 208 px`
- **ROM SHA-256:** `a6262f635695369fa0b7dafb191ebb5f0dd9c75af4a27d92ad461d803c74fcba`
- **ELF SHA-256:** `6e65aa3d4b893331ac303b9d80ca6fc15af00994c697d5b452e4b5dfff244c5c`

## 3. Sequential Verification Matrix

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM a6262f63…`, `ELF 6e65aa3d…` |
| `make check` (default `python3`) | **414 passed, 0 failed, 5 skipped** | Links, hygiene, locks, host & Kanto living-world tests |
| Stdlib-only `python3 -B -S` unittest | **310 passed, 0 failed, 109 skipped** | Stdlib parity |
| Asset-free stdlib unittest | **278 passed, 0 failed, 135 skipped** | Public CI parity without `.local/` donors |
| Native mGBA `Horizon` + `HZSV` | **165 + 9 passed, 0 failed** | Full native core regression pass |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Frame-0 & controller-only opening regression pass |
| `tools/gba_m83_verify.py` (`M8.3a`) | **39 passed, 0 failed** | Zero placeholders, `T`-scaling (0/8/16 badges), Power Plant pre/post repair, Route 23 guards, Route 19/20 water swimmers, Silph directories, Route 5 Day Care, Fly-flag two-way cold Continue, and `v1.0.0` pickup & trainer overlap Continues |
| `tools/gba_m5_verify.py` (with `--pinned`) | **654 passed, 0 failed** | Includes 67 historical FLASH1M saves & all 4 frozen `m2a`–`m4` pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_3a/`.

## 4. Independent Audit & Coordinator Sign-Off

- Round 1 `gpt-6.2-astra` audit identified the `0x493–0x4BF` Fly-flag collision, interior/sign text pool overlap, un-gated Power Plant technician dialogue, and Route 23 `MAN_1` guards (alongside Coordinator's Route 19/20 swimmer surface catch). All six items were fixed and re-verified on dual byte-identical clean builds.
- Round 2 `gpt-6.2-astra` re-review independently confirmed that the built ROM assigns all 45 pickup flags `0x270–0x29C` exactly once across all `1,229` linked maps, verified all 13 fresh screenshots, matched both clean ROM/ELF hashes, and confirmed protected files untouched (raising only two non-ROM validator-tightening edge cases — synthetic `FlagSet(0x270u)`/`"0x26F + 1"` parsing and adding `FLAG_LANDMARK_*` to the verifier snapshot — which Coordinator arbitrated as non-blocking with zero ROM defect).

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)
