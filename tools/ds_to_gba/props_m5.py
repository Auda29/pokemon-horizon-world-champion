"""M5 field interactions on the final, cropped regional layouts."""

from struct import pack_into, unpack_from

from .johto_living_m5 import EntranceReach, Terrain, grid_tile
from .kanto_living_m5 import Dialogue, NEUTRAL, kanto_maps, neighbors, point, read
from .pilot import append, write_json

PREFIX = "HorizonM102_"
# Read the existing regional receipts. Neither inspection changes the puzzle.
SURGE = ("HORIZON_KANTO_SURGE_SWITCH", "HorizonKanto_GetStoryFlag", 1)
# StoryReady is local to the release control room. The other HQ floors
# must be able to read the same receipt without running a story event.
TRIO = (159, "HorizonM5_GetSinnohStoryFlag", 1)


class Fixtures:
    def __init__(self, tree):
        self.tree = tree
        self.dialogue = Dialogue(tree)
        self.rooms = {}
        self.events = []
        self.scripts = {}
        self.layouts = {row["id"]: row for row in read(tree / "data/layouts/layouts.json")["layouts"]}

    def room(self, name):
        if name not in self.rooms:
            self.rooms[name] = read(self.tree / "data/maps" / name / "map.json")
        return self.rooms[name]

    def flush(self):
        for name, room in self.rooms.items():
            write_json(self.tree / "data/maps" / name / "map.json", room)
        self.rooms.clear()

    def stamp(self, name, xy, old, tile):
        """Change only the art on a solid wall or rock face."""
        layout = self.layouts[self.room(name)["layout"]]
        path = self.tree / layout["blockdata_filepath"]
        blocks = bytearray(path.read_bytes())
        offset = 2 * (xy[0] + xy[1] * layout["width"])
        block, = unpack_from("<H", blocks, offset)
        if block & 1023 != old or not block & 0xC00:
            raise ValueError(f"{name} {xy}: expected a solid backing for the sign")
        pack_into("<H", blocks, offset, block & ~1023 | tile)
        path.write_bytes(blocks)

    def bind(self, name, xy, script, *, previous=None, actor=False):
        room = self.room(name)
        table = room["object_events" if actor else "bg_events"]
        if previous is None:
            if any(point(e) == xy for k in ("object_events", "warp_events", "coord_events", "bg_events")
                   for e in room[k]):
                raise ValueError(f"{name} {xy}: fixture would mask an existing event")
            event = dict(type="sign", x=xy[0], y=xy[1], elevation=0, player_facing_dir="BG_EVENT_PLAYER_FACING_ANY")
            table.append(event)
        else:
            event, = (e for e in table if point(e) == xy)
            if event.get("script") != previous:
                raise ValueError(f"{name} {xy}: unexpected binding {event}")
        event["script"] = script
        self.events.append(dict(map=room["id"], room=name, x=xy[0], y=xy[1], script=script, actor=actor))

    def add(self, name, points, key, text, *, previous=None, actor=False, state=None, after=None, heal=False):
        script = PREFIX + key
        definition = text, actor, state, after, heal
        if key in self.scripts and self.scripts[key] != definition:
            raise ValueError(f"Inconsistent fixture {key}")
        if key not in self.scripts:
            self.scripts[key] = definition
            mode = "NPC" if actor and key != "TownMap" else "SIGN"
            body = ""
            if state:
                flag, special, done = state
                branch = self.dialogue.message(script + "Done", after, mode)
                arg = f"\tsetvar VAR_0x8004, {flag}\n" if flag is not None else ""
                body = (arg + f"\tspecialvar VAR_RESULT, {special}\n"
                        f"\tgoto_if_eq VAR_RESULT, {done}, {branch}\n")
            if heal:
                empty = self.dialogue.message(script + "Empty", "The healing machine is ready for a Pokémon.", mode)
                body = (f"\tgetpartysize\n\tgoto_if_eq VAR_RESULT, 0, {empty}\n"
                        "\tlockall\n\tplayfanfare MUS_HEAL\n\tfadescreenspeed FADE_TO_WHITE, 0\n\tspecial HealPlayerParty\n\tfadescreenspeed FADE_FROM_WHITE, 0\n\twaitfanfare\n")
            label = self.dialogue.text(script + "_Text", text)
            self.dialogue.scripts.append(f"{script}::\n{body}\tmsgbox {label}, MSGBOX_{mode}\n\tend")
        for xy in points:
            self.bind(name, xy, script, previous=previous, actor=actor)

    def finish(self):
        hoenn(self)
        self.flush()
        path = "data/scripts/horizon_m102.inc"
        (self.tree / path).write_text(".ifdef HorizonM5Enabled\n" + "\n\n".join(self.dialogue.scripts) + "\n.endif\n")
        append(self.tree / "data/event_scripts.s", f'\t.include "{path}"')
        return dict(events=self.events, text_labels=sorted(self.dialogue.texts), max_line_px=self.dialogue.max_width)


def kanto_signs(f):
    for room, xy, source, key, text in (
        ("PlayersHouse_1F", (6, 1), "TV", "RedTV", "Four boys follow a railway line on TV. A note from Red marks the next showing."),
        ("PlayersHouse_2F", (6, 5), "NES", "RedNES", "Red left a game in the NES. His high score fills every digit!"),
        ("PlayersHouse_2F", (11, 1), "Sign", "RedMemo", "Red's training log starts with one short trip. Pallet to Viridian, on foot."),
        ("RivalsHouse", (11, 1), "Bookshelf", "DaisyBooks", "Daisy's guide to grooming has a little ribbon marking the page on tails."),
        ("RivalsHouse", (12, 1), "Bookshelf", "BlueBooks", "Blue's battle notebooks fill the shelf. Every loss has a rematch date."),
        ("RivalsHouse", (9, 1), "Picture", "FamilyPhoto", "A family photo of Daisy and Blue. Grandpa Oak blinked!"),
        ("RivalsHouse", (6, 4), "TownMap", "TownMap", "Town Map. Take Route 1 to Viridian, then Route 22 west to the League."),
        ("ProfessorOaksLab", (6, 1), "LeftSign", "OakLeft", "OAK LAB FIELD GUIDE\nRecord the habitat with each sighting."),
        ("ProfessorOaksLab", (7, 1), "RightSign", "OakRight", "OAK LAB FIELD GUIDE\nCheck the time of day on a return visit."),
    ):
        f.add("PalletTown_" + room + "_Frlg", [xy], key, text, actor=source == "TownMap",
              previous=f"PalletTown_{room}_EventScript_{source}")
    f.add("PalletTown_Frlg", [(4, 7)], "RedHouse", "RED'S HOUSE\nPlease leave mail with his mother.")

    gyms = {
        "Pewter": ("Brock", "Boulder"), "Cerulean": ("Misty", "Cascade"), "Vermilion": ("Lt. Surge", "Thunder"),
        "Celadon": ("Erika", "Rainbow"), "Fuchsia": ("Janine", "Soul"), "Saffron": ("Sabrina", "Marsh"),
        "Viridian": ("Blue", "Earth"),
    }
    for city, (leader, badge) in gyms.items():
        name = city + "City_Gym_Frlg"
        statues = [point(e) for e in f.room(name)["bg_events"] if e.get("script") == NEUTRAL
                   and not (city == "Vermilion" and e["y"] != 17)]
        if len(statues) != 2:
            raise ValueError(f"{city}: expected two Gym statues")
        f.add(name, statues, city + "Statue", f"{city} Gym\nLeader {leader} - {badge} Badge", previous=NEUTRAL)
    f.add("SeafoamIslands_B4F_Frlg", [(30, 2), (14, 18)], "SeafoamGym",
          "Seafoam Islands Gym\nLeader Blaine - Volcano Badge", previous=NEUTRAL)
    for y in (10, 12, 14):
        for x in (1, 3, 5, 7, 9):
            if (x, y) == (5, 10):
                continue
            if y == 10:
                key, clue = "BinWire", "An empty bin. A wire runs toward the middle of this row."
            elif x == 5:
                key, clue = "BinHum", "Just trash. The hum gets louder toward the shutters."
            else:
                key, clue = "Bin", "Only scraps of paper. One reads, 'Breaker in the top row.'"
            f.add("VermilionCity_Gym_Frlg", [(x, y)], key, clue, previous=NEUTRAL, state=SURGE,
                  after="Just trash. The shutters are already open.")
    for x, y, key, text in (
        (1, 1, "CopycatPC", "Copycat's PC is playing a recording of someone typing."),
        (3, 5, "CopycatConsole", "It's a game console! One player copies every move the other makes."),
    ):
        f.add("SaffronCity_CopycatsHouse_2F_Frlg", [(x, y)], key, text, previous=NEUTRAL)
    for gate, west, east in (
        ("11_East", "A Diglett pops out by the cave!", "A fishing rod bends on the long pier."),
        ("12_North", "Lavender's radio mast catches the sun.", "A flock of Wingull skims the sea."),
        ("15_West", "Fuchsia's rooftops peek over the trees.", "Tall grass ripples along Route 15."),
        ("16_North", "Cyclists coast down the first slope.", "Celadon's rooftop machines gleam."),
        ("18_East", "A cyclist fights the uphill wind.", "A pond sparkles in Fuchsia."),
    ):
        for x, view in ((4, west), (8, east)):
            f.add(f"Route{gate}Entrance_2F_Frlg", [(x, 1)], f"Lookout{gate}{x}",
                  "Through the binoculars...\n" + view, previous=NEUTRAL)
    for xy, key, text in (
        ((2, 4), "Log", "The captain's log lies open. The last line trails off in a wave."),
        ((2, 3), "Chart", "A tide chart is tucked into the captain's log."),
        ((5, 3), "Bin", "A wastebasket full of lemon peels. The cabin smells fresher here."),
    ):
        f.add("SSAnne_CaptainsOffice_Frlg", [xy], "Captain" + key, text, previous=NEUTRAL)
    f.add("Route25_SeaCottage_Frlg", [(4, 5)], "BillPC",
          "Bill's computer shows a diagram of two linked transport pods.", previous=NEUTRAL)
    shop = "CeladonCity_DepartmentStore_3F_Frlg"
    for i, (x, y) in enumerate(((2, 8), (5, 8), (2, 11), (5, 11))):
        scene = ("A racing game is on TV. The two bikes finish in a tie!",
                 "On TV, a tiny spaceship dodges a shower of rocks.",
                 "A puzzle game fills the TV. One more block would clear the screen!",
                 "The TV shows a tennis match. The ball just hit the camera!")[i]
        f.add(shop, [(x, y)], f"StoreTV{i}", scene, previous=NEUTRAL)
        f.add(shop, [(x-1, y)], "StoreNES", "A Super NES is wired to the TV. Both controllers are warm.", previous=NEUTRAL)
    f.add(shop, [(0, 4), (2, 4)], "StorePoster", "GAME DEMOS\nPlease take turns with the controllers.", previous=NEUTRAL)
    for x in (10, 11, 12):
        f.bind("CeladonCity_DepartmentStore_Roof_Frlg", (x, 3),
               "LilycoveCity_DepartmentStoreRooftop_EventScript_VendingMachine", previous=NEUTRAL)
    studio = "CeladonCity_Condominiums_3F_Frlg"
    f.add(studio, [(7, 12), (8, 12)], "Studio", "GAME DEVELOPMENT ROOM\nPlease save your work before leaving.",
          previous=NEUTRAL)
    for x, y, key, text in (
        (0, 9, "Artist", "The artist's screen shows a tiny sprite. Each square is a single pixel."),
        (4, 9, "Composer", "A tune loops on the computer. Just four notes, but they're catchy!"),
        (0, 12, "Coder", "A program is running on the PC. A little hero keeps walking into a wall."),
    ):
        # A developer sits south of each keyboard. The artist's desk is
        # boxed in on the north as well, so use its open right end.
        points = [(x, y), (x + 1, y)]
        for event in f.room(studio)["bg_events"]:
            if point(event) in points:
                event["player_facing_dir"] = "BG_EVENT_PLAYER_FACING_ANY"
                if point(event) == (0, 9):
                    event["x"] = 2
                    points[0] = (2, 9)
        f.add(studio, points, "Studio" + key, text, previous=NEUTRAL)
    elevator = f.room("CeladonCity_DepartmentStore_Elevator_Frlg")["bg_events"]
    panel, = (e for e in elevator if point(e) == (4, 1) and e["script"] == elevator[0]["script"])
    elevator.remove(panel)
    island = "CinnabarIsland_Frlg"
    for old, new, tile, key, text in (
        ((12, 3), (12, 6), 0x5E, "Cliff", "CINNABAR ISLAND\nKeep clear of unstable rock."),
        ((9, 9), (7, 10), 0x63, "Ash", "ERUPTION RECOVERY AREA\nFollow the marked path."),
        ((10, 9), (10, 10), 0x63, "Rest", "CINNABAR REST STOP\nWatch for loose ash on the road."),
        ((22, 5), (21, 5), 0x64, "Gym", "CINNABAR GYM RELOCATED\nSee Blaine at the Seafoam Islands."),
    ):
        e, = (e for e in f.room(island)["bg_events"] if point(e) == old)
        e.update(x=new[0], y=new[1])
        f.stamp(island, new, tile, 1)
        f.add(island, [new], "Cinnabar" + key, text, previous=NEUTRAL)


def kanto_equipment(f):
    # field_control_avatar.c dispatches these behaviours only in IS_FRLG.
    # Emerald already supports MB_PC. Leave storage and explicit BG scripts alone.
    terrain = Terrain(f.tree)
    for name, room in kanto_maps(f.tree).items():
        if not name.endswith("_Frlg") or room["map_type"] not in ("MAP_TYPE_INDOOR", "MAP_TYPE_UNDERGROUND"):
            continue
        grid = terrain.grid(room["layout"])
        width, _, blocks = grid[:3]
        accessible = None
        occupied = {point(e) for k in ("bg_events", "object_events", "warp_events", "coord_events") for e in room[k]}
        for i, block in enumerate(blocks):
            xy = i % width, i // width
            if not block & 0xC00 or xy in occupied:
                continue
            behavior = grid_tile(grid, xy)[1]
            if behavior not in (0xA5, 0xA6, 0xA7, 0xAD, 0xAF):
                continue
            if accessible is None:
                warps = {point(e) for e in room["warp_events"]}
                fixed = {point(e) for e in room["object_events"] if "WANDER" not in e["movement_type"]}
                accessible = EntranceReach(grid, warps, [], {1: fixed}, {}).reachable - occupied
            if not neighbors(xy) & accessible:
                continue
            if name.startswith("PalletTown_"):
                key, text = (("OakLights", "Green, amber, green. Oak's receiver blinks with each new Pokédex entry.")
                             if behavior == 0xAD else
                             ("OakMachine", "The scanner turns a Poké Ball slowly. A heartbeat pulses on the dial."))
            elif behavior == 0xA6:
                key, text = "Phone", "A dial tone. Someone has worn the numbers off the redial button."
            elif behavior == 0xA7:
                if name.startswith("Pewter"):
                    key, text = "MuseumPC", "A computer model puts a coat of feathers on a fossil skeleton."
                elif name.startswith("Rocket"):
                    key, text = "RocketPC", "A list of radio frequencies scrolls past. The sender's name is missing."
                else:
                    key, text = "SilphPC", "The computer shows a cutaway view of a Poké Ball. So many tiny parts!"
            elif name.startswith("PowerPlant"):
                key, text = "Meter", "A needle quivers on the generator's voltage gauge."
            elif name.startswith("Rocket"):
                key, text = "Relay", "A relay clicks twice. An answering click comes from the next rack."
            elif name.startswith("Route25"):
                key, text = "BillLights", "Bill's transporter lights blink in pairs. Both ends are connected."
            elif name.startswith("Vermilion"):
                key, text = "ShutterLamp", "Each lamp is wired to the shutters. The cable runs under the bins."
            else:
                key, text = "SilphLights", "The green lights on the test bench flicker in perfect sequence."
            f.add(name, [xy], key, text)


def johto(f):
    def add(name, points, key, text, **kwargs):
        f.add("Johto_" + name, points, key, text, **kwargs)

    add("NewBarkTown", [(12, 7)], "LabDoor", "A side door to the lab. Please use the main entrance.")
    add("Route34", [(23, 50)], "DayCareDoor", "Day Care service entrance. Please use the front door.")
    lab = "NewBarkTown_ElmsLab"
    f.bind("Johto_" + lab, (3, 1), "EventScript_PC")
    add(lab, [(4, 1)], "ElmMonitor", "Elm's screen shows a tiny pulse inside an Egg. It's getting faster!")
    add(lab, [(3, 4), (4, 4)], "ElmConsole", "Elm's computer is counting the steps it takes for an Egg to hatch.")
    add(lab, [(1, 2), (2, 2)], "ElmHeal", "The machine has restored your party to full health.", heal=True)
    add(lab, [(1, 4), (2, 4)], "ElmMachine", "A lamp shines through an empty shell. Every tiny pore casts a shadow.")
    add(lab, [(x, 1) for x in range(8, 12)], "ElmFiles", "Elm's journals compare markings on Eggs from different parts of Johto.")
    add(lab, [(x, 8) for x in range(1, 5)], "ElmBooks", "A book on baby Pokémon. A tiny footprint smudges the last page.")
    add(lab, [(x, 8) for x in range(8, 12)], "ElmNotes", "Oak's notes. Two Eggs of the same size can hatch days apart.")
    add(lab, [(11, 4)], "ElmBin", "The bin is full of strips of graph paper. Each has a tiny spike.")
    add("NewBarkTown_PlayersHouse_2F", [(10, 1)], "BedroomClock", "The hands on the wall clock tick in time with the wind outside.")
    add("NewBarkTown_PlayersHouse_2F", [(5, 1), (6, 1)], "BedroomBooks", "A guide to exploring Johto opens right to the map of Route 29.")
    add("NewBarkTown_ElmsHouse", [(0, 1), (1, 1)], "ElmHome", "A family cookbook. Elm has filled a whole margin with hatch times.")
    add("NewBarkTown_NeighborsHouse", [(9, 1), (10, 1)], "NeighborBooks", "An old wind atlas shows the sea breeze blowing over New Bark Town.")
    add("Route30_MrPokemonsHouse", [(3, 4)], "Coins", "Old coins are sorted by region. One bears the outline of a tower.")
    add("Route30_MrPokemonsHouse", [(x, 1) for x in range(1, 5)], "Magazines",
        "Mr. Pokémon has circled every mention of a strange Egg in these journals.")
    add("VioletCity_School", [(4, 1), (5, 1)], "Blackboard", "On the blackboard, a Pidgey dodges a Ground move. Flying types are immune!")
    add("VioletCity_School", [(0, 2), (1, 2)], "SchoolBooks", "The class field guide has a pressed Bellsprout leaf on the cover.")
    for city in ("CherrygroveCity", "VioletCity", "AzaleaTown", "GoldenrodCity", "EcruteakCity",
                 "OlivineCity", "CianwoodCity", "MahoganyTown", "BlackthornCity", "Route32", "IndigoPlateau"):
        room = city + "_PokemonCenter_1F"
        clock = {"GoldenrodCity": (1, 1), "IndigoPlateau": (14, 9)}.get(city, (3, 1))
        add(room, [clock], "CenterClock", "The wall clock ticks softly. The night shift is marked on its face.")
        if clock == (3, 1):
            add(room, [(1, 1)], "CenterBooks", "A handbook on status conditions. A Burn can weaken physical attacks.")
            add(room, [(2, 1)], "CenterCare", "A guide to party care. A visit to the nurse restores a move's PP, too.")
    for room, leader, x, right, y in (
        ("VioletCity_Gym", "Falkner", 6, 12, 17), ("AzaleaTown_Gym", "Bugsy", 9, 13, 42),
        ("AzaleaTown_GymArena", "Bugsy", 9, 13, 42), ("GoldenrodCity_Gym", "Whitney", 7, 11, 20),
        ("EcruteakCity_Gym", "Morty", 7, 13, 44), ("OlivineCity_Gym", "Jasmine", 5, 11, 18),
        ("CianwoodCity_Gym", "Chuck", 7, 13, 14), ("MahoganyTown_Gym", "Pryce", 10, 14, 26),
        ("MahoganyTown_GymRoom2", "Pryce", 10, 14, 26), ("MahoganyTown_GymLeaderRoom", "Pryce", 10, 14, 26),
        ("BlackthornCity_Gym", "Clair", 17, 23, 55),
    ):
        city = room.split("_")[0].removesuffix("Town").removesuffix("City")
        add(room, [(x, y), (right, y)], leader + "Statue", f"{city} Gym\nLeader {leader}")
    add("SproutTower_1F", [(8, 16), (12, 16)], "SproutStone", "The stone Bellsprout leans just like the swaying pillar.")
    add("SproutTower_2F", [(12, 16)], "SproutWood", "The figure's roots curl around a carving of the tower.")
    add("SproutTower_3F", [(5, 17), (17, 17), (8, 3), (14, 3)], "SproutGold",
        "Candlelight glints on the statue. Its leaves seem to bend in the breeze.")
    # The donor's painting at (11,1) lies behind the wall and Elder Li.
    add("SproutTower_3F", [(10, 2), (12, 2)], "SproutPainting",
        "A painting of a towering Bellsprout. Its stem becomes the central pillar.")
    for room, points, key, text in (
        ("GoldenrodCity", [(50, 22)], "CityBin", "A crumpled train timetable lies at the bottom of the bin."),
        ("NationalPark", [(14, 42), (34, 42)], "ParkBin", "Only dry leaves. Someone swept the path this morning."),
        ("AzaleaTown_KurtsHouse", [(5, 1)], "Celebi", "A tiny wooden Celebi. The grain follows the curve of its wings."),
        ("AzaleaTown_KurtsHouse", [(2, 1), (3, 1)], "Apricorns", "Kurt's sketches show how to hollow an Apricorn without splitting it."),
        ("AzaleaTown_KurtsHouse", [(11, 1)], "KurtClock", "An old clock with a polished Apricorn for a pendulum."),
        ("AzaleaTown_KurtsHouse", [(9, 1), (10, 1)], "KurtPhoto", "A photo of Kurt and Professor Oak, both much younger."),
        ("Route34_DayCare", [(2, 1), (3, 1)], "DayCare", "A ledger of daily walks. Some Pokémon covered twice the usual distance!"),
        ("Route34_DayCare", [(4, 1), (5, 1)], "DayCareEgg", "An illustrated chart shows how to cradle an Egg on a long walk."),
        ("BurnedTower_1F", [(11, 22), (19, 22)], "BurnedStone", "The fire left a dark line across the stone. Three paw prints lie below it."),
        ("EcruteakCity_DanceTheater", [(10, 8), (11, 8)], "DancePanel", "Five fans unfold across the painted panel, each in a different color."),
        ("DragonsDen_1F", [(27, 46), (35, 46), (27, 36), (35, 36), (29, 4), (33, 4)], "Den",
         "A dragon coils around the stone. Its eyes follow the path to the shrine."),
        ("DragonsDen_Shrine", [(4, 15), (8, 15)], "Shrine", "Two dragons bow to each other. Both have lowered their claws."),
        ("IndigoPlateau", [(x, y) for x in (8, 14) for y in (7, 10, 13)], "Plateau", "League challengers have polished the stone smooth for luck."),
        ("IndigoPlateau_PokemonCenter_1F", [(5, 12), (5, 15), (30, 9), (30, 6), (34, 6), (34, 9)], "Hall",
         "A line of stone sentries stands guard over the road to the Elite Four."),
        ("RadioTower_ObservationDeck", [(10, 5), (11, 5), (12, 5)], "RadioDrinks", "The vending machine has sold out. A sticker advertises the morning show."),
        ("RadioTower_3F", [(x, 9) for x in range(25, 32)], "RadioGate", "A sliding partition separates the studio from the broadcast equipment."),
        ("RocketHQ_B1F", [(39, 1), (30, 1), (38, 6), (34, 19)], "RocketPanel", "The buttons are painted on! The real controls must be elsewhere."),
        ("RocketHQ_B1F", [(31, 11), (38, 15)], "RocketSwitch", "The panel is wired to a row of Persian statues. The switch is stuck."),
        ("RocketHQ_B1F", [(45, 7), (45, 2), (24, 2), (27, 20), (45, 20)], "Persian", "A tiny lens glints inside the Persian statue's eye."),
        ("RocketHQ_B3F", [(11, 12), (12, 12), (13, 12)], "RocketDoor", "A steel door with two worn keypads. A red R is stamped on each one."),
        ("IcePath_B1F", [(5, 12), (5, 13)], "IceNotice", "An icy notice shows how a boulder can stop a long slide."),
    ):
        add(room, points, key, text)

# Each volume spans a pair of shelf tiles. The three floors cover field
# studies, the lake legends and the origin myths respectively.
LIBRARY = {
    1: [
        "A sailor's diary. The iron in the sand clung to the compass needle.",
        "A field guide to Shellos. The drawings change color east of Mt. Coronet.",
        "A Canalave tide table. A child has drawn a Finneon at every high tide.",
        "A study of honey trees. One observer waited a week for a single Munchlax.",
        "An Oreburgh notebook. A fern left its shape in coal long after it died.",
        "A guide to Sinnoh berries. The page on Poffins smells faintly sweet.",
        "An old chart shows the route from Canalave to Iron Island.",
        "A sketch of a Riolu reading the aura of a stranger on the dock.",
        "A worn atlas. The spine splits Sinnoh in two, right along Mt. Coronet.",
        "A book on migration. Each spring, the first Starly returns to the same roof.",
        "A log of lighthouse signals. One distant flash came from a Pokémon at sea.",
    ],
    2: [
        "The lake of knowledge. The first sunrise found Uxie already awake.",
        "A tale of Uxie. A traveler saw its open eyes and forgot the road home.",
        "A pupil drew Uxie with closed eyes. The rest of the page is blank.",
        "An old verse asks what use memory is without someone to remember.",
        "The lake of emotion. Mesprit laughed and a child laughed in reply.",
        "Tears fell into Lake Verity. Mesprit knew at once whose tears they were.",
        "A fisher heard singing on the lake. No two people heard the same song.",
        "A story from Twinleaf says that joy can cross water faster than a boat.",
        "The lake of will. Azelf watched a seedling push through solid rock.",
        "A legend tells of Azelf giving a weary traveler the will to rise again.",
        "Three lamps burn on the shore. In the water they share a single flame.",
        "Three caves, three lakes. A mapmaker drew one heartbeat beneath them all.",
        "A Celestic rubbing shows three small shapes circling a single bright point.",
        "A tale of a lake that kept its mirror still through a winter storm.",
        "A child asked which lake came first. The elder drew a circle in the sand.",
        "An old warning says the lakes grow silent when the mountain stirs.",
        "A song from Snowpoint. Three notes for three lake guardians.",
        "A scrap of paper marks the last page. Three small stars are drawn on it.",
    ],
    3: [
        "A creation myth. Before there was a sky, an Egg turned in the darkness.",
        "The first heartbeat of Dialga gave one moment a place after another.",
        "Palkia stretched the sky until the stars had room to shine.",
        "A faded drawing shows a third shadow on the far side of the world.",
        "A legend of Giratina. In still water, even a mountain can hang upside down.",
        "A temple record. The oldest stones on Mt. Coronet bear no tool marks.",
        "A Sinnoh folk tale. People once shared a single language with Pokémon.",
        "An old custom. Return the bones of a meal to the water and life begins anew.",
        "A story of a lonely hunter. He laid down his sword and heard the forest sing.",
        "The Original One. A thousand fine lines radiate from its ring.",
        "A final verse. Time flows, space opens, and three small lights find a home.",
    ],
}


def sinnoh(f):
    def add(name, points, key, text, **kwargs):
        f.add("Sinnoh_" + name, points, key, text, **kwargs)

    lab = "SandgemTown_RowansLab"
    f.bind("Sinnoh_" + lab, (3, 1), "EventScript_PC")
    add(lab, [(4, 1)], "RowanMonitor", "Rowan's screen compares the weight of a Turtwig before and after evolution.")
    add(lab, [(6, 1), (7, 1), (8, 1), (9, 1)], "RowanDesk",
        "Rowan has underlined one question. Why do some Pokémon never evolve?")
    add(lab, [(1, 1), (0, 2), (0, 3)], "RowanCase",
        "The case holds shells from the same Pokémon at three stages of growth.")
    add(lab, [(2, 2)], "RowanPlant", "A tag on the plant reads, 'Sample from Eterna Forest.'")
    add(lab, [(11, 2), (12, 3)], "RowanFiles", "Stacks of reports from Rowan's assistants. Each records an evolution.")
    add(lab, [(9, 4), (10, 4)], "RowanSpecimens", "A tray of stones. One gives off heat even through the glass.")
    add(lab, [(0, 6), (1, 6), (0, 7), (1, 7)], "RowanBooks",
        "Rowan's early papers trace the changes from Shinx to Luxray.")
    add(lab, [(2, 6), (3, 6), (2, 7), (3, 7)], "RowanTrade",
        "A research journal describes a Kadabra that evolved during a trade.")
    add(lab, [(10, 6), (11, 6), (10, 7), (11, 7), (12, 7)], "RowanMachine",
        "A scanner measures the energy a Pokémon gives off as it evolves.")
    add(lab, [(1, 9), (0, 10), (1, 10), (0, 11), (1, 11)], "RowanStation",
        "A field microscope. Tiny scales from a Beautifly sparkle under the lens.")
    add(lab, [(11, 9), (11, 10), (11, 11), (12, 11)], "RowanStationEast",
        "An assistant's desk. The Lake Verity samples are sorted by depth.")
    add(lab, [(12, 9), (3, 12)], "RowanPot", "A little plant is growing in a jar of soil from the lake shore.")

    # Morti sign coordinates mark the walkable foot of each shelf. Bind the
    # actual bookcase one tile up, including the shelf behind the 2F reader.
    shelves = {
        1: ((1, (0, 5, 7, 10, 12)), (5, (0, 2, 10, 12)), (8, (2, 10))),
        2: ((1, (6, 8, 10, 12)), (4, (0, 2, 10, 12)), (7, (0, 2, 10, 12)), (10, (0, 2, 4, 8, 10, 12))),
        3: ((1, (4, 6, 8, 10, 12)), (4, (0, 2, 10, 12)), (7, (0, 12))),
    }
    for floor, rows in shelves.items():
        anchors = [(x, y) for y, row in rows for x in row]
        for (x, y), story in zip(anchors, LIBRARY[floor], strict=True):
            add(f"CANALAVE_LIBRARY_{floor}F", [(x, y), (x + 1, y)], f"Book{floor}_{x}_{y}", story)

    for points, key, text in (
        ([(3, 4), (5, 4), (6, 4)], "Core", "A drill core from Oreburgh Mine. Count the thin seams of coal between layers."),
        ([(3, 7), (4, 7), (6, 7)], "Fossil", "A fossil skull from the mine. The thick dome once protected a Cranidos."),
        ([(17, 1)], "Lamp", "Each miner's lamp has a number. An empty hook means someone is below."),
        ([(19, 1), (20, 1)], "Tools", "A geologist's tools. The smallest brush is for cleaning fossil teeth."),
        ([(24, 1), (25, 1)], "Shield", "The Armor Fossil fits the outline of a Shieldon's head."),
        ([(26, 1), (27, 1)], "Amber", "A sliver of amber holds a leaf from a forest that grew here long ago."),
        ([(27, 3), (27, 4)], "Drill", "An old survey drill. Its hollow tip lifted whole columns of rock."),
        ([(27, 6), (27, 7)], "Lab", "A lab notebook records a faint pulse inside a piece of fossilized bone."),
        ([(22, 3)], "Coal", "A lump of coal from Oreburgh Mine. A fern leaf is pressed into one side."),
    ):
        add("MINING_MUSEUM", points, "Oreburgh" + key, text)

    for room, points, key, before, after in (
        ("1F", [(43, 13)], "Lobby", "Staff notice. Report all energy readings to the laboratory.",
         "The sign-in sheet ends abruptly. Nobody signed out."),
        ("2F", [(x, 2) for x in range(39, 47)], "Orders", "Galactic terminal. Lake samples received. Forward results to the lab.",
         "Galactic terminal. All three signals lost. The lab has gone offline."),
        ("2F", [(32, 18), (10, 19)], "Memo", "A memo from Cyrus orders the team to prepare for a trip to Mt. Coronet.",
         "The departure log ends with one destination. Mt. Coronet."),
        ("2F", [(40, 13), (42, 11), (43, 11)], "Energy", "Three lines pulse on the monitor. Each has a different rhythm.",
         "All three lines have gone flat. The power draw has stopped."),
        ("3F", [(7, 19)], "Office", "Access log. Cyrus has transferred the lake files to his office.",
         "The files are gone. Only an empty folder remains."),
        ("4F", [(22, 14), (2, 2)], "Cyrus", "A diagram links three crystals into a chain. The last link is circled.",
         "A single file remains. The Red Chain was taken to Mt. Coronet."),
        ("CONTROL_ROOM", [(9, 10), (3, 4), (15, 4), (12, 5)], "Control",
         "Containment monitor. Three life signs. The release control is separate.",
         "Containment monitor. All cages open. No life signs remain inside."),
        ("LABORATORY", [(11, 9), (12, 9), (18, 9), (19, 9)], "Lab",
         "Galactic lab log. The three lake Pokémon are still calling to each other.",
         "The final log shows three signals leaving the lab at the same instant."),
        ("LABORATORY", [(22, 9), (23, 9), (26, 9), (27, 9), (30, 9), (31, 9)], "Crystals",
         "A lab terminal shows three crystals. A red chain is forming between them.",
         "The crystal chamber is empty. The extraction program has stopped."),
    ):
        # The facility bank retains the laboratory's panel graphics but
        # several floors lost their consoles. Mark the solid wall faces,
        # leaving the walkable strip at the foot of the lab walls clear.
        name = "GALACTIC_HQ_" + room
        for index, xy in enumerate(points):
            if key == "Lobby" or (key == "Control" and xy == (9, 10)):
                continue
            old = 0x219 if room == "LABORATORY" else 0x220 if xy in ((32, 18), (15, 4), (12, 5)) else 0x221
            f.stamp("Sinnoh_" + name, xy, old, 0x2B8 + index % 2)
        if key == "Lab":
            points += [(x, 8) for x in (8, 9, 14, 15, 16)]
        add(name, points, "Galactic" + key, before, state=TRIO, after=after)

    for room, points, leader, hint in (
        ("OREBURGH_CITY_GYM", [(4, 12), (8, 12)], "Roark", "Rock types stand firm here."),
        ("ETERNA_CITY_GYM", [(4, 16), (8, 16)], "Gardenia", "Watch the hands of the clock."),
        ("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", [(0, 6), (10, 6)], "Fantina", "Follow the light through the dark."),
        ("VEILSTONE_CITY_GYM", [(4, 24), (7, 24)], "Maylene", "A steady stance wins the bout."),
        ("PASTORIA_CITY_GYM", [(0, 17), (16, 17)], "Crasher Wake", "Watch the water level."),
        ("CANALAVE_CITY_GYM", [(15, 20), (19, 20)], "Byron", "Steel is forged under pressure."),
        ("SNOWPOINT_CITY_GYM", [(4, 24), (12, 24)], "Candice", "Plan each slide before you move."),
        *((f"SUNYSHORE_CITY_GYM_ROOM_{i}", [(0, 17), (9, 17)], "Volkner", "Watch how the gears turn.") for i in (1, 2, 3)),
    ):
        add(room, points, leader.replace(" ", "") + "Statue", f"Gym Leader {leader}\n{hint}")

    for n, xs, floor in (("1F", [(9, 1), (6, 11)], "Welcome desk and store directory"),
                         ("2F", [(4, 1)], "Trainer supplies"), ("3F", [(8, 1)], "Technical Machines"),
                         ("4F", [(4, 1)], "Gifts and souvenirs"), ("5F", [(8, 1), (2, 2)], "Rest area"),
                         ("B1F", [(9, 1), (6, 11)], "Food and fresh produce")):
        add("VEILSTONE_STORE_" + n, xs, "Veilstone" + n, f"VEILSTONE STORE {n}\n{floor}")
    for floor in (1, 2):
        add(f"PASTORIA_CITY_OBSERVATORY_GATE_{floor}F", [(3, 1)], "MarshView",
            "Through the binoculars...\nA Wooper pops up between the reeds!")
    hall = "CONTEST_HALL_LOBBY"
    for i, x in enumerate((3, 5, 7, 23, 25, 27)):
        winner = ("a dancing Buneary", "a soaring Staravia", "a proud Piplup", "a twirling Roselia",
                  "a grinning Pachirisu", "a bowing Gardevoir")[i]
        add(hall, [(x, 1)], f"Portrait{i}", f"A winning portrait of {winner}. A ribbon lines the frame.")
    add(hall, [(23, 5), (23, 9), (27, 5), (27, 9)], "Blender", "A Berry Blender on display. The lid still smells sweet.")
    add(hall, [(18, 3), (30, 1)], "Scores", "The judges awarded a perfect score for a last-second turn!")
    for room, points, key, text in NOTICES:
        add(room, points, key, text)


# A few donor signs point at ordinary grass, behind a wall or onto a
# scripted door in Horizon. Use the nearest surviving fixture instead.
NOTICES = [
    ("VerityLakefront", [(1, 6)], "Verity", "LAKE VERITY\nPlease leave the reeds undisturbed."),
    ("SandgemTown", [(18, 8)], "Sandgem", "Sandgem field station\nVisitors may bring their notes to Rowan."),
    ("SandgemTown", [(14, 20)], "Shore", "Watch the tide. Shellos feed along the edge of the sand."),
    ("JUBILIFE_CITY", [(56, 36)], "Jubilife", "JUBILIFE CITY\nEast to Route 203 and Oreburgh Gate."),
    ("JUBILIFE_CITY", [(52, 16)], "Broadcast", "JUBILIFE TV\nPlease turn off all radios in the studio."),
    ("CANALAVE_CITY", [(6, 30)], "Canalave", "CANALAVE LIBRARY\nPlease return books dry."),
    ("CANALAVE_CITY", [(24, 52)], "Harbor", "Harbor notice. Give mooring lines plenty of room at high tide."),
    ("OREBURGH_CITY", [(52, 22)], "MineTown", "Oreburgh Museum\nDonations of local fossils welcome."),
    ("OREBURGH_CITY", [(48, 0)], "NorthPass", "ROUTE 207\nLoose gravel on the mountain road."),
    ("ETERNA_CITY", [(17, 17)], "Eterna", "ETERNA CITY\nThe oldest trees here predate the town."),
    ("HEARTHOME_CITY", [(11, 12)], "Hearthome", "HEARTHOME CITY\nThe heart of Sinnoh's Contest circuit."),
    ("HEARTHOME_CITY", [(46, 10)], "Square", "AMITY SQUARE\nPlease pick up after your Pokémon."),
    ("HEARTHOME_CITY", [(45, 17), (31, 39)], "Contest", "Contest bulletin. Keep ribbons dry and brush them before each show."),
    ("PASTORIA_CITY", [(29, 41)], "Pastoria", "Pastoria marsh survey\nPlease report migrating flocks."),
    ("PASTORIA_CITY_MART", [(0, 4)], "MarshMart", "A guide to marsh supplies. Keep an Antidote handy in the tall grass."),
    ("VEILSTONE_CITY", [(21, 20), (43, 22)], "Veilstone", "VEILSTONE CITY\nA city carved from the mountainside."),
    ("VEILSTONE_CITY", [(33, 47), (38, 47)], "Meteorite", "Veilstone meteorite survey\nLeave the stones where they fell."),
    ("VISTA_LIGHTHOUSE", [(6, 1)], "Vista", "Through the telescope, sunlight glints on the distant Pokémon League."),
    ("ETERNA_FOREST", [(16, 77), (64, 64)], "Forest", "ETERNA FOREST\nWurmple hang by silk threads overhead."),
    ("SOLACEON_RUINS_ROOM_1", [(3, 2), (4, 2), (5, 2)], "RuinsEntry", "Each letter has a single staring eye. The marks resemble Unown."),
    ("SOLACEON_RUINS_ROOM_7", [(5, 2), (6, 2), (7, 2)], "RuinsEnd", "The last inscription links the shapes of friendship and understanding."),
    ("OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM", [(4, 1)], "Chateau", "A cold draft slips through the wall. Something crackles in the next room."),
    ("VALOR_LAKEFRONT", [(25, 59)], "Valor", "LAKE VALOR\nKeep voices low along the shore."),
    ("ACUITY_LAKEFRONT", [(21, 52)], "Acuity", "LAKE ACUITY\nThin ice can hide under fresh snow."),
    ("ROUTE_203", [(23, 11), (46, 13)], "Route203", "ROUTE 203\nJubilife City west. Oreburgh Gate east."),
    ("ROUTE_204_SOUTH", [(4, 9), (14, 18)], "Route204", "ROUTE 204\nRavaged Path leads to Floaroma."),
    ("ROUTE_205_SOUTH", [(20, 55)], "Wind", "ROUTE 205\nFollow the breeze to Valley Windworks."),
    ("ROUTE_205_NORTH", [(35, 16), (6, 9)], "Route205", "ROUTE 205\nEterna Forest west. Eterna City east."),
    ("ROUTE_207", [(8, 22), (53, 7), (25, 4)], "Route207", "ROUTE 207\nOreburgh City south. Mt. Coronet east."),
    ("ROUTE_208", [(55, 14), (7, 21), (49, 14)], "Route208", "ROUTE 208\nHearthome lies east of Mt. Coronet."),
    ("ROUTE_209", [(58, 47), (59, 47), (58, 48), (59, 48)], "HallowedTower", "The Hallowed Tower has a deep hollow where a stone once rested."),
    ("ROUTE_210_SOUTH", [(26, 86)], "Route210", "ROUTE 210\nTall grass hides the next bend."),
    ("ROUTE_210_NORTH", [(83, 3)], "Fog", "Fog settles quickly on the road to Celestic Town. Stay near the railing."),
    ("ROUTE_211_WEST", [(30, 14), (1, 16)], "WestSlope", "ROUTE 211\nWest to Eterna City."),
    ("ROUTE_211_EAST", [(5, 11), (26, 13)], "EastSlope", "ROUTE 211\nEast to Celestic Town."),
    ("ROUTE_212_NORTH", [(11, 89)], "Garden", "ROUTE 212\nKeep to the Trophy Garden path."),
    ("POKEMON_MANSION_MAIDS_ROOM", [(4, 2), (12, 2), (20, 2)], "Mansion", "A duty roster. Even the garden statues get a morning polish."),
    ("POKEMON_MANSION_OFFICE", [(9, 6)], "MansionDesk", "A guest book. Each visitor seems to have seen a different Pokémon outside."),
    ("ROUTE_212_SOUTH", [(124, 10), (70, 13), (78, 17)], "Mud", "ROUTE 212\nHeavy rain ahead. Watch for mud."),
    ("ROUTE_213", [(27, 30), (66, 16)], "Route213", "ROUTE 213\nPastoria west. Lake Valor east."),
    ("ROUTE_214", [(13, 15), (26, 76)], "Route214", "ROUTE 214\nVeilstone north. Lake Valor south."),
    ("ROUTE_215", [(41, 13)], "Rain", "ROUTE 215\nRain makes the bridges slippery."),
    ("ROUTE_216", [(89, 25)], "Route216", "ROUTE 216\nA lodge offers shelter from snow."),
    ("ROUTE_216_HOUSE", [(8, 2), (9, 2)], "Lodge", "Dry blankets are stacked here for travelers caught in the snow."),
    ("ROUTE_217", [(4, 14)], "Route217", "ROUTE 217\nFollow the markers to Lake Acuity."),
    ("ROUTE_221", [(84, 17)], "Route221", "ROUTE 221\nA warm breeze blows off the sea."),
    ("ROUTE_221_HOUSE", [(3, 1)], "LodgeBooks", "An old ledger lists Pokémon by level. A different number is circled each day."),
    ("ROUTE_222", [(84, 18), (57, 17), (68, 17)], "Route222", "ROUTE 222\nFollow the coast to Sunyshore."),
    ("FLOAROMA_TOWN", [(19, 28)], "Floaroma", "FLOAROMA TOWN\nPlease leave flowers for the Combee."),
    ("SOLACEON_TOWN", [(22, 32)], "Solaceon", "SOLACEON TOWN\nThe ruins lie among the eastern ledges."),
    ("CELESTIC_TOWN_CAVE", [(8, 2), (11, 2)], "Mural", "Three figures surround a point of light. The lines meet at Mt. Coronet."),
]


def hoenn(f):
    store = "LilycoveCity_DepartmentStore_1F"
    directory, = f.room(store)["bg_events"]
    if point(directory) != (0, 8):
        raise ValueError("Unexpected Lilycove directory position")
    directory.update(x=4, y=1)
    f.stamp(store, (4, 1), 0x290, 0x311)
    script = "LilycoveCity_DepartmentStore_1F_EventScript_FloorNamesSign"
    f.bind(store, (4, 1), script, previous=script)
    for name in ("MeteorFalls_1F_1R", "MeteorFalls_1F_2R"):
        events = f.room(name)["bg_events"]
        stale, = (e for e in events if point(e) == (9, 58) and e.get("script") == "0x0")
        events.remove(stale)

    flat = "RustboroCity_Flat1_2F"
    # Leave Dad immediately west of Walda for his existing turnobject scene.
    # The doll on her east side otherwise blocks the only speaking position.
    doll, = (e for e in f.room(flat)["object_events"] if point(e) == (10, 5) and e["script"].endswith("_PokeDoll"))
    doll.update(y=4)
    f.add(flat, [(9, 5)], "Walda", "Walda watches her dad expectantly. She's waiting for a funny word.",
          previous="0x0", actor=True, state=(None, "TryBufferWaldaPhrase", 1),
          after="Walda hears her dad's funny word and bursts into giggles!")
