# M8.5a Sinnoh Living World Evidence

> **Status:** **PASS / Complete** under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `--profile m5`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

- **Zero Placeholder Gate Across All 355 Linked Sinnoh Maps (`tools/ds_to_gba/sinnoh_living_m5.py`, `tools/ds_to_gba/sinnoh_m85a_content.py`, `tools/ds_to_gba/sinnoh_reach_m5.py`):**
  - Retired all **596** `HorizonSinnoh_Neutral` bindings and eliminated every `"Welcome to SINNOH!"` placeholder string across all **355** linked Sinnoh maps (`0` remaining bindings or strings).
  - Authored **552** civilian interactions (`543` rewrites + `9` new residents), **53** Pokémon interactions, and **83** separate sign/directory entries (including Rowan's Lab plaque at `(6, 8)` and Trainer Tips at `(25, 8)` in Sandgem Town), passing the Horizon 5-point canon & side-content filter (guest-region framing, `D022` field-action phrasing, zero false deferred-minigame promises, Galactic-state-aware dialogue) and native GBA Latin font width audit (`<= 208 px` across `1,062` audited dialogue labels).
  - Note on linked baseline scope: Route 224 and Stark Mountain are excluded from the 355 linked Sinnoh maps; late-game placements use Acuity Lakefront and Victory Road.
- **Diverse NPC Sprites, Movement & Multi-State Reachability Guard:**
  - Restored **36** civilian sprite classes with **294** bypass-verified wandering NPCs within Sinnoh's **14/16** simultaneous OBJ palette ceiling.
  - Enforced engine-exact Surf shoreline elevation rules (elevation `3` required for mount/dismount, rejecting all 123 elevation-4 shoreline edges in Sunyshore) and **1,586 map-and-flag obstacle configurations** (exhaustive `2^k` subsets up to 6 flags; single, pair, and extreme toggles above) plus Strength-boulder corridor reservation (all **261** reserved tiles around Victory Road 2F's 15 boulders clear), preserving all **13,884 directed entrance pairs** and **5,049 baseline interaction routes** across `1,533` audited entrances.
- **48 `T`-Scaled Sinnoh Route, Sea & Cave Trainers (`1972–2019` → `HZSV` Slots `69–116`):**
  - Added **48** Gen 1–4 Sinnoh route, cave, mountain, and sea trainers (with Route 220 & Route 223 Swimmers positioned cleanly on water tiles) mapped into Sinnoh's decoupled `HZSV` v3 slots `69–116`, verified live for `T`-curve level & evolution scaling at `0`, `8`, `16`, and `17` badges plus cold Continue persistence.
- **50 Persistent Non-Colliding Field Pickups (`0x8E5–0x916`) & `v1.0.0` Overlap Safety:**
  - Allocated **50** persistent Sinnoh field pickups (`0x8E5–0x916`, bytes `284–290` of the 300-byte persistent flag array, well below `0x920` daily resets), independently verified to have **0** owners in M8.4b & `v1.0.0`, exactly **1** owner across all **1,229** linked maps in M8.5a, and zero collision with system or Fly visit flags.
  - Extended `FirstAppendedObject()` (`engine/gba/horizon_gba_m5.c`) with `horizon_m85_sinnoh_objects.h` so `v1.0.0` saves positioned on newly added Sinnoh pickup or trainer tiles resume cleanly and spawn the object once the player steps off.

## 2. Build & Budget Measurements

Incremental `--profile m5` build (full dual clean-build reproducibility & cross-region M5/M5.6 regression gate runs once at the end of main milestone `M8.5b`):

- **Linked ROM size:** `21,041,264 B` (`20.07 MiB / 30 MiB` private CI ceiling; `33,554,432 B` padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `14/16` across all 355 Sinnoh maps (`14/16` across all M5 story maps)
- **Widest Sinnoh dialogue line:** `208 px` (`<= 208 px` limit across `1,062` audited dialogue labels)

## 3. Sequential Verification Matrix (`M8.5a`)

| Suite | Result | Notes |
| --- | --- | --- |
| Incremental `--profile m5` build | **PASS** | `21,041,264 B`, `1,728 B` SaveBlock1 headroom |
| `python3 tools/gba_check.py` | **PASS** | Docs, links, hygiene, locks & budgets |
| Focused Python suites | **40 passed, 0 failed** | Includes `tests/test_gba_m85a_sinnoh_world.py` (Surf elevation-3 & 2-gate obstacle regressions) and Sinnoh polish tests |
| Native mGBA `Horizon` + `HZSV` | **169 + 9 passed, 0 failed** | Verified in Round 1 (zero C changes in Fix Round 1); includes updated Route 219 assertion |
| `tools/gba_m85_verify.py` (`M8.5a`) | **46 passed, 0 failed** | `0` neutral bindings/welcome strings across 355 maps, `13,884` directed entrance pairs, `5,049` baseline routes, `1,586` obstacle-flag states, `0x8E5–0x916` 1-owner global flag audit, Route 220/223 water Swimmers, 0/8/16/17-badge `T`-scaling, Sandgem Rowan's Lab plaque, and both `v1.0.0` overlap Continues (`144+` 3× captures) |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_5a/`.

## 4. Independent Audit & Sign-Off

- Round 1 `gpt-6.2-astra` review verified all 50 pickup flags (`0x8E5–0x916`), zero neutral stubs across 355 maps, all 48 Gen 1–4 trainers, and all budgets, while flagging 2 Majors and 1 Nit: Surf shoreline elevation-3 dismount enforcement (Sunyshore elevation-4 edges), intermediate obstacle-flag subsets & Strength-boulder corridor protection (Victory Road 2F), and Sandgem Town's Rowan Lab plaque placement (`(25, 8)` → `(6, 8)`).
- Fix Round 1 resolved all three findings (cleanly relocating 2 objects on Mt. Coronet Outside North and 2 in Victory Road 2F clear of all 261 boulder tiles, auditing `1,586` map/flag states, adding both regression unit tests, and capturing Sandgem's corrected Rowan's Lab sign) with zero C changes.
- Round 2 `gpt-6.2-astra` re-review issued **`approve`** (`0` findings), independently verifying all 123 rejected elevation-4 shoreline edges in Sunyshore, all 4 relocated placements and 261 cleared Victory Road boulder tiles, both regression tests, Sandgem's sign screenshot, zero C/build-driver/patch `00`–`10` drift, and all 19 M8.5a unit + 8 linked-ROM checks.

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)
