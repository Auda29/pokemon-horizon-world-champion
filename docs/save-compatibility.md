# Save compatibility

## Battery save format

Horizon uses **FLASH1M**, a 1-Mbit battery save with **131,072 bytes (128 KiB)** of raw flash. Save using the in-game **START → SAVE** command, then close the emulator or let the flashcart flush the save to storage. Keep the battery file with the same basename as the playable ROM, or import it using the emulator's save-file controls.

The game alternates between two Flash save slots. Each generation carries native sector checksums and a **1,024-byte HZSV v3** record with its own CRC32. HZSV holds the shared career state, including regional badges, qualifications, and field-action ownership. If the newest generation fails the native checksum or the HZSV CRC32, Continue can recover the older valid generation. That recovery restores progress as it stood at the earlier save, so keep an external backup as well. Both corruption paths were tested with a cold restart. [Gold-Master save verification](gba-m5-9-gold-master-evidence.md#2-live-gold-master-stress-and-unaudited-visual-dimensions)

## Bring an older Horizon save forward

**v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0, alpha-1.4.0, alpha-1.5.0, alpha-2.0.0, alpha-2.1.0 and alpha-2.2.0 → beta-3.0.0** all support cold Continue. The [M16.8 gate](gba-m16-parity-evidence.md#m168-verification-matrix) passed 35/35 historical cold loads across the first seven releases through alpha-1.5.0, covering each region and Goldenrod. The [release verification](gba-beta-3-0-0-release-evidence.md) covers both a fresh save on the reconstructed Public Beta ROM and a cold Continue from alpha-2.2.0. SaveBlock sizes are unchanged. For lost fossils on older saves, see the [Route 114 recovery steps](player-guide.md#completing-the-pokédex).

HZSV v3 retains 1,216 item flags and 61 zero-reserved bytes. The [493/493 National and 211/211 Hoenn goals](player-guide.md#completing-the-pokédex) include all nine Mythicals. Existing progress and encounter choices carry forward.

<details>
<summary>Johto encounter on an older save (spoilers)</summary>

A Silver Wing already earned still opens Lugia’s chamber. If you lack it, win the Indigo League and finish Goldenrod Radio Tower before returning to the sage.

</details>

M14 keeps existing trainer victories and assigns 163 new Johto opponents to HZSV slots 512–674. M15 uses 152 previously reserved bytes in HZSV v3 for virtual item flags `0x1000–0x14BF`. SaveBlock1 stays at 14,144 bytes. If a new item ball occupies your tile, step off it to reveal the ball. A previously collected item stays collected when its replacement reuses the same flag. All four Itemfinder handoffs check the shared receipt (`0x10FF`), Bag and PC before issuing one.

Historically, v1.1.0 accepted v1.0.0 battery saves. Cold Continue was verified with five
v1.0.0 saves across Kanto, Johto, Hoenn, Sinnoh and World Stadium, including
the saved party, regional badges and story flags. [v1.1.0 gameplay sign-off](gba-m8-6-cohesion-signoff-evidence.md)

The Gold Master carried **all 67 historical Horizon FLASH1M fixtures from `m2a` through `m4.4`** forward through Continue. The tested M4→M5 migration also relocates saves when updated map geometry or actor placements make the old position unsafe. For example, a former harbor-attendant tile or a tile that became solid can resume on a safe nearby tile while conserving the career record.

1. Save through START → SAVE. Close the emulator to flush writes and back up the original.
2. For the latest safety checks, open the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves) even if you patched offline. Choose the backup and compare your trainer’s home and current region, badge totals and qualifications. If you see a warning about different save slots or an unsupported music ID, read the [recovery advice](#save-inspector-and-troubleshooting) before proceeding.
3. Choose **Download renamed .sav**. The download contains exactly the same bytes, including any RTC footer.
4. Copy the battery save to the new ROM's save location and give the copy the new ROM's basename. For `pokemon-horizon-world-champion-beta-3.0.0.gba`, use `pokemon-horizon-world-champion-beta-3.0.0.sav` if your emulator uses the `.sav` extension.
5. Start the new ROM, select **Continue**, and check your trainer, badges, and party. Save again in-game after confirming the state. Keep the original backup if you need to return to the older build.

The [beta-3.0.0 offline download](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.0.0/horizon-patcher.html) has an older inspector. Its report can reveal a late-game opponent and lacks the newer safety checks. The Web Patcher and the updated standalone template on the development branch check saves locally without uploading them.

Save states preserve emulator memory and are tied to the ROM and emulator that created them. For migration, use the battery file from the in-game Save menu. A retail Pokémon Emerald save does not carry a Horizon career.

[M5 legacy verification](gba-m5-world-evidence.md) · [M5.9 verification totals](gba-m5-9-gold-master-evidence.md#4-gold-master-reproducible-builds-budgets-and-verification-matrix)

## HZSV v3 allocation

The Public Beta reads existing saves through alpha-2.2.0 without migration. SaveBlock1 remains 14,144 bytes with 1,728 bytes free. The 1,024-byte version 3 record still uses little-endian fields and a CRC32 over bytes 0–7 and 12–1023. Offsets below are relative to the start of HZSV.

| Bytes | Meaning |
| --- | --- |
| 406, bits 0–1 | Difficulty for M18.3. Normal = 0, Story = 1, Hard = 2, Expert = 3. |
| 406, bit 2 | Hide follower for M18.3. Visible = 0, hidden = 1. |
| 406, bits 3–7 | Must be zero. |
| 479–482 | M18.6 Mythical flags, one little-endian 32-bit word. Bit 0 is the low bit of byte 479. |
| 17, 113, 209, 305, 277–303, 407, 483–511 | All 61 unallocated bytes must be zero. |

Older saves supply zeros for all five newly assigned bytes, so they start on Normal with a visible follower and no Mythical flags. **Keep a backup before upgrading.** Older builds reject saves with nonzero values in these five bytes and may load an earlier slot.

### M18.6 Mythical quest ledger

<details>
<summary>Quest flags and locations (spoilers)</summary>

M5 uses the existing 32-bit word at bytes 479–482. Saves from v1.0.0 through alpha-2.2.0 start with all bits clear. The 1,024-byte record and the 61 zero-only bytes are unchanged.

| Bit | Meaning |
| --- | --- |
| 0–3 | Caught Mew, Celebi, Jirachi, Deoxys, respectively |
| 4 | Received the Manaphy Egg |
| 5–7 | Caught Darkrai, Shaymin, Arceus, respectively |
| 8–11 | Unlocked Mew, Celebi, Jirachi, Deoxys, respectively |
| 12–14 | Unlocked Darkrai, Shaymin, Arceus, respectively |
| 15–31 | Unassigned |

A full party leaves bit 4 clear. Phione uses its ordinary Pokédex entry, completing the nine additions needed for 493/493. A KO, escape or Teleport leaves the catch bit clear. The Cinnabar research room occupies slot `0x4F05`. Newmoon Island, Flower Paradise and the Hall of Origin occupy new map slots `0x543B`–`0x543D`. Existing map and layout numbers stay in place. Keep your backup if you plan to return to alpha-2.2.0 or an older release.

</details>

Before choosing a slot, beta-3.0.0 checks that the current map and layout exist and the party has at most six members. A bad native field permits fallback to the older valid slot. An intact newer unsupported HZSV version still blocks Continue.

Development builds after beta-3.0.0 and both current inspectors also check that the layout belongs to the saved map. They accept scripted variants such as high tide and the two earlier Sandgem Center floors. They read `SaveBlock1.pos` as signed coordinates and check `0 ≤ x < width` and `0 ≤ y < height` against the selected layout. The only exceptions are known landing tiles on the former Pallet pier and inside the old Pallet house. For those legacy positions, Continue moves the player to a safe tile in memory before loading the saved map view.

Continue, dynamic, last-heal and escape destinations must refer to a live map with an in-bounds landing tile. For indexed warps the game uses the event's coordinates. Seven dormant Hoenn events point outside their maps and cannot serve as saved destinations. Unused fields and specific older records with a known repair path remain supported.

After selecting a slot, the development build validates the restored `savedMusic` value before playback. It accepts background music, the default map cue, silence and the Route 118 selector. An invalid override falls back to the map cue in memory. These repairs leave the battery file and HZSV v3 format unchanged.

## Save inspector and troubleshooting

The inspector needs no ROM. It checks both rotating 14-sector generations and their counters, including rollover. The 1,024-byte HZSV v3 block has a separate CRC32. Regional badge totals, the three qualifications and World Championship titles come from that record. The saved map determines the current region. A valid HZSV checksum alone cannot verify the Continue location. The inspector checks the map, layout, player position bounds, warp destinations and party size separately. It cannot verify every tile or story event.

- **Different save slots** — The published beta can accept a newer slot that fails the stricter development checks. Renaming a file preserves both slots and cannot force Continue to load the older one. Keep the original untouched. If the game resumes unexpected progress, quit without saving and use a known-good backup.
- **Unsupported saved music ID** — If both builds select the same slot but beta-3.0.0 cannot use its saved music ID as background music, the inspector sets `musicWarning`. The report flags the ID as an error and says that Continue is unverified. A renamed download preserves every byte, including the music ID. Keep the original and use a known-good backup for the beta.
- **No Continue** — Check that the emulator is loading the correct file. Some emulators use a dedicated save folder. Remove browser-added suffixes such as ` (1)` or a second extension. Import the file through the emulator if needed.
- **Invalid or corrupt** — Use a backup or export a raw battery save. Supported lengths are 131,072 and 131,088 bytes. A damaged newer slot can leave an earlier valid save available. Verify the counter and progress before saving again.
- **Non-Horizon Emerald or unsupported HZSV** — Renaming cannot convert the file. The inspector only offers a download for a valid Horizon v3 career.
- **Need help after moving regions?** The [player guide](player-guide.md) lists the D022 badge requirements, Legendary encounters and their retry rules.

## Emulator and flashcart settings

- **mGBA.** Use automatic save-type detection and RTC. Some mGBA battery files include an additional 16-byte RTC footer. Keep it when staying in mGBA and retain an unmodified backup before exporting the 128 KiB raw Flash payload for another device. [mGBA RTC save format](https://github.com/mgba-emu/mgba/issues/2431)
- **Other emulators and flashcarts.** Set the save type to Flash 128 KiB (1 Mbit) when manual configuration is required. Enable an RTC override or use an RTC-capable cart for clock-based lighting and events. Follow the device's save-flush procedure before removing media.

[Player guide](player-guide.md) · [Release build and patching](build-and-release.md)
