"""Original Horizon dialogue for Sinnoh's M5 campaign and field guides."""

# First interaction, battle defeat (if used), scene resolution, locked, revisited.
CAMPAIGN = {
    "JubilifeTag": (
        "ROWAN: Altogether too bold. Two grown people hounding my assistant in the street! "
        "You came to Sinnoh to challenge its Trainers. Will you stand beside my assistant for this one?",
        "We picked the wrong research team!",
        "ROWAN: A Pokédex is for learning from Pokémon. Galactic is interested in what it can take "
        "from them. Keep that difference in mind on the road to Floaroma.",
        "ROWAN: Take the Oreburgh Gym challenge first. Roark's Coal Badge will tell me "
        "you're ready to help my assistant out here.",
        "ROWAN: The grunts dropped talk of a power station. Check the road east of Floaroma.",
    ),
    "MeadowGrunt": (
        "GRUNT: The flowers bring in a steady supply of Pokémon. Mars told us to keep the "
        "meadow clear and the Windworks locked. Start walking, unless you want to deal with me!",
        "Hey! Don't tell Mars who let you through!",
        "The grunt slips away through the flowers. The second grunt is still holding the key to the Windworks.",
        "A pair of Galactic grunts is causing trouble for Professor Rowan in Jubilife. Check on him first.",
        "The other grunt has the Works Key. Search farther into Floaroma Meadow.",
    ),
    "WorksKey": (
        "GRUNT: My partner was meant to watch the path. So much for that! I'll guard the Works Key myself.",
        "I hope the boss never finds out!",
        "The grunt drops the Works Key. It opens the locked door at Valley Windworks, east of Floaroma.",
        "The first grunt still has the meadow path covered. Get past that lookout before reaching for the key.",
        "The Works Key is in your Bag. Take it to the Windworks door.",
    ),
    "WindworksMars": (
        "MARS: Do you hear those turbines? After hours of work, they finally have something to show for it. "
        "Then you come in with a key that belongs to me. All right. Purugly and I will settle this.",
        "Even Purugly couldn't hold you back!",
        "MARS: The readings will have to do. I'm cutting the experiment short and taking my team out. "
        "You can tell the worker his shift is over.",
        "The Works Key from Floaroma Meadow is needed to reach Mars inside Valley Windworks.",
        "The turbines are back under the workers' control. Route 205 is clear toward Eterna Forest.",
    ),
    "Cheryl": (
        "CHERYL: I can follow the path until the trees close in, and then every path looks the same. "
        "Could we walk to the Eterna exit together? Chansey and I brought enough supplies for both teams.",
        "",
        "CHERYL: Let me see to your team before we start. I'll stay close and keep them healthy until we reach the far exit.",
        "CHERYL: The road from the Windworks still worries me. I'd like to hear that the worker is safe before we set off.",
        "CHERYL: I'm right behind you. Let me look after your team while you find our way to Eterna.",
    ),
    "EternaJupiter": (
        "JUPITER: The cycle shop owner refused to hand over his Pokémon, so I brought him upstairs. "
        "Are you going to make the same mistake? Skuntank, we're still working.",
        "Skuntank, back. We've lost the room.",
        "JUPITER: I've seen how far you'll go over one captive. Keep that in mind if we meet again. "
        "The mechanic is free to leave.",
        "Finish Cheryl's crossing of Eterna Forest, then earn Gardenia's Forest Badge before confronting Jupiter.",
        "The cycle shop owner is safe. His Bicycle gets you onto Cycling Road from Eterna.",
    ),
    "VeilstoneTag": (
        "ASSISTANT: They snatched my Pokédex while I was taking notes by the warehouse. "
        "I can face one of them. Can you take the other so they can't slip past us?",
        "Fine, take your research back!",
        "ASSISTANT: There it is! They bent the cover, but every entry is still here. "
        "I'll copy the notes at the lab as soon as I get back.",
        "ASSISTANT: Drive Jupiter out of the Eterna building and earn Maylene's Cobble Badge. "
        "After that, meet me outside Veilstone's warehouse.",
        "ASSISTANT: My Pokédex is safe. The Fly guide is still in the warehouse if you need it.",
    ),
    "MarshBomb": (
        "GRUNT: One blast took care of our test at the marsh. The next one is already arranged. "
        "If you want answers, you'll have to keep up with me on Route 213!",
        "",
        "The grunt runs for Route 213. The trail leads east from Pastoria toward Valor Lakefront.",
        "Recover the assistant's Pokédex at Veilstone and earn the Fen Badge from Crasher Wake first.",
        "The grunt left through Pastoria's eastern exit. Pick up the trail on Route 213.",
    ),
    "Chase213": (
        "GRUNT: You followed me all the way from Pastoria? My legs are finished. I'm supposed "
        "to keep the next delivery quiet, so I'll settle this with a battle.",
        "This was supposed to be a quiet job!",
        "GRUNT: I'm done. The others have business at Lake Valor. If you ask who told you, it wasn't me!",
        "Follow the Galactic runner from Pastoria's Great Marsh. The chase begins there.",
        "The runner mentioned Lake Valor. Cynthia is waiting on Valor Lakefront.",
    ),
    "SecretPotion": (
        "CYNTHIA: That runner was heading for Valor. I'll keep an eye on the lake. "
        "A flock of Psyduck on Route 210 has been too ill to move. Would you bring them this medicine?",
        "",
        "CYNTHIA: Take the Duck Remedy. Give the Psyduck a little room when it takes effect. "
        "I'll meet you on Route 210 after I've checked the lakefront.",
        "CYNTHIA: There's a Galactic runner on Route 213. Find out what brought him here, then come see me.",
        "CYNTHIA: The Psyduck are gathered at the bend in Route 210. That's where to use the Duck Remedy.",
    ),
    "Psyduck": (
        "The Psyduck are pressing their heads into their wings. One peeks out when you open the Duck Remedy.",
        "",
        "The flock's cries subside. One Psyduck takes a few careful steps up the path. The rest waddle after it.",
        "Their headaches won't let them move. Ask Cynthia at Valor Lakefront for the Duck Remedy.",
        "The flock has moved on. Cynthia is waiting beside the cleared bend.",
    ),
    "OldCharm": (
        "CYNTHIA: Look how quickly they found their feet. Thank you. That trail runs to Celestic Town, "
        "where my grandmother looks after the ruins. Could you carry something to her for me?",
        "",
        "CYNTHIA: Here's the Old Charm. The design is local to Celestic. Grandmother can explain why the "
        "same three shapes keep turning up in stone and cloth.",
        "CYNTHIA: See to the Psyduck with the Duck Remedy first. I'll have a favor to ask after they're well.",
        "CYNTHIA: Give the Old Charm to my grandmother at the ruins in Celestic Town.",
    ),
    "CelesticGrunt": (
        "GRUNT: Centuries of people looking after a pile of stone. If our leader can start the world "
        "over, what's a little demolition ahead of schedule? Stay back!",
        "I can't light it with you standing there!",
        "The grunt backs away from the cave mouth and flees. The elder can inspect the mural in safety.",
        "Bring Cynthia's Old Charm from Route 210 before coming to the Celestic ruins.",
        "The cave is safe. Take Cynthia's Old Charm to the elder inside.",
    ),
    "Mural": (
        "ELDER: My granddaughter Cynthia studied this mural long before she became Sinnoh Champion. "
        "See the same three shapes on her Old Charm? "
        "Three Pokémon gathered here. Our stories remember them as knowledge, feeling, and will.",
        "",
        "ELDER: I'll put the Old Charm away. The three figures are facing the center together. "
        "Whatever power that stone holds, our ancestors drew it with company.",
        "ELDER: A Galactic grunt is still threatening the entrance. Drive him away so I can look at the carving with you.",
        "ELDER: Look closely at the spaces between the figures. The distance each one keeps from the center was deliberate.",
    ),
    "CelesticCyrus": (
        "CYRUS: Knowledge to calculate a purpose, feeling to fear the cost, will to carry it out. "
        "Split an impulse three ways and you call the hesitation wisdom. A world of my design will "
        "carry out its purpose without asking permission.",
        "Your choice made the calculation fail.",
        "CYRUS: You defended a carving because people care about it. You've given me a precise example "
        "of the problem. Keep the stone. I have what I came to learn.",
        "Speak to Celestic's elder about the Old Charm and the mural before confronting Cyrus.",
        "Cyrus has left the ruins. The elder can tell you more about the lakes while you prepare for Canalave.",
    ),
    "Library": (
        "ROWAN: Sit close. The Celestic account describes three Pokémon, and Sinnoh has three lakes. "
        "Barry, keep your finger on Acuity. I want to compare it with the reports from Verity and Valor.",
        "",
        "ROWAN: That report came from Lake Valor. You're the strongest challenger we can spare. "
        "Go to Valor first. My assistant and I will check Verity. Barry, take the north road to Acuity.",
        "ROWAN: Finish with Cyrus in Celestic and bring Byron's Mine Badge from Canalave Gym. "
        "Then we can compare the lake records up here.",
        "The notes mark three destinations. Rowan asked you to check Lake Valor first.",
    ),
    "ValorSaturn": (
        "SATURN: Water, fish, and a few hundred years of quiet. Move them aside and you find one "
        "Pokémon worth the excavation. Azelf is already in transit. You, on the other hand, are still in my way.",
        "You've cost us more time than the blast.",
        "SATURN: Valor was always the first operation. If your professor went to Verity, I'd consider following him.",
        "Meet Professor Rowan on the third floor of Canalave Library to learn what happened at Lake Valor.",
        "Azelf has been taken. Check on Rowan and his assistant at Lake Verity.",
    ),
    "VerityMars": (
        "MARS: The professor put himself between us and the water. My team went around him. "
        "He and the assistant are safe for now. If you've come to get Mesprit back, you'll have to take it up with me.",
        "Purugly, I owe you a quiet trip home.",
        "MARS: Mesprit's transport has left. If your friend up north held out as long as you did, "
        "Jupiter will still be at Acuity when you get there.",
        "Check the drained Lake Valor cavern and deal with Saturn before coming to Verity.",
        "The fight at Verity is over. Barry went north alone. Check Lake Acuity once you can climb to it.",
    ),
    "AcuityWitness": (
        "JUPITER: Your friend charged in without looking past the first opening. Uxie is already on "
        "its way to Veilstone. The cages at headquarters have room for all three.",
        "",
        "JUPITER: Take your friend off the ice. I have a delivery to check at Galactic HQ.",
        "Settle the fight at Lake Verity. Then earn Candice's Icicle Badge and find the Rock Climb guide on Route 217.",
        "Jupiter returned to Veilstone. Look for Looker near the Galactic warehouse.",
    ),
    "StorageKey": (
        "LOOKER: That is your first lesson in surveillance. If the person with the key keeps looking back, "
        "let him turn a corner before you follow. He dropped this behind the warehouse. Can I trust you with it?",
        "",
        "LOOKER: Take the Depot Key. Go through the warehouse basement. Their inner doors use a different "
        "key, so search the lower level before trying the main entrance.",
        "LOOKER: We need confirmation of where the lake Pokémon went. Check on Barry at Lake Acuity first.",
        "LOOKER: Use the Depot Key here at the warehouse. Search the basement for the headquarters key.",
    ),
    "GalacticKey": (
        "A key lies in a case marked Galactic HQ. Its teeth match the locks on the doors above the basement.",
        "",
        "You put the Galactic Key in your Bag. It fits the inner doors of Galactic headquarters.",
        "Speak with Looker at the Veilstone warehouse and get his Depot Key first.",
        "The Galactic Key will open the headquarters doors. Looker is watching the assembly hall.",
    ),
    "Assembly": (
        "LOOKER: Keep your voice down. Cyrus told this room the whole team would inherit the world he builds. "
        "His orders say one man goes to the summit. I'd like a look at those papers on the fourth floor.",
        "",
        "LOOKER: He's left the hall. Go after him upstairs. I can stay here and make sure nobody follows you.",
        "LOOKER: Find the Galactic Key in the basement. We need an open route farther into headquarters.",
        "LOOKER: Cyrus took the Red Chain upstairs. His office is on the fourth floor.",
    ),
    "HQCyrus": (
        "CYRUS: They applauded because each heard something different. The Red Chain is more exact. "
        "The lake Pokémon gave its links the means to command. At Spear Pillar I intend to use them.",
        "You have interrupted a rehearsal.",
        "CYRUS: Every step from here to the summit of Mt. Coronet was decided long before you arrived. "
        "Saturn can answer for the cages. I have something else to attend to.",
        "Meet Looker in Galactic HQ's assembly hall to learn where Cyrus went.",
        "Cyrus left for Mt. Coronet. Find Saturn and the lake trio in the HQ control room.",
    ),
    "HQSaturn": (
        "SATURN: I was given an energy target and told to reach it. He never let me see the drawings "
        "for the thing we were powering. I still have my orders. You'll have to win the release switch.",
        "Fine. You can have the switch.",
        "SATURN: Press the control beside the cages. I've taken the lock off it. "
        "After that, I intend to find out what Cyrus actually built with our work.",
        "Confront Cyrus on the fourth floor before challenging Saturn in the control room.",
        "SATURN: The release control is by the cages. Use it now.",
    ),
    "ReleaseTrio": (
        "The release switch is within reach. Behind the glass, three small shapes turn toward it at the same time.",
        "",
        "The locks release. Uxie, Mesprit, and Azelf rise out of the cages. For a moment they all face Mt. Coronet.",
        "Saturn has the controls locked. Beat him in the control room before trying the release switch.",
        "The cages are empty. Follow the lake Pokémon to Spear Pillar at the summit of Mt. Coronet.",
    ),
    "SummitGrunts": (
        "GRUNT: Cyrus put the two of us here for anyone stubborn enough to climb Coronet. "
        "Let's send these Trainers down before the commanders notice.",
        "That was our only barricade!",
        "The guards retreat down the steps. The summit is open, but Mars and Jupiter still stand between you and the pillars.",
        "Free Uxie, Mesprit, and Azelf in Galactic HQ before climbing to Spear Pillar.",
        "The guards have gone. Join Barry against the two commanders farther up the summit.",
    ),
    "SpearTag": (
        "MARS: You again. We took measurements at the Windworks, then at the lakes. "
        "I want to stay long enough to see what all that work was for. Jupiter, beside me!",
        "We fought for this? Look past the pillars!",
        "Two Red Chains tighten across the summit. Dialga and Palkia pull against them. "
        "Their cries reach you together, then the whole mountain goes quiet.",
        "Get past the two Galactic guards below with Barry before taking on Mars and Jupiter here.",
        "The commanders have fallen back. Go down to Mt. Coronet 6F and turn around. The same door now leads "
        "to the distorted summit, where Cynthia is waiting by the portal.",
    ),
    "DistortionCyrus": (
        "CYRUS: Here even falling depends on where you stand. I could live with a law that strange, "
        "if only people would obey it as faithfully as the water does. You followed me because the "
        "people on the other side asked you to. How long do you intend to let them decide where you go?",
        "Your team chose to follow you anyway.",
        "CYRUS: You can go back to them. I won't. I want to know what this place becomes without anyone "
        "trying to put it in order. Leave me to watch it.",
        "Fill the three marked boulder pits for Uxie, Mesprit, and Azelf before meeting Cyrus on this ledge.",
        "Cyrus stays near the ledge. Find Cynthia before proceeding to Giratina's chamber.",
    ),
    "DistortionCynthia": (
        "CYNTHIA: Every time I thought I'd mapped this place, a footstep proved me wrong. Giratina has "
        "been living here through all of it. I wonder what it made of us coming through its door.",
        "",
        "CYNTHIA: The last path is clear. Let Giratina see how you stand with your partners. "
        "I'll follow when it lets the two worlds settle.",
        "CYNTHIA: Finish the confrontation with Cyrus on this ledge first. Then we can approach Giratina.",
        "CYNTHIA: Go on to the last chamber. Giratina is waiting there in its Origin Form.",
    ),
    "SpringCynthia": (
        "CYNTHIA: Listen to the reeds. I didn't notice the wind until it stopped up there. "
        "I think Giratina was protecting this shore as much as its own world.",
        "",
        "CYNTHIA: Spring Path is open again. Go to the Sandgem lab and tell Professor Rowan what you saw. "
        "I'd like the first account to come from the Trainer who stood there.",
        "CYNTHIA: Settle the encounter with Giratina in the final chamber before leaving for Spring Path.",
        "CYNTHIA: Professor Rowan is at his lab in Sandgem. Tell him the lakes are safe.",
    ),
    "RowanDebrief": (
        "ROWAN: Start with the spring. From there, tell me each thing you saw for yourself. "
        "I have enough secondhand accounts of Spear Pillar to fill a shelf. Yours will be the first I file.",
        "",
        "ROWAN: You arrived in Sinnoh with a challenge ahead of you. You interrupted it for people you "
        "hardly knew. I won't forget that. The east road to Sunyshore is open. Go see what Volkner makes of your team.",
        "ROWAN: Speak with Cynthia at Sendoff Spring before bringing me your account of the summit.",
        "ROWAN: Your account is in the lab notes. The road to Sunyshore is clear for your Gym challenge.",
    ),
}

# First acquisition, prior global acquisition, locked, revisited, bag full.
GIFTS = {
    "RockSmash": (
        "HIKER: Roark showed me where to strike a loose stone. Here's the Rock Smash field guide. "
        "With Sinnoh's Coal Badge, check a cracked rock to use the skill. Your team can keep its moves.",
        "HIKER: You've learned Rock Smash on your travels already. Take this Rare Candy. "
        "The Coal Badge still lets you use your skill on cracked rocks here in Sinnoh.",
        "HIKER: Find me inside Oreburgh Gate if you'd like the Rock Smash field guide.",
        "HIKER: Cracks are your clue. With the Coal Badge, use Rock Smash at the rock itself.",
        "HIKER: Your Bag's packed tight. Clear a little space and I'll have your gift ready here.",
    ),
    "Cut": (
        "CYNTHIA: I'm Cynthia, Sinnoh's Champion. I study the myths carved into Eterna's old statue.\n"
        "Take the Cut field guide. With Gardenia's Forest Badge, check a small tree to clear it. "
        "There's no move to change on your team.",
        "CYNTHIA: I'm Cynthia, Sinnoh's Champion. I study the myths carved into Eterna's old statue.\n"
        "You already know Cut! Please take this Rare Candy instead. "
        "Gardenia's Forest Badge gives you permission to use your skill on small trees here.",
        "CYNTHIA: Find me by the paths in Eterna City for the Cut field guide.",
        "CYNTHIA: Use Cut at small trees once Gardenia has given you the Forest Badge. "
        "I walk past those same trees when I go to read the old statue.",
        "CYNTHIA: Make a little space in your Bag before I hand you your gift. I'll be here when you're ready.",
    ),
    "Defog": (
        "You found the Defog field guide among the Solaceon carvings. With Sinnoh's Relic Badge, "
        "use Defog to clear a foggy area. It takes no team moveslot.",
        "You've already learned Defog. The ball contains a Rare Candy for you instead. "
        "The Relic Badge still authorizes your skill in Sinnoh's foggy areas.",
        "The Defog field guide is in the final chamber of the Solaceon Ruins.",
        "The guide has been collected. With the Relic Badge, Defog clears mist without using a team moveslot.",
        "Your Bag has no room for the package found among the ruins. Clear a slot, then check it again.",
    ),
    "Fly": (
        "You found the Fly field guide in the warehouse. With the Cobble Badge, pick a destination "
        "you've visited from the Fly menu. No teammate needs to learn the move.",
        "You already know Fly from your travels. You take a Rare Candy instead. "
        "Sinnoh's Cobble Badge authorizes trips to destinations you've visited here.",
        "Recover the assistant's Pokédex outside the Veilstone warehouse before collecting the Fly field guide.",
        "The Fly guide has been collected. With the Cobble Badge, choose a visited destination in the Fly menu.",
        "There's no room for this parcel. Make room in your Bag and come back to the warehouse.",
    ),
    "Surf": (
        "ELDER: You stood up for the mural and the people who keep it. Take this Surf field guide. "
        "The Fen Badge lets you use Surf at a suitable shore without changing anyone's moves.",
        "ELDER: So you've already learned Surf on another shore. Take this Rare Candy with my thanks. "
        "The Fen Badge permits Surf on Sinnoh's waters.",
        "ELDER: First deal with Cyrus here in the Celestic ruins. Then we can talk about crossing Sinnoh's waters.",
        "ELDER: Find a gentle shoreline and check the water with your Fen Badge. "
        "The lakes have a different face when you see them from the water.",
        "ELDER: There isn't room to put my gift away safely. Make some space in your Bag and come back.",
    ),
    "Strength": (
        "RILEY: A good foothold matters as much as force on Iron Island. Take the Strength field guide. "
        "Once you have Sinnoh's Mine Badge, check a pushable boulder to move it. "
        "Your team doesn't have to give up a move.",
        "RILEY: You've already learned Strength. Please take this Rare Candy instead. "
        "Byron's Mine Badge lets you put your experience to use on Sinnoh's boulders.",
        "RILEY: Come find me on Iron Island if you need the Strength field guide.",
        "RILEY: With the Mine Badge, you can move a boulder one push at a time. "
        "Look at the ground where it'll land before you start.",
        "RILEY: Your Bag won't take anything else. Make room before you head deeper into the island.",
    ),
    "RockClimb": (
        "You brush snow off the Rock Climb field guide. With the Icicle Badge, "
        "check a marked cliff to climb it. Your partners can keep all their moves.",
        "You've learned Rock Climb before. You collect a Rare Candy instead. "
        "With the Icicle Badge, you can use your skill at marked Sinnoh cliffs.",
        "Search the snow beside the hiker's house on Route 217 for the Rock Climb field guide.",
        "You already checked the parcel. The Icicle Badge authorizes Rock Climb at marked cliffs in Sinnoh.",
        "The snow has kept this parcel safe. Leave it here until you can make room in your Bag.",
    ),
    "Waterfall": (
        "JASMINE: I'm visiting from Olivine in Johto. I came to see how Sunyshore keeps its harbor lit. "
        "Please take this Waterfall field guide. Your Beacon Badge lets you ascend a waterfall from the water "
        "without taking a move from your team.",
        "JASMINE: You've already learned Waterfall. Here's a Rare Candy from Olivine instead. "
        "Your Beacon Badge permits you to use your skill on Sinnoh's falls.",
        "JASMINE: First earn the Beacon Badge from Volkner. I'll wait here with the Waterfall field guide.",
        "JASMINE: Your Beacon Badge lets you use Waterfall while you're on the water. "
        "Look for the harbor light when you pass Olivine again.",
        "JASMINE: Your Bag looks full. Make a little room and come back to the shore before you leave.",
    ),
}

SUPPORT = {
    "JubilifeAssistant": "ASSISTANT: My partner is ready. I'll take the one on the left. Let's give the professor some room.",
    "JubilifeGrunt": "GRUNT: The professor brought help, did he? We'll take his research as soon as we're through here.",
    "JubilifeGruntDefeat": "There goes our chance at his notes!",
    "EternaBikeNote": "A note from the cycle shop owner reads, Thanks for the rescue! Cycling Road is open. "
    "I've left a bike for you if you need one.",
    "RowanRevisit": "ROWAN: How is your research going? Keep recording where you meet each Pokémon. "
    "Even a familiar species can surprise us.",
    "LibraryBarryProgress": "BARRY: I lost to Jupiter at Acuity. This time I'll listen to my team before I rush ahead.",
    "LibraryAssistantProgress": "ASSISTANT: We drove Mars away from Verity. I'm comparing our notes on the lake trio.",
    "EternaBikeOwner": "CYCLE SHOP OWNER: I thought nobody would look on the top floor. I'll open Cycling Road for you. "
    "If you need a Bicycle, take mine. The ride south is the best part of my day.",
    "VeilstoneLooker": "LOOKER: Call me Looker. I'm with the International Police. I'm investigating Team Galactic.\n"
    "While you kept them busy, I unlocked the warehouse. You'll find a Fly guide inside.",
    "VeilstoneGruntDefeat": "The Boss will want a better excuse.",
    "WindworksFamilyWaiting": "GIRL: Dad can see me from his station. I promised I'd stay by the door until his shift is over.",
    "WindworksFamily": "GIRL: Dad asked me to count the turns of the turbines until he came back. "
    "I lost count, but I kept watching the door.",
    "WindworksFather": "WORKER: You stayed here all that time? Come on, we'll go home together when I've secured the machinery.",
    "LibraryBarry": "BARRY: I found Acuity on the map first. Okay, I was holding the map upside down. "
    "I know the road to Snowpoint. I'll check the lake myself.",
    "LibraryAssistant": "ASSISTANT: I've marked the shore at Verity. I'll go there with the professor. "
    "You know more about the trouble at Valor than either of us.",
    "LibraryBarryBefore": "BARRY: Rowan asked me to wait here for his briefing. Do you think he'd mind if I read ahead?",
    "LibraryAssistantBefore": "ASSISTANT: I'm checking what the old books say about Sinnoh's three lakes. "
    "I'll have my notes ready when the professor calls us over.",
    "LibraryBarryAfter": "BARRY: I went back to Acuity and stood there for a while. The water's still again. "
    "I'm glad we all made it back.",
    "LibraryAssistantAfter": "ASSISTANT: Word came back from all three lakes. They're safe. "
    "I've been writing down what happened so the next researcher knows where to start.",
    "LibraryQuake": "The shelves rattle. A book slips to the floor. An emergency alert names Lake Valor.",
    "AcuityBarry": "BARRY: I had a speech ready for when you got here. I was going to say how fast I handled it. "
    "Jupiter beat me before I knew where Uxie was. Please help me get them back.",
    "AcuityBarryBefore": "BARRY: I'm keeping an eye on Acuity. I'll check the far shore while you're here.",
    "AcuityBarryAfter": "BARRY: The lake trio made it out. I'll keep an eye on Acuity until the water settles.",
    "AcuityBarryScene": "BARRY: I kept calling for another attack. I didn't think to look behind her. "
    "Go to Veilstone. I'll get my team warm, then catch up when I can help.",
    "AssemblyCyrus": "CYRUS: The world we inherit is one of accident and delay. When the summit work is complete, "
    "you will see what a world with one purpose looks like. Your work here has brought us to that hour.",
    "ReleaseTrioFlight": "For a heartbeat, all three cages reflect the same light. Then the room goes still.",
    "SummitBarry": "BARRY: I took the long way up. This time I checked the path before I ran. "
    "Two guards, two of us. I'll watch your side if you watch mine.",
    "SummitGruntDefeat": "The summit is yours. The stairs are ours!",
    "SpearBarry": "BARRY: Acuity taught me what happens when I only see my own battle. "
    "I'll watch Mars and Jupiter both. Call it when you see an opening.",
    "SpearBarryBefore": "BARRY: Those Galactic guards are still on the steps. Let's get past them together first.",
    "SpearBarrySafe": "BARRY: We can take our time walking down the mountain now. I might even stop to look at the view.",
    "SpearJupiter": "JUPITER: The runner from Acuity, and the challenger from Eterna. "
    "This time you can both watch what happens when the experiment succeeds.",
    "SpearJupiterDefeat": "No. The Chain was meant to hold.",
    "SpearCyrus": "CYRUS: Time and space answer through the Chain. Once they answer together, the rest of creation must follow.",
    "BoundDialga": "Dialga strains against the red links. Its cry hangs in the air long after its jaw closes.",
    "BoundPalkia": "Palkia pulls at the red links. The pillars seem to lean toward it, then snap back into line.",
    "SpearRift": "Giratina rises out of the rift between the pillars. The Red Chains snap. "
    "Cyrus turns toward the opening just as Giratina pulls him through.",
    "SpearCynthia": "CYNTHIA: Cyrus went through that opening with Giratina. "
    "Step onto the gravity node when you're ready. I'll meet you inside.",
    "SpearCynthiaAfter": "CYNTHIA: The mountain feels steady again. I can finally stand here and hear the wind.",
    "SpearCynthiaArrival": "CYNTHIA: Both chains broke. Dialga and Palkia are free, but I saw Cyrus go through. "
    "Come with me. We'll find out where that opening leads.",
    "GiratinaIntervention": "The rift still holds the outline of Giratina's wings. Beyond it, a blue platform hangs at an impossible angle.",
    "GravityCynthia": "CYNTHIA: I saw the three lake Pokémon run ahead. Watch where they look. "
    "The paired blue nodes turn your footing to the next surface. I think they want us to try one.",
    "DistortionCynthiaArrival": "CYNTHIA: The lake trio made this route for us, pit by pit. "
    "Cyrus has made his choice. I'll stay here and keep the path back in sight.",
    "LakeCue0": "Uxie watches the western pit, then the boulder. Use Strength at the stone with the Mine Badge. "
    "Line up the boulder with the marked pit on the left.",
    "LakeCue1": "Mesprit hangs over the middle pit. Push the boulder toward it with Strength. "
    "The return marker can put the stone back at the start if it gets stuck.",
    "LakeCue2": "Azelf darts between the boulder and the eastern pit. Stand behind the stone and use Strength "
    "to guide it toward the mark on the right.",
    "BoulderReset0": "The western ledge shivers. If the boulder's still loose, it returns to its first resting place. Uxie's filled pit stays filled.",
    "BoulderReset1": "The middle ledge folds back. The loose boulder's path begins again here. Mesprit's filled pit stays filled.",
    "BoulderReset2": "The eastern ledge tilts just enough to return a loose boulder. If Azelf's pit is filled, it stays that way.",
    "GravityWaterfall": "The water falls upward between two blue platforms. Step onto either platform to follow the current "
    "to the other side. This crossing uses the gravity nodes.",
    "Giratina": "Giratina unfolds above the ledge in its Origin Form. The air steadies as it lowers its face toward your team.",
    "GiratinaLocked": "Finish the three boulder deliveries, face Cyrus, and speak with Cynthia on the last ledge "
    "before approaching Giratina.",
    "GiratinaDone": "The chamber hangs quiet. The way to Sendoff Spring is open.",
    "RockClimbHikerLost": "HIKER: My Rock Climb guide slipped out when I shook the snow off my coat. "
    "Search the snow beside this house. Candice's Icicle Badge will let you use it at the marked cliffs.",
    "RockClimbHikerFound": "HIKER: You found the parcel! With the Icicle Badge, check a marked cliff when you're ready to climb. "
    "Your team can keep its moves for Snowpoint Gym and the road beyond.",
}
