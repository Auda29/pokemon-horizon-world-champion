"""Original Johto residents, fixture notices and optional encounters for M5."""

# The coordinates are on the staged maps. The metatile is checked before a
# notice is attached, since most HnS fixtures use MB_NORMAL rather than MB_SIGNPOST.
SIGNS = {
    "CherrygroveCity": (
        (51, 12, 0x003, "CHERRYGROVE CITY\nRoute 29 east. Route 30 north."),
    ),
    "VioletCity": (
        (25, 36, 0x37B, "VIOLET CITY GYM\nLeader: Falkner. Flying-type battles."),
    ),
    "AzaleaTown": (
        (25, 24, 0x160, "AZALEA TOWN GYM\nLeader: Bugsy. Bug-type battles."),
        (17, 11, 0x003, "KURT'S HOUSE\nApricorn Poké Ball workshop."),
        (13, 15, 0x002, "ILEX FOREST\nKeep to the path past the gate."),
        (35, 23, 0x003, "AZALEA KILN\nHistoric charcoal works."),
        (55, 12, 0x003, "SLOWPOKE WELL\nKeep stones away from the well mouth."),
        (50, 23, 0x003, "AZALEA TOWN\nIlex Forest west. Union Cave east."),
    ),
    "GoldenrodCity": (
        (12, 22, 0x34A, "GOLDENROD RADIO TOWER\nStudios and transmission offices."),
        (30, 30, 0x34A, "GAME CORNER\nNo games are available."),
        (26, 22, 0x34A, "MAGNET TRAIN\nGoldenrod and Saffron service. Ask at the station."),
        (19, 13, 0x34A, "UNDERGROUND WALKWAY\nNorth entrance. Shops below."),
        (19, 38, 0x34A, "UNDERGROUND WALKWAY\nSouth entrance. Shops below."),
        (43, 39, 0x34A, "BICYCLE WORKSHOP\nMach and Acro Bike exchange."),
        (41, 13, 0x304, "GOLDENROD CITY GYM\nLeader: Whitney. Normal-type battles."),
        (45, 12, 0x34A, "GOLDENROD FLOWER SHOP\nPlease leave delivery crates by the door."),
        (41, 37, 0x352, "GOLDENROD DEPARTMENT STORE\nTravel supplies on the ground floor."),
        (27, 13, 0x32F, "NAME RATER\nOpen near the Game Corner."),
    ),
    "GoldenrodCity_Mart": (
        (21, 4, 0x377, "DEPARTMENT STORE DIRECTORY\n1F: Travel supplies."),
    ),
    "EcruteakCity": (
        (22, 48, 0x390, "ECRUTEAK CITY GYM\nLeader: Morty. Ghost-type battles."),
        (36, 40, 0x3AF, "ECRUTEAK DANCE THEATER\nPlease keep the stage clear."),
        (41, 25, 0x002, "BELLCHIME DISTRICT\nPreservation area."),
        (24, 15, 0x3AE, "BURNED TOWER\nWatch for damaged floorboards."),
        (27, 40, 0x3AF, "ECRUTEAK CITY\nRoute 38 west. Route 42 east."),
    ),
    "OlivineCity": (
        (13, 27, 0x160, "OLIVINE CITY GYM\nLeader: Jasmine. Steel-type battles."),
        (36, 48, 0x002, "OLIVINE LIGHTHOUSE\nKeep the stairs clear."),
        (22, 52, 0x3B3, "OLIVINE HARBOR\nFerry inquiries at the pier."),
        (22, 24, 0x3AC, "OLIVINE CITY\nRoute 39 north. Route 40 west."),
        (7, 44, 0x002, "OLIVINE CAFE\nHarbor district."),
    ),
    "CianwoodCity": (
        (33, 48, 0x1F9, "CIANWOOD CITY\nRoute 41 across the channel."),
        (21, 51, 0x1F9, "CIANWOOD PHARMACY\nMedicines and traveling supplies."),
        (17, 44, 0x290, "CIANWOOD CITY GYM\nLeader: Chuck. Fighting-type battles."),
        (14, 33, 0x002, "CIANWOOD BLUFF\nRock face beyond this point."),
    ),
    "MahoganyTown": (
        (7, 11, 0x003, "MAHOGANY TOWN\nLake of Rage via Route 43."),
        (17, 11, 0x003, "MAHOGANY SHOP\nSnack counter and travel supplies."),
        (12, 19, 0x160, "MAHOGANY TOWN GYM\nLeader: Pryce. Ice-type battles."),
    ),
    "BlackthornCity": (
        (28, 13, 0x003, "DRAGON'S DEN\nFollow the approach along the shore."),
        (26, 26, 0x160, "BLACKTHORN CITY GYM\nLeader: Clair. Dragon-type battles."),
        (13, 49, 0x200, "MOVE REMINDER\nAsk inside about forgotten moves."),
        (42, 42, 0x200, "BLACKTHORN CITY\nIce Path above town. Route 45 south."),
    ),
    "Route29": (
        (64, 15, 0x003, "ROUTE 29\nNew Bark Town east. Cherrygrove City west."),
        (2, 13, 0x003, "ROUTE 29\nEastbound trail to New Bark Town."),
    ),
    "Route30": (
        (31, 29, 0x002, "ROUTE 30\nRoute 31 north. Cherrygrove City south."),
        (20, 19, 0x003, "TRAINER TIPS\nA weakened wild Pokémon is easier to catch."),
        (32, 4, 0x169, "MR. POKéMON\nParcels at the front door."),
    ),
    "Route31": (
        (8, 8, 0x002, "ROUTE 31\nViolet City through the west gate."),
        (50, 10, 0x002, "DARK CAVE\nOpen. Bring a light."),
    ),
    "Route32": (
        (22, 5, 0x002, "ROUTE 32\nPokémon Center near Union Cave."),
        (17, 1, 0x002, "ROUTE 32\nViolet City north."),
        (20, 96, 0x1F9, "UNION CAVE\nRoute 33 beyond the south exit."),
    ),
    "Route34": (
        (29, 8, 0x34A, "ROUTE 34\nGoldenrod City north."),
        (27, 28, 0x002, "ROUTE 34 DAY CARE\nPlease close the yard gate."),
        (33, 65, 0x33D, "ILEX FOREST GATE\nAzalea Town beyond the forest."),
    ),
    "Route35": (
        (15, 7, 0x002, "NATIONAL PARK\nFootpath through the north gate."),
        (11, 46, 0x002, "ROUTE 35\nGoldenrod City through the south gate."),
    ),
    "Route36": (
        (54, 23, 0x002, "ROUTE 36\nWatch for loose rocks beside the path."),
        (25, 16, 0x003, "NATIONAL PARK EAST GATE\nPlease stay on the trail."),
    ),
    "Route37": ((20, 13, 0x003, "ROUTE 37\nEcruteak City north."),),
    "Route38": (
        (42, 14, 0x002, "ROUTE 38\nEcruteak City through the east gate."),
        (15, 27, 0x272, "ROUTE 38\nRoute 39 west."),
    ),
    "Route39": (
        (25, 31, 0x002, "ROUTE 39\nPlease leave pasture fences intact."),
        (22, 46, 0x003, "ROUTE 39\nOlivine City south."),
        (25, 17, 0x002, "ROUTE 39\nRoute 38 east."),
    ),
    "Route42": (
        (18, 9, 0x003, "MT. MORTAR\nWest cave entrance."),
        (82, 11, 0x187, "MT. MORTAR\nEast cave entrance."),
        (89, 10, 0x187, "ROUTE 42\nMahogany Town east."),
        (10, 13, 0x003, "ROUTE 42\nEcruteak City through the west gate."),
    ),
    "Route43": (
        (17, 3, 0x002, "ROUTE 43\nLake of Rage north."),
        (14, 47, 0x002, "ROUTE 43\nMahogany Town south."),
        (21, 39, 0x003, "GATEHOUSE\nKeep both entrances clear."),
    ),
    "Route44": (
        (66, 13, 0x002, "ICE PATH\nStay clear of the stair landings."),
        (5, 17, 0x1F9, "ROUTE 44\nMahogany Town west."),
    ),
    "Route45": ((31, 4, 0x200, "ROUTE 45\nSteep descent toward Route 46."),),
    "Route46": ((11, 35, 0x002, "ROUTE 46\nSouth gate leads to Route 29."),),
    "Route27": (
        (32, 20, 0x002, "TOHJO FALLS\nWest entrance. Strong water flow."),
        (44, 18, 0x002, "TOHJO FALLS\nEast entrance. Strong water flow."),
    ),
    "Route28_Link": ((56, 14, 0x002, "ROUTE 28\nIndigo border trail."),),
    "LakeOfRage": (
        (30, 36, 0x002, "LAKE OF RAGE\nDeep water beyond the shore."),
        (37, 41, 0x003, "LAKE OF RAGE\nRoute 43 south."),
    ),
    "IndigoPlateau": ((13, 7, 0x002, "INDIGO PLATEAU\nLeague registration and recovery services."),),
    "IlexForest": (
        (32, 36, 0x2AC, "ILEX SHRINE\nPlease leave offerings in place."),
        (23, 27, 0x002, "ILEX FOREST\nTrail to Route 34 and Azalea Town."),
    ),
    "NationalPark": (
        (16, 45, 0x2EF, "NATIONAL PARK\nQuiet seating area."),
        (31, 33, 0x2EF, "NATIONAL PARK\nPlease keep battles off the flower beds."),
        (14, 4, 0x296, "NATIONAL PARK\nOld contest field. No events scheduled."),
    ),
    "RadioTower_1F": (
        (20, 4, 0x395, "RADIO TOWER\nGround floor. Reception."),
        (10, 4, 0x395, "RADIO TOWER\nKeep the reception aisle clear."),
    ),
    "RadioTower_2F": (
        (30, 4, 0x395, "RADIO TOWER 2F\nSound library."),
        (15, 4, 0x395, "RADIO TOWER 2F\nReturn recordings to their sleeves."),
    ),
    "RadioTower_3F": (
        (15, 4, 0x395, "RADIO TOWER 3F\nRecording rooms."),
        (11, 4, 0x395, "RADIO TOWER 3F\nQuiet near the studio doors."),
    ),
    "RadioTower_4F": (
        (11, 4, 0x395, "RADIO TOWER 4F\nEngineering."),
        (28, 4, 0x395, "RADIO TOWER 4F\nKeep equipment vents uncovered."),
    ),
}

# A preferred position is an anchor for the placement checks, not permission
# to occupy that exact tile. Text and graphics describe the same resident.
RESIDENTS = {
    "Route29": (
        ("PICNICKER", 13, 15, "I walk this way when the coast is quiet. From here I can hear both towns."),
    ),
    "Route30": (
        ("OLD_WOMAN", 25, 42, "I check the berry leaves for holes before I water them. A Caterpie might already have breakfast."),
    ),
    "Route34": (
        ("POKEFAN_M", 28, 29, "My Pokémon remembers the Day Care fence. It always slows down to look for its old friends."),
    ),
    "Route39": (
        ("WOMAN_5", 21, 28, "I bring my milk home wrapped in cloth. It keeps the bottle cool on the walk."),
    ),
    "Route44": (
        ("HIKER", 60, 16, "I stop to retie my boots here. The cold makes the laces feel like string pulled through wax."),
    ),
    "CherrygroveCity": (
        ("POKEFAN_M", 52, 17, "Even the Pidgey follow the sea wall when the wind blows in."),
        ("GIRL_2", 44, 9, "I mark a little star on my map for every Center I've visited."),
        ("FISHERMAN", 34, 20, "Sand gets in the reel here. I rinse it before I put my rod away."),
        ("WOMAN_4", 40, 17, "The sea air gets all the way up Route 30 on a good morning."),
    ),
    "VioletCity": (
        ("SCHOOL_KID_M", 42, 38, "Our class counted Hoothoot calls last night. I lost count when two called back."),
        ("OLD_MAN", 28, 24, "Sprout Tower sways a little in the wind. The old builders planned it that way."),
        ("POKEFAN_F", 28, 40, "I hear the Gym's wings beating before I reach the door."),
        ("LASS", 36, 46, "The school lets me borrow type charts. I keep mine folded around my badge case."),
        ("BOY_3", 47, 48, "The west wind catches my partner by the school roof. We practice landing downwind."),
    ),
    "AzaleaTown": (
        ("BUG_CATCHER", 17, 20, "I can tell a Caterpie has passed by the lace it leaves in the leaves."),
        ("OLD_WOMAN", 22, 12, "Kurt judges an Apricorn by tapping it. I still can't hear the difference."),
        ("HIKER", 49, 18, "The stone at the well keeps cool even when the road is hot."),
        ("COOK", 32, 24, "I use charcoal from here for my stove. The slow heat is good for rice."),
        ("PICNICKER", 28, 16, "I carry a towel for my Pokémon. The shade around Ilex Forest holds on to dew."),
    ),
    "GoldenrodCity": (
        ("REPORTER_F", 14, 25, "You can tell how far a signal travels by who writes in about the weather."),
        ("CYCLING_TRIATHLETE_M", 46, 39, "The wheel rims pick up grit near Route 34. I clean them before I ride home."),
        ("POKEFAN_F", 29, 32, "I always write down a nickname before I say it aloud. Some sound better on paper."),
        ("MAN_4", 25, 24, "Freight used to set the station clock. Now I set mine by the train."),
        ("WOMAN_3", 42, 16, "I know the flower shop by smell. On wet days it's stronger than the street food."),
        ("LITTLE_BOY", 36, 32, "My Pokémon knows the way to the department store. It thinks the sliding doors are a trick."),
        ("GENTLEMAN", 18, 35, "My old walking route cut under the city. I take the avenue now and count the shop windows."),
    ),
    "EcruteakCity": (
        ("OLD_WOMAN", 24, 41, "On clear days a bell carries from one end of Ecruteak to the other."),
        ("BEAUTY", 39, 42, "I practice the quiet steps first. A wooden stage tells on a heavy heel."),
        ("OLD_MAN", 37, 24, "These old tiles lift when the ground freezes. I check them every spring."),
        ("GENTLEMAN", 23, 18, "My grandfather could name every timber in the towers just by looking up."),
        ("LASS", 38, 49, "I put the radio away here. I like hearing the leaves move along the eaves."),
    ),
    "OlivineCity": (
        ("SAILOR", 23, 54, "I can tell a ferry by the length of its horn. The fishing boats have a sharper sound."),
        ("FISHERMAN", 33, 49, "I look for the lighthouse before I try to pick out a single roof."),
        ("WOMAN_2", 18, 43, "When the harbor turns foggy, I follow the smell of soup home."),
        ("BLACK_BELT", 13, 30, "I tried carrying my partner up the lighthouse stairs. We both needed a rest."),
        ("LITTLE_GIRL", 23, 40, "The ferries look like toys from the top of the hill. Up close they're louder than the Gym."),
    ),
    "CianwoodCity": (
        ("FISHERMAN", 32, 50, "I watch where the foam breaks before I take my Pokémon out into the channel."),
        ("BLACK_BELT", 17, 47, "Chuck has us train where the sand is soft. Every step takes a little more effort."),
        ("WOMAN_5", 22, 54, "The pharmacy wraps glass bottles twice. The trip back over the water can be rough."),
        ("PICNICKER", 31, 40, "I dry off on this side of the island. The wind catches the other shore."),
    ),
    "MahoganyTown": (
        ("OLD_MAN", 19, 12, "I remember when the biggest news here was whose Magikarp tore a net."),
        ("POKEFAN_M", 17, 22, "I leave the lake before dusk. It gets hard to see which ripples are close."),
        ("EXPERT_F", 12, 15, "I dry my boots by the door before I go to Pryce's Gym. Damp soles are trouble on ice."),
        ("LITTLE_BOY", 21, 16, "I take two snacks to the lake. One for me, and one for whoever gets hungry first."),
    ),
    "BlackthornCity": (
        ("EXPERT_M", 26, 30, "The mountain wind sounds fierce, but a patient Pokémon can ride it all afternoon."),
        ("EXPERT_M", 13, 52, "I still remember my first partner's favorite move. I can't remember what I had for lunch."),
        ("WOMAN_3", 30, 49, "I set my boots by the stove after a walk through Ice Path. The laces freeze first."),
        ("LITTLE_GIRL", 40, 43, "I count the footbridges when I walk home. My Pokémon counts the puddles."),
        ("HIKER", 28, 21, "I take the long way around the lake. The cliffside path always makes me stop and look."),
    ),
    "CherrygroveCity_House1": (
        ("WOMAN_2", 6, 6, "My windows fog when the tide comes in. I open the shutters and let the kettle cool."),
    ),
    "CherrygroveCity_House2": (
        ("YOUNGSTER", 6, 6, "I keep a spare Poké Ball by the door. I forgot my whole bag the first time I left town."),
    ),
    "VioletCity_School": (
        ("GIRL_3", 8, 5, "I drew arrows between types until the whole page looked like a spiderweb."),
        ("SCHOOL_KID_M", 6, 7, "I used to leave my first Pokémon in every battle. Now I practice switching before a bad matchup."),
    ),
    "VioletCity_House1": (
        ("WOMAN_4", 4, 6, "I leave a perch by the window. Last night a Hoothoot sat there until the lamps went out."),
    ),
    "AzaleaTown_KurtsHouse": (
        ("LITTLE_GIRL", 7, 5, "The Apricorn shells all look smooth until you turn them in the light. Then you can see the grain."),
        ("OLD_MAN", 3, 6, "I sweep the bench with a soft brush. Apricorn dust gets into the smallest hinges."),
    ),
    "GoldenrodCity_Mart": (
        ("WOMAN_4", 17, 8, "I pick supplies for the trip home before I look at anything else. My bag still ends up full."),
        ("POKEFAN_M", 8, 8, "I compare Ball prices here. Outside the window everyone seems to be going somewhere."),
    ),
    "GoldenrodCity_MagnetTrainStation": (
        ("GENTLEMAN", 9, 9, "I took the ferry for years. From the train window, the same coastline goes by in a blink."),
        ("MAN_4", 15, 8, "I check the platform edge when the station is quiet. Even a loose coin can cause trouble."),
    ),
    "GoldenrodCity_FlowerShop": (
        ("WOMAN_5", 5, 7, "I water the cuttings from the bottom. The leaves bruise if I pour over them."),
    ),
    "EcruteakCity_DanceTheater": (
        ("BEAUTY", 13, 13, "I sew a little weight into the hem so my sleeve falls right when I turn."),
        ("GENTLEMAN", 8, 10, "The floorboards by the stage are worn smooth. I remember sitting here as a child."),
    ),
    "OlivineHarbor_Gatehouse": (
        ("SAILOR", 6, 6, "I mark the wind direction before each shift. A calm street can hide a rough dock."),
    ),
    "OlivineLighthouse_1F": (
        ("SAILOR", 10, 9, "I keep the window latches oiled. Salt in the air stiffens everything."),
    ),
    "OlivineLighthouse_2F": (
        ("WOMAN_3", 10, 9, "When I clean the steps I work down from the top. That way I only carry the bucket up once."),
    ),
    "OlivineLighthouse_4F": (
        ("GENTLEMAN", 11, 7, "I used to count ships from this floor. In fog, I had to count their horns instead."),
    ),
    "OlivineLighthouse_Exterior": (
        ("SAILOR", 10, 9, "The sea looks close from the balcony. I can see exactly where the waves hit the wall."),
    ),
    "CianwoodCity_Mart": (
        ("WOMAN_5", 8, 6, "I label the medicine bottles before I put them on the shelf. The roots all look alike when they're ground."),
    ),
    "MahoganyTown_Mart": (
        ("OLD_WOMAN", 7, 7, "I buy the wrapped sweets for the walk to the lake. The unwrapped kind stick to my gloves."),
    ),
    "BlackthornCity_MoveReminderHouse": (
        ("MAN_5", 8, 8, "My partner forgot its first move years ago. I recognized its stance the instant it remembered."),
    ),
    "Route34_DayCare": (
        ("OLD_WOMAN", 7, 6, "In the mornings I check the fence first. The little ones can find a gap no wider than a shoe."),
        ("OLD_MAN", 3, 7, "Some Pokémon nap shoulder to shoulder here. Others want the whole sunny patch to themselves."),
    ),
    "RadioTower_1F": (
        ("REPORTER_F", 15, 8, "I keep a paper copy of the weather report. A dead microphone won't stop me writing."),
        ("MAN_4", 23, 9, "This building has enough wire to go around the block. I label both ends of every cable."),
    ),
    "RadioTower_2F": (
        ("REPORTER_M", 20, 8, "I can pick a bird out of a recording by the gap between its notes."),
    ),
    "RadioTower_3F": (
        ("SCIENTIST_2", 19, 10, "I leave a few seconds of silence at the start of a tape. It helps me hear the room."),
    ),
    "RadioTower_4F": (
        ("SCIENTIST_1", 19, 10, "The transmitter gets warm even in winter. I check the vents whenever I go past."),
    ),
    "RadioTower_5F": (
        ("MAN_4", 21, 8, "The papers on this floor curl if I leave them next to the equipment."),
    ),
    "Route29_North_Gatehouse": (
        ("CAMPER", 6, 7, "The slope comes down fast from Route 46. I stop in here before I go on to Cherrygrove."),
    ),
    "Route31_Gatehouse": (
        ("MAN_4", 7, 7, "The schoolchildren come through in pairs. I can hear them counting the steps to Violet."),
    ),
    "VioletCity_West_Gatehouse": (
        ("HIKER", 6, 8, "I knock sand off my boots here before I head through town."),
    ),
    "IlexForest_North_Gatehouse": (
        ("PICNICKER", 6, 7, "I take a few minutes here before my eyes get used to the dark under the trees."),
    ),
    "IlexForest_South_Gatehouse": (
        ("BUG_CATCHER", 6, 7, "I look at the undersides of leaves. That's where all the good tracks are."),
    ),
    "Route35_Gatehouse": (
        ("CYCLING_TRIATHLETE_F", 7, 7, "The pavement changes under my wheels as soon as I leave Goldenrod."),
    ),
    "NationalPark_South_Gatehouse": (
        ("GIRL_3", 7, 8, "My notebook is full of park sketches. The bugs move too fast, so I draw the leaves they sit on."),
    ),
    "NationalPark_East_Gatehouse": (
        ("WOMAN_4", 7, 8, "This gate catches the afternoon sun. I wait here when the benches are damp."),
    ),
    "Route38_Gatehouse": (
        ("POKEFAN_M", 6, 7, "I can smell the grass from the pasture before I hear the Pokémon."),
    ),
    "Route42_Gatehouse": (
        ("HIKER", 7, 7, "Mt. Mortar has several mouths. I mark the one I used before I go in."),
    ),
    "Route43_South_Gatehouse": (
        ("FISHERMAN", 7, 7, "I carry an extra spool of line. It always tangles when the wind is off the lake."),
    ),
    "Route43_North_Gatehouse": (
        ("MAN_4", 7, 7, "When boots come through wet, I sweep the floor before it can get slick."),
    ),
    "SlowpokeWell_Entrance": (
        ("HIKER", 5, 7, "The air changes a few steps down. That's how I know how close I am to the water."),
    ),
    "DragonsDen_Entrance": (
        ("MAN_5", 8, 8, "You'll hear your footsteps twice here. The second sound comes back off the water."),
    ),
    "LakeOfRage": (
        ("FISHERMAN", 30, 38, "Magikarp leave tiny rings when they rise. The wind can make a whole lake of them disappear."),
        ("MAN_4", 35, 40, "I measure the water from the same stone each week. The level tells me more than the color."),
    ),
    "IndigoPlateau": (
        ("EXPERT_F", 12, 11, "I went through my bag three times on the way here. I still found one more Berry at the bottom."),
        ("HIKER", 14, 11, "The wind up here takes the breath out of me. I leave a little time to rest before going inside."),
    ),
}

# Locally specific remarks in rooms that share the same service layout.
CENTERS = {
    "CherrygroveCity": ("I make my first stop here after Route 29. My Pokémon objects when I go straight for the grass.",
                        "I leave a light on upstairs for people coming in late from the coast."),
    "VioletCity": ("My team gets noisy after a climb up Sprout Tower. The nurse has heard worse.",
                   "The upstairs windows fog when the school groups come in out of the rain."),
    "AzaleaTown": ("I empty my pockets here after Ilex Forest. Today I found a whole acorn.",
                   "I keep spare cloths upstairs. People bring half the forest in on their boots."),
    "GoldenrodCity": ("Some evenings the waiting room sounds like the station. You can hear three accents at once.",
                      "I meet my walking partner up here. Downstairs I'd miss them in the crowd."),
    "EcruteakCity": ("My partner dozes off whenever the town bells ring. I have to wake it up when the nurse calls.",
                     "The hill catches the evening light from this floor. I take a break by the window between shifts."),
    "OlivineCity": ("I leave my bag by my feet here. The benches fill quickly when a boat comes in.",
                    "I keep the upstairs windows shut in a sea wind. The salt makes the latches stiff."),
    "CianwoodCity": ("I rest my partner here after the channel crossing. It falls asleep before I finish drying my hair.",
                     "We get so many wet coats upstairs that I keep a rail by the stairs."),
    "MahoganyTown": ("I come here after the lake even if my Pokémon look fine. The cold can tire them out.",
                     "I thaw my gloves upstairs after coming in from Route 43. The seams are always the last to dry."),
    "BlackthornCity": ("After Ice Path I sit down until I can feel my toes. My team is usually ready before I am.",
                      "I carry the dry blankets upstairs. The trainers coming out of Ice Path use most of them."),
    "Route32": ("I top up my team's energy here before Union Cave. There isn't another nurse underground.",
                "The cave walkers meet upstairs and compare how long it took them to cross."),
}

MARTS = {
    "CherrygroveCity": "I buy just a few Balls at a time. Route 29 is short enough to come back for more.",
    "VioletCity": "I put the Escape Rope where I can reach it without taking off my bag.",
    "AzaleaTown": "I ran out of Antidotes once in Ilex Forest. I buy a spare even on a short walk now.",
    "EcruteakCity": "I check my pocket for an Awakening before I make for the Gym.",
    "OlivineCity": "I keep my medicine in a waterproof pouch when I travel by sea.",
    "BlackthornCity": "I carry two Ice Heals. Trying to take off a lid with numb fingers takes practice.",
}

# These old scripts are civilian advice only. Their object IDs and positions
# remain stable for older batteries.
LEGACY_RESIDENTS = {
    ("Route29", "CatchingGuide"): "I watch how a wild Pokémon moves before I reach for a Ball. They slow down when they're tired.",
    ("CherrygroveCity", "GuideGent"): "New to the coast? The Pokémon Center is just up the street. Route 30 climbs inland to the north.",
    ("CherrygroveCity_House1", "CenterAdvice"): "The nurse restores a team's energy and its moves. I stop in even after a short walk.",
    ("CherrygroveCity_House2", "MartAdvice"): "I put a few Antidotes by the door. They tend to slip right to the bottom of my bag.",
    ("VioletCity", "VioletAdvice"): "A walk up Sprout Tower can teach you a lot before your first Gym battle.",
    ("VioletCity_School", "School"): "If a matchup looks bad, switch early. Write down what you tried after the battle while it's still fresh.",
    ("Route31", "VioletAdvice"): "Violet is past the gate. If you hear wings over the roofs, you've gone far enough.",
    ("Route31_Gatehouse", "VioletAdvice"): "The road from Cherrygrove gets narrow near here. I see a lot of tired feet at the gate.",
    ("SproutTower_1F", "TowerAdvice"): "Listen when the beam shifts. Once you get used to that sound, it's easy to tell footsteps from the wind.",
}

# These IDs are permanent save identities. Add future trainers at the end of
# the allocation, keeping the IDs and Johto save slots of every row here.
TRAINERS = (
    (2933, "Route29", "Kit", "Camper", 50, 19, ("Sentret",)),
    (2934, "Route30", "Mina", "Lass", 28, 29, ("Hoppip", "Pidgey")),
    (2935, "Route30", "Aster", "Bug Catcher", 32, 13, ("Ledyba",)),
    (2936, "Route31", "Lin", "Picnicker", 41, 12, ("Mareep",)),
    (2937, "Route32", "Rafe", "Fisherman", 21, 64, ("Magikarp", "Wooper")),
    (2938, "Route32", "Iona", "Lass", 15, 23, ("Flaaffy",)),
    (2939, "Route33", "Alden", "Hiker", 22, 23, ("Geodude", "Machop")),
    (2940, "Route34", "Nell", "Picnicker", 23, 38, ("Snubbull", "Oddish")),
    (2941, "Route34", "Dale", "Camper", 37, 19, ("Sandshrew", "Psyduck")),
    (2942, "Route35", "Ria", "Cyclist", 24, 21, ("Doduo",)),
    (2943, "Route36", "Fenn", "Psychic", 32, 19, ("Natu", "Drowzee")),
    (2944, "Route37", "Nia", "Lass", 19, 22, ("Clefairy", "Jigglypuff")),
    (2945, "Route38", "Bram", "Camper", 31, 23, ("Farfetch'd", "Raticate")),
    (2946, "Route39", "Orrin", "Fisherman", 27, 38, ("Chinchou",)),
    (2947, "Route40", "Seth", "Swimmer M", 15, 23, ("Tentacool", "Qwilfish")),
    (2948, "Route40", "Neve", "Swimmer F", 22, 43, ("Shellder", "Staryu")),
    (2949, "Route41", "Mara", "Swimmer F", 39, 38, ("Corsola", "Remoraid")),
    (2950, "Route41", "Finn", "Swimmer M", 27, 57, ("Mantine", "Seadra")),
    (2951, "Route42", "Rory", "Hiker", 77, 14, ("Machop", "Graveler")),
    (2952, "Route43", "Bess", "Picnicker", 15, 23, ("Girafarig", "Skiploom")),
    (2953, "Route44", "Ivo", "Fisherman", 46, 20, ("Poliwhirl", "Seaking")),
    (2954, "Route45", "Nolan", "Hiker", 29, 34, ("Gligar", "Onix")),
    (2955, "Route46", "Lio", "Camper", 12, 27, ("Phanpy", "Spearow")),
    (2956, "Route26", "Eda", "Ace", 21, 34, ("Rapidash", "Flaaffy", "Noctowl")),
    (2957, "Route27", "Tess", "Ace", 69, 24, ("Furret", "Ponyta")),
    (2958, "UnionCave_1F", "Soren", "Hiker", 19, 24, ("Sandshrew", "Onix")),
    (2959, "IlexForest", "Perrin", "Bug Catcher", 31, 48, ("Spinarak", "Pineco")),
    (2960, "NationalPark", "Ari", "Bug Catcher", 35, 38, ("Paras", "Butterfree")),
    (2961, "NationalPark", "Tali", "Picnicker", 18, 19, ("Sunkern", "Ledyba")),
    (2962, "MtMortar_1F", "Keir", "Black Belt", 31, 27, ("Machoke", "Primeape")),
    (2963, "IcePath_1F", "Sive", "Ace", 16, 13, ("Swinub", "Jynx")),
    (2964, "IcePath_B2F", "Len", "Hiker", 14, 12, ("Swinub", "Golbat")),
    (2965, "VictoryRoad_1F", "Val", "Ace", 15, 14, ("Donphan", "Magneton")),
    (2966, "VictoryRoad_2F", "Hale", "Black Belt", 25, 16, ("Hitmontop", "Machoke")),
    (2967, "VictoryRoad_3F", "Arden", "Hiker", 19, 13, ("Graveler", "Ursaring")),
    (2968, "TohjoFalls", "Liv", "Ace", 13, 9, ("Goldeen", "Poliwhirl")),
    (2969, "LakeOfRage", "Beck", "Fisherman", 22, 40, ("Gyarados", "Quagsire")),
)

# Field sprite, battle class, portrait and gender.
ROLES = {
    "Camper": ("CAMPER", "Camper", "Camper", "Male"),
    "Lass": ("LASS", "Lass", "Lass", "Female"),
    "Bug Catcher": ("BUG_CATCHER", "Bug Catcher", "Bug Catcher", "Male"),
    "Picnicker": ("PICNICKER", "Picnicker", "Picnicker", "Female"),
    "Fisherman": ("FISHERMAN", "Fisherman", "Fisherman", "Male"),
    "Hiker": ("HIKER", "Hiker", "Hiker", "Male"),
    "Cyclist": ("CYCLING_TRIATHLETE_F", "Triathlete", "Cycling Triathlete F", "Female"),
    "Psychic": ("PSYCHIC_M", "Psychic", "Psychic M", "Male"),
    "Swimmer M": ("SWIMMER_M", "Swimmer M", "Swimmer M", "Male"),
    "Swimmer F": ("SWIMMER_F", "Swimmer F", "Swimmer F", "Female"),
    "Black Belt": ("BLACK_BELT", "Black Belt", "Black Belt", "Male"),
    "Ace": ("BEAUTY", "Cooltrainer", "Cooltrainer F", "Female"),
}

# Permanent trainer ID -> challenge, defeat, and later conversation.
TRAINER_LINES = {
    858: ("Before you climb, can you bend like the pillar of Sprout Tower?",
           "A fine bow to finish.", "Watch the pillar where it meets the floor. Even the tower gives a little."),
    859: ("I practice in silence. Can my Bellsprout read a nod?",
           "My nod came too late.", "We started with a word, then a whisper. One day a glance will do."),
    860: ("Hoothoot keeps time for our morning drills. Join the next round.",
           "The hour belongs to you.", "Between two calls I can hear Bellsprout's leaves brush the boards."),
    861: ("My Spearow takes off like a shot! Try to keep up!",
           "My takeoff needs work!", "Falkner says to look where Spearow will be, not where it was."),
    862: ("Two Pidgey, two flying styles. Can you tell them apart?",
           "You read both flights!", "One likes to climb, the other banks low. I know them by their shadows."),
    863: ("My Rattata ran all the way up Route 30 for a battle!",
           "We ran out of puff!", "See that little nick in its ear? I'd know my Rattata in a crowd of a hundred!"),
    2933: ("Sentret's on lookout duty. That's our signal to battle!",
           "I should've kept watch too!", "I take the late shift. Sentret sleeps with its tail across the tent flap."),
    2934: ("Hoppip, hang on! Let's battle before the breeze picks up.",
           "Off my feet in one gust!", "Pidgey flies on the windy side to keep Hoppip near me."),
    2935: ("Ledyba landed on my net handle. That's how we met!",
           "You caught us by surprise!", "The net's full of holes. I keep it because Ledyba still sits there."),
    2936: ("Mareep's wool is crackling. Care for a little spark?",
           "My hair's standing up!", "I use a wooden comb now. The metal one made my fingers tingle."),
    2937: ("That tug was Wooper chewing my float. Might as well battle!",
           "You reeled us in!", "Magikarp splashes when I get a bite. It's a very wet alarm."),
    2938: ("Who needs a lantern? Flaaffy, light up our match!",
           "What a bright finish!", "You can see that tail from the far bank on a misty evening."),
    2939: ("Rain or shine, we train outside Union Cave. Step right up!",
           "The rain won this round too!", "It takes two of us to wring out my coat. Good thing Machop likes helping."),
    2940: ("Snubbull's making that face again. It means she'd like a match!",
           "Oh, don't pout!", "Oddish hides under the blanket when Snubbull smiles. We're working on it."),
    2941: ("Sandshrew dug us a fire pit. How about a match while we wait?",
           "We got roasted!", "Psyduck keeps filling the pit with water. Cold supper again."),
    2942: ("I race Doduo round the park. Want to try beating us on foot?",
           "You passed us on the inside!", "I ring my bell twice at a corner. Once for each head."),
    2943: ("Natu has been staring at this very spot. Are you the reason?",
           "That explains the stare.", "Drowzee had the same dream three nights in a row. You were in it."),
    2944: ("My two stars are warming up for Ecruteak. Be our first audience!",
           "You stole the show!", "Clefairy dances until Jigglypuff starts singing. Then the curtain comes down."),
    2945: ("Farfetch'd drew a line in the dirt. Step over it and we battle!",
           "We crossed our own line!", "Raticate gnawed my tent pegs. Farfetch'd won't lend me its leek."),
    2946: ("I fish by the light of Chinchou. Let's see what it can do by day!",
           "Outshone on dry land!", "From the hill I can see the lighthouse wink back at us."),
    2947: ("Careful of Qwilfish! We need a wide lane for this race.",
           "You left us in your wake!", "I stopped using an inflatable ring when I met Qwilfish."),
    2948: ("Staryu spins and I tread water. Your turn to show us a trick!",
           "That deserves a ten!", "Shellder shut tight when I tried the spin. Tough judge."),
    2949: ("Corsola knows the quiet spots near the islands. Let's duel here!",
           "So much for quiet!", "Tiny Remoraid shelter among Corsola's branches when the tide turns."),
    2950: ("Mantine can clear a wave in one leap. Can you top that?",
           "You cleared the bar!", "Seadra swims below the foam. That's where the water runs clear."),
    2951: ("We hauled our gear over Mt. Mortar. Let's put those muscles to use!",
           "That was the steepest part!", "Graveler rolls down in a minute. Machop and I take the long way."),
    2952: ("Girafarig's tail saw you first. It wants a battle too!",
           "Caught at both ends!", "Skiploom drifts behind us. The tail likes having someone to talk to."),
    2953: ("I trade fishing tips for battles. Interested?",
           "That tip cost me plenty!", "Watch the rings by the reeds. Seaking noses the stems before it surfaces."),
    2954: ("Gligar takes the shortcut down the cliffs. Try catching up!",
           "You beat us to the bottom!", "I can trace the whole descent by the marks Onix left."),
    2955: ("My Phanpy just learned to roll downhill. Stand your ground!",
           "We rolled to a stop!", "Spearow circles my pack when I forget it. That's twice today."),
    2956: ("The League's close. Show me what you've saved for the last mile.",
           "I spent my last reserve.", "Noctowl keeps watch while Rapidash cools down. Rest is part of our routine."),
    2957: ("We just crossed the falls. Are we ready for Kanto yet?",
           "One more practice run, then.", "Furret shook itself dry. Ponyta and I got soaked all over again."),
    2958: ("Hear that rumble underfoot? Onix is coming up for a match!",
           "That shook the dust loose!", "Sandshrew curls up in the hollow Onix leaves behind."),
    2959: ("I found a Pineco by listening for a knock. Can you hear it?",
           "My knees are knocking now!", "Branches tap together in the wind. Pineco taps back."),
    2960: ("Butterfree picked this patch of flowers for our bout!",
           "What a flutter of wings!", "I sketch the patterns on its wings while Paras naps in the shade."),
    2961: ("Sunkern bounced out of my lunch basket. Ready to play?",
           "That's the last bounce!", "Ledyba found a crumb on the blanket. Now the whole swarm wants lunch."),
    2962: ("A waterfall drowns out my calls. Let's see what our drills taught us.",
           "My stance broke first.", "Machoke watches my hands. Primeape watches Machoke."),
    2963: ("Swinub can turn on a patch of ice this small. Watch!",
           "You took the corner better!", "I follow the little tracks in the frost when I lose my bearings."),
    2964: ("Hold still, Golbat! Our challenger is over here!",
           "Even the echo beat me back!", "Swinub found a warm spot by the wall. I'm leaving my gloves there."),
    2965: ("Donphan cleared a space for our final rehearsal. Take your place!",
           "We'll need another rehearsal.", "Magneton keeps pulling my Badge case open. It knows how close we are."),
    2966: ("Hitmontop can balance on a pebble. Test our form!",
           "We wobbled at the finish.", "I start every session by standing still. Harder than it sounds in here."),
    2967: ("Ursaring can smell the fresh air. One more match before we leave!",
           "I'll be glad to see daylight!", "All this way and there's still a pebble in my boot."),
    2968: ("I train by the roar of Tohjo Falls. You'll have to speak up!",
           "I heard that loud and clear!", "Goldeen swims against the flow. Poliwhirl practices in the eddies."),
    2969: ("You should've seen the bend in my rod when I met Gyarados!",
           "My best line snapped!", "Quagsire sat and watched the whole struggle. Never even blinked."),
    2982: ("Nidoking and Nidoqueen make quite a pair. Meet my royal guard!",
           "You took the crown!", "I stitched two extra pockets in my coat for their Poké Balls."),
    2983: ("The higher we climb, the harder we train. Ready for the summit?",
           "You had another gear!", "Machoke carries the rope. Graveler would just get tangled."),
    2984: ("Onix knows every bend in Union Cave. Let's see how you handle one!",
           "I took a wrong turn there!", "Geodude marks the safe turns with little stacks of stones."),
    2985: ("Eevee, show them how we battle beside the underground lake!",
           "Smooth as still water!", "Vaporeon slips into the lake and all I see is a ripple."),
    2986: ("My meter's jumping! Is that your team or my Magnemite?",
           "Right off the scale!", "Every train through Goldenrod makes my needle twitch."),
    2987: ("I enjoy a good puzzle. Shall we see who switches first?",
           "You found the winning sequence.", "I've numbered the switches in my notebook. Koffing smudged the ink."),
    2988: ("Machoke, put that crate down. We've got company!",
           "You boxed us in!", "Golbat finds its way around these stacks even after a delivery."),
}

# Each assigned flag is explicit so edits to the list preserve old pickups.
PICKUPS = (
    (0x29D, "Route29", "POTION", 53, 14),
    (0x29E, "Route30", "ANTIDOTE", 36, 23),
    (0x29F, "Route31", "POKE_BALL", 32, 12),
    (0x2A0, "Route32", "GREAT_BALL", 20, 33),
    (0x2A1, "Route32", "REPEL", 27, 75),
    (0x2A2, "Route33", "PARALYZE_HEAL", 19, 22),
    (0x2A3, "Route34", "SUPER_POTION", 35, 47),
    (0x2A4, "Route35", "ETHER", 25, 22),
    (0x2A5, "Route36", "AWAKENING", 41, 21),
    (0x2A6, "Route37", "GREAT_BALL", 25, 21),
    (0x2A7, "Route38", "MAX_REPEL", 27, 23),
    (0x2A8, "Route39", "MOOMOO_MILK", 26, 28),
    (0x2A9, "Route40", "PEARL", 13, 13),
    (0x2AA, "Route42", "HYPER_POTION", 38, 13),
    (0x2AB, "Route43", "FULL_HEAL", 18, 18),
    (0x2AC, "Route44", "ULTRA_BALL", 48, 21),
    (0x2AD, "Route45", "ELIXIR", 27, 47),
    (0x2AE, "Route46", "SUPER_POTION", 16, 19),
    (0x2AF, "Route26", "MAX_ELIXIR", 20, 47),
    (0x2B0, "Route27", "RARE_CANDY", 83, 24),
    (0x2B1, "UnionCave_1F", "ESCAPE_ROPE", 17, 26),
    (0x2B2, "IlexForest", "ANTIDOTE", 33, 39),
    (0x2B3, "NationalPark", "SUN_STONE", 34, 30),
    (0x2B4, "SlowpokeWell_B1F", "SUPER_POTION", 19, 12),
    (0x2B5, "BurnedTower_1F", "BURN_HEAL", 15, 12),
    (0x2B6, "MtMortar_1F", "NUGGET", 40, 20),
    (0x2B7, "IcePath_1F", "ICE_HEAL", 21, 16),
    (0x2B8, "IcePath_B1F", "NEVER_MELT_ICE", 9, 10),
    (0x2B9, "IcePath_B2F", "MAX_REPEL", 21, 14),
    (0x2BA, "IcePath_B3F", "CARBOS", 13, 12),
    (0x2BB, "VictoryRoad_1F", "FULL_RESTORE", 18, 14),
    (0x4A0, "VictoryRoad_2F", "HP_UP", 20, 14),
    (0x4A1, "VictoryRoad_3F", "MAX_REVIVE", 13, 12),
    (0x4A2, "TohjoFalls", "MOON_STONE", 15, 12),
    (0x4A3, "LakeOfRage", "TM10", 21, 35),
    (0x4A4, "OlivineLighthouse_3F", "ETHER", 10, 9),
    (0x4A5, "OlivineLighthouse_5F", "LUXURY_BALL", 10, 9),
    (0x4A6, "OlivineCity", "SUPER_REPEL", 32, 44),
    (0x4A7, "CianwoodCity", "STARDUST", 30, 30),
    (0x4A8, "BlackthornCity", "DRAGON_SCALE", 29, 35),
    (0x4A9, "DragonsDen_1F", "TM24", 16, 13),
    (0x4AA, "SproutTower_2F", "ESCAPE_ROPE", 14, 10),
    (0x4AB, "SproutTower_3F", "PARALYZE_HEAL", 18, 14),
    (0x4AC, "GoldenrodCity", "SILK_SCARF", 46, 30),
    (0x4AD, "VioletCity", "X_DEFEND", 36, 30),
)

# Keep the crowded scripted rooms, puzzles and original starting sequence
# available for their own campaign interactions.
CAMPAIGN_ONLY = frozenset({
    "MtSilverReserved", "MtSilverSummit", "MahoganyTown_GymRoom2",
    "OlivineLighthouse_6F", "RocketHQ_B1F", "RocketHQ_B2F", "RocketHQ_B3F",
    "RadioTower_ObservationDeck", "IndigoPlateau_PokemonCenter_1F",
    "OlivineHarbor", "DragonsDen_Shrine", "BurnedTower_B1F",
})
