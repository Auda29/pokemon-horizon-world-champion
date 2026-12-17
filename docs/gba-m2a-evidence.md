# M2a Evidence — Hoenn Engineering Alpha

**PASS / Complete** on 2026-11-26 · M2a release source `4d10e73f` · [Engine lock](../config/gba-engine.lock.json)

## 1. Environment & Ordered Patch Stack

- Upstream `rh-hideout/pokeemerald-expansion` at tag `expansion/1.17.2`, commit `79dd436920845ebc145577649de624f65298c209`.
- Compiler `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`.
- `python3 tools/gba_build.py --check-patches` verified all five patches against the pin.

| Ordered Patch | SHA-256 |
| --- | --- |
| `00_horizon_config.patch` | `31112ce6ad842e4622f1f8a4402d25884d6c904b26a2aa2f4adc5eba78737126` |
| `01_save_and_world.patch` | `b9e3477e5ae96ef5fc6fbcbd40b800a436591a4bc57f8b9f82abe4a29ca47929` |
| `02_progression_rules.patch` | `df0ac28ceac9cfdc2241ce2c4c9b414b659e5f0daa5ae60d671cf1e070612470` |
| `03_field_actions_and_mapsec.patch` | `1f57b58c8b570997e1323e04ca80f913033b5beb242d8aaf4b7a0c1e815aa7ff` |
| `04_hoenn_m2a_alpha.patch` | `b11d132ecc3954ea8f6912405336c9d42e4fa3340c01ee9509936d39ba006de9` |

## 2. Measured Release Build

| Metric | Measured |
| --- | ---: |
| Unpadded ROM used | 16,579,604 B (15.81 MiB, 49.41% of 32.00 MiB) |
| Padded ROM file | 16,777,216 B (16.00 MiB) |
| `SaveBlock1` | 14,144 B / 15,872 B, with 1,728 B of headroom after `HZSV` v3 |
| `BoxPokemon` | 80 B |
| `pokeemerald-release.gba` SHA-256 | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` |

Two runs of `python3 tools/gba_build.py build --clean` produced byte-identical ROMs. The published bundle `c8fee87f408147f08d8c11083abc18f1` and clean rebuild `c07fd0cd87b645629e8be171e384a602` both matched the SHA-256 and measurements above.

## 3. Verification

| Suite | Result | Coverage |
| --- | --- | --- |
| `make check` | **23 / 23 PASS** | Documentation links, build and data contracts, host tests, and battery-save parser checks. |
| Native mGBA · `python3 tools/gba_build.py test --filter "Horizon"` | **37 / 37 PASS** | Core regressions and Hoenn alpha coverage, including all three starters against production Roxanne, catching, PC storage, healing, blackout recovery, and unfinished exits. The Poké Center 2F test dispatches the first-visit Cable Club OnFrame script from Birch's state `1`. After one frame with no input, the state is `2`, the save counter is unchanged, field controls are unlocked, and the message box is hidden. |
| Native mGBA · `python3 tools/gba_build.py test --filter "HZSV"` | **6 / 6 PASS** | Live save mutations, flag routing, Flash fallback and version protection, entry gates, starter delivery, and rematch tracking. |
| `python3 tools/gba_save_restart_test.py` | **PASS** | Controller-driven New Game and Save in Littleroot. A second mGBA process used Continue to restore the player, map and position, save counter, and all 1,024 `HZSV` bytes. |
| `python3 tools/gba_m2a_verify.py` | **3 / 3 PASS** | Treecko, Torchic, and Mudkip each defeated production Roxanne, received the Stone Badge and one TM39, discovered the Route 104 pier, and saved. Continue restored the badge, TM39, pier discovery, and Hoenn completion bit 193. Roxanne's revisit left the rewards unchanged, and the dock refused travel with one badge before and after Continue. |

Both restart runners used mGBA 0.10.2 and the release ROM identified above. Each run validated the live `HZSV` v3 record against the 131,072-byte FLASH1M save and against the record restored by a separate mGBA process. The Badge 1 verifier uses checkpoint warps and trained starters to reach Roxanne, then drives the production battle, reward sequence, dock interactions, Save, and Continue with controller inputs.
