# Save compatibility

## Battery save format

Horizon uses **FLASH1M**, a 1-Mbit battery save with **131,072 bytes (128 KiB)** of raw flash. Save using the in-game **START → SAVE** command, then close the emulator or let the flashcart flush the save to storage. Keep the battery file with the same basename as the playable ROM, or import it using the emulator's save-file controls.

The game alternates between two Flash save slots. Each generation carries native sector checksums and a **1,024-byte HZSV v3** record with its own CRC32. HZSV holds the shared career state, including regional badges, qualifications, and field-action ownership. If the newest generation fails the native checksum or the HZSV CRC32, Continue can recover the older valid generation. That recovery restores progress as it stood at the earlier save, so keep an external backup as well. Both corruption paths were tested with a cold restart. If either inspector warns that a newer slot was discarded, compare the selected older progress with your backup before saving. Downloading a copy preserves both slots and any RTC footer. [Gold-Master save verification (spoilers)](gba-m5-9-gold-master-evidence.md#2-live-gold-master-stress-and-unaudited-visual-dimensions)

## Bring an older Horizon save forward

**v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0, alpha-1.4.0, alpha-1.5.0, alpha-2.0.0, alpha-2.1.0, alpha-2.2.0, beta-3.0.0, beta-3.1.0, beta-3.1.1, beta-3.2.0, beta-3.3.0, beta-3.4.0, beta-3.4.1, beta-3.4.2 and beta-3.5.0 → beta-3.6.0** (both English and German ROMs) all support cold Continue. Battery `.sav` files are also 100% bidirectionally interchangeable between the English and German `beta-3.6.0` ROMs. Pokémon without nicknames take their new species name in the active ROM’s language on evolution. Language swaps preserve custom nicknames, but evolution replaces an exact match for the other language’s species name (like “Endivie” for an English Chikorita) with the evolved species name in the active ROM’s language. The [historical compatibility checks (spoilers)](gba-m16-parity-evidence.md#m168-verification-matrix) passed 35/35 historical cold loads across the first seven releases through alpha-1.5.0, covering each region and Goldenrod. The [release verification (spoilers)](gba-beta-3-6-0-release-evidence.md) covers cold Continues from beta-3.5.0, beta-3.4.2, beta-3.4.1, beta-3.4.0, beta-3.3.0, beta-3.2.0, beta-3.1.1, beta-3.1.0, beta-3.0.0 and alpha-2.2.0 on both English and German ROMs plus bidirectional EN↔DE swaps. SaveBlock sizes are unchanged. For lost fossils on older saves, see the [Route 114 recovery steps](player-guide.md#completing-the-pokédex).

The new ROMs passed 20/20 legacy cold Continues from ten releases through beta-3.5.0. Across 12/12 advanced multi-region cold Continues, both languages restored all 32 badges, four piers and the championship bracket. Six loads recovered the earlier generation after a damaged party sector invalidated the newer one. Each load completed the Johto → Kanto → Hoenn → Sinnoh → Johto ferry circuit, for 48/48 live ferry departures including 24 after recovery. Check your party and title count before saving again.

Existing Running Shoes carry over. Continue can restore missing shoes on an older save with a home starter, a completed home prologue or at least one badge. New careers record the pending handoff in a native game variable outside HZSV. Saving and reloading before visiting Mom in Pallet Town or the Guide Gent in Cherrygrove City leaves the handoff available.

HZSV v3 retains 1,216 item flags and 61 zero-reserved bytes. The [493/493 National and 211/211 Hoenn goals](player-guide.md#completing-the-pokédex) include all nine Mythicals. Existing progress and encounter choices carry forward.

<details>
<summary>Johto encounter on an older save (spoilers)</summary>

A Silver Wing already earned still opens Lugia’s chamber. If you lack it, win the Indigo League and finish Goldenrod Radio Tower before returning to the sage.

</details>

The game retains existing trainer victories and assigns 163 additional Johto opponents to HZSV slots 512–674. It uses 152 previously reserved bytes in HZSV v3 for virtual item flags `0x1000–0x14BF`. SaveBlock1 stays at 14,144 bytes. If a new item ball occupies your tile, step off it to reveal the ball. A previously collected item stays collected when its replacement reuses the same flag. All four Itemfinder handoffs check the shared receipt (`0x10FF`), Bag and PC before issuing one.

Historically, v1.1.0 accepted v1.0.0 battery saves. Cold Continue was verified with five
v1.0.0 saves across Kanto, Johto, Hoenn, Sinnoh and World Stadium, including
the saved party, regional badges and story flags. [v1.1.0 gameplay sign-off](gba-m8-6-cohesion-signoff-evidence.md)

The Gold Master carried **all 67 historical Horizon FLASH1M fixtures from `m2a` through `m4.4`** forward through Continue. The tested M4→M5 migration also relocates saves when updated map geometry or actor placements make the old position unsafe. For example, a former harbor-attendant tile or a tile that became solid can resume on a safe nearby tile while conserving the career record.

1. Save through START → SAVE. Close the emulator to flush writes and back up the original.
2. Open the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves) or use the offline inspector. Choose the backup and compare your trainer’s home and current region, badge totals and qualifications. If you see a warning about a recovered slot or a music repair, read the [recovery advice](#save-inspector-and-troubleshooting) before proceeding.
3. Choose **Download renamed .sav**. The download contains exactly the same bytes, including any RTC footer.
4. Copy the battery save to the new ROM's save location and give the copy the new ROM's basename. For `pokemon-horizon-world-champion-beta-3.6.0-en.gba`, use `pokemon-horizon-world-champion-beta-3.6.0-en.sav` (or `pokemon-horizon-world-champion-beta-3.6.0-de.sav` for the German ROM) if your emulator uses the `.sav` extension.
5. Start the new ROM, select **Continue**, and check your trainer, badges, and party. Save again in-game after confirming the state. Keep the original backup if you need to return to the older build.

The [beta-3.6.0 offline download](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.6.0/horizon-patcher.html) uses the same inspector as the website. Both check your save locally on your device.

Save states preserve emulator memory and are tied to the ROM and emulator that created them. For migration, use the battery file from the in-game Save menu. A retail Pokémon Emerald save does not carry a Horizon career.

[M5 legacy verification](gba-m5-world-evidence.md) · [M5.9 verification totals](gba-m5-9-gold-master-evidence.md#4-gold-master-reproducible-builds-budgets-and-verification-matrix)

## HZSV v3 allocation

The Public Beta reads existing saves through alpha-2.2.0 without migration. SaveBlock1 remains 14,144 bytes with 1,728 bytes free. The 1,024-byte version 3 record still uses little-endian fields and a CRC32 over bytes 0–7 and 12–1023. Offsets below are relative to the start of HZSV.

| Bytes | Meaning |
| --- | --- |
| 406, bits 0–1 | Difficulty. Normal = 0, Story = 1, Hard = 2, Expert = 3. |
| 406, bit 2 | Follower visibility. Visible = 0, hidden = 1. |
| 406, bits 3–7 | Must be zero. |
| 479–482 | Mythical flags, one little-endian 32-bit word. Bit 0 is the low bit of byte 479. |
| 17, 113, 209, 305, 277–303, 407, 483–511 | All 61 unallocated bytes must be zero. |

Older saves supply zeros for all five newly assigned bytes, so they start on Normal with a visible follower and no Mythical flags. **Keep a backup before upgrading.** Older builds reject saves with nonzero values in these five bytes and may load an earlier slot.

### Mythical quest ledger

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
| 15 | Won the Dragon’s Den tag battle and unlocked repeatable Indigo Plateau rematches |
| 16 | Defeated Giovanni during Celebi’s time travel |
| 17 | Received one creation Pokémon on the Mystri Stage |
| 18 | Received Spiky-eared Pichu |
| 19 | Won the Fight Area tag battle and unlocked Barry’s Survival Area rematches |
| 20 | Completed the Team Galactic epilogue at Stark Mountain |
| 21–31 | Unassigned |

Bits 15–18 start clear on saves through beta-3.4.2. Bits 19–20 start clear on saves through beta-3.5.0. You can play the new ending even if you returned the Magma Stone or caught Heatran. Your catch stays recorded. Only successful delivery to the party or a PC Box sets a gift bit. With both full, you can retry. Save before upgrading and keep the original file for use with earlier versions.

The Sinjoh Ruins exterior (`0x4E5A`) and Mystri Stage (`0x4E5B`) passed 4/4 cold language swaps, one per map in each direction. Both ROMs restored all four bits (`0x78000`), the exact tile and party without changing Flash. The hosted and offline inspectors passed 8/8 checks on those saves and 72/72 overall.

Five Sinnoh saves per language passed 10/10 same-language and 10/10 opposite-language cold Continues. All 20 restored the party, local characters and follower. Both inspectors matched all 20 counters and CRCs.

A full party leaves bit 4 clear. Phione uses its ordinary Pokédex entry, completing the nine additions needed for 493/493. A KO, escape or Teleport leaves the catch bit clear. The Cinnabar research room occupies slot `0x4F05`. Newmoon Island, Flower Paradise and the Hall of Origin occupy new map slots `0x543B`–`0x543D`. Existing map and layout numbers stay in place. Keep your backup if you plan to return to alpha-2.2.0 or an older release.

</details>

Before choosing a slot, beta-3.6.0 checks that the current map and layout exist and the party has at most six members. The game and both inspectors reject an empty or unterminated player name, control codes within the name and invalid gender values. If neither slot passes, use another backup. A bad native field permits fallback to the older valid slot. An intact newer unsupported HZSV version still blocks Continue.

The game and both beta-3.6.0 inspectors also check that the layout belongs to the saved map. They accept scripted variants such as high tide and the two earlier Sandgem Center floors. They read `SaveBlock1.pos` as signed coordinates and check `0 ≤ x < width` and `0 ≤ y < height` against the selected layout. The only exceptions are known landing tiles on the former Pallet pier and inside the old Pallet house. For those legacy positions, Continue moves the player to a safe tile in memory before loading the saved map view.

Continue, dynamic, last-heal and escape destinations must refer to a live map with an in-bounds landing tile. For indexed warps the game uses the event's coordinates. Seven dormant Hoenn events point outside their maps and cannot serve as saved destinations. Unused fields and specific older records with a known repair path remain supported.

After selecting a slot, beta-3.6.0 validates the restored `savedMusic` value before playback. It accepts background music, the default map cue, silence and the Route 118 selector. An invalid override falls back to the map cue in memory. These repairs leave the battery file and HZSV v3 format unchanged.

## Save inspector and troubleshooting

The inspector needs no ROM. Check the displayed filename and byte count before comparing saves. It checks both rotating 14-sector generations and their counters, including rollover. The 1,024-byte HZSV v3 block has a separate CRC32. Regional badge totals, the three qualifications and World Championship titles come from that record. The saved map determines the current region. A valid HZSV checksum alone cannot verify the Continue location. The inspector checks the map, layout, player position bounds, warp destinations and party size separately. It cannot verify every tile or story event.

- **Older valid save** — An amber warning identifies a damaged newer generation and the older counter selected for Continue. It flags uncertain order if the sector counters disagree. Compare the reported progress with your backup before saving in-game. Keep the original file for rollback.
- **Saved music repair** — Continue keeps the chosen generation and replaces an invalid music override with the map theme in memory. The downloaded copy retains every byte.
- **No Continue** — Check that the emulator is loading the correct file. Some emulators use a dedicated save folder. Remove browser-added suffixes such as ` (1)` or a second extension. Import the file through the emulator if needed.
- **Invalid or corrupt** — Use a backup or export a raw battery save. Supported lengths are 131,072 and 131,088 bytes. A damaged newer slot can leave an earlier valid save available. Verify the counter and progress before saving again.
- **Non-Horizon Emerald or unsupported HZSV** — Renaming cannot convert the file. The inspector only offers a download for a valid Horizon v3 career.
- **Need help after moving regions?** The [player guide](player-guide.md) lists the field action badge requirements, Legendary encounters and their retry rules.

## Emulator and flashcart settings

- **mGBA.** Use automatic save-type detection and RTC. Some mGBA battery files include an additional 16-byte RTC footer. Keep it when staying in mGBA and retain an unmodified backup before exporting the 128 KiB raw Flash payload for another device. [mGBA RTC save format](https://github.com/mgba-emu/mgba/issues/2431)
- **Other emulators and flashcarts.** Set the save type to Flash 128 KiB (1 Mbit) when manual configuration is required. Enable an RTC override or use an RTC-capable cart for clock-based lighting and events. Follow the device's save-flush procedure before removing media.

[Player guide](player-guide.md) · [Release build and patching](build-and-release.md)
