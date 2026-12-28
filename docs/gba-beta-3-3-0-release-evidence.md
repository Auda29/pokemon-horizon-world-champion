# beta-3.3.0 Public Beta verification

**Spoiler warning.** The stack probes include late-game locations and opponents.

M20.7A verified game source `51b080c33e3ae6c7f9bb4606e26860bc5c8615ab` on 23 December 2026. The release packaging uses the resulting immutable binaries. A continuous human playthrough across all four regions and a subjective listening pass remain open.

[Release manifest](../config/release-beta-3.3.0.json) · [Previous verification](gba-beta-3-2-0-release-evidence.md) · [Offline build instructions](build-and-release.md#build-offline-with-docker) · [Screenshot provenance](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.3.0/docs/images/screenshots/README.md)

## Clean builds and budgets

Each language reproduced its ROM and ELF byte for byte across Local A, Local B and offline Docker (6/6 builds, three per language). Each m5 build used a fresh root. German used `--lang de --strict-l10n`. The table identifies each build receipt separately because bundle IDs and environment metadata differ. The ROM and ELF hashes below apply to all three runs of the corresponding language. Linker maps differ across runs.

| Language | Run | Bundle ID | Receipt SHA-256 |
| --- | --- | --- | --- |
| EN | Local A | `f3720067da3a4bebbd99193b6ab9932a` | `4d65b9a3b5cc7fd415f54be7c0be81292a2718e5e8d82a93e3866aed7e485438` |
| EN | Local B | `5dd2abbeaa3c44e8a1f4a20f94ebda88` | `bc982d55b9c9f7fb058cc6e520e8fa056dbaf1d9a52a4fe10702c6c9af102e28` |
| EN | Offline Docker | `46b53c06548d4a29ba1697bf7450772d` | `bd967508c9778cabb752ccc56a76390444b2ae1f697940a5e6c83b1f3f1f42e8` |
| DE | Local A | `f9e22906d5ec4c0aad126e8eb593e4ad` | `04c6b9cf23ee2c8a77b1077705bf131147845641565479cbc71c133e60f4bf1a` |
| DE | Local B | `2b62053629df40cc9672dcc81d9d60f2` | `542722d83a30ee7012698478e029b9cfc9a4a128b5a73124480b991e3bb2202b` |
| DE | Offline Docker | `6432e31db68e487c9971c34ef7785eb6` | `1e81b4182d239ba0b5b7113b18d30d76dce0ec9371092cee1ff37fd213badd64` |

Both Docker runs used `horizon-release:v1.1.0` (`sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52`, linux/amd64, `--network=none --pull=never`). All six used `arm-none-eabi-gcc (15:13.2.rel1-2) 13.2.1 20231009`. Each log had zero C/LTO/script warnings, 212 known upstream PNG diagnostics and four newlib diagnostics. Each local run also recorded four pkg-config lookup messages during libpng detection. Host tools linked successfully.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `pokemon-horizon-world-champion-beta-3.3.0-de.elf` | 35,171,288 | `ca8be4e2fe8e1df488c31d78a9b73e00cd12d2f8fe2b5fa191c4b4f6a4356370` |
| `pokemon-horizon-world-champion-beta-3.3.0-de.gba` | 33,554,432 | `40a07e91d8b2eddb88cd25af4284e3d292910a7f878b3950fd2865252b311dc8` |
| [pokemon-horizon-world-champion-beta-3.3.0-de.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.3.0/docs/patches/pokemon-horizon-world-champion-beta-3.3.0-de.hzmp) | 10,283,750 | `11cbd328f90eafd3dc0b843ef3157c2d4d1739cc510294fb4a98987ea728fffd` |
| `pokemon-horizon-world-champion-beta-3.3.0-de.map` | 7,124,788 | `1059486d9edde2935e9b2431b24ccd33d1ce7ecb720f05ad653b5a0ec78a73db` |
| `pokemon-horizon-world-champion-beta-3.3.0-en.elf` | 35,077,256 | `104a78d82671b8e19b59606731bdae590181f185a76917b91cfc7e92768f61f0` |
| `pokemon-horizon-world-champion-beta-3.3.0-en.gba` | 33,554,432 | `daa448c6a301cf84c5fee506a3b95e23594e154794209fd46f432fd6bdeacf53` |
| [pokemon-horizon-world-champion-beta-3.3.0-en.hzmp](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.3.0/docs/patches/pokemon-horizon-world-champion-beta-3.3.0-en.hzmp) | 9,809,655 | `a65a1dd71822d7313d0f867245447a0ec8f392f9f54903fcd273d5e7f79330d4` |
| `pokemon-horizon-world-champion-beta-3.3.0-en.map` | 7,099,393 | `c1975880eced4ec663360db37601fc23fb7b6b2990e928a1e5d3d734c0f3e749` |
| `receipt-de.json` | 10,433,539 | `04c6b9cf23ee2c8a77b1077705bf131147845641565479cbc71c133e60f4bf1a` |
| `receipt-en.json` | 10,417,552 | `4d65b9a3b5cc7fd415f54be7c0be81292a2718e5e8d82a93e3866aed7e485438` |

| Resource (bytes unless noted) | EN | DE | Budget or ABI |
| --- | --- | --- | --- |
| box_pokemon_bytes | 80 | 80 | 80 |
| ewram_used_bytes | 224534 | 224534 | 262144 |
| hzsv_v3_bytes | 1024 | 1024 | 1024 |
| hzsv_v3_trainer_defeat_bits | 4096 | 4096 | 4096 bits |
| iwram_used_bytes | 27240 | 27240 | 28224 |
| pokemon_storage_bytes | 34144 | 34144 | 35712 |
| rom_file_bytes | 33554432 | 33554432 | 33554432 |
| rom_used_bytes | 23139476 | 23233544 | 31457280 |
| save_block1_bytes | 14144 | 14144 | 15872 |
| save_block1_headroom_after_hzsv_bytes | 1728 | 1728 | ≥512 |
| save_block2_bytes | 2544 | 2544 | 3968 |
| save_block3_bytes | 4 | 4 | 1624 |

The 4 B `sTitleCareerOptions` object brings EWRAM to 707 sized symbols totaling 224,213 B. With alignment, the linked extent rose by 8 B to **224,534 B**, leaving 37,610 B below 262,144 B. SaveBlock1 uses **14,144 B**. M20.7A used temporary verifier pins. M20.7B checked both final ELFs and receipts with the updated repository limits.

Static IWRAM fell from **27,996 B → 27,240 B** (+756 B of relief), leaving **984 B** below the static ceiling. Six buffers moved to EWRAM (+752 B). Both builds start with 5,080 B between static IWRAM and the system stack at offset 32,320. Instruction tracing and the boot sentinel passed **48/48 stack probes** (24 per language). The one-slot Continue with follower reached SP `0x030072fc`, depth 2,884 B. The minimum untouched margin was **2,196 B**, exceeding the 1,024 B guard by 1,172 B. These are sampled paths in libmGBA 0.10.2. Hardware interrupt timing may differ.

| Probe | EN depth | DE depth | EN untouched | DE untouched |
| --- | --- | --- | --- | --- |
| cold Continue | 1880 | 1880 | 3200 | 3200 |
| START and World Map | 1484 | 1484 | 3200 | 3200 |
| World Map journal through Distortion World | 1188 | 1188 | 3200 | 3200 |
| Trainer Card | 2348 | 2348 | 2732 | 2732 |
| Save | 1204 | 1144 | 2732 | 2732 |
| reload with HZSV v3 options and flags | 1880 | 1880 | 3200 | 3200 |
| battle | 2372 | 2372 | 2708 | 2708 |
| Distortion World | 2664 | 2664 | 2416 | 2416 |
| Origin Giratina | 2372 | 2372 | 2416 | 2416 |
| one-slot Continue with follower | 2884 | 2884 | 2196 | 2196 |
| Sinnoh Cynthia on Expert, 10 music tracks | 2560 | 2560 | 2196 | 2196 |
| Day Care deposit and growth | 2744 | 2744 | 2336 | 2336 |
| Day Care withdrawal and evolution | 2660 | 2660 | 2336 | 2336 |
| Day Care Move Reminder and field return | 2444 | 2444 | 2336 | 2336 |
| PC Move Items, icon load and Take | 2396 | 2396 | 2336 | 2336 |
| 32 badges and three qualifications | 2484 | 2484 | 2596 | 2596 |
| Cynthia battle through north exit | 2408 | 2408 | 2596 | 2596 |
| Red battle through north exit | 2560 | 2560 | 2520 | 2520 |
| full-Bag Hall of Fame save | 2344 | 2344 | 2520 | 2520 |
| cold Continue after the Hall save | 2328 | 2328 | 2752 | 2752 |
| late-game Career options | 2272 | 2272 | 2752 | 2752 |
| late-game Trainer Card and career summary | 2348 | 2348 | 2732 | 2732 |
| late-game Trainer Card and World Map help | 2348 | 2348 | 2732 | 2732 |
| late-game World Map and landmark status | 2272 | 2272 | 2732 | 2732 |

## Dual-language (EN and DE) localization checks

- **272/272 native ARM tests** passed (261 Horizon, 11 HZSV) on a separate clean EN m5 test tree.
- Strict DE applied **33,797/33,797** entries and 85 localized graphics. Strict glossary lint found zero errors and warnings. Linked German DIN 5007-1 A–Z order covered 493 National and 211 Hoenn entries. Both begin with Aalabyss, Abra, Absol and end with Zwirrlicht.
- Both ROMs reached **493/493 National** and **211/211 Hoenn** on all 162 paths (81 starter combinations × two Dojo choices). Both passed 31/31 PC family release checks.
- **168/168** regional tracks per ROM passed two cycles with 1,521 parts, 1,497 recurring parts and 237,586 attacks per pass. Peak simultaneous direct-sample attacks were six. All 634 Johto and Sinnoh map headers plus Route 28 used regional music or intentional silence.
- Eight live 720×480 frames show controlled verification states, scaled 3× with nearest-neighbor filtering.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `13-trainer-card-32-badges.png` | 12,215 | `03b7c4c9b031300ee941acc4be164eec3718b96b985e7c6d0a266bf3d28ab076` |
| `43-sunset-main-menu.png` | 6,068 | `8114de186218c9e4178ce08deac0fa9391002d36656781cd124eb0db92c2298f` |
| `44-world-map-journal.png` | 14,386 | `d236d5a25c202961db1bed7069adf433b497522bbb72b36560b6a316d86d7577` |
| `45-de-trainer-card-32-badges.png` | 12,236 | `b437e0a393942beffda103bc4e8b531c28655ca68cdc2646bf2bd894ebac7a08` |
| `46-de-sunset-main-menu.png` | 6,128 | `c02de7d7044901a0d2b7c20692f1b242165db2957110d0ac850e4d472d6c7e95` |
| `47-de-world-map-journal.png` | 14,519 | `d3308f0fc9c769c086c7a564e7b51c2b6835bff18cc63632c498ab2a1cb0cd77` |
| `48-seals-guide.png` | 9,249 | `2fbf8c1323af3edc6f6a94951782c4fc5cbfbbbcd7474f6d60c23f0fdc6d0860` |
| `49-de-seals-guide.png` | 9,501 | `033e363d5ab23bbfce905ee4dfc64b8e41febe1e61ec2fcc2d2c1ef3d6da0b90` |

## Four-ROM HZMP1

Both [official bundles](multirom-patcher.md) use the same [US Rev 0 inputs](../config/multirom-inputs.json) with `custom_inputs=false`. The following SHA-256 values precede normalization. The final two rows are Platinum NTR and DSi-signed respectively. The encoder used NTR. The alternate SHA-1 pin permits normalization of the DSi signature.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `pokeemerald.gba` | 16,777,216 | `a9dec84dfe7f62ab2220bafaef7479da0929d066ece16a6885f6226db19085af` |
| `firered_us_rev0.gba` | 16,777,216 | `3d0c79f1627022e18765766f6cb5ea067f6b5bf7dca115552189ad65a5c3a8ac` |
| `Pokemon HeartGold.nds` | 134,217,728 | `2767e2cb80acc206074232c10a3b74a479e45a472f2ef9f84bbfc55e36ad962d` |
| `platinum.nds` | 134,217,728 | `67de86a1bc8e7eb6479dbbbd6e8f5edfc2fa160576a38e40e06d2180ed63b110` |
| `platinum_us_rev0.nds` | 134,217,728 | `ede62292aa7f7014ff27d42097e769753380531739889c29b968b67b80f80678` |

| HZMP1 bytes | EN | DE |
| --- | --- | --- |
| Emerald SourceCopy | 5331820 | 4430415 |
| FireRed SourceCopy | 631801 | 570172 |
| HeartGold SourceCopy | 177499 | 173869 |
| Platinum SourceCopy | 25265 | 24714 |
| target_copy_bytes | 16303929 | 16711382 |
| insert_bytes | 11084118 | 11643880 |
| action_bytes | 12534602 | 13295527 |
| payload_bytes | 9808236 | 10282331 |
| Stored patch bytes | 9809655 | 10283750 |

All four [literal audits](multirom-patcher.md#audit-patch-literals-in-a-development-checkout) returned `TargetInsert matches >= 16 bytes: 0 (longest reported: 0)`. This test covers individual inserts. Shorter matches and runs split across actions remain possible.

**16/16 reconstructions** matched the target bytes and hashes (EN and DE × NTR and DSi × Python CLI, hosted JS, offline JS and embedded kit). M20.7A used temporary candidate pins and Node v26.13.0. The kit embedded EN and read DE separately. **52/52 tamper checks** rejected 8 CLI and 32 Node one-bit donor changes at offset `0x10000` plus 12 Node header, manifest or payload mutations.

## Cold Continue and cross-language save compatibility

**10/10 legacy cold Continues** passed in libmGBA 0.10.2. Controller input generated fresh Johto saves on the five source versions below (EN for beta-3.2.0). Both targets restored control and preserved the 1,024-byte HZSV v3 record and all 131,072 battery bytes. RTC footers are outside that payload.

| Source | Target | Map, x, y | Counter | Party | Badges J/K/H/S | CRC32 | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| alpha-2.2.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| alpha-2.2.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.0.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.0.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.1 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.1.1 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.2.0 | beta-3.3.0-en | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |
| beta-3.2.0 | beta-3.3.0-de | 0x4b00, 5, 6 | 1 | 0 | 0/0/0/0 | 0xad541970 | PASS |

**3/3 EN ↔ DE round trips** used in-game saves. Controlled setup supplied nonzero badge masks and the evolution party. Both level-15 Chikorita evolved in German using Rare Candy.

| Fixture | EN → DE | DE → EN |
| --- | --- | --- |
| Johto | 0/0/0/0, counter 1 | 0/0/0/0, counter 2 |
| Kanto | 3/5/1/7, counter 1 | 3/5/1/7, counter 2 |
| Evolution | Chikorita → Lorblatt, Leafy → Leafy | Lorblatt and Leafy preserved |

**4/4 native P2 player-name checks** passed. The newer slot had valid checksums and eight unterminated name bytes. `CheckSaveSlot` excluded it before counter comparison. With a valid older generation, status 255 restored counter 1, one party member, 3/5/1/7 badges and HZSV SHA-256 `6a38154d27efda7dbcf016aecb8c513a4cb08300954d0fa941c3ae784c8eb741`. With only the damaged slot, status 2 suppressed Continue. Flash remained unchanged.

| Case | Status | Counter | Menu type | Field CRC | Flash unchanged |
| --- | --- | --- | --- | --- | --- |
| en-fallback | 255 | 1 | 1 | ce5c4a35 | True |
| en-single | 2 | 0 | 0 | No Continue | True |
| de-fallback | 255 | 1 | 1 | ce5c4a35 | True |
| de-single | 2 | 0 | 0 | No Continue | True |

The M20.7B slot suites covered 289 battery images per language (7 + 25 + 257). The recorded layout and music counts below are per language, counting 95 slot cases specifying a layout and 15 restored savedMusic values. The optional exhaustive sweep was outside this verification. [Back up the original before upgrading](save-compatibility.md#bring-an-older-horizon-save-forward).

## Title-Screen Career Options

**4/4 live checks** passed. In both languages, OPTION → SELECT on blank Flash applied Expert and Follower OFF to New Game with Exp. Share locked. With a Johto save, Continue applied Hard and Follower OFF. Existing Flash stayed unchanged until an in-game save. A second cold boot restored the chosen settings in all four cases.

## Recorded native checks

```json
{
  "game_source_sha": "51b080c33e3ae6c7f9bb4606e26860bc5c8615ab",
  "rom_sha256": "daa448c6a301cf84c5fee506a3b95e23594e154794209fd46f432fd6bdeacf53",
  "elf_sha256": "104a78d82671b8e19b59606731bdae590181f185a76917b91cfc7e92768f61f0",
  "libmgba_version": "0.10.2",
  "native_arm_tests": 272,
  "stack_probes": 48,
  "stack_top_offset_bytes": 32320,
  "maximum_stack_depth_bytes": 2884,
  "stack_guard_bytes": 1024,
  "minimum_stack_margin_bytes": 2196,
  "battery_images": 289,
  "map_layout_probes": 95,
  "saved_music_ids": 15,
  "music_tracks": 168,
  "music_loops": 2,
  "resolved_sample_peak": 6,
  "patch_sha256": "a65a1dd71822d7313d0f867245447a0ec8f392f9f54903fcd273d5e7f79330d4",
  "reconstructions": 16,
  "tamper_rejections": 52,
  "cold_continues": 10,
  "literal_minimum_bytes": 16,
  "literal_matches": 0,
  "iwram_static_limit": 28224,
  "three_way_build_match": true,
  "languages": {
    "en": {
      "rom_sha256": "daa448c6a301cf84c5fee506a3b95e23594e154794209fd46f432fd6bdeacf53",
      "elf_sha256": "104a78d82671b8e19b59606731bdae590181f185a76917b91cfc7e92768f61f0",
      "patch_sha256": "a65a1dd71822d7313d0f867245447a0ec8f392f9f54903fcd273d5e7f79330d4",
      "iwram_used_bytes": 27240
    },
    "de": {
      "rom_sha256": "40a07e91d8b2eddb88cd25af4284e3d292910a7f878b3950fd2865252b311dc8",
      "elf_sha256": "ca8be4e2fe8e1df488c31d78a9b73e00cd12d2f8fe2b5fa191c4b4f6a4356370",
      "patch_sha256": "11cbd328f90eafd3dc0b843ef3157c2d4d1739cc510294fb4a98987ea728fffd",
      "iwram_used_bytes": 27240
    }
  },
  "language_swaps": 3,
  "player_checks": 4,
  "title_options_checks": 4
}
```

## Verification fingerprints

The Local A maps and receipts appear above. These digests identify the other maps, build logs, private test fixtures and M20.7A verification records. The reports contain per-case results and the hashes of intermediate logs. Only their fingerprints are public.

| Record | SHA-256 |
| --- | --- |
| en_local_a build log | `d0cf9cab0b4a31e1ae4e2417d01d172ecc0669584cfb495ccc5d6e5706ed8c87` |
| en_local_b linker map | `a892446f26abe29d9dd57d9136155ccd0d03e55152024f525f0751e985fd864b` |
| en_local_b build log | `1eb1d96351a375dfecb3918fb2c42e86c05a66484199e6d8d788d87d98b66115` |
| en_docker linker map | `89abf2744ea0d3ee8784f200751e7e2a91417558074b2c6bffad55e6ac7ec603` |
| en_docker build log | `182b7b0ebacd086b5d14392084ea3c6d4e50e367eb23896fcea7f561590c7ac8` |
| de_local_a build log | `b2d77743cf7d096f2efaace990b511db77629bb42ab648dae0b3ab58b790aa79` |
| de_local_b linker map | `0284102f77d3115affd3dd55dda06dc1a397bfb1fd8b9f710cce67f8bc5d9362` |
| de_local_b build log | `513e7e600e652ae3c507474beec61f95d6447eb43c9a3fe1a10f3702e2d1f190` |
| de_docker linker map | `d255dd7c841c707e43fa631bcb2ab8d0c51733ea5aa8fd92a9ad3370ceb238c9` |
| de_docker build log | `5cd1495baaa8b50803ee72e53be14a103580c79b4ab6c8a5412f71814d53235d` |
| `alpha-2.2.0.sav` | `9b7e6469010dff6aa6dd4ba7ab9a9c37067dbae2cb0077e30107ea90dadbede6` |
| `beta-3.0.0.sav` | `87404de3e0bfe0f6c75579c1728b9805881580a57e9421b08ac54079661bb70c` |
| `beta-3.1.0.sav` | `5010ff4f92acfe33c66c9f1d2d772a6f22eeac8a6b9e28fd2529c3c34e9170dd` |
| `beta-3.1.1.sav` | `567b4eab7017ffc38c99646753bfafff9627996762ea0418af70a2b8d07ab6e2` |
| `beta-3.2.0.sav` | `10c7e62a90a88dfc5936297e9a50e32a18f9fb8d60750841dde32eaf145b2318` |
| `de-fallback.sav` | `390605c0038771366c3e838926b598d36df3d006f115990d8f2946308a84edbe` |
| `de-single.sav` | `5d99833e93220665b205c3958716403ea3fff6c1f4d4b5ce86ea112809a2f5a4` |
| `en-fallback.sav` | `390605c0038771366c3e838926b598d36df3d006f115990d8f2946308a84edbe` |
| `en-single.sav` | `5d99833e93220665b205c3958716403ea3fff6c1f4d4b5ce86ea112809a2f5a4` |
| `checkpoint-en.json` | `80da8efba1167a9f4c31352e120f99420ed6d6b1cfcbe7e47303d49c9dfcfe2a` |
| `m20_7a_report.json` | `dd41a7cf9931695dff05dd0ce12d46b1b6adee3aa2ca5ffe60e7a7ff93838a84` |
