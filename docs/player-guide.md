# Player guide

Choose Johto or Kanto, then visit the other regions with your original team. The **beta-3.6.0 Public Beta** spans 1,360 maps and 32 Gyms in both **English and German** (with 100% shared `.sav` files built from the same four US Rev 0 cartridges). Bring your [in-game save](save-compatibility.md) from any release since v1.0.0.

Select your four unzipped US Rev 0 dumps of Emerald, FireRed, HeartGold and Platinum.

- In the [Web Patcher](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html),
  select English or German ROM, choose **Build my GBA game**, then **Download verified .gba** (32 MiB).
- In the [beta-3.6.0 offline download](https://github.com/Auda29/pokemon-horizon-world-champion/releases/download/beta-3.6.0/horizon-patcher.html),
  the English patch is included. For the German ROM, also download [pokemon-horizon-world-champion-beta-3.6.0-de.hzmp](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp),
  open **Use a separate patch → Choose patch**, leave **Custom HZMP** unchecked, then choose **Build my GBA game** and **Download verified .gba**.

[File requirements and troubleshooting](multirom-patcher.md)

### Known limitations

- **Four exact US Rev 0 dumps required.** European or German retail dumps are not supported for either language.
- **Offline standalone embeds English.** Building the German ROM offline requires also selecting the separate [DE `.hzmp` patch](patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp).
- **Mobile browser memory.** Mobile browsers read files one at a time to save RAM; a desktop browser is recommended for fastest patching.
- **Backups, scope & open checks.** Back up your `.sav` before upgrading. Optional side minigames such as Pokéathlon and Sinnoh Underground are postponed ([regional system inventory](regional-systems.md)). A full continuous human four-region playthrough, real GBA hardware testing and a subjective 168-track listening pass remain open external checks ([beta-3.6.0 verification report (gameplay spoilers)](gba-beta-3-6-0-release-evidence.md)).

Press A, B, START or SELECT during the opening flight to skip to the title screen. Wait there to watch it again.

## Emulator settings

Open the `.gba` in standalone mGBA (tested) and choose **New Game** for a fresh start. You can also import the file into Delta on iOS or use RetroArch with the mGBA core.

In mGBA, let the emulator detect the save hardware and use the host's local clock for day and night. VBA-M is another option with GBA RTC and Flash size overrides. If your emulator or flashcart needs manual settings, choose **Flash 128 KiB (1 Mbit)** and enable RTC. Use the in-game Save command for portable progress.

Save through START → SAVE in v1.0.0, v1.1.0, alpha-1.1.0, alpha-1.2.0, alpha-1.3.0, alpha-1.4.0, alpha-1.5.0, alpha-2.0.0, alpha-2.1.0, alpha-2.2.0, beta-3.0.0, beta-3.1.0, beta-3.1.1, beta-3.2.0, beta-3.3.0, beta-3.4.0, beta-3.4.1, beta-3.4.2 or beta-3.5.0. Close the emulator and back up your .sav or .srm.

Use the [Web Patcher’s save inspector](https://auda29.github.io/pokemon-horizon-world-champion/patcher.html#saves)
or the offline inspector. It checks your 128 KiB save locally and accepts an optional 16-byte RTC footer.
Download the unchanged copy as `pokemon-horizon-world-champion-beta-3.6.0-en.sav` (or match your German ROM’s filename).
Keep your backup separate. If the inspector warns about a damaged newer slot,
compare the older progress with your backup before saving in-game. The download preserves both slots.

Switching languages keeps your nicknames. If a nickname exactly matches the species name in the other language, evolution replaces it with the evolved species name in the active language.

- **[mGBA](https://mgba.io/)** · Open the game with File → Load ROM. For `Horizon.gba`, put `Horizon.sav` in the configured save folder, usually beside the ROM.
- **[Delta](https://faq.deltaemulator.com/)** · Import the game with +, long-press it and choose **Manage Save File → Import Save File**. Select the `.sav` copy.
- **[RetroArch](https://www.retroarch.com/)** · Use the mGBA core. Check **Settings → Directory → Save Files**. If the emulator creates `Horizon.srm`, rename the copy to match and place it in that folder with the game closed.

Choose **Continue** and confirm your party and badges before saving again.

## Choose a home region

Choose **New Game** at the animated Horizon title screen to meet Professor Oak
and Pikachu. Oak asks you to choose Johto or Kanto after naming your trainer.
Both starts lead to the same four-region career.

Hold **R** when Oak introduces Pikachu for the **Short Intro** (Kurzfassung). Your home lab also offers a shorter introduction before you choose a partner.

Inspect the Poké Balls on the lab table to see each Pokémon and hear its cry. Choose **No** to inspect another or **Yes** to take it. At Lake Verity, you can also preview your choice before confirming.

- **Johto.** Start upstairs in New Bark Town. Visit Professor Elm to choose Chikorita, Cyndaquil, or Totodile and begin the Mystery Egg errand. Ask the aide on the left for five Poké Balls and three Potions. Follow Route 29 west to Cherrygrove City and talk to the Guide Gent outside for your Running Shoes. Mr. Pokémon offers a rest before the return trip. Falkner in Violet City is your first Gym challenge.
- **Kanto.** Start upstairs in the third house in Pallet Town. Visit Professor Oak to choose Bulbasaur, Charmander, or Squirtle and get your Pokédex. Oak’s aide offers five Poké Balls. Go home to Mom for your Running Shoes. Brock in Pewter City is your first Gym challenge.

Hold **B** while moving to run. If your Bag was full, make room and return to the lab for any missing supplies. In Hoenn, ask Birch for the five Poké Balls if you missed them.

Your home starter joins at Lv. 5. In another region, your starter joins 20 levels below your base career target, with a minimum of Lv. 5 and a maximum of Lv. 30. Changing difficulty leaves that level alone. With six party members, check the message for a transfer to the PC.

## Regional music

The native GBA soundtrack covers all **636 maps in Johto and Sinnoh** with **168 authentic regional tracks**. Johto has 63 tracks across 219 maps and Sinnoh has 105 across 417. Stay in Jubilife City past dusk to hear the night arrangement. Sinnoh Gym Leaders have their own battle theme. Sandgem and Pastoria use Platinum’s daytime music. In occupied towns the music changes with the story. Surfing, cycling, trainer encounters and successful catches also follow the region.

- **Johto** · Step outside in New Bark Town, visit Goldenrod and Ecruteak, then challenge a Gym Leader. Listen for Team Rocket’s battle theme.
- **Sinnoh** · Hear Twinleaf, Jubilife, Hearthome and Snowpoint, then climb Mt. Coronet. Listen for Team Galactic’s battle theme.

<details>
<summary>Late-game music cues (spoilers)</summary>

Listen for Lance, Red, Ho-Oh and Lugia in Johto. In Sinnoh, climb to Spear Pillar
and listen for Cyrus, Cynthia and Dialga or Palkia. In the Hall of Origin, the music
changes when you face Arceus. Giratina and the
Distortion World each have a separate theme.

</details>

## Career options

For **Title-Screen Career Options**, open **OPTION → SELECT** before New Game or Continue. Set your difficulty and follower, then save in-game to keep the changes.

During play, open **START → OPTION** and press
**SELECT** for Career. Use Up and Down to pick a row and Left and Right to
change it. Press SELECT again for system settings. Choose DONE or press B to leave. Changes
take effect immediately. Save in-game to keep them.

- **Difficulty** changes the target level (T) used for trainer battles and battle experience. Regional Poké Marts and Day Care always use the base career T. Story lowers T by 3 with a minimum of 5. Normal uses the base target. Hard adds 4 and Expert adds 8. Expert opponents also choose moves more carefully. Stadium teams range from 77–87, 80–90, 84–94 and 88–98 respectively.
- **Exp. Share All** shows LOCKED until you obtain the item. Switching it here or using it in the Bag changes the same setting.
- **Follower** hides or shows your lead Pokémon. When you switch it back on, take a step in an open area to see it follow you.

Saves through alpha-2.2.0 start on Normal with the follower on. Your Exp. Share setting
carries over. At zero seals the Stadium journal shows **A → SELECT**. Flip the Trainer Card with **A**, then press **SELECT** for **Seals & Guide**.
The redesigned icons mark the **Red Seal**, **Emerald Seal** and **Platinum Seal**.
Each row explains a qualification. The key distinguishes League ribbons from
world titles and explains T. Press **SELECT** again to return.

Press **START** on the **World Map** (Weltkarte) to open the **Adventure Journal** (Abenteuer-Journal). Select a region to see your progress and next step. Press START again to return.

## Travel and maps

After earning **four total badges**, speak to your home professor to register your Travel Pass. The ports recognize it automatically, so you won’t see a new item in your Bag. Ferries run from Olivine Harbor in Johto, Vermilion Harbor in Kanto, Slateport Harbor in Hoenn, and Canalave Harbor in Sinnoh. Your first crossing takes you into the destination's opening story. Talk to the harbor attendant once you reach the harbor so later ferries can drop you there. A guest-house host can help you return to a region you have already reached while a local route is still closed.

The **Magnet Train** links Goldenrod and Saffron in both directions. After repairing Kanto's Power Plant, bring Copycat a Poké Doll from the Celadon Department Store to get the separate **Train Pass**.

Open **START → WORLD MAP** at any point in the career. Press **SELECT** on the PokéNav Region Map or Fly map to switch to the world overview. The overview can open any of the four regional maps. To Fly, choose an unlocked landing in your current region after obtaining Fly and the local badge. Use the train or a ferry to change regions. The Trainer Card tracks all 32 badges and shows regional totals and career progress on the back.

## Four-region walkthrough

<details>
<summary>Show story events and bosses by region (spoilers)</summary>

- **Johto.** Take the egg back to Elm. Follow Violet, Azalea and Goldenrod to Ecruteak. Wake the Beasts in Burned Tower, cross to Cianwood for Amphy’s medicine, then finish the Lake of Rage, Mahogany HQ and Goldenrod Radio Tower. Pass Clair’s trial in Dragon’s Den. Head east via Tohjo Falls to Victory Road and the shared Indigo League.
- **Kanto.** Go north through Viridian Forest to Brock. Cross Mt. Moon to Cerulean and visit the Cape. Follow the Gym circuit through Vermilion, Celadon, Fuchsia and Saffron. Recover the Machine Part, restore power and check the Lavender radio service. Finish Cinnabar and Viridian. With both sets of eight badges and an Indigo win, take Route 28 and climb Mt. Silver to face Red.
- **Hoenn.** Meet Birch as a visiting trainer. From Rustboro, cross to Dewford and Slateport. Continue through Mauville and Lavaridge, return to Norman in Petalburg, then head through Fortree to the coast. Follow Magma and Aqua, use Dive to reach the Seafloor Cavern, resolve the Sootopolis crisis and challenge Wallace at Ever Grande.
- **Sinnoh.** Start at Twinleaf and Lake Verity. Visit Rowan, then head through Jubilife to Oreburgh. Free the Valley Windworks, reach Eterna and follow Galactic through the lakes and Veilstone HQ. Climb Mt. Coronet to Spear Pillar. Follow Cynthia through the Distortion World, report to Rowan in Sandgem and finish Sunyshore and the League. After Cynthia, explore Route 224 and sail from Snowpoint to the Battle Zone and Routes 225–230.

Five outdoor Fly stops reward exploration. In Johto, reach Mt. Silver through the 16-badge gate. In Sinnoh, visit the Fight, Survival and Resort Areas and the north side of the Pokémon League. The southern entrance alone leaves the northern stop locked.

</details>

## Field actions

Use Flash to light dark caves and Defog to clear Sinnoh fog. In Hearthome Gym, look for the illuminated floor pad. In Canalave Gym, use the lifts to find a way to the leader. In Vermilion, the second switch is next to the first.

Find each action's item once to unlock it for the entire career. Then earn the listed badge to use it in a region. Use the indicated obstacle, Bag action, or menu entry. Your Pokémon keep all their battle move slots.

| Action | Johto | Kanto | Hoenn | Sinnoh |
| --- | --- | --- | --- | --- |
| Cut | Hive | Cascade | Stone | Forest |
| Fly | Storm | Thunder | Feather | Cobble |
| Surf | Fog | Soul | Balance | Fen |
| Strength | Plain | Rainbow | Heat | Mine |
| Flash | Zephyr | Boulder | Knuckle | Coal |
| Rock Smash | Zephyr | Boulder | Dynamo | Coal |
| Waterfall | Rising | Volcano | Rain | Beacon |
| Dive | — | — | Mind | — |
| Whirlpool | Glacier | Marsh | — | — |
| Rock Climb | Kanto's Earth | Earth | — | Icicle |
| Defog | — | — | — | Relic |

A dash means the action has no local authorization. On shared **Johto–Kanto border maps** such as Routes 26–28, Tohjo Falls, Victory Road, and Indigo Plateau, either region's eligible badge works. On those shared maps, Johto's **Rising Badge** also authorizes Rock Climb. In ordinary Johto maps, Rock Climb requires **Kanto's Earth Badge**. You still need to acquire Rock Climb.

[Field-action decision](decisions.md#d022-eleven-team-slot-free-unified-field-actions)

## Training and services

- **Target Level (`T`).** At 8, 16, 24 and 32 badges, the base target is 37, 47, 56 and 66. Your first two qualifications each add four levels. On Normal with 32 badges, the last qualification takes you from 74 to 78. Your team keeps its levels when traveling. [Full target table](progression-rules.md#target-and-story-state) (contains late-game spoilers)
- **Trainer Hill.** The challenge on Hoenn Route 111 is closed. If you load an older save upstairs, you return to the lobby and can exit to the route.
- **Training for the World Stadium.** Once you have a Gym's badge, challenge its Leader again. On Normal, the first-clear ceiling rises in steps to Lv. 63, 66, 69 and 72 at 20, 21, 22 and 23 badges. The actual level still depends on T. With two seals and 20–24 badges, the next Normal ace is Lv. 63, 65, 66, 67 or 68 respectively. On Normal, all 32 Leaders offer rematches at T + 3 up to Lv. 76, regional Champions top out at Lv. 85 and Stadium teams range from Lv. 80 to 90.
- **Day Care.** Day Care uses the base career target T on every difficulty. After a League win or later badge milestones, Pokémon below `T` can earn a full level on a walking interval, up to the target. At or above `T`, they earn one experience point per step. If a level-up move was held back to protect the current moveset, check the Move Reminder after withdrawing the Pokémon.
- **Exp. Share.** When you visit another region, the professor points you to the local source if you still need it. Once you have it, turn it on in your Bag and check the setting on your Trainer Card. Keep new recruits healthy in the party while stronger teammates battle trainers. A Pokémon at least 15 levels below `T` gets triple catch-up experience on its share.
  - **Kanto** · Go upstairs in Route 15's west gate.
  - **Johto** · Visit Mr. Pokémon on Route 30 after the Lake of Rage event or once you have four Johto badges.
  - **Hoenn** · After delivering the letter to Steven, return to Mr. Stone at Devon Corp. 3F in Rustboro City.
  - **Sinnoh** · Talk to the scientist at Route 206's south gate.
- **Move Reminder and Tutors.** Speak to a Move Reminder to recover eligible level-up or egg moves for free. Tutors teach eligible moves from their own lists. The World Stadium lobby offers a free Move Reminder and tutors that charge ₽4,000 per move.
- **Regional services.** Take the Goldenrod Department Store elevator to 2F–6F or B1F. Look for Move Deleters and tutors with 42 distinct moves across the regions. Bring Apricorns to Kurt in Azalea Town for seven kinds of Poké Balls.
- **Sinnoh Berries.** Start at the soil outside Floaroma’s flower shop. Plant a Berry from your Bag, water with the Wailmer Pail and return after time passes on the real-time clock. Sinnoh has 38 plots.

## Completing the Pokédex

**The Public Beta** lets you obtain **493/493 Gen I–IV species** and **211/211 Hoenn entries** in one save. The [Pokédex audit (spoilers)](gba-beta-3-6-0-release-evidence.md#dual-language-en-and-de-localization-checks) checks all 81 starter combinations with both Dojo choices.

- Talk to Bill and Bebe about Eevee, and leave room for the Riolu and Togepi Eggs. Revisit the labs later to adopt the other starters.
- Take Root and Claw Fossils to Devon Corp. 2F in Rustboro City. Museum scientists in Pewter and Oreburgh revive the other five fossils. Check the six in-game trades, including Abra for Mr. Mime.
- Regional Poké Marts stock the Linking Cord for trade evolutions at base career T ≥ 21. Without League seals, that takes four badges on every difficulty. The Celadon, Goldenrod and Veilstone Department Stores sell it immediately alongside trade-evolution items and stones. League Marts also carry it. Look for the Prism Scale at an evolution-item counter for Feebas.
- You cannot sell or toss any of the seven fossils or the Odd Keystone. If you lost a Root or Claw Fossil on an older save, ask the Fossil Maniac in the tunnel behind his Route 114 house. He replaces one previously collected fossil per visit, unless Devon is reviving it or you already registered its Pokémon. Check items held by Pokémon in PC boxes and Day Care first.
- **PC release protection.** The PC checks 27 families before release. The standard rule covers 26 of them, including the 12 starter families, seven fossil families and the Porygon, Riolu, Togepi, Tyrogue, Beldum, Drifloon and Eevee lines. Aerodactyl is a family of one. Once you revive it, you can release your only one. For the other families, register every species as caught or keep a second member in your party, a PC box or Day Care. An Egg of the same family counts. For Tyrogue, remember all three Hitmon evolutions. The [Mythical quest clues](#mythical-quests) explain the special rule for the 27th family.
- If you lose a gift fossil before getting its Pokémon, ask the giver again at Mt. Moon (Helix or Dome), Pewter Museum (Old Amber) or Oreburgh Mining Museum (Skull or Armor). Return to Route 208 for a lost Odd Keystone while you still need Spiritomb. Celadon Department Store 4F sells all nine Incenses and the Ice Stone.
- Level up Eevee in Eterna Forest for Leafeon or on Route 217 for Glaceon. The Moss Rock and Ice Rock take priority over friendship, even if Eevee would otherwise evolve into Espeon or Umbreon. Try Magneton and Nosepass at Mt. Coronet for Magnezone and Probopass.
- Mindy’s Haunter in Snowpoint’s west house holds an Everstone. Remove it and use a Linking Cord to get Gengar.
- For the National diploma, register all 484 non-Mythical species. The Game Designer has a special message for all 493. Visit the Game Designer on the second floor of the Cove Lily Motel in Lilycove. Choose **National** or **Hoenn** to view that diploma. **Cancel** or **B** takes you back.

### Shopping

There are 36 adjusted prices (45 audited total). The nine Incenses still cost ₽9,600 each.

| Item | Buy | Sell |
|---|---:|---:|
| Fire, Water, Thunder and Leaf Stones | ₽3,000 | ₽1,500 |
| Moon, Sun, Dawn, Dusk, Shiny, Ice and Oval Stones | ₽5,000 | ₽2,500 |
| Linking Cord, Metal Coat, Dragon Scale, King’s Rock, Upgrade, Deep Sea Tooth, Deep Sea Scale and Prism Scale | ₽6,000 | ₽3,000 |
| Dubious Disc, Protector, Electirizer, Magmarizer, Reaper Cloth, Razor Claw and Razor Fang | ₽8,000 | ₽4,000 |
| Any of the nine breeding Incenses | ₽9,600 | ₽4,800 |
| TM17 Protect, TM31 Brick Break, TM40 Aerial Ace and TM44 Rest | ₽6,000 | ₽3,000 |
| TM13 Ice Beam, TM24 Thunderbolt, TM26 Earthquake, TM29 Psychic, TM30 Shadow Ball and TM35 Flamethrower | ₽12,000 | ₽6,000 |

You can teach a purchased TM as often as you like across all four regions. If you sell it, you’ll need another copy to teach the move again.

### Mythical quests

<details>
<summary>Show all nine Mythicals, quest solutions and the PC exception (spoilers)</summary>

All nine Mythicals are available solo. You can start most of them after winning a regional League. Only the last one requires a World title.

| Pokémon | When to look | First clue and destination |
| --- | --- | --- |
| Mew | Eight Kanto badges and an Indigo victory | Inspect the ash west of Cinnabar’s Pokémon Center. Ask the researcher in the ruins of Pokémon Mansion 1F about a journal. Take the chart to the Vermilion Harbor gate and explore Faraway Island. |
| Celebi | Eight Johto badges and an Indigo victory | Visit Kurt in Azalea Town. Bring the GS Ball to the Ilex Forest shrine. |
| Jirachi | Defeat Wallace | Ask the scientist in the northwest corner of Mossdeep Space Center 1F about the comet. Make a wish at the white rock outside. |
| Deoxys | Defeat Wallace | Find the sailor on the left side of Lilycove Harbor and sail to Birth Island. The sailor previews the exact level. All wild Mythicals use the base target regardless of difficulty. Deoxys adds 6 levels, with a minimum of 52 and a maximum of 70. |
| Manaphy and Phione | Defeat Cynthia | Leave one party slot free for the courier at Canalave Harbor. Hatch the blue Egg, then leave Manaphy with Ditto at Day Care. Hatch their Egg to register Phione. The PC protects your sole Manaphy until you register Phione as caught. Only another Manaphy counts as a spare. A Phione Egg alone does not count. |
| Darkrai | Defeat Cynthia and cure Eldritch’s son with the Lunar Wing | Rest in the bed at Canalave Harbor Inn. Follow the dream to Newmoon Island. |
| Shaymin | Defeat Cynthia | Examine the white rock at the north end of Route 224. Give thanks and follow the flowers to Flower Paradise. |
| Arceus | Win a World Championship | Inspect the northern altar between the rifts on Spear Pillar. Follow the Azure Flute to the Hall of Origin. |

Talk to Celebi or Jirachi after it appears. If a wild Mythical escapes, teleports or faints, leave the encounter map and come back. Repeat the shrine or rock interaction if needed. Speak to the sailor to leave either ferry island. Walk south past your arrival point to leave the dream, meadow or sky stairs.

</details>

## Itemfinder and ground items

Face 767 trainers across Kanto, Johto and Sinnoh. Their teams scale with Target Level T. Bring two battle-ready Pokémon for the 21 double-battle pairs. Talk to the 581 residents and visit the six clerks on floors 1–3 of the Veilstone Department Store.

These three regions have 878 items to find. Look for visible item balls and use the **Itemfinder** to locate hidden items. You only need one for the entire journey.

| Region | Visible balls restored | Hidden items | Where to get the Itemfinder |
| --- | ---: | ---: | --- |
| Kanto | 77 | 99 | Route 11, upstairs at the east entrance |
| Johto | 150 | 66 | Ecruteak Pokémon Center, 2F |
| Sinnoh | 265 | 221 | Route 207, north of Oreburgh |
| Hoenn | — | 112 unchanged | Route 110, from your rival |

The three imports account for 492 visible and 386 hidden items. With Hoenn, there are 498 hidden items. If your Bag is full, make room and try again. If you already received the Itemfinder, check your Bag and PC.

## Legendary and special encounter guide

<details>
<summary>Show encounter levels and locations by region (spoilers)</summary>

Badges and qualifications set your base target. Most encounters use the difficulty-adjusted target T. Add the tier bonus, raise to the encounter minimum if needed, then apply the cap. Special encounters use T up to 65, with floors such as 20 for Rotom and 25 for Lapras. Birds, lake guardians, the Regis, Latias, Latios and Cresselia use T + 3 up to 82. The Regis and roaming Lati start at 40, the others at 50.

Ho-Oh uses T + 6 with a minimum of 45 and a maximum of 80. Giratina starts at 47. The Hoenn weather trio, Dialga, Palkia, Regigigas and Heatran start at 70. Giratina and the Lv. 70 group use T + 6. On Normal, T reaches 78, so the highest encounter level is 84. On Hard and Expert the Lv. 85 cap applies. The Johto Beasts, Lugia and Mewtwo use your base target on every difficulty. The Beasts add 5 levels and appear at Lv. 28–50. Lugia adds 5 levels and appears at Lv. 45–70. Mewtwo adds 6 and appears at Lv. 53–70 once you have 16 badges.

Only a catch retires a Legendary. After a KO, escape or Teleport, leave the encounter map and re-enter it. Story events may still advance and clear a road. Some older saves already recorded cleared story encounters.

### Kanto

- **Mewtwo (Lv. 53–70).** With 16 career badges, enter Cerulean Cave. Use Rock Smash on 2F and descend to B1F.
- **Articuno.** Drop Strength boulders to tame the Seafoam Islands currents. Surf to the B4F ice shelf.
- **Zapdos · Electrode.** Surf from Route 10 to the Power Plant. Search the generator room and check the two moving item balls.
- **Moltres.** Search the shared Victory Road 2F on the Indigo approach.
- **Snorlax.** Restore power, pick up the Lavender radio upgrade and tune to the Poké Flute by Diglett’s Cave on Route 11.

### Johto

- **Raikou · Entei · Suicune.** After the Burned Tower B1F awakening, ask Eusine. Raikou waits south of the middle cave on Route 42, Entei west of the Route 37 path and Suicune on Cianwood’s north shore. All three stay in fixed spots.
- **Ho-Oh (Lv. 45–80).** Save Goldenrod Radio Tower and ask the sage north of Ecruteak for the Rainbow Wing. Follow Bellchime Trail and climb to the Tin Tower roof.
- **Lugia (Lv. 45–70).** After saving the Radio Tower and winning the Indigo League, visit the same sage for the Silver Wing. Surf on Route 41, use Whirlpool and descend through the Whirl Islands to Lugia’s chamber. If you already earned the Silver Wing on an earlier save, you can go straight there.
- **Lapras · Tyrogue · Unown.** Surf to Union Cave B2F any day. Beat Kiyo in Mt. Mortar B1F for his gift. Visit the Ruins of Alph lab and Unown chamber. Explore Dark Cave between Routes 31, 45 and 46, and use Surf and Strength in Slowpoke Well for the King’s Rock.
- **Sudowoodo · Gyarados · Electrode.** Water the tree on Route 36. Surf to the red Gyarados at the Lake of Rage, then help Lance with the six Rocket HQ generators. Check beside a cleared path when returning.

### Hoenn

- **Rayquaza · Groudon · Kyogre.** Return to the Sky Pillar summit after the crisis. After Wallace, ask the Route 119 Weather Institute about drought or rain to locate Terra Cave or Marine Cave. Follow the current report and Dive for the marine entrance.
- **Regirock · Regice · Registeel.** Solve the Sealed Chamber on Route 134 with Relicanth and Wailord. Visit Desert Ruins (111), Island Cave (105) and Ancient Tomb (120). Read each inscription for the local puzzle.
- **Latias · Latios.** After Wallace, visit Lilycove Harbor for the roaming choice and Eon Ticket. Track one across Hoenn and take the ferry to Southern Island for the other. The roamer relocates after escape and recovers after a KO.
- **Voltorb · Electrode · Kecleon · Sudowoodo.** Inspect item balls in New Mauville and Aqua Hideout. After Steven’s Route 120 demonstration use the Devon Scope on invisible obstacles. Water the odd tree at the Battle Frontier.

### Sinnoh

- **Rotom.** Inspect the Old Chateau TV upstairs in Eterna Forest.
- **Giratina.** Follow the gravity nodes through the Distortion World. If you leave without a catch, return via Sendoff Spring and Turnback Cave. Go north or east past the pillars and check the rift. Both forms share one catch.
- **Uxie · Mesprit · Azelf.** After Mt. Coronet’s crisis, enter the caverns at Lake Acuity, Lake Verity and Lake Valor respectively. Mesprit stays in its cavern.
- **Dialga · Palkia.** Report back to Rowan for the Adamant and Lustrous Orbs. Return to Spear Pillar for the west and east rifts respectively.
- **Regigigas.** After Cynthia, enter Snowpoint Temple B5F. Keep all three Regis in your party or PC, or ask the keeper outside for Candice’s Ancient Key.
- **Cresselia.** After Cynthia and Rowan’s debrief, talk to Eldritch at Canalave’s dock. Sail to Fullmoon Island and bring the Lunar Wing to his family just west of the pier.
- **Heatran.** Take the Snowpoint ferry after Cynthia. Help Buck in Stark Mountain’s deepest chamber. Meet him at the Survival Area Battleground and return to the chamber once he replaces the Magma Stone.

</details>

<details class="spoilers">
<summary>Spoilers · Five Johto postgame stories (HGSS)</summary>

- **Dragon’s Den.** Earn the Rising Badge, beat Silver on Victory Road and win the Indigo League. Meet Silver in the shrine and pick three healthy Pokémon for a 2v2 tag battle against Lance and Clair.
- **Indigo Plateau.** After you win together, visit Silver in the Pokémon Center. You can challenge his team of six as often as you like.
- **Ilex Forest Shrine.** Bring Celebi in your party and follow it back in time to face Giovanni at Tohjo Falls. If you lose, return to the shrine to try again.
- **Sinjoh Ruins.** With Arceus in your party, talk to the researcher outside the Ruins of Alph. Meet Cynthia on the Mystri Stage in the temple. Choose just one of Dialga, Palkia or Giratina at Lv. 1 with its Orb. The guide outside takes you back.
- **Spiky-eared Pichu.** Bring Pichu to the Ilex Forest Shrine without Celebi, or revisit after defeating Giovanni. This Pichu can follow you but cannot evolve. If your party and PC are both full, make space and retry either gift.

</details>

<details>
<summary>Spoilers · Four Sinnoh postgame stories (Platinum)</summary>

- **Fight Area.** After beating Cynthia, take the ferry from Snowpoint City. Talk to Barry and pick three battle-ready Pokémon for a 2v2 tag battle against Flint and Volkner. If you lose, your team heals and you can try again.
- **Survival Area.** Win together in the Fight Area and Barry moves here. Challenge his team of six as often as you like.
- **Stark Mountain.** In the deepest chamber, join Buck against Mars and Jupiter of Team Galactic. Pick three Pokémon again. After you win, Looker arrests Charon. Meet Buck at the Battleground to return the Magma Stone, then go back to the chamber for Heatran. If you already returned the stone on an older save, an uncaught Heatran reappears as soon as the arrest ends.
- **Survival Area Battleground.** Challenge the five Stat Trainers to repeatable battles. Cheryl, Riley, Mira and Marley are ready when you arrive. For Buck, talk to him again after he returns the stone.

</details>

## Horizon World Stadium

<details>
<summary>Show the qualifiers, opponents and finale (spoilers)</summary>

Earn all three qualifications in any order by defeating **Red** on Mt. Silver, **Wallace** in the Hoenn League, and **Cynthia** in the Sinnoh League. The shared Indigo League is part of the Johto and Kanto career. The Stadium qualification for that part of the world comes from Red. On Normal with all three qualifications, `T` becomes 78. Speak to a World Championship Envoy at one of the four harbors or Indigo Plateau to charter to the island. Use the lobby to heal and prepare, then register for the bracket.

Win the Grand Final and Red steps aside. Walk through the open door to meet Oak, Elm, Birch and Rowan. Come back to defend your title.

### Coronation with a full Bag

The Envoys recognize your first seal. Before you face Steven, Lance, Cynthia and Red, check your held items and bring a way to cure status. Entry hazards can punish repeated switches. Trainer Hill is closed, so try Gym rematches for practice.

A full Bag no longer delays the four professors’ salutes, your home professor’s tribute or the Hall of Fame save. If either prize won't fit, the **Lobby registrar** at the north counter holds the Master Ball and Sacred Ash together. Make room in both the Poké Balls and Items pockets and speak to him. You can cancel the defense menu and keep the gifts.

</details>

## Troubleshooting FAQ

### Why is my ROM rejected?

Check the game code, US Rev 0, byte count and SHA-1 in the slot. Extract archives first. A correct header with a different hash calls for a fresh, unmodified dump. For both HeartGold and Platinum, either listed SHA-1 signature works (NTR or DSi-signed).

### Why does the patch fail?

Check that the patcher and HZMP1 both say beta-3.6.0. Use the paired files from the [Public Beta kit](https://github.com/Auda29/pokemon-horizon-world-champion/releases/tag/beta-3.6.0) if the site shows a different version. Extract ZIP files first and use full, untrimmed dumps. Both browser patchers read one ROM at a time during assembly. If your phone runs out of memory, use a desktop browser with Web Crypto and deflate support.

### Why is Continue missing?

Close the old emulator, check the save directory and remove any double extension such as .sav.sav. Import the battery save if necessary. Keep backups. Save states and retail Emerald saves cannot transfer a Horizon career.

### Why is a field action locked?

Check the destination badge in the field action table and confirm you collected the action. Fly stays within a region. Use the Travel Pass for ferries and the separate Train Pass for the Magnet Train.

### Why is the Stadium locked?

Check the back of your Trainer Card for all three seals. The Indigo League alone does not earn one. Visit an Envoy at a harbor or Indigo Plateau with all three wins. [Show qualification details](#horizon-world-stadium) (spoilers).

[mGBA downloads](https://mgba.io/downloads.html) · [VBA-M releases](https://github.com/visualboyadvance-m/visualboyadvance-m/releases) · [Save compatibility and migration](save-compatibility.md) · [Build and patch guide](build-and-release.md)
