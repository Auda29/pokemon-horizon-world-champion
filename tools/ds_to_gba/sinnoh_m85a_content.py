"""Original Sinnoh conversations and optional field encounters on M5 layouts."""

# One line per human resident, in staged local-ID order. Pokémon actors have
# species-specific interactions and do not consume these lines.
RESIDENTS = {}


def residents(map_name, lines):
    RESIDENTS[map_name] = tuple(lines.strip().splitlines())


residents("CAFE", """I put the kettle on when the rain hits the roof. It rarely has time to cool.
My Psyduck can hear the cups clinking from all the way out on the road.""")
residents("CANALAVE_CITY", """My grandfather could tell the cargo by how low the ferry sat.
I shelve books at the library. Trainers usually ask for the volume about the three lakes.
Byron worked the mine long before he ran the Gym. You can hear it in the way he talks about steel.
On a foggy morning you hear the ferry before you see it.
Wild Wingull wait under the bridge for fish to pass in the shade.
The east bank gets the first sun. I cross over there to warm my hands.
A trainer from another region brought the library a tide chart from Olivine.
Sailors get tired of the motion when they stop, too. The floor feels like it's still moving.
After a sea crossing I take my team straight to the Pokémon Center.""")
residents("CANALAVE_CITY_EAST_HOUSE", """Every spare hook by our door has a raincoat on it. Visitors tend to stay dry in this house.""")
residents("CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE", """Eldritch knows the Iron Island channel so well that he can steer it by the sound of the shallows.""")
residents("CANALAVE_CITY_SOUTHEAST_HOUSE", """I've been mending this same sail since before Byron took over the Gym.
Sea air leaves a film on everything. Even the windows taste of salt.""")
residents("CANALAVE_CITY_WEST_HOUSE", """My first Pokémon was a Wingull. It still follows the boat when I head out.""")
residents("CANALAVE_LIBRARY_1F", """Wet coats go by the entrance. A single damp sleeve can spoil a whole shelf.
I started with a map of Sinnoh. Now I've got four regions' worth of atlases open.""")
residents("CANALAVE_LIBRARY_2F", """These books give the same lake three names. Each was written in a different valley.
The older a field guide is, the more likely it is to describe a Pokémon by its footprints.""")
residents("CANALAVE_LIBRARY_3F", """I read the lake legends in all three versions. The endings agree even when the details change.
Someone returned a book about Mt. Coronet with a pressed alpine flower inside.
Up here, the bells from the harbor reach you through the glass.""")
residents("CELESTIC_TOWN", """The eldest houses are above the hollow. The old shrine is down between them.
I sweep the cave mouth after a storm. Loose grit wears down the carved stone.
Take a good look at the wall paintings. The three shapes always face inward.
I leave a little room in my notebook for how other regions tell our stories.""")
residents("CELESTIC_TOWN_NORTHEAST_HOUSE", """My grandmother kept a rubbing of the old stone. You can barely make out its edges now.
We never take lamps into the cave with an open flame. The soot would settle on the paintings.""")
residents("CELESTIC_TOWN_NORTHWEST_HOUSE", """The wind in this house is loud enough that I know when someone opens the lower gate.""")
residents("CELESTIC_TOWN_NORTH_HOUSE", """The Old Charm is small enough to carry in a pocket. It holds a much longer story.
We used to count the years by how many spring visits Cynthia made.
I can see the foot of Coronet through the window when the clouds lift.""")
residents("CELESTIC_TOWN_SOUTHWEST_HOUSE", """Happiny likes the flat stones by the shrine. I leave the loose ones there for it to inspect.""")
residents("CONTEST_HALL_LOBBY", """The hall is quiet today. I can finally hear the hinges on the stage door.
We keep the old ribbons under glass. Some have faded to almost the same color.
I used to take my Buneary here to get it used to crowds.
It took longer to light the stage than to rehearse our entrance.
The backstage clock always ran a little fast. Nobody wanted to miss a cue.
I still have a program from the night the lights went out and the audience kept clapping.
The stage floor is softer at the corners. That's where the dancers practiced.
People used to bring Pokémon here that never wanted to set foot in a Gym.
My favorite photo is of a judge trying to stay stern while a Skitty chased its pencil.
The spare costumes have pockets for berry treats. I found one while doing repairs.""")
residents("CYCLE_SHOP", """The slope south of Eterna is easier when both brakes are working. I check mine before every ride.""")
residents("ETERNA_CITY", """I buy bitter herbs here before hiking Coronet. My Pokémon can smell them through the bag.
Gardenia knows every patch of shade in the forest. She can tell which plants will like it.
The statue looks different from the north side. The wings catch the afternoon light there.
I roll my bicycle down the first stretch before I get on. The city stones can be slick.
The forest paths dry slowly. It's a relief to hear bicycle bells again when you get back.
My neighbor remembers when the old statue was the tallest thing on this street.
From the east road, the wall of Mt. Coronet seems to rise out of the houses.
I set my watch by the bells on Cycling Road, which means it's usually wrong.""")
residents("ETERNA_CITY_CONDOMINIUMS_1F", """I leave the stair light on until the last cyclist comes home.
The forest side of this building stays cooler through summer.
We put mats down for muddy boots when the rain comes off Coronet.""")
residents("ETERNA_CITY_CONDOMINIUMS_2F", """The old statue is easier to draw from the landing.
I bring my Pokémon up here to watch the clouds move around the mountain.
Someone downstairs waters herbs on the sill. The whole hallway smells of mint.""")
residents("ETERNA_CITY_CONDOMINIUMS_3F", """On a clear morning I can see the first bend in Cycling Road.
I've heard visitors from Johto compare our roofs to the ones in Ecruteak.
A Combee followed the flower scent right up to our window once.
The wind reaches this floor first. I bring the laundry in when the window starts rattling.""")
residents("ETERNA_CITY_EAST_HOUSE", """I keep a sketch of the statue in every season. Snow makes the shape easiest to read.
The mountain trail was a mail route before most of today's houses were built.
My team takes a while to warm up after a long cave walk. A good rest makes all the difference.""")
residents("ETERNA_CITY_HERB_SHOP", """I dry the leaves on cloth so the small ones don't blow through the rack.
The bitter smell gets into your sleeves after a morning of sorting herbs.
I write the plant's name on the bundle as soon as I cut it. Many look the same once dry.""")
residents("ETERNA_CITY_SOUTH_HOUSE", """The bicycle tires hum as they come off the road. I know when my neighbors are nearly home.""")
residents("ETERNA_CITY_UNDERGROUND_MAN_HOUSE", """I've spent years labeling rocks brought down from Coronet. Half the work is keeping the dust off the labels.
The stone in the oldest Eterna walls came from quarries up the mountain.""")
residents("ETERNA_FOREST", """I use the old trees to find my bearings. Some are much wider on the side facing the river.""")
residents("ETERNA_FOREST_OUTSIDE", """If you're bound for Eterna, check the creek before cutting back toward the trees. The banks narrow upstream.""")
residents("FLOAROMA_MEADOW", """The blooms don't all open together. From week to week the whole slope changes color.
I leave room between the rows so Combee can work without brushing against my sleeves.
A gust from the river can flatten an entire row. The plants usually straighten by morning.""")
residents("FLOAROMA_MEADOW_HOUSE", """I bring flowers in one armful at a time. Any more and the stems bend under their own weight.""")
residents("FLOAROMA_TOWN", """The meadow gate opens toward the hill so the wind can't slam it shut.
I could tell the seasons by smell here before I could read a calendar.
The air turns cool when the power station casts its shadow over the river.
I carry the heavier pots inside before wind comes off Route 205.
A passing trainer mailed us a photo of a field in Hoenn. I'd never seen so much red in one place.
If your team needs a rest, the Pokémon Center is just off the flower beds.""")
residents("FLOAROMA_TOWN_MIDDLE_HOUSE", """Our Clefairy likes the flowers best after dark. I leave the curtains open for it.
I dry a few stems from each spring. That way I can remember which colors came first.""")
residents("FLOAROMA_TOWN_SOUTHEAST_HOUSE", """The river is the quickest way to tell how hard it rained up north.
I keep a spare pair of boots for anyone who comes in from the meadow soaked.""")
residents("FLOWER_SHOP", """I turn the pots toward the door for the morning light.
Our flowers travel farther than I do. A sailor carried a bunch all the way to Canalave.""")
residents("FOOTSTEP_HOUSE", """A Pokémon tells you a lot before it makes a sound. Watch where it puts its weight when it stands beside you.""")
residents("FOREIGN_BUILDING", """I come in here when the city gets too loud to think.
Even footsteps sound softer once you pass the doorway.
I leave a word of thanks here after a difficult journey.
The doors open into a room with no shop counter and no battle floor. That's rare in a city this size.
My granddaughter likes the light on the far wall in the morning.
Some visitors put their Poké Balls away while they're here. I think their teams enjoy the quiet.
I found my place here while traveling with a homesick Pokémon.
After a long time away, the silence here was the part I remembered best.
I can hear the city again as soon as I touch the door handle.""")
residents("FUEGO_IRONWORKS_BUILDING", """Steel changes color long before it's cool enough to handle. Keep your distance from the furnace.""")
residents("GRAND_LAKE_ROUTE_213_EAST_HOUSE", """The waves sound different here when the tide has covered the first row of rocks.""")
residents("GRAND_LAKE_ROUTE_213_LOBBY", """If your team has been on the beach, there's a mat for wet sand by the door.
The lakefront path is uphill from here. Most guests leave the seaside until their last morning.""")
residents("GRAND_LAKE_ROUTE_213_NORTHEAST_HOUSE", """I bring a book to the shore and never manage to read more than a page.
The hotel lanterns are easy to pick out from the beach on a gray day.""")
residents("GRAND_LAKE_ROUTE_213_NORTHWEST_HOUSE", """Trainers straight from Snowpoint always seem relieved to see the sea.
We keep the shutters latched when the wind blows in across Route 213.""")
residents("GRAND_LAKE_VALOR_LAKEFRONT_EAST_HOUSE", """I can smell the salt down the hill even though the big lake is fresh water.""")
residents("GRAND_LAKE_VALOR_LAKEFRONT_WEST_HOUSE", """The path to the lake is rough on suitcase wheels. I tell people to carry their bags over the stones.""")
residents("HEARTHOME_CITY", """The Fan Club will sit and listen if you've got a good story about your first Pokémon.
I still catch myself humming the music that used to come out of the hall.
Fantina can make a battle look like a dance. Following her footwork won't tell you what she'll send out.
The avenue is wide enough that a big Pokémon can walk next to its trainer.
I like the quiet building best on an afternoon when the streets are crowded.
Guests coming across Coronet see our roofs before they see the eastern side of Sinnoh.
There's a baker in the south quarter who keeps the smallest crumbs for Starly.
I live upstairs and still get turned around in these apartment blocks.
People stop to read the old placards by the hall even on days when the doors are quiet.
My Buneary picked a favorite route across the city. I just keep up.
I always meet traveling trainers at the Center. Everyone can find the red roof.
The first time I challenged Fantina, I was so nervous I forgot my team's order.""")
residents("HEARTHOME_CITY_NORTHEAST_HOUSE_1F", """Please give the stair door room to open. It sticks in damp weather.
Our Pikachu recognizes every tenant by the sound of their steps.
The elevator bell is quieter than the one over at Jubilife TV.
I fold the washing before taking it upstairs so I can see past the basket.
The morning sun catches the windows facing the hall.
A guest once showed me the view from the top of Olivine Lighthouse. I've been saving up for the trip since.""")
residents("HEARTHOME_CITY_NORTHEAST_HOUSE_2F", """I can see Starly land on the square from this landing.
We keep a little rug by the elevator for muddy shoes.
The neighbor's Pikachu can find our door without seeing the number.
The high windows catch enough of Fantina's Gym lights to color the hallway after dark.""")
residents("HEARTHOME_CITY_NORTHWEST_HOUSE", """A trainer waiting on the street once taught my child how to approach a shy Buneary.""")
residents("HEARTHOME_CITY_POKEMON_FAN_CLUB", """The first thing I ask about a Pokémon is what makes it comfortable around strangers.
I made a cushion for Clefairy. It prefers to sit on the pile of unfinished ones.""")
residents("HEARTHOME_CITY_SOUTHEAST_HOUSE_1F", """Shroomish tracks dirt in if I forget to put the bench by the door.
I know the elevator's getting old because I can feel it through the floorboards.
If you're going out toward Pastoria, check the sky. That road holds rain long after town dries.""")
residents("HEARTHOME_CITY_SOUTHEAST_HOUSE_2F", """Clefairy wakes at the softest step. Please let it finish its nap.""")
residents("IRON_ISLAND_B2F_LEFT_ROOM", """I stop here to listen for running water. You can usually tell which bend leads deeper.
Drops from the ceiling leave little copper-colored rings on my pack.""")
residents("JUBILIFE_CITY", """I stopped counting how many trainers left the school and came straight back with a question.
The TV tower looks close from anywhere. You'll still be walking a while from the south gate.
I saw a match from Goldenrod on a monitor in the lobby. I'd been to neither Gym at the time.
I design watch faces at the Pokétch Company. They have to be readable in rain and bright snow.
The west gate is the way to Canalave. Take dry socks if your route goes near the shore.
I can pick out a trainer bound for Oreburgh by the rock dust on the ones coming back.
My first visit to a city this big was the day I signed up for Pokémon School.
Everyone thinks the Pokétch Company's tower is the TV station at least once.
There's a narrow window before the morning rush when the whole street belongs to Starly.
If you're headed north, the path through Ravaged Path comes out below Floaroma.
The statue in Eterna is older than our tallest tower. I try to remember that when I look up here.
People talk about the World Championship at the station. At the school they start with how to choose a move.""")
residents("JUBILIFE_CITY_CONDOMINIUMS_2F", """I use the tower lights to keep my bearings when I get back late.
The street seems quiet from here even when the Center is busy.""")
residents("JUBILIFE_CITY_SOUTHWEST_HOUSE_1F", """Our Pikachu likes to sit by the stairs so it can see who comes home.
I keep a pocket guide to the neighboring routes by the front door.""")
residents("JUBILIFE_CITY_SOUTHWEST_HOUSE_2F", """The TV antenna is the last thing I can see when the fog rolls in.
Somebody always waves from the street when I water these plants.
I can spot the blue roofs near the canal from the landing.
After a trip to Oreburgh I learned to brush my shoes before taking the stairs.""")
residents("JUBILIFE_CITY_SOUTH_HOUSE_1F", """Pachirisu keeps stashing things near the stairs. This week it was my spare keys.
I used to think the whole city fit on the school map. Then I walked to the far gate.""")
residents("JUBILIFE_CITY_SOUTH_HOUSE_2F", """At dinner I can see the reflection of the station lights across the room.
We'll hear the first trainers coming up from Sandgem before breakfast.
I have a photo of this house with grass right up to the front step.""")
residents("JUBILIFE_TV_1F", """The lobby is as far as most visitors go. Production staff use the stairs when the elevator is busy.
Before we record an interview, I ask travelers how their names are pronounced.
When a story comes in from the coast, we check the tide before we send a crew.
The lights in the studio are warm enough to dry a coat after a rainy assignment.
The station can tell what Gym had a big match by where the letters come from next day.""")
residents("JUBILIFE_TV_2F", """I listen for the echo before I pick where to put the microphone.
We keep a spare cable on every shoot. The one you leave behind is the one you'll need.
That shelf has old footage of the Oreburgh mine. The tunnels look narrower in black and white.
Pokémon usually get used to a camera before their trainers do.""")
residents("JUBILIFE_TV_2F_GALLERY", """My favorite clip is a fisherman losing his hat in the wind while his team stays perfectly still.
I cut the footage around the sound of the referee's whistle.
You can see the weather change in the background of that old harbor reel.""")
residents("JUBILIFE_TV_3F", """I once carried a tripod through the snow as far as Acuity Lakefront.
A field reporter always learns the way back to the Pokémon Center first.
The sharpest picture we got of Coronet was shot just after the rain.
We save the end of each tape so there's room for the name of the person who shot it.""")
residents("JUBILIFE_TV_4F", """The upper racks are where we keep recordings that can still be used for a broadcast.
One good minute on television can take a whole afternoon to film.
The transmitter is in a separate room. A Pokémon curious about lights could do real damage in there.""")
residents("LAKE_ACUITY", """The lake keeps a thin rim of ice after the snow on the road has gone soft.""")
residents("LAKE_ACUITY_LOW_WATER", """I'm keeping my distance from the exposed shore. The ground hasn't settled yet.""")
residents("LAKE_VERITY_LOW_WATER", """When the water drops, the reeds tell you where the shoreline used to be.""")
residents("MINING_MUSEUM", """The darker bands in a core sample are easier to see if you hold it sideways.
I used to work underground. Here the lamps stay on even after I take my helmet off.
This fossil came out in two halves. It took a week to fit them back together.
School groups always ask whether a rock can remember being a Pokémon.
Most of our labels were written by the miners who found the specimens.""")
residents("MT_CORONET_1F_NORTH_ROOM_1", """This passage has a draft from both ends. I follow the colder one when I'm returning north.""")
residents("MT_CORONET_2F", """I keep one hand free for the rock wall. There isn't always a place to put your whole foot.
The cave floor channels water off the slope. Rest on a dry shelf if you need to open your pack.
From here you can see how far the light reaches from the lower entrance.""")
residents("OLD_CHATEAU_BACK_MIDDLE_EAST_ROOM", """I took a picture facing this wall and found a frame in it that I couldn't see in the room.""")
residents("OLD_CHATEAU_DINING_AREA", """I counted every chair when I came in. I'm going to count them again on the way out.""")
residents("OREBURGH_CITY", """The mine shift starts before the museum opens. Watch for helmets on the south road.
Roark can pick a fossil out of an ordinary stack of rock at a glance.
The gate to the west is sheltered. It's where I scrape the worst dust off my boots.
I bring two coats underground. You get cold quickly when you stop moving.
At the museum you can see what our boring gray spoil looks like under a good lamp.
The coal wagons used to rattle the windows in the east houses.
I started work here with a Machop that was smaller than my lunchbox.
Route 207 climbs fast at the north end of town. Save some strength for the last stretch.
A Gym visitor once brought a fossil all the way from Hoenn to compare with ours.
After a dusty shift my team gets the first wash, no matter how tired I am.
The best light for drawing the pit is just before the sun drops behind the rim.""")
residents("OREBURGH_CITY_EAST_HOUSE_1F", """The gray apron is the one I wear to the museum. It doesn't show the dust.
I set my boots on the bottom stair where I won't forget them.
If you hear us tapping stones late, it's because my kid wants to know what each one sounds like.""")
residents("OREBURGH_CITY_EAST_HOUSE_2F", """We can see the pit from this floor. The cuts in the rock are clearer on a bright day.
I keep the smallest samples in a box that used to hold sewing thread.
When the windows are closed I only hear the carts at the sharpest turn.""")
residents("OREBURGH_CITY_MIDDLE_HOUSE", """The mine has its own sound in the early morning. Two knocks and you know the shift has started.
The gear by the door is clean. That's how you know someone has tomorrow off.""")
residents("OREBURGH_CITY_NORTHWEST_HOUSE_1F", """I don't let anyone take the stairs in their mine boots.
The first houses on this side were built close to the gate so the shift could get underground quickly.
If the sun is out, put the stone beside the window before you try to name it.""")
residents("OREBURGH_CITY_NORTHWEST_HOUSE_2F", """Our Psyduck prefers the stairs to the lift. I think the hum bothers it.
I used to borrow the family helmet to look for fossils in our flower pots.
Most of the pebbles on that sill came out of my pockets after work.""")
residents("OREBURGH_CITY_NORTH_HOUSE_1F", """I leave the pit maps downstairs where everyone can check them before leaving.
Oreburgh Gate was the first cave my team crossed. We still visit when the weather is bad.
The narrow bowl on our shelf was carved by my aunt from a bad piece of slate.""")
residents("OREBURGH_CITY_NORTH_HOUSE_2F", """Up here you can tell if the smoke is drifting toward town.
A museum guide told me the ridges on my pebble were left by water.
I've been putting off my Gym challenge until I have a partner that likes rough ground.""")
residents("OREBURGH_CITY_SOUTH_HOUSE", """By the time I get back from the mine, dinner smells good halfway across the street.""")
residents("OREBURGH_CITY_WEST_HOUSE", """Our Pikachu's ears are the first thing I see over the sill after a long shift.
The gate stays cold even when the sun is hitting the whole west wall.""")
residents("OREBURGH_GATE_B1F", """I keep to the dry shelf when I stop. That way anyone coming behind me has room to pass.""")
residents("OREBURGH_MINE_B1F", """I can tell which Machop is on shift by the way the ore cart runs into its stop.
Stay in the wide part of the tunnel when you sort your gear.
Some of the marks on the wall are from tools my grandfather used.""")
residents("OREBURGH_MINE_B2F", """Two carts can pass in the main cut. In the side passages, I give the loaded one priority.""")
residents("PASTORIA_CITY", """I scrub mud off the doormat twice a day when the marsh is high.
Wake can project his voice right across the water. Everybody knows when there's a Gym match.
Our streets are built low so the stormwater can run away from the houses.
A Psyduck can stand so still among the reeds that I mistake it for a rock.
I like the view from the observatory when the clouds are low over the marsh.
Route 213 is bright and sandy. By Route 212 you'll be looking for a dry place to stand.
The gym crowd buys snacks from the same few stores after a match.
When the meadow floods, Starly sit on the fence and wait out the rain.
The quickest walk through town depends on which puddles are up to your ankles.
I've never seen Wake look tired after a swim. The rest of us can barely talk by the end.
The water gets warmer near the shallows. Small Pokémon come there first when the sun comes out.""")
residents("PASTORIA_CITY_EAST_HOUSE", """The tide doesn't reach this far inland. A bad rain can still put water right under the step.
I know there are Pokémon in the reeds when all the frogs stop singing at once.""")
residents("PASTORIA_CITY_MIDDLE_HOUSE", """There's a clean towel by the door for anyone coming back from the muddy road.
Some trainers carry a map that folds into quarters. Mine folds around the driest path home.""")
residents("PASTORIA_CITY_NORTHEAST_HOUSE", """Pachirisu refuses to get its feet wet. I carry it to higher ground after a downpour.
The Center staff keep an extra mop ready for the winter rains.""")
residents("PASTORIA_CITY_NORTH_HOUSE", """Psyduck likes the sound of water spilling into a bucket.
I don't keep any furniture on the floor that a flood could carry away.""")
residents("PASTORIA_CITY_OBSERVATORY_GATE_1F", """The stairs lead to the viewing floor. The wetland paths beyond the gate are closed.""")
residents("PASTORIA_CITY_OBSERVATORY_GATE_2F", """I watch for ripples near the reeds. A moving Pokémon leaves a different pattern from falling rain.
There's a strip of water that catches the evening light even when the rest of the marsh goes dark.
I bring my field notebook upstairs when the ground outside is too soft to stand on.""")
residents("PASTORIA_CITY_SOUTHWEST_HOUSE", """I learned to tell berries apart while drawing the wetland plants.
My back room stays dry when the road floods. That's where I keep the albums.""")
residents("POKEMON_DAY_CARE", """When two Pokémon need time to get used to each other, I give each a quiet corner.
People still write to tell us how a Pokémon that used to live here is getting on.""")
residents("POKEMON_LEAGUE_AARON_ROOM", """I tend the plants beside the arena. Aaron always checks the leaves before he checks the seats.""")
residents("POKEMON_LEAGUE_BERTHA_ROOM", """The arena stones hold warmth after the lights go down. I wait for them to cool before sweeping.""")
residents("POKEMON_LEAGUE_FLINT_ROOM", """Service staff keep the floor clear between matches. A fast battle can carry debris halfway across the room.""")
residents("POKEMON_LEAGUE_LUCIAN_ROOM", """I bring the returned books out after the match. The room goes quiet enough to shelve them by ear.""")
residents("POKEMON_MANSION", """The housekeeper keeps the east windows open so the rugs can air.
I dust the picture frames with a cloth that won't catch on the old wood.
Garden visitors usually come in with more grass seeds on their shoes than they expect.
We keep the service corridor clear. Everyone needs to get through at dinner time.""")
residents("POKEMON_MANSION_MAIDS_ROOM", """Grass seeds are the hardest thing to brush out of these uniforms.
I fold the clean sheets first. It gives the garden mud time to dry on the others.""")
residents("POKEMON_MANSION_OFFICE", """We keep the planting records in binders. The oldest sheets still have pressed leaves between them.
It takes more work to keep a garden through winter than it does to plant one.
I was told to check the western path before the next rainfall. It drains slowly.""")
residents("POKETCH_CO_1F", """A screen that looks good in the lab can disappear in direct sun.
I count the buttons by touch when I'm testing a watch with gloves on.
The early prototypes had enough screws to cover this whole desk.
We test the cases in a bucket before we let anyone take one to the marsh.""")
residents("POKETCH_CO_2F", """Clefairy would rather press the same button six times than try the one next to it.
Pachirisu has been the best battery tester we ever had. It never lets a screen go to sleep.""")
residents("POKETCH_CO_3F", """I print watch faces at their real size before choosing the numbers.
Our travel testers bring back grit from every kind of route in Sinnoh.
We keep each prototype in a cloth bag so the screens can't scratch each other.""")
residents("RESTAURANT", """Trainers order the hottest dishes after coming down from Snowpoint, even on a warm day here.""")
residents("ROUTE_202", """Young Starly practice landing along this path. I walk around when they spread their wings.
I make one trip to Jubilife with a light bag, then come back for the rest.""")
residents("ROUTE_203", """I rest before the Oreburgh Gate. Once I'm inside, I can hear my steps all the way down.
My Shinx listens for movement in the grass before I even notice the wind has stopped.""")
residents("ROUTE_204_NORTH", """If you can smell flowers from here, you're almost to Floaroma.""")
residents("ROUTE_204_SOUTH", """The grass gets wet before the trail does. I follow the hard-packed ground into Ravaged Path.""")
residents("ROUTE_205_HOUSE", """People come through here soaked after following the river path. I leave a hook free for a wet coat.
My shoes take much longer to dry in the shade of the forest.""")
residents("ROUTE_205_NORTH", """Eterna is close now. You can hear bicycle bells where the path straightens.""")
residents("ROUTE_205_SOUTH", """I watch for Wingull when the river rises. They always get here before the fishermen.
Down by the power station, the grass bends in the direction of the turbines.
The first shade in the afternoon is on the forest road. I save that stretch for last.
On clear days the river shows more of the forest than you can see from the bank.
When it rains up north, wait a while before crossing the smaller paths by the river.
I go into Floaroma whenever I need supplies. Coming back, my bag smells of flowers.
A Shellos left a trail along the damp bank. It stopped where the sand turned to stone.
Water from the hills comes through here before it reaches the coast.""")
residents("ROUTE_206_CYCLING_ROAD_NORTH_GATE", """Test your brakes before heading downhill. The slope starts right outside.
Eterna is the last city you'll see for a bit if you keep straight on the bike path.
We sweep little stones off the ramp before the regular riders come through.""")
residents("ROUTE_206_CYCLING_ROAD_SOUTH_GATE", """I can tell which cyclists are new by how long they take to stop at the bottom.
The path below the raised road has its own entrance. Check your map before you set off.""")
residents("ROUTE_207", """Part of Oreburgh is hidden from up here. You can still see the dust from the pit.
I bring a little more water for the climb than I ever need on the way down.
Geodude lose their color against the rock here. Look twice before leaning on a boulder.
The north path and the cave entrance can feel like opposite seasons by midday.
Keep your team close when the wind blows over the ledges. Small Pokémon can lose their footing.""")
residents("ROUTE_208_GATE_TO_HEARTHOME_CITY", """After a cold trip through Coronet, the city feels warm even before you get to the gate.
When the sky goes dark over the mountain, people hurry through here without looking back.""")
residents("ROUTE_208_HOUSE", """The berry bushes take the worst of the wind. I put the lower branches back in place after a storm.
Soil this close to Coronet dries on top while it's still wet underneath.
Our window gets just enough sun to ripen a tray of berries indoors.""")
residents("ROUTE_209", """Some people leave flowers by the Lost Tower before they go on to Solaceon.
I can hear my team better if I stay off the main path for a rest.
The light coming off the river makes it easy to miss the bend in the road.
I stop by the tower when my travels take me close. Sometimes I remember small things there.
The fence line can lead you toward Solaceon when the grass gets high.
At Hearthome I used to be afraid of ghosts. Now I bring a warm coat and a good light.
A Bibarel near the water always knows where the firm bank begins.""")
residents("ROUTE_209_GATE_TO_HEARTHOME_CITY", """I remind visitors to speak quietly around the Lost Tower.
The walk into Hearthome feels shorter coming back from the open fields.""")
residents("ROUTE_209_LOST_TOWER_1F", """I come to remember a Pokémon that taught me to be patient.
My team waits quietly here without my having to ask.""")
residents("ROUTE_209_LOST_TOWER_5F", """A little light makes a big difference up here. Take the stairs slowly on the way down.
When the room goes still I can hear the wind cross the stone above us.""")
residents("ROUTE_210_GRANDMA_WILMA_HOUSE", """Visitors try to guess the weather by looking over the ridge. I listen for the birds under the eaves.""")
residents("ROUTE_210_NORTH", """In this fog, hearing a battle doesn't tell you how far away it is.""")
residents("ROUTE_211_EAST", """The rock faces turn dark when it rains. I stay on the trail until the stone dries.""")
residents("ROUTE_212_GATE_TO_HEARTHOME_CITY", """Mud gets in the door track. We clear it every evening.
Check the sky before heading south. The marshy part of the route has very little shelter.
I keep a dry map on the counter for anyone whose own got soaked.""")
residents("ROUTE_212_HOUSE", """Half my visitors come in to wait for the rain to pass.
I keep the old boots by the door because they take longer to wear out than any new pair.
The water line on the wall is from one of the wettest weeks I can remember.""")
residents("ROUTE_212_NORTH", """I always get off the grass before a storm. There's room under the mansion eaves.
The road bends just past the big gate. Stay on the public path if you're heading for Pastoria.
A visiting trainer showed up here with a photo of a garden outside Saffron.
This road has two kinds of rain. One is easy to see and the other soaks you while you're looking away.
I follow the higher edge of the path when water collects in the middle.
A Staravia calls from that row of trees whenever the wind changes.
The mansion hedge makes just enough shelter to get something out of a wet bag.""")
residents("ROUTE_212_SOUTH", """One careless step here and your boot stays in the mud after your foot comes out.
The puddles keep the sky's color even after the light goes flat everywhere else.
I travel with a Wooper. It waits while I find a way around the places it can wade straight through.""")
residents("ROUTE_213", """You can hear the shore through town on a day when the wind is coming off the water.
I find the cleanest shells close to the dunes, out of reach of the tide.
Hotels are uphill. Footstep House is where the sand meets the road.
My little Buizel likes the wave just before it breaks. It always knows where to stand.
The wet sand feels solid until a big wave takes it out from under your feet.""")
residents("ROUTE_213_GATE_TO_PASTORIA_CITY", """Visitors headed to the beach can shake loose sand outside the east door.
The beach road is dry and bright. Pastoria can be wet even when there's no rain in sight.""")
residents("ROUTE_214", """I follow the high bank toward Veilstone. The lower path takes longer after a shower.
You can smell the lake well before you reach the turnoff.""")
residents("ROUTE_214_GATE_TO_VEILSTONE_CITY", """I keep the south doorway clear for trainers coming up from the lake.
The weather at Valor can be different from the weather in town. Don't dress by the city window.""")
residents("ROUTE_215", """I put my notes inside the coat before I take this road. The rain gets through most bags.
You can read the direction of the last storm from the way the grass leans.
The path to Veilstone keeps curving after you see the city. I always leave some extra time.""")
residents("ROUTE_215_GATE_TO_VEILSTONE_CITY", """There's a clear stretch of floor here where you can get the water out of your boots.""")
residents("ROUTE_216_HOUSE", """I warm my gloves before going back out. You lose the feeling in your fingers faster than you think.
Everyone comes in from the cave with cold hands, even if they started out in sunshine.""")
residents("ROUTE_217", """Snow covers the little landmarks first. I look for rooftops and tall trees when the trail disappears.""")
residents("ROUTE_217_NORTHEAST_HOUSE", """I keep the doorway dug out. It's surprising how quickly a drift can fill the gap again.""")
residents("ROUTE_218", """The sound of the canal changes when a boat passes. Give the wash time to reach the bank.
From Jubilife the road looks like a straight crossing. The last stretch is easier with Surf.""")
residents("ROUTE_218_GATE_TO_CANALAVE_CITY", """I send harbor visitors along the east bank if they want the library and the bridge.
Salt from Route 218 dries white on the doorway when it's windy.""")
residents("ROUTE_218_GATE_TO_JUBILIFE_CITY", """The west door leads toward the water. Stay close to the shoreline until you can use Surf.
I check the weather over Canalave before a long shift. The sound of the gate changes when it's gusty.""")
residents("ROUTE_221", """After the long crossing I always take my boots off and check for sand.
The grass by the path grows low enough here to show the direction of the sea wind.""")
residents("ROUTE_221_HOUSE", """Boats used to bring me letters from the mainland. I still listen for them at the same time of day.""")
residents("ROUTE_222", """Sunyshore's solar paths catch the light before the houses do.
I like to hear the sea when I train. It keeps me from rushing through the quiet parts.
The sand here is darker than the sand by Lake Valor. It warms fast after sunrise.
Electric Pokémon move closer to Sunyshore before a storm. I see them from the lower road.""")
residents("ROUTE_222_EAST_HOUSE", """I keep my old field sketches in this house, where the sea air can't scatter them.""")
residents("ROUTE_222_GATE_TO_SUNYSHORE_CITY", """I start early when I'm crossing toward the lake. There is little shade near the city wall.
The lighthouse is the easiest landmark to find after this gate.""")
residents("ROUTE_222_WEST_HOUSE", """Pikachu always find the warmest part of the floor. I sit there when they're done with it.""")
residents("SANDGEM_TOWN_COUNTERPART_HOUSE_1F", """Rowan's research trips start earlier than most fishing boats. We know to leave breakfast ready.
I leave a place by the door for whichever field assistant gets back last.""")
residents("SANDGEM_TOWN_HOUSE", """When a trainer comes to town for Rowan, I point them to the lab before I ask where they started.
After a windy night I sweep the same sand out of the doorway twice.""")
residents("SNOWPOINT_CITY", """Candice gets challengers warmed up just by greeting them. I don't think she ever feels the cold.
The houses are low so the wind can pass over the roofs instead of catching them.
The lake freezes from the bank inward. It takes time for the rest to catch up.
Put on dry socks before you set out south. The snow sticks all the way down from here.
Carving a route through packed snow is hard work. I let the first traveler set the pace.""")
residents("SNOWPOINT_CITY_EAST_HOUSE", """I shake the snow off on the step so it doesn't melt under the stove.
Our spare blankets are the ones trainers use while they're drying a coat.""")
residents("SNOWPOINT_CITY_WEST_HOUSE", """I can tell when a visitor has come through Coronet by the pale dust on their boots.
Some traders put their letters in waxed paper so they survive the hike from the south.""")
residents("SOLACEON_RUINS_ROOM_2", """I use a notebook to keep my place. Every stair looks the same after the first few rooms.""")
residents("SOLACEON_TOWN", """Most of the roads other people call dusty go right past someone's home here.
I carry books to the News Press when they're writing about Pokémon from other regions.
The eastern trail takes you to the ruins. Give the first staircase time to make sense.
The Day Care gets quiet when the Pokémon have all settled in for the afternoon.
I heard about the World Championship from a traveling trainer who was here to see the ruins.
I take the long road past the fences because my team likes the sound of the other Pokémon.
Beyond the north fields the grass gets deep enough to hide a big Pokémon.
I know the weather is changing when Pachirisu comes down from the fence.""")
residents("SOLACEON_TOWN_EAST_HOUSE", """Someone rubbed a puzzle from the ruins onto paper. Now people stop by to argue over the letters.
I keep the sand we track home from the ruins out of my seed pots.""")
residents("SOLACEON_TOWN_NORTHEAST_HOUSE", """A route map makes the ruins look close. It can't tell you where to put your feet on the rocks.
Our table is flat enough to lay out every sketch from a day in the ruins.""")
residents("SOLACEON_TOWN_NORTH_HOUSE", """I carry drinking water instead of relying on the streams out by the tall grass.
On dry mornings I can hear people coming from Route 210 before I can see them.""")
residents("SOLACEON_TOWN_POKEMON_NEWS_PRESS", """I keep one notebook for names and another for things travelers saw.
We print the town news even on weeks when the only story is the weather.""")
residents("SUNYSHORE_CITY", """Volkner can tell which walkway panel has come loose just by listening as he goes past.
The market stays in the shade long after the panels out on the path have caught the sun.
A sailor from Johto told me Olivine has the same habit of putting a lighthouse where everybody can see it.
When the power goes out, people all look up at the solar paths at once.
I meet swimmers coming down from the League. They have the same look on their faces as hikers coming off Coronet.
Vista Lighthouse is worth the walk if the wind's in your favor.
I take the lower street when the panels have just been washed. They can stay slippery for a while.
On clear nights the lights from the paths reach all the way down to the sea.
The northern shore faces the last swim of the Sinnoh League trip.
Electric Pokémon rest in the shade after walking the panels in the midday sun.""")
residents("SUNYSHORE_CITY_EAST_HOUSE", """Our kitchen catches the lighthouse beam for about as long as it takes to pour tea.""")
residents("SUNYSHORE_CITY_NORTHEAST_HOUSE", """I leave the chair nearest the window free. From there you can see where Route 223 begins.""")
residents("SUNYSHORE_CITY_NORTHWEST_HOUSE", """The panels above our roof make enough shade to keep the back room nice and cool.""")
residents("SUNYSHORE_CITY_WEST_HOUSE", """If I leave the radio on during a storm, I know when lightning hits the water.
The western gate gets the travelers who are pleased to have the rainy stretch behind them.
I've kept the old wiring diagram since Volkner rewired the street. He put his notes in the margins.""")
residents("SUNYSHORE_MARKET", """I put my stall on this side because the first customers come down the west walkway.
The sea air takes the shine off polished metal by the end of the day.
I keep the paper bags low on the shelf so they won't blow toward the shore.
Seasoned travelers know to tie the top of a bag before carrying it along the panels.""")
residents("TRAINERS_SCHOOL", """If you write down which move went first, it's much easier to understand why a battle turned.
A Pokémon can be quick and still have trouble on a bad surface. Ask where the match was held.
I learned to count PP before I learned how to buy enough supplies for a whole route.
The newer students always get the window seats. They want to see who heads out onto Route 203.
If one of your moves can help a teammate, it can matter more than an attack.
On our practice sheet I draw an arrow for every type advantage I can remember.
Our teacher keeps an atlas on the shelf for World Championship contenders visiting from abroad.""")
residents("TWINLEAF_TOWN_NORTHEAST_HOUSE", """If you're traveling with Rowan's field notes, keep them dry on the way to the lake.""")
residents("TWINLEAF_TOWN_SOUTHWEST_HOUSE", """The quietest place in Twinleaf is beside the window before anybody sets out for Route 201.
Visitors ask me what's at the end of the south path. Mostly there is water, and room to think.""")
residents("VALOR_CAVERN", """I stop talking when I come through the entrance. Sound stays in this chamber after you stop making it.""")
residents("VALOR_LAKEFRONT", """The hotel path stays up on the bluff. The lake road drops into the trees.
I point out the waterline on the approach when a traveler asks how deep the lake is.
The restaurant lets the evening rush pass before the staff take their own walk by the water.""")
residents("VEILSTONE_CITY", """The big store stays open long enough to see the last trainers back from Route 215.
Maylene trains with her Pokémon. You can see the same footwork on both sides of the arena.
There's a low stone wall near the warehouses. I sit there when the wind's blowing hard.
The stairways get shorter the longer you've been here. A visitor still notices every one.
I chose my first pair of training shoes on an upper floor of that department store.
Trainers come in off the rainy road and head right for the brightest windows.
The stone here is full of little lights when you look at it after rain.
I used to take the long way around the warehouse just to see where the side road went.
You can't tell how hard Maylene hits by looking at the soles of her shoes. They barely wear down.
Hearthome visitors always ask which set of steps leads back out of town.
I carry an extra towel down to the gate whenever the forecast calls for wind.
The stones near the meteorite site stay warm after the rest of the city cools.""")
residents("VEILSTONE_CITY_NORTHEAST_HOUSE", """The clouds catch on the high ridge. I hang clothes out only after they pass.
You can hear the department store shutters when this window is open.""")
residents("VEILSTONE_CITY_NORTHWEST_HOUSE", """My Buneary takes the front steps two at a time. I used to be able to keep up.""")
residents("VEILSTONE_CITY_SOUTHEAST_HOUSE", """The pavement shines after a storm. It's easiest to see from the stairs by the window.
The store used to look tall to me. Then I helped carry supplies into its basement.""")
residents("VEILSTONE_CITY_SOUTHWEST_HOUSE", """I bought the chair by that window because Clefairy likes the patch of afternoon light.
The Gym has a different rhythm on training days. I can feel it through the street stones.""")
residents("VEILSTONE_STORE_1F", """The stairs are handy when you only need one floor. The elevator gets busy with big bags.
I head out after buying enough supplies for the rain on Route 215.
Please leave the center of the lobby open. Travelers stop there to find their floor.
If you've come in from off the northern road, the mat by the door can take even the wettest boots.""")
residents("VEILSTONE_STORE_2F", """I make a list at the door so I remember why I walked upstairs.
I brought my little brother in to see the department store and he counted all the shelves.
The clerk keeps the small boxes low enough to see the writing on them.
The sound of the elevator is different on this floor. That's how I know when to get ready.""")
residents("VEILSTONE_STORE_3F", """I checked every label because I wanted a present that would fit in a trainer's pocket.
The shop lights alter the color of everything. I take a good look by the window first.
I come up here to get a little distance from the racket in the lobby.""")
residents("VEILSTONE_STORE_4F", """People take their time on this floor. I leave a little room around the displays.
The colored display boxes are the first thing my kid asks to see when we get here.
From the upper aisle you can just see the town if you look out past the sign.
I leave my bag empty if I have to carry anything fragile back down the stairs.
A trainer once told me the department store in Celadon also feels bigger on the inside.
The elevator saves my knees after a day when I've carried packages all the way across town.""")
residents("VEILSTONE_STORE_5F", """I stay up here until the rain stops. The view of the street tells me when it's safe to go.
It's easy to spend longer looking at the town than looking at what's on the floor.
An evening crowd always gathers when the clouds clear over the roof.
I like to see how far I can trace the route toward the lake from this height.""")
residents("VEILSTONE_STORE_B1F", """The basement is the best place to wait out a gust. I can still hear it through the stairwell.
Stock comes in before the upper floors get busy. The boxes are gone before most travelers arrive.
The elevator is small compared with the loads the store moves in a day.""")
residents("VISTA_LIGHTHOUSE", """I used to see the League road as a blur from here. Now I can pick out the waves along the whole first turn.
The best time to watch the shoreline is just before the sun shines directly on the glass.""")
residents("WAYWARD_CAVE_1F", """I stop when the passage splits and listen. Coming back, it's easy to take the noisier branch by mistake.""")

# Progress-sensitive conversations read canonical HZSV receipts. Each row has
# a distinct active and cleared line. Actors are still present at the same IDs.
STORY_RESIDENTS = {
    "VALLEY_WINDWORKS_OUTSIDE": (135, (
        ("I can see the turbines from town. I'm waiting to hear if the station workers are safe.",
         "The workers are safe. I can look at the turning blades without worrying again."),
    )),
    "VALLEY_WINDWORKS_BUILDING": (135, (
        ("The machinery is still turning. Whoever's here must be keeping it running.",
         "I'm checking every gauge since Team Galactic left. The steady readings feel good again."),
        ("I heard someone struggling up ahead. I'm staying close to the exit.",
         "This time the footfalls down the hall belong to the shift coming back."),
        ("Mars keeps asking how much power we can pull off the grid.",
         "The grid has room to feed Floaroma again. The big drain went away with Mars."),
        ("I can't leave the circuits unattended while Galactic is in the building.",
         "I can go home once I've checked the last of the backup circuits."),
        ("The fans are loud enough that I can't tell who's on the next floor.",
         "At the end of the shift I'll get to shut down the fans for inspection."),
    )),
    "TEAM_GALACTIC_ETERNA_BUILDING_1F": (137, (
        ("The bike shop owner was taken upstairs. I couldn't get past the entrance.",
         "The bicycle shop owner is back. I'll head over when I finish here."),
    )),
    "TEAM_GALACTIC_ETERNA_BUILDING_2F": (137, (
        ("I saw Jupiter on the top floor. She had someone from town with her.",
         "Jupiter left this floor in a hurry. The doors are still standing open."),
    )),
    "TEAM_GALACTIC_ETERNA_BUILDING_4F": (137, (
        ("Buneary can hear people up here. It won't come out from behind the desk.",
         "Buneary's ears have finally relaxed. The people holding the stairs are gone."),
        ("I came to look for someone from the cycle shop. I'm still listening for a way upstairs.",
         "I can take the stairs again. Nobody's waiting to block the landings."),
    )),
    "GALACTIC_HQ_1F": (159, (
        ("I was told to leave any parcels with the desk nearby. They won't let me upstairs.",
         "There's nobody at the receiving desk. I'll wait outside with the parcel."),
        ("Galactic keeps the loading doors shut even in the middle of a delivery.",
         "They left the loading doors open. I can hear the wind from here."),
        ("The people on the stairs don't look like they're expecting visitors.",
         "I'm going back to the street. There isn't anyone to report the delivery to."),
        ("I hear a lift moving even though the public one is stopped.",
         "The lifts got quiet. I finally heard somebody on the street below."),
        ("That much equipment can't have come in through the public lobby.",
         "The crates are still piled by the wall. Most of the people who put them there are gone."),
    )),
    "GALACTIC_HQ_3F": (159, (
        ("I wait a moment before following anyone onto those pads. It's hard to see where they go.",
         "I can hear a pad fire without hearing boots on the other side anymore."),
    )),
    "GALACTIC_HQ_4F": (159, (
        ("A messenger just came from the lab. Nothing was written on the folder.",
         "There's an empty folder by the lab door. Whoever carried it must've left in a rush."),
    )),
    "GALACTIC_HQ_B1F": (159, (
        ("Somebody wants the lights on down here even when nobody's posted at the stairs.",
         "I'm keeping the lights on while I check what's still in the basement."),
    )),
    "GALACTIC_HQ_B2F": (159, (
        ("The warehouse and the main building share a corridor. The rush down it hasn't stopped.",
         "I finally heard the fan at the far end of this corridor instead of people running."),
    )),
    "GALACTIC_HQ_CONTROL_ROOM": (159, (
        ("The machines upstairs keep sending us new readings.",
         "The latest readings stopped when the cages were opened."),
        ("My orders say to keep those gauges where Saturn left them.",
         "The cages are empty. No one has sent down new orders."),
    )),
    "GALACTIC_HQ_HALL": (159, (
        ("Everyone is supposed to face the stage when the signal comes.", "The microphone is still on. Nobody has touched it."),
        ("I keep the middle aisle clear for whoever is coming up from the lab.", "The middle aisle is still clear. Nobody has come up from the lab."),
        ("The controls over there adjust the lights above the stage.", "I switched off the stage lights. The room felt twice as big in the dark."),
        ("I was sent back for another stack of briefings.", "Briefing sheets went everywhere when people rushed out."),
        ("I can't make out the stage from the back row.", "From the back row I watched the last row of seats empty."),
        ("They told us to leave our Pokémon outside during the briefing.", "I want to take my Pokémon out to see the sky after all this."),
        ("The east side of the hall has room to handle another crowd.", "I could walk down the east side with my eyes shut. It's been empty for a while."),
        ("Somebody keeps calling for more people to come down here.", "That switchboard is so quiet I can hear myself breathe."),
        ("The footsteps in the corridor have been getting louder.", "If there's anyone left in the corridor, they're keeping very still."),
        ("The doors swing inward. Give the people coming in room.", "The door keeps swinging in the draft. I'll pull it shut when I go."),
        ("I heard Cyrus speak even out in the hall last time.", "Nobody asked me to set up for another speech."),
        ("The top step gives a better view during an address.", "Someone left a notebook on the top step. I'll put it with the other lost things."),
    )),
    "GALACTIC_HQ_LABORATORY": (159, (
        ("The equipment is humming all the way down the row of cages.", "The cages are open. The equipment has nothing left to measure."),
        ("I heard something move in the lab before the door shut.", "I'm listening for any of the Pokémon that still need a way out."),
    )),
    "LAKE_VALOR_DRAINED": (148, (
        ("The water went out so fast the Magikarp couldn't follow it.", "Saturn is gone. I'll check the pools for Pokémon still stranded here."),
        ("I can't get near the cavern while Saturn has people posted around it.", "There's room to get down to the cavern now. The footing's still poor."),
        ("Please step around the Magikarp. The biggest pools are still very shallow.", "I hope the water comes back soon. The remaining pools get smaller in the sun."),
    )),
    "SPEAR_PILLAR": (175, (
        ("The air changes at the top of these steps. I'm waiting to see who's up there.",
         "Go back down into Mt. Coronet 6F, then return through the same door. It leads to the distorted summit now."),
        ("The footsteps on the summit don't sound like they belong to the usual climbers.", "The voices at the summit stopped all at once."),
        ("I'm recording every change in the clouds over that stone arch.", "The clouds are thinning around the arch. The sky past it still looks strange."),
        ("If you stop here, you can hear voices over the wind near the pillars.",
         "Cynthia is by the portal on the distorted summit. Take the steps down to Mt. Coronet 6F and come right back up."),
        ("I haven't found any steps higher than these in all of Sinnoh.", "The stone's still in place. I thought it had shifted when I felt the ground move."),
    )),
    "SPEAR_PILLAR_DISTORTED": (200, (
        ("The opening draws the sound away. I can see where the summit used to end.", "The air is calmer here since the trouble on the other side ended."),
        ("I wait until the floor stops shaking before I move any closer.", "The floor sits still now. I can finally tell the rumble from the sound of the wind."),
    )),
}

# New public residents in the three exteriors without civilian templates.
NEW_RESIDENTS = {
    "TwinleafTown": (
        ("POKEFAN_F", 12, 14, "If you're staying with the host family, turn in before the road bends. They keep the light on for visiting trainers."),
        ("LITTLE_BOY", 9, 20, "When Starly crowd the fences I can tell which ones came from the lake by the mud on their feet."),
        ("OLD_MAN", 17, 18, "Prof. Rowan's lab is in Sandgem. Follow the road east once you reach Route 201."),
    ),
    "SandgemTown": (
        ("SCIENTIST_1", 14, 14, "Rowan's lab gets visitors from every region. Most of them ask first when they can head out to see the lakes."),
        ("FISHERMAN", 21, 21, "I set out south when the wind's quiet. There's shelter up here that you won't get on the water."),
        ("GIRL_3", 9, 12, "My Pokémon learned to recognize the red roof before I could read the word Center."),
    ),
    "POKEMON_LEAGUE": (
        ("BEAUTY", 14, 53, "When you've reached this shore, take a minute to look back. Most people never see the whole swim from here."),
        ("SAILOR", 17, 35, "The upper path leads to the hall. Rest the team before you join the challengers."),
        ("HIKER", 14, 17, "The walk through Victory Road wore me out. I'm going to wait here until my team is ready."),
    ),
}

# A resident who remains in the Windworks after the original story script ends.
WINDWORKS_FAMILY = (
    "Dad can still hear me from the door. I'm waiting for him here until Mars goes away.",
    "Dad asked whether I saw the turbines turn. I told him I'd been counting the turns until he came back.",
)

POKEMON_VOICES = {
    "AZELF": "Azelf's gaze makes the chamber seem very still.",
    "BUNEARY": "Buneary twitches one ear and gives a little hop.",
    "CLEFAIRY": "Clefairy hums a soft note and watches for a reply.",
    "DRIFLOON": "Drifloon drifts on the air from the turbines.",
    "HAPPINY": "Happiny cups its smooth stone in both hands.",
    "MACHOP": "Machop sets its feet wide and flexes its arms.",
    "MAGIKARP": "Magikarp splashes in what little water is left.",
    "MESPRIT": "Mesprit watches quietly from the shadows.",
    "PACHIRISU": "Pachirisu curls its tail out of the way.",
    "PIKACHU": "Pika! Pikachu's ears perk up.",
    "PSYDUCK": "Psyduck blinks and holds its head in both hands.",
    "SHROOMISH": "Shroomish settles back against the cool floor.",
    "STARLY": "Starly shakes the lake spray out of its feathers.",
    "UXIE": "Uxie floats in silence with its eyes closed.",
}

# These coordinates identify signs, mailboxes, and display fixtures already
# present on the final staged maps. No block or tileset writes are needed.
SIGNS = {
    "TwinleafTown": (
        (12, 12, 0x003, "TWINLEAF TOWN\nRoute 201 and Lake Verity north."),
        (14, 18, 0x22B, "TWINLEAF GUEST HOUSE\nMail for visiting trainers."),
        (9, 9, 0x22B, "BARRY'S HOUSE\nLocal deliveries."),
    ),
    "SandgemTown": (
        (20, 8, 0x003, "SANDGEM TOWN\nRoute 202 north. Route 219 south."),
        (6, 8, 0x003, "ROWAN POKÉMON LAB\nSinnoh field research."),
        (22, 21, 0x01B, "SANDGEM SHORE\nRoute 219 leads to the sea."),
        (25, 8, 0x003, "TRAINER TIPS\nPokémon Centers heal Pokémon\nfor free."),
    ),
    "JUBILIFE_CITY": (
        (45, 52, 0x2DC, "JUBILIFE CITY\nSandgem via Route 202."),
        (41, 37, 0x003, "TRAINERS' SCHOOL\nClassroom and reading room."),
        (17, 16, 0x003, "POKÉTCH COMPANY\nDevelopment offices and reception."),
        (43, 16, 0x003, "JUBILIFE TV\nBroadcast studios. Visitors use the lobby."),
        (51, 5, 0x2DC, "NORTH EXIT\nFloaroma via Ravaged Path."),
        (62, 17, 0x2DC, "EAST EXIT\nOreburgh via Route 203."),
        (8, 17, 0x2DC, "WEST DISTRICT\nCanalave gate and Route 218."),
        (23, 42, 0x003, "JUBILIFE DIRECTORY\nSchool east. Broadcasting district north."),
    ),
    "OREBURGH_CITY": (
        (56, 15, 0x003, "OREBURGH MINING MUSEUM\nFossils and mine exhibits."),
        (50, 54, 0x003, "OREBURGH MINE\nKeep the haul roads clear."),
        (5, 13, 0x003, "OREBURGH GATE\nRoute 203 and Jubilife to the west."),
        (26, 21, 0x26B, "OREBURGH GYM\nLeader Roark. Rock-type battles."),
        (48, 11, 0x003, "OREBURGH CITY\nRoute 207 north."),
    ),
    "FLOAROMA_TOWN": (
        (19, 13, 0x003, "FLOWER SHOP\nLocal blooms and display beds."),
        (31, 17, 0x003, "EAST EXIT\nRoute 205 and Valley Windworks."),
        (15, 20, 0x003, "FLOAROMA TOWN\nMeadow entrance at the northwest gate."),
    ),
    "ETERNA_CITY": (
        (14, 9, 0x003, "ETERNA CITY\nForest to the west. Cycling Road south."),
        (55, 15, 0x003, "ETERNA STATUE\nNames on the lower stone are worn away."),
        (24, 17, 0x003, "ETERNA CITY DIRECTORY\nHousing east of the Center."),
    ),
    "HEARTHOME_CITY": (
        (11, 42, 0x1E7, "WEST GATE\nRoute 208 and Mt. Coronet."),
        (48, 42, 0x1E6, "EAST GATE\nRoute 209 and the Lost Tower."),
        (26, 15, 0x003, "CONTEST HALL\nHistoric stage and ribbon displays."),
        (35, 30, 0x003, "HEARTHOME CITY\nFan Club and residential district."),
        (20, 30, 0x298, "HEARTHOME DISTRICT\nPlease keep the wide walk clear."),
    ),
    "SOLACEON_TOWN": (
        (14, 11, 0x003, "POKÉMON DAY CARE\nDay Care house and paddocks."),
        (27, 24, 0x003, "SOLACEON NEWS PRESS\nLocal Pokémon news and field notes."),
    ),
    "VEILSTONE_CITY": (
        (23, 38, 0x1D6, "VEILSTONE CITY\nDepartment store north. Gym west."),
        (27, 29, 0x252, "VEILSTONE DEPARTMENT STORE\nShoppers enter at street level."),
        (12, 35, 0x131, "VEILSTONE GYM\nLeader Maylene. Fighting-type battles."),
        (39, 59, 0x003, "SOUTH EXIT\nRoute 214 and Valor Lakefront."),
    ),
    "PASTORIA_CITY": (
        (28, 27, 0x142, "PASTORIA CITY\nGreat Marsh to the north."),
        (19, 26, 0x131, "PASTORIA GYM\nLeader Crasher Wake. Water-type battles."),
        (39, 8, 0x016, "GREAT MARSH OBSERVATORY\nViewing floor access. Field gates closed."),
    ),
    "CELESTIC_TOWN": (
        (21, 24, 0x002, "CELESTIC TOWN\nHistoric cave in the central hollow."),
    ),
    "CANALAVE_CITY": (
        (5, 22, 0x003, "CANALAVE LIBRARY\nRegional histories and field records."),
        (11, 48, 0x003, "CANALAVE CITY\nWest bank waterfront."),
        (7, 45, 0x003, "ELDRITCH RESIDENCE\nHarbor quarter."),
        (26, 14, 0x003, "NORTH QUAY\nIron Island boat at the pier."),
    ),
    "SNOWPOINT_CITY": (
        (10, 51, 0x203, "SNOWPOINT CITY\nRoute 217 via Acuity Lakefront."),
        (13, 33, 0x247, "SNOWPOINT GYM\nLeader Candice. Ice-type battles."),
    ),
    "SUNYSHORE_CITY": (
        (20, 25, 0x003, "SUNYSHORE MARKET\nUse the lower street for stalls."),
        (34, 43, 0x207, "SUNYSHORE CITY\nVista Lighthouse to the east."),
        (19, 10, 0x257, "NORTH SHORE\nRoute 223 and the Sinnoh League."),
    ),
    "POKEMON_LEAGUE": (
        (22, 59, 0x003, "SINNOH POKÉMON LEAGUE\nSouthern Center and Victory Road."),
        (18, 42, 0x01B, "LEAGUE APPROACH\nUpper hall beyond Victory Road."),
    ),
    "MINING_MUSEUM": (
        (4, 4, 0x20F, "OREBURGH CORE SAMPLE\nDark bands formed under pressure."),
        (5, 7, 0x210, "FOSSIL DISPLAY\nFragments from a mine survey."),
        (18, 1, 0x256, "MINE LAMPS\nEquipment from the city collection."),
    ),
    "VALLEY_WINDWORKS_OUTSIDE": (
        (18, 84, 0x003, "VALLEY WINDWORKS\nTurbines feed the local power grid."),
    ),
    "Route201": (
        (55, 3, 0x01B, "ROUTE 201\nSandgem Town east."),
        (40, 12, 0x003, "ROUTE 201 JUNCTION\nTwinleaf Town south."),
        (13, 16, 0x01B, "LAKE VERITY APPROACH\nFollow the path west."),
    ),
    "ROUTE_202": (
        (14, 3, 0x003, "ROUTE 202 NORTH\nJubilife City ahead."),
        (11, 14, 0x003, "ROUTE 202 FOOTPATH\nTall grass along the trail."),
        (21, 25, 0x003, "ROUTE 202 SOUTH\nSandgem Town ahead."),
    ),
    "ROUTE_203": (
        (52, 7, 0x01B, "OREBURGH GATE\nOreburgh on the far side."),
        (4, 18, 0x01B, "ROUTE 203\nJubilife City west."),
    ),
    "ROUTE_204_SOUTH": ((10, 2, 0x003, "RAVAGED PATH\nThrough the cave to north Route 204."),),
    "ROUTE_204_NORTH": ((17, 7, 0x003, "ROUTE 204 NORTH\nFloaroma Town beyond the flower beds."),),
    "ROUTE_205_SOUTH": (
        (17, 18, 0x003, "ETERNA FOREST\nKeep to the trail."),
        (23, 85, 0x003, "ROUTE 205 SOUTH\nFloaroma west. Windworks east."),
    ),
    "ROUTE_205_NORTH": ((26, 18, 0x003, "ROUTE 205 NORTH\nEterna east. Forest west."),),
    "ROUTE_206": ((17, 116, 0x003, "ROUTE 206\nOreburgh approaches south."),),
    "ROUTE_208": ((60, 21, 0x1E6, "ROUTE 208\nHearthome gate east."),),
    "ROUTE_209": (
        (11, 60, 0x003, "ROUTE 209 SOUTH\nHearthome gate west."),
        (56, 10, 0x003, "ROUTE 209 NORTH\nSolaceon Town ahead."),
        (56, 41, 0x003, "LOST TOWER APPROACH\nQuiet around the memorial."),
    ),
    "ROUTE_210_SOUTH": ((28, 51, 0x003, "ROUTE 210\nCafe near the eastern turn."),),
    "ROUTE_210_NORTH": ((7, 11, 0x01B, "ROUTE 210 NORTH\nCelestic Town to the west."),),
    "ROUTE_211_EAST": ((11, 16, 0x003, "ROUTE 211 EAST\nMt. Coronet west. Celestic east."),),
    "ROUTE_212_NORTH": (
        (9, 10, 0x003, "ROUTE 212 NORTH\nHearthome gate ahead."),
        (22, 70, 0x003, "POKÉMON MANSION\nHouse and garden paths."),
    ),
    "ROUTE_213": ((13, 6, 0x1E7, "ROUTE 213\nPastoria gate west. Grand Lake east."),),
    "ROUTE_215": (
        (6, 23, 0x1E6, "ROUTE 215 WEST\nRoute 210 and the cafe."),
        (82, 23, 0x1E7, "ROUTE 215 EAST\nVeilstone gate ahead."),
    ),
    "ROUTE_216": ((18, 23, 0x218, "ROUTE 216 SHELTER\nRoute 217 climbs north."),),
    "Route219": ((21, 1, 0x1E7, "ROUTE 219\nOpen water south across Route 220."),),
}

# The Summit campaign uses 1936–1945 and the Sinnoh gyms use 1967–1971.
# Keep every route opponent's numeric ID explicit for save compatibility.
TRAINERS = (
    (1972, "Route201", "Leif", "Camper", 33, 12, ("Bidoof", "Starly")),
    (1973, "ROUTE_202", "Inez", "Lass", 11, 19, ("Starly", "Shinx")),
    (1974, "ROUTE_202", "Wes", "Youngster", 20, 9, ("Bidoof", "Kricketot")),
    (1975, "ROUTE_203", "Eda", "Lass", 29, 13, ("Abra", "Budew")),
    (1976, "ROUTE_203", "Perrin", "Hiker", 45, 9, ("Geodude", "Zubat")),
    (1977, "ROUTE_204_SOUTH", "Ren", "Bug Catcher", 14, 23, ("Wurmple", "Burmy Plant")),
    (1978, "ROUTE_204_NORTH", "Tansy", "Picnicker", 20, 16, ("Budew", "Geodude")),
    (1979, "ROUTE_205_SOUTH", "Jory", "Fisherman", 24, 62, ("Magikarp", "Shellos West")),
    (1980, "ROUTE_205_SOUTH", "Della", "Hiker", 12, 35, ("Geodude", "Machop")),
    (1981, "ROUTE_205_NORTH", "Nia", "Picnicker", 17, 20, ("Pachirisu", "Buizel")),
    (1982, "ROUTE_206", "Ada", "Cyclist", 14, 65, ("Shinx", "Ponyta")),
    (1983, "ROUTE_207", "Harlan", "Hiker", 22, 15, ("Onix", "Machop")),
    (1984, "ROUTE_208", "Lotte", "Ace", 40, 19, ("Roselia", "Combee")),
    (1985, "ROUTE_209", "Cleo", "Breeder", 46, 37, ("Happiny", "Cleffa", "Pichu")),
    (1986, "ROUTE_209", "Edwin", "Psychic", 20, 52, ("Drowzee", "Abra")),
    (1987, "ROUTE_210_SOUTH", "Kiri", "Breeder", 30, 67, ("Bonsly", "Mime Jr")),
    (1988, "ROUTE_210_NORTH", "Alma", "Ace", 45, 15, ("Swablu", "Buizel", "Shinx")),
    (1989, "ROUTE_211_WEST", "Kenzo", "Black Belt", 15, 14, ("Meditite", "Machop")),
    (1990, "ROUTE_211_EAST", "Nell", "Hiker", 20, 20, ("Nosepass", "Graveler")),
    (1991, "ROUTE_212_NORTH", "Errol", "Gentleman", 18, 24, ("Chatot", "Roselia")),
    (1992, "ROUTE_212_SOUTH", "Pia", "Ranger", 38, 17, ("Wooper", "Marill", "Hoothoot")),
    (1993, "ROUTE_213", "Orla", "Tuber", 32, 30, ("Buizel", "Shellos West")),
    (1994, "ROUTE_214", "Baird", "Ruin Maniac", 24, 48, ("Bronzor", "Shieldon")),
    (1995, "ROUTE_214", "Tess", "Ace", 19, 63, ("Houndour", "Murkrow")),
    (1996, "ROUTE_215", "Vera", "Ranger", 56, 24, ("Marill", "Gligar")),
    (1997, "ROUTE_215", "Oren", "Black Belt", 23, 26, ("Croagunk", "Machop")),
    (1998, "ROUTE_216", "Mira", "Skier", 42, 26, ("Snover", "Swinub")),
    (1999, "ROUTE_217", "Fenn", "Skier", 24, 72, ("Snorunt", "Swinub", "Snover")),
    (2000, "ROUTE_218", "Merritt", "Sailor", 15, 19, ("Wingull", "Machop")),
    (2001, "Route219", "Nessa", "Swimmer F", 18, 17, ("Finneon", "Buizel")),
    (2002, "ROUTE_220", "Tarin", "Swimmer M", 19, 14, ("Finneon", "Wingull")),
    (2003, "ROUTE_220", "Carys", "Swimmer F", 46, 12, ("Staryu", "Tentacool")),
    (2004, "ROUTE_221", "Bram", "Fisherman", 58, 23, ("Remoraid", "Goldeen")),
    (2005, "ROUTE_222", "Piers", "Sailor", 38, 20, ("Mantyke", "Octillery")),
    (2006, "ROUTE_223", "Runa", "Swimmer F", 12, 84, ("Mantyke", "Finneon", "Seadra")),
    (2007, "ROUTE_223", "Fintan", "Swimmer M", 21, 31, ("Pelipper", "Tentacruel")),
    (2008, "OREBURGH_GATE_1F", "Cade", "Hiker", 13, 15, ("Geodude", "Onix")),
    (2009, "OREBURGH_MINE_B2F", "Faron", "Worker", 18, 21, ("Machop", "Geodude")),
    (2010, "ETERNA_FOREST", "Flora", "Bug Catcher", 28, 65, ("Burmy Plant", "Kricketot", "Wurmple")),
    (2011, "ETERNA_FOREST", "Ione", "Psychic", 53, 38, ("Misdreavus", "Meditite")),
    (2012, "WAYWARD_CAVE_1F", "Pax", "Ruin Maniac", 31, 36, ("Bronzor", "Baltoy")),
    (2013, "WAYWARD_CAVE_B1F", "Linn", "Ranger", 20, 22, ("Gible", "Zubat")),
    (2014, "MT_CORONET_1F_SOUTH", "Tor", "Hiker", 18, 15, ("Clefairy", "Chingling", "Graveler")),
    (2015, "MT_CORONET_OUTSIDE_NORTH", "Sela", "Skier", 42, 29, ("Snover", "Sneasel")),
    (2016, "ACUITY_LAKEFRONT", "Bess", "Skier", 13, 16, ("Swinub", "Spheal")),
    (2017, "VICTORY_ROAD_1F", "Rafe", "Black Belt", 20, 63, ("Riolu", "Machoke", "Heracross")),
    (2018, "VICTORY_ROAD_2F", "Anwen", "Ace", 17, 16, ("Magmar", "Gible", "Floatzel")),
    (2019, "IRON_ISLAND_B1F_RIGHT_ROOM", "Hugh", "Worker", 12, 14, ("Magnemite", "Onix")),
)

# Field sprite, battle class, portrait and gender.
ROLES = {
    "Youngster": ("YOUNGSTER", "Youngster", "Youngster", "Male"),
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
    "Breeder": ("POKEFAN_F", "Pkmn Breeder", "Pokemon Breeder F", "Female"),
    "Gentleman": ("GENTLEMAN", "Gentleman", "Gentleman", "Male"),
    "Ranger": ("BEAUTY", "Pkmn Ranger", "Pokemon Ranger F", "Female"),
    "Tuber": ("TUBER_F", "Tuber F", "Tuber F", "Female"),
    "Ruin Maniac": ("HIKER", "Ruin Maniac", "Ruin Maniac", "Male"),
    "Skier": ("EXPERT_F", "Cooltrainer", "Cooltrainer F", "Female"),
    "Sailor": ("SAILOR", "Sailor", "Sailor", "Male"),
    "Worker": ("HIKER", "Hiker", "Hiker", "Male"),
}

# Permanent trainer ID -> challenge, defeat, and later conversation.
TRAINER_LINES = {
    1972: ("Bidoof chewed through my tent rope. Got time for a match while I fix it?",
           "There goes the other rope!", "Starly brings me twigs for repairs. I think it wants a nest on top."),
    1973: ("Shinx lights up when it wants to battle. Look at those ears!",
           "Just a flicker left!", "Starly learned to spot that glow before I did. It's our signal to stop walking."),
    1974: ("Kricketot, give us a drumroll! This is my big match!",
           "Cue the sad part.", "Bidoof drums along with its teeth. We're starting a band."),
    1975: ("Abra says you're heading to Oreburgh. Battle us on the way?",
           "It didn't tell me that part!", "Budew opens up a little more with every sunny mile."),
    1976: ("We train on this side of the gate for the fresh air. Join us!",
           "I need to catch my breath!", "Zubat prefers the tunnel. It hangs in my hood till we get there."),
    1977: ("Spot the leaf that moved? That's my Burmy. Come on out!",
           "So much for camouflage!", "Wurmple keeps eating holes in Burmy's coat. I'm always collecting leaves."),
    1978: ("I found a sunny place for Budew. Let's share it for a match!",
           "You made the most of that sun!", "Geodude warms up like a paving stone. Budew loves sitting on its head."),
    1979: ("My Shellos is pink. What color are the ones where you're from?",
           "You showed your colors!", "A friend east of Mt. Coronet drew me a blue one. Same smile as mine."),
    1980: ("Machop and I count reps to the beat of the windmills. Keep up!",
           "We skipped a beat!", "When the wind dies down, Geodude claps out the rhythm instead."),
    1981: ("Pachirisu hid my lunch again! Distract it with a battle?",
           "Now where's my bag?", "Buizel found the sandwiches in a hollow log. The nuts are still missing."),
    1982: ("Shinx races my front wheel. Let's see how fast your team moves!",
           "You won by a wheel!", "Ponyta used to shy away from the bell. Now it waits for the starting ring."),
    1983: ("This slope is our training ground. How steady are your feet?",
           "You had the better grip!", "Machop climbs beside Onix, one big stone at a time."),
    1984: ("Combee led me to these flowers. Roselia, greet our challenger!",
           "A sweet victory for you!", "I used to buy perfume in Hearthome. Now I walk home with Roselia."),
    1985: ("The little ones have had their nap. Who's up for a play fight?",
           "All tuckered out!", "Happiny tucks a pebble in with Cleffa when it's time for bed."),
    1986: ("I dreamed I'd meet someone by the old tower. Was it you?",
           "My dream ended differently.", "Abra sleeps through the bells. Drowzee wakes up a moment before each one."),
    1987: ("Mime Jr. copies my calls. See if you can tell who's in charge!",
           "Even my sigh got an echo!", "Bonsly cries and Mime Jr. joins in. Then I start to feel a bit weepy too."),
    1988: ("My Swablu can pick out a shape in the thickest fog. Found you!",
           "You saw straight through us!", "Buizel takes the lead by water. Shinx lights the way back."),
    1989: ("Meditite holds a pose while the wind howls. Can you break our focus?",
           "My mind wandered.", "Machop counts breaths instead of punches when we train together."),
    1990: ("Nosepass points north. I point out our next opponent!",
           "I could use a new direction.", "If I set my compass too close to Nosepass, the needle just spins."),
    1991: ("Chatot insists on announcing each match. Kindly indulge us!",
           "A most eloquent reply!", "It learned the entire greeting in a day. We're still working on goodbye."),
    1992: ("I patrol the marsh with Wooper. Up for a muddy match?",
           "Right in the mud!", "Marill's tail floats above the reeds. That's how I find the deep spots."),
    1993: ("My inner tube is the ring. Who can stay in the middle?",
           "I spun right out!", "Buizel tows me back to the sand when my legs get tired."),
    1994: ("Shieldon, face forward! Let's test that ancient defense.",
           "A crack in my theory!", "I made a rubbing of Bronzor's back. Half the marks were just dirt."),
    1995: ("Two dark shapes on the ridge. One barks, one calls. Here they come!",
           "You kept your nerve!", "Murkrow drops shiny stones at my feet. Houndour buries every one."),
    1996: ("Rain brings out my best patrol team. Show me yours!",
           "You weathered it well!", "Gligar shelters under a ledge. Marill jumps in puddles."),
    1997: ("Croagunk never slips on wet stone. Let's see your stance!",
           "I went down on one knee!", "The secret is in those toes. My boots will have to do."),
    1998: ("Fresh powder! Swinub, carve us a line to the challenger!",
           "I caught an edge!", "Snover dusts the tracks behind us. It always looks like the first run."),
    1999: ("Can you see my red scarf? Follow it for a battle!",
           "I lost sight of the finish!", "Snorunt shelters in my tracks until the worst of the wind passes."),
    2000: ("Wind off Canalave! Wingull, show them how we tack!",
           "We lost the wind!", "Machop practices tying knots with me. Untying them takes a whole crew."),
    2001: ("See the flash under the waves? Finneon's ready to race!",
           "You touched shore first!", "I used to swim near Sandgem with a float. Now Buizel swims beside me."),
    2002: ("I've counted a hundred strokes. Time for a battle break!",
           "Make that a longer break!", "Wingull circles when the current changes. I turn back when it does."),
    2003: ("The tide's just right for Staryu. Come take a dip with us!",
           "A perfect turn at the buoy!", "Tentacool looks like a patch of sun on the waves. Watch where you reach."),
    2004: ("My line's gone slack. Remoraid, let's try a different sport!",
           "You took the bait and the match!", "Goldeen likes to nudge the float just to see me jump."),
    2005: ("Mantyke spotted you from the air. Permission to come alongside?",
           "You run a tight ship!", "Octillery holds the chart flat on deck when the sea breeze kicks up."),
    2006: ("We're swimming to the League. Give us a warm-up match!",
           "That used up my second wind!", "Seadra sets a pace even Finneon can keep for the whole crossing."),
    2007: ("Pelipper, keep my towel dry. We're going in!",
           "Soaked from head to toe!", "I hang on to the towel myself now. Pelipper brought it back full of fish."),
    2008: ("A battle in the gate sounds twice as big. Listen to this!",
           "Did I lose twice?", "Onix grinds the stone down so fine it gets into every seam in my pack."),
    2009: ("Shift's over! Machop's still itching to lift something.",
           "That's us clocked out!", "Geodude gets a ride up in the empty carts. I take the stairs."),
    2010: ("I can name a bug by the holes it leaves. Try my other talent!",
           "A hole in my plan!", "Burmy chose three different leaves for that coat. I've drawn each one."),
    2011: ("I hear laughter behind the trees. Misdreavus wants a playmate.",
           "You had the last laugh.", "When the forest goes quiet, Meditite can hear a single leaf fall."),
    2012: ("My chalk marks run in circles. A battle might clear my head!",
           "I'm still going in circles!", "Baltoy spins the same way at every fork. I really should stop asking it."),
    2013: ("Gible follows vibrations. It felt you coming round the bend!",
           "You gave us quite a jolt!", "Zubat scouts the ceiling while Gible checks the floor. I mind the walls."),
    2014: ("Hear that tiny chime? My team is calling you out!",
           "The mountain went quiet.", "Chingling rides on my shoulder. Its bell helps Clefairy find us in the dark."),
    2015: ("Sneasel cut steps in the ice. Think you can match that precision?",
           "You cut a sharper line!", "Snover stays on the uphill side to break the wind for us."),
    2016: ("Spheal rolled all the way to the lake. Let's see you stop it!",
           "A snowbank finish!", "Swinub sniffs out my skis when they vanish in the drifts."),
    2017: ("Riolu felt your resolve as you came in. Let me feel it too!",
           "Strong to the last step!", "Heracross plants its feet before a push. I've added that to my drills."),
    2018: ("I've saved three answers for the League. Ask me a tough question!",
           "You found a fourth question!", "Magmar and Floatzel never agree on the best place to take a break."),
    2019: ("Hear the rails hum? Magnemite's back from the lower level!",
           "That stopped the whole line!", "I check the rails for loose bolts. Magnemite brings them to me."),
    2020: ("We came through Victory Road to practice by the sea. Join us?",
           "The sea air suits you!", "Milotic swims close to shore while Gallade marks out our practice court."),
    2021: ("Steelix polished this rock just by turning around. Watch your step!",
           "That was a rough landing!", "Rhydon leaves deep tracks. Even in the rain I can find our campsite."),
    2022: ("Hariyama and I train on the narrow ledges. Hold your ground!",
           "One step too far!", "Lucario senses the shift in my weight before I even lift my heel."),
    2023: ("Ash on your shoulders already? Let's see how you fare up here!",
           "You shook us off!", "Skarmory spreads its wings over Flareon when ash starts to fall."),
    2024: ("A shape in the sand! A ruin or a challenger?",
           "There goes my expedition!", "I spent an hour brushing sand off a stone. Then Hippowdon yawned."),
    2025: ("Scyther cut this clearing. Pinsir, show them what you can do!",
           "That clipped our wings!", "At dusk I bring a lamp and draw Venomoth in the clearing."),
    2026: ("Wailord, easy on the waves! We've got a guest in our lane.",
           "You made the bigger wave!", "Sealeo likes to balance a beach ball. Pelipper keeps trying to catch it."),
    2027: ("Espeon's whiskers just twitched. Let's see what they picked up.",
           "A future I missed!", "Espeon turns when Grumpig's pearls gleam. What do they sense?"),
}

# This block is in the permanent system bank, below the daily reset range
# (0x920+). Every entry must resolve solely to its native FLAG_UNUSED macro.
PICKUPS = (
    (0x8E5, "Route201", "POKE_BALL", 24, 12),
    (0x8E6, "ROUTE_202", "POTION", 20, 21),
    (0x8E7, "ROUTE_202", "ANTIDOTE", 11, 6),
    (0x8E8, "ROUTE_203", "PARALYZE_HEAL", 18, 17),
    (0x8E9, "ROUTE_204_SOUTH", "REPEL", 17, 24),
    (0x8EA, "ROUTE_204_NORTH", "HEAL_BALL", 18, 14),
    (0x8EB, "ROUTE_205_SOUTH", "X_DEFENSE", 18, 68),
    (0x8EC, "ROUTE_205_SOUTH", "SUPER_POTION", 23, 38),
    (0x8ED, "ROUTE_205_NORTH", "ETHER", 16, 15),
    (0x8EE, "ROUTE_206", "BURN_HEAL", 8, 46),
    (0x8EF, "ROUTE_207", "GREAT_BALL", 35, 19),
    (0x8F0, "ROUTE_208", "REPEL", 49, 18),
    (0x8F1, "ROUTE_209", "AWAKENING", 32, 43),
    (0x8F2, "ROUTE_209", "GREAT_BALL", 54, 21),
    (0x8F3, "ROUTE_210_SOUTH", "FULL_HEAL", 30, 65),
    (0x8F4, "ROUTE_210_NORTH", "SMOKE_BALL", 59, 16),
    (0x8F5, "ROUTE_211_WEST", "POTION", 18, 21),
    (0x8F6, "ROUTE_211_EAST", "DRAGON_FANG", 15, 19),
    (0x8F7, "ROUTE_212_NORTH", "SUPER_REPEL", 16, 35),
    (0x8F8, "ROUTE_212_SOUTH", "MAX_REPEL", 62, 21),
    (0x8F9, "ROUTE_213", "PEARL", 32, 32),
    (0x8FA, "ROUTE_214", "REVIVE", 13, 50),
    (0x8FB, "ROUTE_215", "FULL_HEAL", 51, 29),
    (0x8FC, "ROUTE_216", "ICE_HEAL", 36, 27),
    (0x8FD, "ROUTE_217", "HYPER_POTION", 16, 54),
    (0x8FE, "ROUTE_217", "MAX_REPEL", 18, 87),
    (0x8FF, "ROUTE_218", "HONEY", 13, 23),
    (0x900, "Route219", "PEARL", 25, 4),
    (0x901, "ROUTE_221", "ULTRA_BALL", 72, 22),
    (0x902, "ROUTE_222", "QUICK_BALL", 42, 17),
    (0x903, "ROUTE_223", "RARE_CANDY", 24, 49),
    (0x904, "OREBURGH_GATE_1F", "ESCAPE_ROPE", 17, 16),
    (0x905, "OREBURGH_GATE_B1F", "DUSK_BALL", 33, 12),
    (0x906, "OREBURGH_MINE_B1F", "POTION", 15, 14),
    (0x907, "OREBURGH_MINE_B2F", "ETHER", 24, 22),
    (0x908, "ETERNA_FOREST", "ANTIDOTE", 27, 68),
    (0x909, "ETERNA_FOREST", "NET_BALL", 50, 37),
    (0x90A, "RAVAGED_PATH", "ESCAPE_ROPE", 16, 15),
    (0x90B, "WAYWARD_CAVE_1F", "SUPER_POTION", 30, 32),
    (0x90C, "WAYWARD_CAVE_B1F", "RARE_CANDY", 24, 19),
    (0x90D, "MT_CORONET_1F_SOUTH", "REVIVE", 14, 17),
    (0x90E, "MT_CORONET_2F", "MAX_REPEL", 24, 25),
    (0x90F, "MT_CORONET_B1F", "MAX_ELIXIR", 17, 28),
    (0x910, "MT_CORONET_OUTSIDE_NORTH", "ULTRA_BALL", 43, 34),
    (0x911, "IRON_ISLAND_B1F_LEFT_ROOM", "HYPER_POTION", 13, 8),
    (0x912, "IRON_ISLAND_B2F_LEFT_ROOM", "IRON", 22, 27),
    (0x913, "ACUITY_LAKEFRONT", "ICE_HEAL", 16, 17),
    (0x914, "VICTORY_ROAD_1F", "FULL_RESTORE", 25, 51),
    (0x915, "VICTORY_ROAD_2F", "MAX_REVIVE", 21, 18),
    (0x916, "FUEGO_IRONWORKS_OUTSIDE", "FIRE_STONE", 19, 18),
)


# Existing upper-floor receptionists, in local-ID order. Only Sandgem has three.
RECEPTION = {
    "SandgemTown_PokemonCenter_2F": (
        "Sandgem Trade Club is closed. Held items go along in a trade!",
        "Battle desk on break. Rowan's pupils often have their first match here.",
        "Wireless desk closed. I sort Sandgem's records by Trainer ID.",
    ),
    "JUBILIFE_CITY_POKECENTER_2F": ("Jubilife's link desk is closed. Our last match was on TV!",),
    "OREBURGH_CITY_POKECENTER_2F": ("Oreburgh Trade Club is on break. Miners compare Geodude here.",),
    "FLOAROMA_TOWN_POKECENTER_2F": ("No link trades today. A visitor from the meadow left a jar of Honey on my desk.",),
    "ETERNA_CITY_POKECENTER_2F": ("Eterna's record desk is closed. I'm pressing a forest leaf between the pages of our old log.",),
    "HEARTHOME_CITY_POKECENTER_2F": ("No links today. Hearthome fans love a show of ribbons!",),
    "SOLACEON_TOWN_POKECENTER_2F": ("Solaceon Trade Club closed. I collect photos of Day Care hatchlings.",),
    "VEILSTONE_CITY_POKECENTER_2F": ("No link battles today. Those towels are for Maylene's class.",),
    "PASTORIA_CITY_POKECENTER_2F": ("Pastoria records closed. I'm wiping Great Marsh mud off the log!",),
    "CELESTIC_TOWN_POKECENTER_2F": ("No wireless today. I can see mist rolling into Celestic.",),
    "CANALAVE_CITY_POKECENTER_2F": ("Link desk off duty. This book came from Canalave Library.",),
    "SNOWPOINT_CITY_POKECENTER_2F": ("Snowpoint Trade Club is closed. Leave wet mittens over here!",),
    "SUNYSHORE_CITY_POKECENTER_2F": ("Wireless on hold. Volkner drew a solar panel on this desk!",),
    "POKEMON_LEAGUE_SOUTH_POKECENTER_2F": ("Link battles are on hold. Save your strength for Victory Road just ahead.",),
    "POKEMON_LEAGUE_NORTH_POKECENTER_2F": ("League records closed. Can I see your Sinnoh Badges?",),
    "FightArea_PokemonCenter_2F": ("Fight Area links closed. The first boat brings our biggest crowd.",),
    "SurvivalArea_PokemonCenter_2F": ("No wireless links in the Survival Area today. I keep a paper log for teams back from Stark Mountain.",),
    "ResortArea_PokemonCenter_2F": ("Resort Area Trade Club is on holiday. We're all at the lake!",),
}

MINE_MACHOP = {
    4: "Machop hefts a chunk of coal and holds it out for you to try.",
    5: "Machop taps a rhythm on the rail. A distant clank answers.",
    6: "Machop brushes coal dust off its arms, then proudly flexes both muscles.",
}
