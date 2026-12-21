"""M5-only encounters, specimen gifts, museum revivals and regional trades."""

from collections import Counter
import json

from .career_m5 import check_tile
from .donor_items_m5 import M164_FLAGS
from .donor_parity_m5 import archive
from .donor_placement_m5 import viewport
from .kanto_living_m5 import Dialogue
from .m3 import object_event
from .pilot import append, write_json
from .regional_services_m5 import dispatch, replace

FLAGS = {key.split("_", 1)[1]: flag for key, flag in M164_FLAGS.items()}

# The M5 geography has no separate Mania or Bill house. Keep the residents
# in their home towns and introduce Bill at the Ecruteak PC first.
GIFTS = {
    "Seller": ("Route4_PokemonCenter_1F_Frlg", 3, "Magikarp", 5, "A little investment! Buy my Magikarp for ¥500?"),
    "Lapras": ("SilphCo_7F_Frlg", 3, "Lapras", 25, "Lapras needs a way out of this office. Will you take it to sea?"),
    "Dojo": ("SaffronCity_Dojo_Frlg", 1, "Hitmonlee", 25, "Choose a partner. Would you like the kicking expert Hitmonlee?"),
    "Celadon": ("CeladonCity_Condominiums_RoofRoom_Frlg", 1, "Eevee", 25,
                "In Eterna Forest and on Route 217, the rocks outweigh friendship when Eevee evolves. "
                "Will you show Eevee the world?"),
    "Mania": ("Johto_CianwoodCity", 3, "Shuckle", 20, "MANIA: I worry about my Shuckle. Could you look after it for me?"),
    "Dratini": ("Johto_DragonsDen_Shrine", 1, "Dratini", 15, "You passed our trial. Will you raise a Dratini that knows ExtremeSpeed?"),
    "Bill": ("Johto_GoldenrodCity", 4, "Eevee", 20,
             "BILL: Did you know? In Eterna Forest and on Route 217, rocks take priority over friendship "
             "when Eevee evolves. Would you take this Eevee?"),
    "Kenya": ("Johto_Route35_Gatehouse", 2, "Spearow", 20, "My Spearow is called Kenya. Would you give it a new home?"),
    "Bebe": ("Sinnoh_HEARTHOME_CITY_NORTHWEST_HOUSE", 1, "Eevee", 20,
             "BEBE: Even a strong friendship won't change how Eevee evolves in Eterna Forest or on Route 217. "
             "Want to raise this one?"),
    "Porygon": ("Sinnoh_VEILSTONE_CITY_NORTHEAST_HOUSE", 1, "Porygon", 25, "Porygon is ready to leave my computer. Want to take it along?"),
    "Riley": ("Sinnoh_IRON_ISLAND", 2, "Riolu", 0, "RILEY: I can feel a pulse of aura. Will you carry this Egg?"),
    "Cynthia": ("Sinnoh_ETERNA_CITY", 13, "Togepi", 0, "CYNTHIA: Eterna is safe again. Will you care for this Egg?"),
}
FOSSILS = {
    "Helix": ("HELIX_FOSSIL", "Omanyte"), "Dome": ("DOME_FOSSIL", "Kabuto"),
    "Amber": ("OLD_AMBER", "Aerodactyl"), "Skull": ("SKULL_FOSSIL", "Cranidos"),
    "Armor": ("ARMOR_FOSSIL", "Shieldon"), "Root": ("ROOT_FOSSIL", "Lileep"),
    "Claw": ("CLAW_FOSSIL", "Anorith"),
}
TRADES = {
    "Mime": ("Route2_House_Frlg", 2, "Abra", "Mr. Mime", "MR_MIME"),
    "Farfetchd": ("VermilionCity_House2_Frlg", 1, "Spearow", "Farfetch'd", "FARFETCHD"),
    "Jynx": ("CeruleanCity_House1_Frlg", 1, "Poliwhirl", "Jynx", "JYNX"),
    "Abra": ("Sinnoh_OREBURGH_CITY_NORTHWEST_HOUSE_1F", 3, "Machop", "Abra", "ABRA"),
    "Chatot": ("Sinnoh_ETERNA_CITY_CONDOMINIUMS_1F", 3, "Buizel", "Chatot", "CHATOT"),
    "Haunter": ("Sinnoh_SNOWPOINT_CITY_WEST_HOUSE", 2, "Medicham", "Haunter", "HAUNTER"),
}
LABS = (
    ("Johto_NewBarkTown_ElmsLab", 1, ("Chikorita", "Cyndaquil", "Totodile")),
    ("PalletTown_ProfessorOaksLab_Frlg", 4, ("Bulbasaur", "Charmander", "Squirtle")),
    ("LittlerootTown_ProfessorBirchsLab", 2, ("Treecko", "Torchic", "Mudkip")),
    ("Sinnoh_SandgemTown_RowansLab", 1, ("Turtwig", "Chimchar", "Piplup")),
)
HABITATS = {
    "ROUTE15": "EXEGGCUTE KANGASKHAN", "ROUTE10": "CUBONE", "JOHTO_ROUTE37": "MURKROW",
    "JOHTO_ROUTE33": "AIPOM", "JOHTO_ROUTE42": "HERACROSS", "ROUTE102": "SURSKIT",
    "ROUTE114": "ZANGOOSE", "METEOR_FALLS_1F_1R": "LUNATONE",
    "SINNOH_ROUTE_205_SOUTH": "COMBEE MUNCHLAX", "SINNOH_ROUTE_205_NORTH": "BURMY",
    "SINNOH_ROUTE_208": "CHERUBI", "SINNOH_ROUTE_206": "STUNKY",
    "SINNOH_ROUTE_218": "GLAMEOW", "SINNOH_ROUTE_212_SOUTH": "CARNIVINE",
}


def encounters(tree):
    path = tree / "src/data/wild_encounters.json"
    data = json.loads(path.read_text())
    rows = data["wild_encounter_groups"][0]["encounters"]
    source = "files/fielddata/encountdata/gs_enc_data.json"
    with archive("johto", [source]) as (root, _):
        hg = {r["map"]: r for r in json.loads((root / source).read_text())["encounters"]}
    areas = {f"SINNOH_ROUTE{i}": f"route_{i}" for i in range(225, 231)}
    areas.update(SINNOH_RESORT_AREA="resort_area", SINNOH_FIGHT_AREA="route_230")
    # Fight Area's extension of the Route 230 coast has no separate DS table.
    with archive("sinnoh", ["res/field/encounters"]) as (root, _):
        pt = {k: json.loads((root / f"res/field/encounters/encounters_{v}.json").read_text())
              for k, v in areas.items()}

    def slot(mon):
        return dict(min_level=mon["level_min"], max_level=mon["level_max"], species=mon["species"])

    for row in rows:
        key = row["map"][4:]
        time = row["base_label"].rsplit("_", 1)[-1]
        if key in pt:
            src = pt[key]
            row["water_mons"] = dict(encounter_rate=src["surf_rate"], mons=list(map(slot, src["surf_encounters"])))
            rods = (("old", [0, 4]), ("good", [0, 2, 4]), ("super", range(5)))
            row["fishing_mons"] = dict(encounter_rate=25, mons=[
                slot(src[rod + "_rod_encounters"][i]) for rod, indices in rods for i in indices])
        if key in ("JOHTO_DARK_CAVE_SOUTH_SIDE", "JOHTO_DARK_CAVE_NORTH_SIDE", "JOHTO_RUINS_OF_ALPH_OUTSIDE"):
            src = hg["D24R0101" if "ALPH" in key else "D42R0102"]
            if "NORTH" not in key:
                period = {"Morning": "morn", "Night": "nite"}.get(time, "day")
                row["land_mons"] = dict(encounter_rate=src["land"]["rate"], mons=[
                    dict(min_level=m["level"], max_level=m["level"], species=m["species"][period])
                    for m in src["land"]["mons"]])
            rocks = src["rock_smash"]
            row["rock_smash_mons"] = dict(encounter_rate=rocks["rate"], mons=[
                dict(min_level=m["level"]["min"], max_level=m["level"]["max"], species=m["species"])
                for m in [rocks["mons"][i] for i in (0, 1, 1, 1, 1)]])
        if key not in HABITATS or (key == "JOHTO_ROUTE37" and time != "Night"):
            continue
        slots = row["water_mons" if key == "ROUTE102" else "land_mons"]["mons"]
        for name in HABITATS[key].split():
            counts = Counter(m["species"] for m in slots)
            # Replace a duplicate only. Never remove the last local slot.
            new = "SPECIES_" + name
            if new not in counts:
                next(m for m in reversed(slots) if counts[m["species"]] > 1)["species"] = new
    write_json(path, data)


def install_trades(tree):
    names, rows = [], []
    for key, nick, ot, number, item in (
        ("Abra", "KAZZA", "HILARY", 25643, "ORAN_BERRY"),
        ("Chatot", "CHARAP", "NORTON", 44142, "LEPPA_BERRY"),
        ("Haunter", "GASPAR", "MINDY", 19248, "EVERSTONE"),
    ):
        _, _, request, _, species = TRADES[key]
        names.append(f"    INGAME_TRADE_{species},")
        rows.append(f'''    [INGAME_TRADE_{species}] = {{
        .nickname = _("{nick}"), .species = SPECIES_{species},
        .ivs = {{15, 15, 15, 15, 15, 15}}, .otId = {number}, .personality = {number},
        .heldItem = ITEM_{item}, .mailNum = -1, .otName = _("{ot}"),
        .otGender = {"MALE" if key == "Chatot" else "FEMALE"}, .requestedSpecies = SPECIES_{request.upper()},
    }},''')
    for path, anchor, lines in (("include/constants/trade.h", "    INGAME_TRADE_JOHTO_ONIX,", names),
                                ("src/data/trade.h", "static const struct InGameTrade sIngameTrades[] =\n{", rows)):
        replace(tree / path, anchor, anchor + "\n#ifdef HORIZON_M5_WORLD\n" + "\n".join(lines) + "\n#endif")


def install_trainer(tree):
    append(tree / "include/constants/opponents.h", "#ifdef HORIZON_M5_WORLD\n#define TRAINER_HORIZON_KOICHI 1201\n#endif")
    party = """=== TRAINER_HORIZON_KOICHI ===
Name: Koichi
Class: Black Belt
Pic: Black Belt
Gender: Male
AI: Basic Trainer

Hitmonlee
Level: 37

Hitmonchan
Level: 37
"""
    append(tree / "src/data/trainers.party", party)
    if (tree / "test/horizon").is_dir():
        append(tree / "test/battle/trainer_control.party", party)


def install(tree, budget):
    encounters(tree)
    install_trades(tree)
    install_trainer(tree)
    scripts = tree / "data/scripts"
    dialogue = Dialogue(tree)
    body, actors, additions = [], {}, {}
    sources = list(scripts.glob("horizon*.inc"))

    def text(key, line):
        return dialogue.text("HorizonM164_" + key + "Text", line)

    def emit(*lines):
        body.extend(line if line.endswith(":") else "\t" + line for line in lines)

    def start(key, *, face=True):
        emit(f"HorizonM164_{key}::", "lockall")
        if face:
            emit("faceplayer")

    def hook(key, name, lid, *, label=None, commands=None):
        room = json.loads((tree / f"data/maps/{name}/map.json").read_text())
        obj = room["object_events"][lid - 1]
        actors[key] = dict(map=room["id"], local_id=lid, script=obj["script"])
        label = label or obj["script"]
        anchor = f"\n{label}::\n"
        files = [f for f in sources if anchor in f.read_text()]
        path, = files or [tree / f"data/maps/{name}/scripts.inc"]
        # Keep released M14 conversations and trainer intros reachable.
        if label.startswith("HorizonM14_"):
            if key == "Keystone":
                anchor += path.read_text().split(anchor)[1].split("\n")[0] + "\n"
                if "trainerbattle_single" not in anchor:
                    raise ValueError(label)
                anchor += f"\tmsgbox {label}_After, MSGBOX_NPC\n"
            else:
                anchor += f"\tmsgbox {label}_Text, MSGBOX_NPC\n"
        code = commands or f"\tgoto HorizonM164_{key}\n"
        replace(path, anchor, anchor + "\t.ifdef HorizonM5Enabled\n" + code + "\t.endif\n")

    for key, room, lid, hint in (
        ("MossRock", "ETERNA_FOREST", 1, "See that Moss Rock? Level up Eevee in Eterna Forest and it'll evolve into Leafeon."),
        ("IceRock", "ROUTE_217_NORTHEAST_HOUSE", 1, "Even under all that snow, the Ice Rock works! Level up Eevee on Route 217 for Glaceon."),
        ("Magnet", "MT_CORONET_2F", 2,
         "Mt. Coronet's magnetic field is strong! Level up Magneton here for Magnezone or Nosepass for Probopass."),
    ):
        hook(key, "Sinnoh_" + room, lid)
        start(key)
        emit(f"msgbox {text(key, hint)}, MSGBOX_DEFAULT", "goto HorizonM164_End")

    refresh = []
    for key, name, x, y, gfx in (
        ("Wayward", "Sinnoh_WAYWARD_CAVE_1F", 58, 54, "ITEM_BALL"),
        ("MetBill", "Johto_EcruteakCity_PokemonCenter_1F", 3, 3, "YOUNGSTER"),
        ("Psychic", "SaffronCity_House_Frlg", 3, 3, "PSYCHIC_M"),
        ("RuinsRock", "Johto_RuinsOfAlph_Outside", 34, 25, "BREAKABLE_ROCK"),
    ):
        path = tree / f"data/maps/{name}/map.json"
        room = json.loads(path.read_text())
        obj = object_event(x, y, gfx, "HorizonM164_" + key)
        obj["elevation"] = check_tile(tree, room, x, y)
        if key == "Wayward":
            obj["flag"] = str(FLAGS[key])
        elif key == "RuinsRock":
            # Like the native smashable rocks, respawn on the next visit.
            obj.update(script="EventScript_RockSmash", flag="FLAG_TEMP_1")
        room["object_events"].append(obj)
        lid = len(room["object_events"])
        if lid > 64 or viewport(room["object_events"]) > 16:
            raise ValueError(name)
        actors[key] = dict(map=room["id"], local_id=lid, script=obj["script"])
        additions[name] = room
        refresh.append(f'    case {room["id"]}: donor |= 1ULL << {lid-1}; break;')
        write_json(path, room)
    (tree / "include/horizon_m164_objects.h").write_text("\n".join(refresh) + "\n")
    palettes = budget(tree, additions)
    if max(palettes.values()) > 14:
        raise ValueError("M16.4 palette overflow")
    emit("HorizonM164_Wayward::", "finditem ITEM_DRAGON_FANG", "end")
    start("MetBill")
    emit(f"setflag {FLAGS['MetBill']}", "goto HorizonM164_Greeting")
    for key, message in {
        "Greeting": "BILL: I'm checking the PC network. Come see me in Goldenrod! I have an Eevee there.",
        "Done": "Thanks for stopping by again!",
        "Full": "Your party and PC are full. Make room and come back.",
        "EggFull": "Keep one space in your party for the Egg and come back.",
        "BagFull": "Make room in your Bag and try again.",
        "Poor": "You need ¥500. Come back anytime!",
        "EggReceipt": "You received an Egg! Keep it with your team until it hatches.",
        "Wrong": "That's a different Pokémon. Let's try again another time.",
        "Empty": "Bring me a fossil. I can bring its Pokémon back to life!",
        "Quiet": "The hollow is silent now.",
        "Away": "Bill is checking the PCs in Ecruteak City.",
    }.items():
        emit(f"HorizonM164_{key}::", f"msgbox {text(key, message)}, MSGBOX_DEFAULT", "goto HorizonM164_End")
    emit("HorizonM164_End::", "releaseall", "end")

    emit("HorizonM164_GiftReceipt::", "playfanfare MUS_OBTAIN_ITEM",
         "goto_if_eq VAR_RESULT, MON_GIVEN_TO_PC, HorizonM164_Stored",
         "msgbox HorizonM164_PartyText, MSGBOX_DEFAULT", "goto HorizonM164_ReceiptEnd",
         "HorizonM164_Stored:", "call HorizonM8_Stored", "HorizonM164_ReceiptEnd:",
         "waitfanfare", "goto HorizonM164_End", "HorizonM164_PartyText::",
         '.string "{STR_VAR_1} joined your team!$"')

    def preview(species, prompt):
        emit(f"showmonpic SPECIES_{species.upper()}, 10, 3",
             f"playmoncry SPECIES_{species.upper()}, CRY_MODE_NORMAL",
             f"msgbox {prompt}, MSGBOX_YESNO", "hidemonpic")

    def deliver(key, species, level, prompt, decline="End", *, adoption=None):
        egg = level == 0
        if egg:
            emit(f"msgbox {text(key, prompt)}, MSGBOX_YESNO")
        else:
            preview(species, text(key, prompt))
        if key == "Dojo":
            emit("goto_if_eq VAR_RESULT, YES, HorizonM164_Kick")
            preview("Hitmonchan", text("Punch", "How about Hitmonchan, the boxing expert?"))
            emit("goto_if_ne VAR_RESULT, YES, HorizonM164_End", "givemon SPECIES_HITMONCHAN, 25",
                 "bufferspeciesname STR_VAR_1, SPECIES_HITMONCHAN",
                 "goto HorizonM164_DojoResult", "HorizonM164_Kick:")
        else:
            emit(f"goto_if_ne VAR_RESULT, YES, HorizonM164_{decline}")
        if key == "Seller":
            emit("checkmoney 500", "goto_if_eq VAR_RESULT, FALSE, HorizonM164_Poor")
        if adoption is not None:
            emit(f"setvar VAR_0x8004, {adoption}", "specialvar VAR_0x8005, HorizonM5_AdoptionLevel",
                 f"givemon SPECIES_{species.upper()}, VAR_0x8005")
        elif not level:
            emit("specialvar VAR_RESULT, CalculatePlayerPartyCount",
                 "goto_if_ge VAR_RESULT, PARTY_SIZE, HorizonM164_EggFull", f"giveegg SPECIES_{species.upper()}")
        elif key == "Kenya":
            emit("specialvar VAR_RESULT, HorizonM5_GiveKenya")
        else:
            moves = ", move1=MOVE_EXTREME_SPEED, move2=MOVE_WRAP, move3=MOVE_THUNDER_WAVE" if key == "Dratini" else ""
            emit(f"givemon SPECIES_{species.upper()}, {level}{moves}")
        if not egg:
            emit(f"bufferspeciesname STR_VAR_1, SPECIES_{species.upper()}")
        if key == "Dojo":
            emit("HorizonM164_DojoResult:")
        emit("goto_if_eq VAR_RESULT, MON_CANT_GIVE, HorizonM164_Full")
        if key == "Seller":
            emit("removemoney 500")
        if key.startswith("Revive"):
            emit("copyvar VAR_0x8008, VAR_RESULT", f"removeitem ITEM_{FOSSILS[key[6:]][0]}",
                 "copyvar VAR_RESULT, VAR_0x8008")
        else:
            emit(f"setflag {FLAGS[key]}")
        if egg:
            emit("playfanfare MUS_OBTAIN_ITEM", "waitfanfare", "goto HorizonM164_EggReceipt")
        else:
            emit("goto HorizonM164_GiftReceipt")

    for key, (name, lid, species, level, prompt) in GIFTS.items():
        # Leave Cut, Strength and the Shrine trial in front of the new gifts.
        label = {"Cynthia": "HorizonSinnoh_GiftCutDone", "Riley": "HorizonSinnoh_GiftStrengthDone",
                 "Dratini": "HorizonM84b_DenDone"}.get(key)
        commands = None
        if key == "Cynthia":
            commands = ("\tsetvar VAR_0x8004, 137\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
                        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM164_Cynthia\n")
        hook(key, name, lid, label=label, commands=commands)
        start(key)
        emit(f"goto_if_set {FLAGS[key]}, HorizonM164_Done")
        if key == "Bill":
            emit(f"goto_if_unset {FLAGS['MetBill']}, HorizonM164_Away")
        if key == "Dojo":
            emit("goto_if_defeated TRAINER_HORIZON_KOICHI, HorizonM164_Choose",
                 f'msgbox {text("Koichi", "KOICHI: My students train their fists and feet. Show us your style!")}, MSGBOX_DEFAULT',
                 f'trainerbattle_no_intro TRAINER_HORIZON_KOICHI, {text("Lost", "An excellent demonstration!")}',
                 "HorizonM164_Choose:")
        deliver(key, species, level, prompt)

    for region, (name, lid, group) in enumerate(LABS):
        code = [f"\tsetvar VAR_0x8004, {region}", "\tspecialvar VAR_RESULT, HorizonM5_GraduateChoice",
                f"\tgoto_if_eq VAR_RESULT, 0, HorizonM164_Lab{region}"]
        for choice, species in enumerate(group, 1):
            code.extend([f"\tgoto_if_eq VAR_RESULT, {choice}, HorizonM164_Skip{species}",
                         f"\tgoto_if_unset {FLAGS[species]}, HorizonM164_{species}", f"HorizonM164_Skip{species}:"])
            start(species)
            deliver(species, species, None, f"Congratulations, Champion! Would you like to raise {species} too?",
                    "Decline" + species, adoption=region)
            # YESNO overwrites VAR_RESULT. Restore the original choice before
            # resuming the professor's skip chain, including their usual script.
            emit(f"HorizonM164_Decline{species}:", "releaseall", f"setvar VAR_0x8004, {region}",
                 "specialvar VAR_RESULT, HorizonM5_GraduateChoice", f"goto HorizonM164_Skip{species}")
        hook("Lab" + str(region), name, lid, commands="\n".join(code + [f"HorizonM164_Lab{region}:\n"]))

    for key, name, lid, options in (
        ("Helix", "MtMoon_B2F_Frlg", 1, ("Helix", "Dome")),
        ("Amber", "PewterCity_Museum_1F_Frlg", 3, ("Amber",)),
        ("Skull", "Sinnoh_MINING_MUSEUM", 4, ("Skull", "Armor")),
        ("Psychic", None, 0, ("Psychic",)),
        ("Keystone", "Sinnoh_ROUTE_208", 10, ("Keystone",)),
    ):
        if name:
            hook(key, name, lid)
        start(key)
        for option in options:
            item = {"Psychic": "TM29", "Keystone": "ODD_KEYSTONE"}.get(option) or FOSSILS[option][0]
            line = {"Psychic": "MR. PSYCHIC: I knew you'd come. Take TM29 and teach Psychic to your partner.",
                    "Keystone": "I dug up this Odd Keystone. Try it at the Hallowed Tower on Route 209."}.get(
                        option, f"Take this {item.replace('_', ' ').title()} to a museum scientist in Pewter or Oreburgh!")
            if option == "Psychic":
                emit(f"goto_if_set {FLAGS[option]}, HorizonM164_Done")
            else:
                emit(f"goto_if_unset {FLAGS[option]}, HorizonM164_First{option}")
                if option == "Keystone":
                    emit(f"goto_if_set {FLAGS['Spiritomb']}, HorizonM164_Done")
                species = "NONE" if option == "Keystone" else FOSSILS[option][1].upper()
                replacement = f"Lost yours? Here, take another {item.replace('_', ' ').title()}!"
                emit(f"setvar VAR_0x8004, ITEM_{item}", f"setvar VAR_0x8005, SPECIES_{species}",
                     "specialvar VAR_RESULT, HorizonM5_NeedsQuestItem",
                     f"goto_if_eq VAR_RESULT, FALSE, HorizonM164_After{option}",
                     f"msgbox {text('Replace' + option, replacement)}, MSGBOX_DEFAULT",
                     f"goto HorizonM164_Give{option}", f"HorizonM164_First{option}:")
            # This expansion's EventScript_NoRoomForItem returns FALSE silently.
            # Preflight once so the post-giveitem failure path never adds a box.
            emit(f"msgbox {text(option, line)}, MSGBOX_DEFAULT", f"HorizonM164_Give{option}:",
                 f"checkitemspace ITEM_{item}, 1",
                 "goto_if_eq VAR_RESULT, FALSE, HorizonM164_BagFull", f"giveitem ITEM_{item}",
                 "goto_if_eq VAR_RESULT, FALSE, HorizonM164_End", f"setflag {FLAGS[option]}",
                 "goto HorizonM164_End", f"HorizonM164_After{option}:")
        emit("goto HorizonM164_Done")

    hook("Pewter", "PewterCity_Museum_1F_Frlg", 5, commands="\tgoto HorizonM164_Revive\n")
    hook("Oreburgh", "Sinnoh_MINING_MUSEUM", 5, commands="\tgoto HorizonM164_Revive\n")
    start("Revive")
    emit("setvar VAR_0x8008, FALSE")
    for key, (item, species) in FOSSILS.items():
        emit(f"checkitem ITEM_{item}", f"goto_if_eq VAR_RESULT, FALSE, HorizonM164_Next{key}",
             f"HorizonM164_Revive{key}::", "setvar VAR_0x8008, TRUE")
        deliver("Revive" + key, species, 20,
                f"I found traces of {species}! Revive it from your {item.replace('_', ' ').title()}?", "Next" + key)
        emit(f"HorizonM164_Next{key}:")
    emit("goto_if_eq VAR_0x8008, TRUE, HorizonM164_End", "goto HorizonM164_Empty")

    for key, (name, lid, request, offer, trade) in TRADES.items():
        hook(key, name, lid)
        start(key)
        article = "an" if request[0].lower() in "aeiou" else "a"
        prompt = text(key, f"Would you trade {article} {request} for my {offer}?")
        thanks = "HorizonM164_DoneText"
        repeat = "Done"
        if key == "Haunter":
            repeat = "Mindy"
            thanks = text(repeat, "MINDY: Fooled you! My Haunter held an Everstone. Take it off and use a Linking Cord "
                          "from a Poké Mart or department store to evolve Haunter without trading.")
        emit(f"goto_if_set {FLAGS[key]}, HorizonM164_{repeat}",
             f"ingame_trade INGAME_TRADE_{trade}, {prompt}, HorizonM164_End, HorizonM164_Wrong, {thanks}",
             f"setflag {FLAGS[key]}", "goto HorizonM164_End")

    start("Mindy")
    emit("msgbox HorizonM164_MindyText, MSGBOX_DEFAULT", "goto HorizonM164_End")

    hook("Drifloon", "Sinnoh_VALLEY_WINDWORKS_OUTSIDE", 1)
    # The released balloon has flag zero. Filter spawns without changing its
    # template, even on a camera reload following a successful catch.
    anchor = "    u16 graphicsId = objectEventTemplateLocal.graphicsId;"
    replace(tree / "src/event_object_movement.c", anchor, anchor + f"""
#ifdef HORIZON_M5_WORLD
    if (((mapGroup << 8) | mapNum) == MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE
     && objectEventTemplate->localId == 1 && FlagGet({FLAGS['Drifloon']}))
        return OBJECT_EVENTS_COUNT;
#endif""")
    dispatch(scripts / "horizon_m102.inc", "HorizonM102_HallowedTower",
             f"\tgoto_if_set {FLAGS['Spiritomb']}, HorizonM164_TowerEmpty\n\tcheckitem ITEM_ODD_KEYSTONE\n"
             "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM164_Spiritomb\n")
    emit("HorizonM164_TowerEmpty:", "lockall", "goto HorizonM164_Quiet")
    for key, level, line in (("Drifloon", 22, "The balloon tugs at your sleeve!"),
                             ("Spiritomb", 25, "The Odd Keystone fits. A voice echoes from inside the tower!")):
        start(key, face=key == "Drifloon")
        emit(f"playmoncry SPECIES_{key.upper()}, CRY_MODE_ENCOUNTER",
             f"msgbox {text(key, line)}, MSGBOX_DEFAULT", "waitmoncry", "closemessage",
             f"setvar VAR_0x8004, SPECIES_{key.upper()}", f"setvar VAR_0x8005, {level}",
             "setvar VAR_0x8006, 0", "setvar VAR_0x8007, 65", "specialvar VAR_RESULT, HorizonM5_PrepareLegendaryBattle",
             "goto_if_eq VAR_RESULT, 0, HorizonM164_End", "setflag FLAG_SYS_CTRL_OBJ_DELETE",
             "special BattleSetup_StartScriptedWildBattle", "clearflag FLAG_SYS_CTRL_OBJ_DELETE",
             "specialvar VAR_RESULT, GetBattleOutcome", "goto_if_ne VAR_RESULT, B_OUTCOME_CAUGHT, HorizonM164_End",
             f"setflag {FLAGS[key]}", "removeobject VAR_LAST_TALKED" if key == "Drifloon" else "removeitem ITEM_ODD_KEYSTONE",
             "goto HorizonM164_End")

    # The stock diploma has both backgrounds. Let the player revisit either.
    hook("Diploma", "LilycoveCity_CoveLilyMotel_2F", 1, commands=(
        "\tsetvar VAR_0x8004, 0\n\tspecialvar VAR_RESULT, HorizonM5_NationalComplete\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM164_Diploma\n"))
    start("Diploma")
    emit("setvar VAR_0x8004, 1", "specialvar VAR_RESULT, HorizonM5_NationalComplete",
         "goto_if_eq VAR_RESULT, TRUE, HorizonM164_Perfect",
         f'message {text("Diploma", "All 484 required species! Which diploma would you like to see?")}',
         "goto HorizonM164_Menu", "HorizonM164_Perfect:",
         f'message {text("Perfect", "All 493, even the Mythical Pokémon! Your Pokédex is complete. Which diploma would you like to see?")}',
         "HorizonM164_Menu:", "waitmessage",
         f'dynmultipush {text("National", "National")}, TRUE',
         f'dynmultipush {text("Hoenn", "Hoenn")}, FALSE',
         f'dynmultipush {text("Cancel", "Cancel")}, 2',
         "dynmultistack 0, 0, FALSE, 3, 0, TRUE, DYN_MULTICHOICE_CB_NONE",
         "goto_if_ge VAR_RESULT, 2, HorizonM164_End", "copyvar VAR_0x8004, VAR_RESULT",
         "closemessage", "special Special_ShowDiploma", "goto HorizonM164_End")
    path = tree / "src/diploma.c"
    replace(path, '#include "diploma.h"', '#include "diploma.h"\n#ifdef HORIZON_M5_WORLD\n#include "event_data.h"\n#endif')
    replace(path, "    if (HasAllMons())", "#ifdef HORIZON_M5_WORLD\n    if (gSpecialVar_0x8004 == TRUE)\n"
            "#else\n    if (HasAllMons())\n#endif")
    # Special_ShowDiploma suspends the caller. Resume it so release runs.
    replace(path, "        SetMainCallback2(CB2_ReturnToFieldFadeFromBlack);",
            "#ifdef HORIZON_M5_WORLD\n        SetMainCallback2(CB2_ReturnToFieldContinueScriptPlayMapMusic);\n"
            "#else\n        SetMainCallback2(CB2_ReturnToFieldFadeFromBlack);\n#endif")
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n\tdef_special HorizonM5_GraduateChoice\n"
           "\tdef_special HorizonM5_AdoptionLevel\n"
           "\tdef_special HorizonM5_GiveKenya\n\tdef_special HorizonM5_NationalComplete\n"
           "\tdef_special HorizonM5_NeedsQuestItem\n.endif")
    append(scripts / "horizon_world_championship.inc", ".ifdef HorizonM5Enabled\n" +
           "\n".join(body + dialogue.scripts) + "\n.endif")
    return dict(actors=actors, palettes=palettes, max_px=dialogue.max_width, flags=M164_FLAGS)
