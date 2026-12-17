"""Original field and battle dialogue for the M5 Johto campaign."""

# Intro, defeat, TM explanation, revisit, rematch prompt, rematch defeat, return.
GYM_DIALOGUE = {
    "Falkner": (
        "FALKNER: The wind over Violet changes every hour. My father taught me "
        "to watch the feathers on my Pidgeotto's wings for the first sign of a turn.\n"
        "Let's see how well you read the sky from down here.",
        "Even a headwind couldn't stop you.",
        "FALKNER: Roost lets a flier land and recover HP. For that turn it loses "
        "its Flying type. Pick the right moment to come down.",
        "FALKNER: In Sprout Tower you learned to bend. Here you learned when "
        "to stand against the wind.",
        "FALKNER: The wind has turned since we last met. Care to fly another round?",
        "You caught me on the turn again!",
        "FALKNER: Pidgeotto and I are taking the long way home today. "
        "I want to feel this wind for ourselves.",
    ),
    "Bugsy": (
        "BUGSY: I kept a notebook in Ilex Forest until the rain took it. "
        "Scyther led me to a hollow tree and waited out the storm with me.\n"
        "Since then I've filled three more notebooks. Here's what we learned together!",
        "You spotted the gap in my swarm!",
        "BUGSY: U-turn hits and then sends in a teammate. My Scyther uses it "
        "to get out of reach while the other side is still turning around.",
        "BUGSY: The Slowpoke have settled down. I can hear the bugs over the well again.",
        "BUGSY: I have a new pattern in my notes. Want to help me test it?",
        "That wasn't in my notes at all!",
        "BUGSY: Wait there a second. I want to write down what your team just did.",
    ),
    "Whitney": (
        "WHITNEY: Hi! Everyone was telling me about the Trainer who came up "
        "through Union Cave. Did you really walk all that way?\n"
        "Miltank and I have been practicing our timing. Keep your eyes on her feet!",
        "Oh! Miltank… We lost? We really lost?",
        "WHITNEY: Attract can make a foe of the opposite gender hesitate. "
        "Miltank gets an opening when it works. Keep a second plan handy!",
        "WHITNEY: I brought tissues today. And Miltank's favorite snack. "
        "We both felt a lot better after a walk.",
        "WHITNEY: Miltank keeps looking your way. Want to give us another match?",
        "I… did a little better that time!",
        "WHITNEY: This time I can say it right away. That was a great battle!",
    ),
    "Morty": (
        "MORTY: All my life I've watched the sky above the Tin Tower. "
        "For years I thought the rainbow would come if I could just hold still long enough.\n"
        "Then the shapes beneath Burned Tower woke up for you. "
        "Let me see what they saw in your team.",
        "I saw the turn coming and still lost.",
        "MORTY: Shadow Ball strikes from a distance and can lower Special Defense. "
        "My ghosts use the opening to press their attack.",
        "MORTY: I still go to the towers at dusk. Lately I'm listening for "
        "footsteps in the street as much as wings above it.",
        "MORTY: I can picture three ways this battle ends. Would you show me a fourth?",
        "The future took a different turn.",
        "MORTY: My ghosts always settle down after a battle with you. "
        "I'll take them past the tower on the way home.",
    ),
    "Chuck": (
        "CHUCK: Ha! I can hear you now! A waterfall teaches you to keep your feet "
        "when the whole world is pushing you down.\n"
        "My team and I train right here. Come on. Let's see your stance!",
        "You knocked the wind right out of us!",
        "CHUCK: Focus Punch takes a turn to gather your strength. "
        "A hit before the punch lands breaks that focus. Give yourself room!",
        "CHUCK: Now that the waterfall's quiet, I can hear my wife calling me to dinner.",
        "CHUCK: I've been working on my footing since your last visit. Another round?",
        "You'll have me back under the falls!",
        "CHUCK: That was worth drying off for! Next time I'll have a towel ready.",
    ),
    "Jasmine": (
        "JASMINE: I saw Amphy's beam from the Gym steps last night. "
        "Every ship at anchor flashed back. Thank you for bringing the medicine.\n"
        "Steel takes time to heat, but it holds that warmth. "
        "Please let me show you what my partners and I can do.",
        "Steelix held on as long as it could.",
        "JASMINE: Iron Tail hits hard and can lower Defense. "
        "It can miss, so I save it for a chance Steelix can really take.",
        "JASMINE: If you're ever on the water at night, look for Amphy. "
        "I'll tell it to watch for you.",
        "JASMINE: Steelix rested well. Would you like us to battle with you again?",
        "Your partners were there for you.",
        "JASMINE: A little rest for Steelix, and then I'm going to check the lamp.",
    ),
    "Pryce": (
        "PRYCE: I've crossed the Lake of Rage in every season. "
        "I've had thin ice break under my boots and young Pokémon pull me out.\n"
        "You gave them back their quiet lake. As a Gym Leader, "
        "I still owe you the hardest match I can give.",
        "There's more for this old man to learn.",
        "PRYCE: Ice Beam holds its aim better than a blizzard. "
        "A clean hit can freeze the target. On a cold day, one clean hit is enough.",
        "PRYCE: The lake is still again. I might take a walk there when the Gym closes.",
        "PRYCE: My team is warmed up. Would you indulge an old man in one more match?",
        "You made every turn count.",
        "PRYCE: Good. My team will remember that one through the winter.",
    ),
    "Clair": (
        "CLAIR: Dragons hear the tiniest doubt in a Trainer's voice. "
        "I've spent my whole life learning to give a command they can believe.\n"
        "Lance knows the sound of that voice too. "
        "Come across the floor and find out whether you do.",
        "Kingdra… I heard you. I was too late.",
        "CLAIR: TM02 is Dragon Claw. It's a physical strike, "
        "so let a partner with the strength to land it put it to use.",
        "CLAIR: I went back to the shrine yesterday. The Elder asked how Kingdra "
        "was doing before he asked me about the Gym.",
        "CLAIR: The Elder asked me to listen more closely in battle. "
        "Would you give me another chance to practice?",
        "I heard my team clearly this time.",
        "CLAIR: Thank you. It gets easier to say that every time we battle.",
    ),
}

GYM_LOCKED = {
    "Falkner": "FALKNER: Meet Elder Li at the top of Sprout Tower. "
               "When he's trusted you with Flash, come show me what you learned.",
    "Bugsy": "BUGSY: I heard the Slowpoke crying under the well. "
             "Kurt's house is west of here. I'll take challenges when they're safe.",
    "Morty": "MORTY: Go down into Burned Tower. Something in that cellar has been "
             "waiting a long time. Come back after you've seen it.",
    "Chuck": "CHUCK: WHAT? I CAN'T HEAR! The switch upstairs shuts off the falls. "
             "I'll be right here when it goes quiet.",
    "Jasmine": "The Gym is closed while Jasmine looks after Amphy. "
               "Look for her at the top of Olivine Lighthouse.",
    "Pryce": "PRYCE: Go to the Lake of Rage and find Lance. "
             "This Gym can wait until the signal beneath Mahogany has gone quiet.",
    "Clair": "CLAIR: There's a Rocket broadcast coming out of Goldenrod. "
             "I'll open my floor when the Radio Tower is free.",
}

GATE_NOTICES = {
    "BugsyDoor": "AZALEA GYM CLOSED\nVisit Kurt northwest of the Gym.\nThen head to Slowpoke Well and drive out Proton.",
    "MortyDoor": "ECRUTEAK GYM CLOSED\nMeet Silver in Burned Tower.\nThe three beasts are stirring in the cellar.",
    "BeastsDoor": "ECRUTEAK GYM CLOSED\nGo downstairs in Burned Tower.\nJoin Eusine there to see the three beasts awaken.",
    "JasmineDoor": "OLIVINE GYM CLOSED\nFind Jasmine atop the Lighthouse.\nShe is caring for Amphy, the Pokémon that lights the sea.",
    "RemedyDoor": "OLIVINE GYM CLOSED\nSail to Cianwood City.\nAsk the pharmacist there for the Amphy Remedy.",
    "AmphyDoor": "OLIVINE GYM CLOSED\nAmphy needs your help.\nTake the Amphy Remedy to Jasmine atop the Lighthouse.",
    "PryceDoor": "MAHOGANY GYM CLOSED\nMeet Lance at the Lake of Rage.\nHe needs your help with the red Gyarados.",
    "PetrelDoor": "MAHOGANY GYM CLOSED\nMeet Lance under the shop.\nFind Petrel on B3F of Team Rocket's headquarters.",
    "ArianaDoor": "MAHOGANY GYM CLOSED\nStop Ariana on B2F of Rocket HQ.\nShe guards the transmitter for the radio signal.",
    "SignalDoor": "MAHOGANY GYM CLOSED\nFree the six Electrode in Rocket HQ.\nOnce the transmitter is down, report to Lance.",
    "LakeDoor": "The hidden stairs are blocked. Meet Lance at the Lake of Rage and help the red Gyarados first.",
    "IlexDoor": "The path is overgrown. Ask the woman near the thin tree in Ilex Forest for Cut. "
                "Bugsy's Hive Badge lets you use it.",
    "TreeDoor": "Sudowoodo blocks Route 37.\nVisit Goldenrod Flower Shop.\nShow Whitney's badge there to get a SquirtBottle.",
    "BottleDoor": "Use the SquirtBottle on Sudowoodo on Route 36 to open the road north.",
    "RadioDoor": "RADIO TOWER TAKEOVER\nEntry requires 7 Johto Badges.\nStop Team Rocket at the top of the tower.",
    "IceDoor": "ROUTE 44 AND ICE PATH CLOSED\nTeam Rocket is still on the air.\nStop Archer's broadcast at the top of Goldenrod Radio Tower.",
    "DenDoor": "DRAGON'S DEN\nBeat Clair in Blackthorn Gym first.",
    "Route30Egg": "Visit Mr. Pokémon for the Egg.\nLook in the northeast of Route 30.",
    "Route30Silver": "Take the Mystery Egg south. Look for Silver at Cherrygrove's east exit, then return to Elm in New Bark Town.",
}


OPENING = {
    "Frontier": "The trail ends here. Follow the main road through Johto.",
    "Mom": "You look tired from the road. Come sit down and let your team have a rest.",
    "TrainerDefeat": "I'll try a different opening next time.",
    "MysteryEgg": "MR. POKéMON: I carried this egg home inside my coat. "
                  "When I took it out, the shell was warm enough to fog my glasses.\n"
                  "Elm will want to see the markings. Keep it upright on the way back.\n"
                  "You received the Mystery Egg!",
    "Pokedex": "OAK: A shell like that can send a researcher back to the beginning. "
               "You're standing at the beginning of something, too.\n"
               "Take my Pokédex. Every Pokémon you encounter will give you "
               "another reason to open it.\nYou received the Pokédex!",
    "OakWait": "OAK: My friend asked me to come see an egg. "
               "He'd like to show it to you himself. He's right beside me.",
    "OakReturn": "OAK: The egg is in good hands with you. "
                 "Give Elm my regards and keep making notes in your Pokédex.",
    "ReturnedEgg": "ELM: There! The shell moves before the egg even rocks. "
                   "I'll get a lamp and put a cloth around it.\n"
                   "Try Sprout Tower in Violet City while I take some readings. "
                   "Elder Li will know when you're ready for Falkner.",
    "ElmViolet": "ELM: The shell has settled down now. I can watch it from this side "
                 "of the room without disturbing it.\n"
                 "At Sprout Tower, watch how the Elder listens to his partner. "
                 "Falkner will give you a chance to put that into practice.",
    "SilverChallenge": "SILVER: You came from Elm's lab with a Pokémon. "
                       "I took one from the same shelf after you left.\n"
                       "He can keep his notes. I'm going to show him what "
                       "a strong Trainer can do with it.",
    "SilverDefeat": "How did I lose with a partner that strong?",
    "SilverAfter": "SILVER: You caught me once. Next time I'll make every "
                   "Pokémon in my party strong enough to win.",
    "TowerSilver": "SILVER: The Elder saw my starter and asked if I'd ever "
                   "waited for it to come to me on its own.\n"
                   "Elm was just going to leave it on a shelf. I took it "
                   "so we could win. That should have been enough for him.",
    "ElderDefeat": "You let your partner find its footing.",
    "ElderAdvice": "ELDER LI: Flash lights dark rooms as a field action. "
                   "No move slot needed. When you travel, check which badge the region requires.\n"
                   "Tell Falkner the tower has tested you. The floor at his Gym "
                   "is steady, but his Pokémon know every current in the air.",
    "PickupCall": "Rrring! Rrring!\nELM: Can you hear me on your Pokégear?\n"
                  "The egg is healthy. It reacts whenever my aide walks past "
                  "with his team. I think it's ready to travel.\n"
                  "He's waiting at Violet Poké Mart. Would you go see him?",
    "AssistantWait": "AIDE: The lab sent me up to Violet with an incubator. "
                     "Elm will call your Pokégear when we're ready to open it.",
    "AssistantEgg": "AIDE: There it goes again. It rocks whenever your Pokémon "
                    "come close. Elm asked me to let you take it along.\n"
                    "You received a Togepi Egg! Keep it in your party "
                    "while you walk so it can hatch.",
    "AssistantRevisit": "AIDE: Route 32 is a good long walk. "
                        "A few miles with your party should keep the egg warm.",
    "AssistantFull": "AIDE: All six places in your party are full. "
                     "I'll keep the incubator warm until you come back with room.",
    "PostHandoff": "The shell shifts in your hands. A little warmth comes "
                   "through it as you step out into Violet.",
    "Complete": "Route 32 leads south to Union Cave. Beyond the cave is Azalea Town. "
                "The egg will have plenty of company on the walk.",
}

RIVAL = {
    "AzaleaSilver": (
        "SILVER: I heard what you did at the well. The Rockets fold as soon "
        "as they run into somebody who can hit back.\n"
        "I didn't come here to thank you. I want to see whether you got any stronger.",
        "I was waiting for you to give in.",
        "SILVER: Your Pokémon looked tired and still got up for you. "
        "Mine should know better than to slow down.",
        "SILVER: Get going. The forest is right there.",
    ),
    "BurnedSilver": (
        "SILVER: I thought there'd be something strong in the cellar. "
        "All I found was a hole in the floor and a man talking about legends.\n"
        "You're here, at least. Show me how far the road from Violet took you.",
        "I called for more and they had nothing left.",
        "SILVER: If they're tired already, I'll just have to train harder. "
        "Go see what you can find downstairs.",
        "SILVER: The boards over that hole won't hold much longer. "
        "The stairs might be a better way down.",
    ),
    "RoadSilver": (
        "SILVER: Lance told me my partners heard me ask for strength "
        "long before they heard me ask how they were.\n"
        "We trained for this road without shouting once. "
        "I'd like you to see how we battle now.",
        "They trusted me right to the end.",
        "SILVER: I heard my partner behind me when I turned to leave. "
        "It could have stayed where it was. I think I understand Lance now.\n"
        "Go on. I'll catch up after we rest.",
        "SILVER: My team and I are taking a breather. "
        "You've still got time to make it to Indigo today.",
    ),
}

# The matching badge can be earned before or after most of these gifts.
GIFT_DIALOGUE = {
    "Cut": (
        "I lost track of my Farfetch'd in this brush. It came back to the sound "
        "of me trimming the branches. Take this guide to Cut.\n"
        "With the Hive Badge, you can clear a thin tree as a field action. "
        "Your party keeps all its moves.",
        "Young trees grow right across the trail here. Try Cut when the branches block your way.",
        "You learned Cut on another road? Then you know what it's like to clear "
        "this brush. Here, save a Rare Candy for the partner who helps you through.",
    ),
    "Surf": (
        "I watch the dancers cross the stage as lightly as a ripple. "
        "They asked me to pass this Surf guide on to a traveler.\n"
        "The Fog Badge lets you use Surf at a bank. "
        "It opens the water without taking a move slot.",
        "The theater has a fine view of the rain. My mind's already on the path over the water.",
        "So you've already learned to Surf on your travels. "
        "Keep this Rare Candy for the partner that gets you across.",
    ),
    "Fly": (
        "CHUCK'S WIFE: You got the waterfall to stop and my husband to sit still "
        "for a whole minute. Take this guide to Fly.\n"
        "Your Storm Badge lets you fly to places you've visited. "
        "The field action works without a move slot.",
        "CHUCK'S WIFE: Fly home when the sea turns rough. "
        "I promise I'll tell him you crossed it fair and square the first time.",
        "CHUCK'S WIFE: You learned to Fly before you came to Cianwood? "
        "Take a Rare Candy for the partner who brings you home.",
    ),
    "Strength": (
        "HIKER: My camp used to be right where that boulder rolled down. "
        "We got it moving together. Here, take my Strength guide.\n"
        "With the Plain Badge you can push boulders as a field action. "
        "Your team keeps its battle moves.",
        "HIKER: Look where the boulder can go before you push. "
        "Getting it out of a corner is a different day's work.",
        "HIKER: Someone already showed you how to use Strength. "
        "Then take a Rare Candy for your lifting partner.",
    ),
    "RockSmash": (
        "HIKER: I used to pack a hammer just to get through the rubble here. "
        "This Rock Smash guide is a lot lighter.\n"
        "With the Zephyr Badge you can clear cracked rocks on the trail "
        "without giving up a move slot.",
        "HIKER: If you see a crack, try Rock Smash. "
        "Leave the solid boulders for Strength.",
        "HIKER: I can tell you've used Rock Smash on other trails. "
        "Here, keep a Rare Candy in your pack for the next rough stretch.",
    ),
    "Whirlpool": (
        "LANCE: You can hear the drip from the pipes now. "
        "The lake should settle once the signal dies away.\n"
        "Take my Whirlpool guide. With the Glacier Badge you can cross "
        "spinning water without using a move slot.",
        "LANCE: The current will still pull hard. Use Whirlpool at the edge "
        "and keep your eyes on the water ahead.",
        "LANCE: You learned Whirlpool before coming here? Good. "
        "Take this Rare Candy. Your team has earned it down here.",
    ),
    "Waterfall": (
        "A Waterfall guide is tucked inside the case, dry beneath its seal.\n"
        "The Rising Badge lets you climb cascades from the water. "
        "Waterfall works without taking a move slot.",
        "The case is empty. Follow the spray to find water you can climb.",
        "You already learned Waterfall elsewhere. "
        "The case holds a Rare Candy for a team that can climb the falls.",
    ),
}

ELITE_DIALOGUE = {
    "Will": (
        "WILL: I used to know what my team would do before they moved. "
        "After traveling together, I know when to let them surprise me.\n"
        "I guard the first room at Indigo. Show me a turn worth remembering.",
        "That future never crossed my mind.",
        "WILL: Koga is waiting in the next room. "
        "You've shown me how fast you think. He'll see how long you can keep it up.",
    ),
    "Koga": (
        "KOGA: My daughter Janine leads Fuchsia Gym now. "
        "She says the new Trainers there can spot every trap I taught her.\n"
        "I've been working on a few new ones up here. "
        "By the time you see the opening, you'll have to decide whether to take it.",
        "You held your ground through every trap.",
        "KOGA: Bruno is next. If you have an Antidote, use it before you open his door.",
    ),
    "Bruno": (
        "BRUNO: I train on a bare ridge where a missed step means starting over. "
        "Onix has hauled me up that slope more times than I can count.\n"
        "Our feet are on solid ground now. Let's find out what we can do with it.",
        "Your team had the stronger stance.",
        "BRUNO: Take a breath before you go. Karen is going to ask "
        "something different of your team.",
    ),
    "Karen": (
        "KAREN: Everyone has a list of the Pokémon they think can win. "
        "Ask them which partner they'd walk through a storm for and "
        "you'll hear a different answer.\n"
        "I brought the ones I wanted beside me. "
        "Show me what the partners you chose can do.",
        "You gave each one a chance to shine.",
        "KAREN: Keep that team beside you. Lance will understand "
        "exactly why you brought them.",
    ),
    "Lance": (
        "LANCE: I am the reigning Indigo Champion. My dragons and I defend this title together.\n"
        "From the first gate to this room, your team kept finding one more turn. Show me how!",
        "Your team has earned the Indigo title.",
        "LANCE: I remember the first time I walked into that hall. "
        "Go on. Listen for your partners' steps behind you.",
    ),
}


# Left to right, at x = 4, 8 and 12 on the existing upper floors.
RECEPTION = {
    "CherrygroveCity": (
        "Cherrygrove Trade Club here. We're closed, but I can explain a trade. Both partners must agree!",
        "Battle Colosseum signups are closed. First match? Check your moves!",
        "Wireless desk here. All I pick up today is the cry of Wingull!",
    ),
    "VioletCity": (
        "Violet Trade Club is closed. Trade a Bellsprout for Onix? Ask in town!",
        "Battle Colosseum closed today. Falkner's pupils are at the Gym.",
        "Record desk here. Can you hear the boards creak in Sprout Tower?",
    ),
    "Route32": (
        "Route 32 Trade Club is closed. Anglers compare catches here.",
        "No Battle Colosseum bouts today. Need a towel after fishing?",
        "Wireless desk on break. The signal fades near Union Cave.",
    ),
    "AzaleaTown": (
        "Azalea Trade Club is closed. Did Kurt make those Poké Balls?",
        "Battle Colosseum closed. Keep it down or you'll wake the Slowpoke!",
        "No new records in Azalea today. Bugsy filled a page last week!",
    ),
    "GoldenrodCity": (
        "Goldenrod Trade Club is on break. We get visitors from Saffron!",
        "Battle Colosseum closed. Whitney's fans filled every seat!",
        "Wireless is down. I wish we had an aerial like the Radio Tower's!",
    ),
    "EcruteakCity": (
        "Ecruteak Trade Club is closed. A dancer once brought us five different evolutions of Eevee.",
        "Battle Colosseum closed. Morty's guests prefer lantern light.",
        "No new records today. Hear the music from the Dance Theater?",
    ),
    "OlivineCity": (
        "Olivine Trade Club is closed. Sailors bring us news of Pokémon from Vermilion.",
        "No Battle Colosseum signups today. The harbor crew trains in shifts.",
        "Wireless links are down. See that flash? The lighthouse is still on duty.",
    ),
    "CianwoodCity": (
        "Cianwood Trade Club is closed. A swimmer showed me a Shuckle!",
        "Battle Colosseum closed. Chuck's pupils moved all the benches!",
        "No links today. I'm brushing salt off our island records.",
    ),
    "MahoganyTown": (
        "Mahogany Trade Club is closed. Everyone keeps asking what color my Gyarados is.",
        "Battle Colosseum on break. At least our floor has no ice!",
        "Wireless desk here. We're off the air. It's good to hear the lake birds again.",
    ),
    "BlackthornCity": (
        "Trade Club closed. A Dragonair once shed a scale right here!",
        "Battle Colosseum closed. Clair's pupils love a tough pairing.",
        "Wireless desk closed. The cliffs block our signal again.",
    ),
}
