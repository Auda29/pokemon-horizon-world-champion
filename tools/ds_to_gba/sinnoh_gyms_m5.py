"""M5 Sinnoh Gym challenge, leader meetings, and Barry rivalry scripts."""

from dataclasses import dataclass
import re
from struct import unpack_from

from .kanto_living_m5 import point, read
from .sinnoh_gyms import BARRY, GYMS, PREFIX
from .sinnoh_living_m5 import SinnohDialogue

LOCK = "\tlock\n\tfaceplayer\n"
END = "\trelease\n\tend\n"
GUARD = ".ifdef HorizonM5Enabled\n"
BADGE_CITIES = ("Oreburgh", "Eterna", "Hearthome", "Veilstone", "Pastoria", "Canalave", "Snowpoint", "Sunyshore")


@dataclass(frozen=True)
class LeaderDialogue:
    intro: str
    defeat: str
    locked: str
    tm: str
    revisit: str
    prompt: str
    rematch_defeat: str
    after_rematch: str


LEADERS = {
    "Roark": LeaderDialogue(
        "ROARK: So you made it from the mine to my Gym. Down there, one bad swing can bring "
        "half a wall with it. Up here, I get to show you what a good swing can do. "
        "My Rock types are ready. Let's find out how your Sinnoh team handles pressure!",
        "I left one seam open. You struck it clean through!",
        "ROARK: Come down to Oreburgh Mine B2F and see how I split a boulder. "
        "After that demonstration, we'll battle here.",
        "ROARK: Take the TM for Stealth Rock. It leaves sharp stones around the opposing side. "
        "Whenever a foe switches in, the stones hurt it. Rock-weak foes take the worst of it.",
        "ROARK: I told the mine crew how you spotted the seam in my defense. "
        "Now the new miners keep asking if they can watch us battle.",
        "Shall we give the crew a rematch?",
        "You found a different seam this time!",
        "ROARK: I'll go over that last turn on my walk down to the mine. "
        "Tell me next time if you've found a third way through.",
    ),
    "Gardenia": LeaderDialogue(
        "GARDENIA: The clock's open! My three trainers know every spoke by heart. "
        "They'll want to hear how you got past them. You came all this way to try Sinnoh's Gyms. "
        "Let's see how you deal with a team that's put down roots.",
        "I could practically hear my whole team wilt!",
        "GARDENIA: Battle all three trainers around my flower clock. Each win turns the hands. "
        "When the north walkway opens, come back to me.",
        "GARDENIA: Take the TM for Grass Knot. It trips the target with grass. "
        "The heavier the target, the harder it falls. I keep it handy for the big ones.",
        "GARDENIA: I've been replanting around the clock. It looks lovely in daylight. "
        "At night the leaves rustle in that one corner and I find a reason to go home early.",
        "Want to battle while the sun's still up?",
        "How do you keep uprooting my plans?",
        "GARDENIA: Next time I'll let my team spread out before you get to work. "
        "If you pass Eterna Forest, tell me what's flowering near the path.",
    ),
    "Fantina": LeaderDialogue(
        "FANTINA: Ah, my visitor from the Contest Hall! Every lamp gave you just enough light "
        "to find one true door. My Ghost types prefer the moment after a light goes out. "
        "Let us see what you do with that moment!",
        "You found the opening before I changed the lights!",
        "FANTINA: Light the lamps in the first three rooms and take the door marked by the "
        "matching symbol each time. That is how you reach my stage properly.",
        "FANTINA: Here is the TM for Shadow Claw. It strikes with a claw made of shadow. "
        "The swipe often lands a critical hit. Give it a good entrance!",
        "FANTINA: I tried your timing in rehearsal. The dancers took an extra beat to catch up, "
        "and the result was quite marvelous. It deserves another rehearsal.",
        "Shall we bring the Ghost types out for an encore?",
        "I missed the cue. You didn't!",
        "FANTINA: Bravo! Just as I took my bow, you swept the stage out from under me!",
    ),
    "Maylene": LeaderDialogue(
        "MAYLENE: Give me one breath, please. My feet are still cold from training out back. "
        "You got both bags to the end of their rails. That's the rhythm I've been working on "
        "with my Fighting types. Let's see who can keep it under pressure.",
        "I lost my footing. Your team held theirs.",
        "MAYLENE: Stand south of each punching bag and push it north along its rail. "
        "Both bags have to reach the stops and knock the tires out of the way.",
        "MAYLENE: I have a TM for Drain Punch. The user recovers half the damage it deals. "
        "It helps my team keep their feet when a battle runs long. I hope it helps yours.",
        "MAYLENE: I used to repeat the same drill until my legs went numb. "
        "Since our match I've had my team call the pace. The drills go better that way.",
        "Could we try another round together?",
        "My guard came up one breath too late.",
        "MAYLENE: Good match. There's a stretch we do for tired legs if you're heading north. "
        "Hold the railing and take your time.",
    ),
    "Wake": LeaderDialogue(
        "WAKE: You brought the water all the way up! Hear it slap the side of the platform? "
        "I can hear it all the way from the entrance. I'm Crasher Wake, and my Water types "
        "have been waiting to see what a challenger from out of town can do in the deep end!",
        "Ha! My team just got swept off the deck!",
        "WAKE: Raise the water with the green switch, then hit blue from its marked stair. "
        "I want the upper walkway floating before we start.",
        "WAKE: Here's the TM for Brine. It hits twice as hard when the target is down to half "
        "its HP or less. That's your cue to let the wave break!",
        "WAKE: A kid from the Marsh came here to ask how you stayed on your feet. "
        "I had to tell her the truth. You were watching the water while I was making noise.",
        "Ready to make another splash in Pastoria?",
        "The whole platform shook with that finish!",
        "WAKE: That's the sort of battle that sends everyone home wanting to train. "
        "I'll see you out by the Marsh when the Gym closes.",
    ),
    "Byron": LeaderDialogue(
        "BYRON: The last lift shakes a little on the way up. Roark used to put both hands on "
        "the rail. Now he's raising his own challengers down in Oreburgh. You got past my boy. "
        "Let's see what you make of the Steel types I trained here in Canalave.",
        "You bent my defense all the way back!",
        "BYRON: Take the lifts to the top platform. The side platforms let you double back "
        "until you find the lift that reaches me.",
        "BYRON: Take the TM for Flash Cannon. It concentrates light into a steel-bright blast. "
        "Sometimes it lowers the target's Sp. Def. Then the next blast has an easier way in.",
        "BYRON: Roark asked how our match went. I told him I'd learned something from a visitor "
        "he once took underground. Now I owe him the whole account.",
        "Can you give me a second match to tell him about?",
        "There goes another steel wall!",
        "BYRON: That's two accounts Roark is going to enjoy hearing. "
        "Maybe I'll get him on the next boat over and let him see for himself.",
    ),
    "Candice": LeaderDialogue(
        "CANDICE: I heard both snowballs go! That's what I listen for between matches. "
        "Snowpoint gets quiet enough to hear my team's feet on the ice. "
        "Breathe once, then keep your eyes on us. We're happiest when the floor's slippery!",
        "I blinked, and there went the opening!",
        "CANDICE: Clear both snowballs from the upper lanes. Start at the south end of each "
        "ice stretch and build speed before you hit the snow.",
        "CANDICE: The TM is Avalanche. If the target hits the user first that turn, "
        "the return hit deals double damage. Let it come to you, then take your chance.",
        "CANDICE: I asked my students to watch how patiently you set up. "
        "Now they wait at the top of the hill to see who can hold a slide all the way down.",
        "Want to give my class another match to study?",
        "Somehow you're even steadier on the ice!",
        "CANDICE: I have a new drill for tomorrow's class. "
        "I'll tell them who gave me the idea if they can finish it without falling.",
    ),
    "Volkner": LeaderDialogue(
        "VOLKNER: The third gear caught. I can feel it through the floor. When we spoke at "
        "the lighthouse, I said I'd give this Gym one more serious battle. Well, my Electric types "
        "are already straining to get out. Turns out I've been looking forward to it too.",
        "For a second, I forgot to listen to the gears.",
        "VOLKNER: Line up the gear bridges in all three rooms. Each room has a switch. "
        "Follow the powered crossing to the next exit before you move on.",
        "VOLKNER: Here's the TM for Charge Beam. It fires a weak electrical beam with a good "
        "chance to raise the user's Sp. Atk. Let a few charges build and see what happens.",
        "VOLKNER: Flint says people can hear me laughing from the lobby again. "
        "I was sure I'd need to leave this town to find a battle that made me feel that way.",
        "Got enough charge for another round?",
        "My hands are still shaking. Good match.",
        "VOLKNER: I'll leave the lights on tonight. If Flint asks how it went, "
        "tell him I spent the whole match trying to keep up.",
    ),
}


@dataclass(frozen=True)
class RivalDialogue:
    intro: str
    defeat: str
    done: str
    locked: str


RIVAL = {
    "203": RivalDialogue(
        "BARRY: Hey, traveler! I left Twinleaf early so I could get to Oreburgh first. "
        "Then I had to wait here. That's a fine! I'll waive it if you battle me before I go. "
        "Come on, let's see what you and your Sinnoh partner picked up on the road.",
        "Huh? My big opening lasted about one turn!",
        "BARRY: Fine canceled. I can hear the mine carts from the gate! "
        "I'm going to get Roark's badge before you finish catching your breath.",
        "BARRY: I'll be on Route 203, between Jubilife and Oreburgh. Hurry up!",
    ),
    "Hearthome": RivalDialogue(
        "BARRY: I got through Fantina's doors on my second try. Third, if you count the first "
        "time I forgot the lamp. So! We've got three badges each. How about a match before "
        "you take your team into the next town? First one to get set wins the warm-up!",
        "I was a turn ahead until you changed the question!",
        "BARRY: One lamp at a time, one battle at a time. That's what Fantina said. "
        "I'll remember that on the road to Solaceon. Or at least until the next corner.",
        "BARRY: Bring your first three Sinnoh badges back to Hearthome. I want a fair race!",
    ),
    "Pastoria": RivalDialogue(
        "BARRY: I was going to run laps around the Marsh while I waited, but the mud took a "
        "shoe. You beat Maylene too? Let me show you what we practiced in Veilstone. "
        "This time I'm definitely watching what you do before I call my next move.",
        "Okay. I watched it happen and still fell for it.",
        "BARRY: My team's earned a rest. We'll clear the mud off and ask Wake about those "
        "switches. Go on ahead if you're ready. I'll catch up after I find my shoe.",
        "BARRY: I'll wait in Pastoria until you've got Maylene's Cobble Badge.",
    ),
    "Canalave": RivalDialogue(
        "BARRY: The bridge rattles every time the harbor gets a big swell. I stood here "
        "listening to it while my team got their breath back. Bet you thought I'd rush the whole "
        "way to Byron. Let's have a proper match while the bridge is down.",
        "We kept our heads this time. You still got us.",
        "BARRY: Come up to Canalave Library when Rowan calls. You know enough of Sinnoh by "
        "now to spot things the rest of us walk past. I want to hear what you make of those books.",
        "BARRY: Meet me by the Canalave bridge once you've taken Wake's Fen Badge.",
    ),
    "League": RivalDialogue(
        "BARRY: Remember how I used to count every second you kept me waiting? "
        "I had a lot of time to think after Lake Acuity. Up on the mountain, you trusted me to "
        "cover you. I want one more match before you go in, with that same trust on both sides.",
        "I knew you were ready. I wanted to feel it for myself.",
        "BARRY: Go on. You crossed the sea to take this challenge, and you saw it through "
        "with us. Cynthia's going to want your best. I'll be rooting for you from down here.",
        "BARRY: Come back with all eight Sinnoh badges. We'll have our last warm-up here.",
    ),
}

# These trainers remain optional in Oreburgh and drive the clock in Eterna.
SIDE_TRAINERS = {
    "TerraceTrainer0": (
        "The first terrace always catches fresh challengers. Can you keep your balance?",
        "You made it look like level ground!",
        "The next gap is on the other side. Roark laid the walkways out like the mine.",
    ),
    "TerraceTrainer1": (
        "A miner has to know when to brace and when to step aside. Let's see which you choose.",
        "I braced on the wrong side!",
        "That last passage is straight ahead. Roark can hear us all the way from there.",
    ),
    "ClockTrainer0": (
        "I take the first shift at the flower clock. A win from you will put my shift behind us.",
        "My flowers closed up early!",
        "You've finished my shift. Keep around the clock for the trainers you haven't battled.",
    ),
    "ClockTrainer1": (
        "We trimmed the plants back from the clock hands this morning. They have room to move now.",
        "You took that opening fast!",
        "The hands count our wins and losses. They'll open the north path once you beat all three of us.",
    ),
    "ClockTrainer2": (
        "I test Gardenia's seedlings on the last spoke. Show me how your team holds up when mine digs in.",
        "I should have given those roots more room!",
        "If the north lane is open, Gardenia is waiting. If it's closed, ask around the other spokes.",
    ),
}

LAMP_TEXT = (
    "The first lamp catches a blue mark above one door. Follow that mark into the next room.",
    "As the second lamp comes up, look for the matching blue symbol. The other doors take you back.",
    "One more lamp. Follow its blue mark and you'll reach Fantina's stage.",
    "The stage lamp lights the floor around Fantina. All three of the passage lamps are behind you.",
)


def label(name):
    return PREFIX + name


def message(name, mode="MSGBOX_DEFAULT"):
    return f"\tmsgbox {label(name)}Text, {mode}\n"


def jump(name):
    return f"\tgoto {label(name)}\n"


def branch(value, name, *, var="VAR_RESULT", op="eq"):
    return f"\tgoto_if_{op} {var}, {value}, {label(name)}\n"


def special(operation, value, *, result="VAR_RESULT"):
    return f"\tsetvar VAR_0x8004, {value}\n\tspecialvar {result}, {label(operation)}\n"


def story_flag(bit, name, *, when="TRUE"):
    return (f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
            + branch(when, name))


def move(name, local="VAR_LAST_TALKED"):
    return f"\tapplymovement {local}, {label(name)}\n\twaitmovement {local}\n"


def battle(trainer, text):
    return f"\ttrainerbattle_no_intro TRAINER_HORIZON_SINNOH_{trainer}, {label(text)}Text\n"


def defeated(trainer, name):
    return f"\tgoto_if_defeated TRAINER_HORIZON_SINNOH_{trainer}, {label(name)}\n"


class GymScripts:
    def __init__(self, tree, source):
        self.tree = tree
        self.dialogue = SinnohDialogue(tree)
        self.preamble, *parts = re.split(r"(?m)^HorizonSinnoh_(\w+)::\n", source)
        self.blocks = dict(zip(parts[::2], parts[1::2], strict=True))
        if len(self.blocks) * 2 != len(parts):
            raise ValueError("Duplicate Sinnoh Gym script label")

    def text(self, name, value, *, defeat=False):
        # Battle result text scrolls across the battle message window.
        text = self.dialogue.text(label(name) + "Text", value, scroll=defeat)
        self.blocks[name + "Text"] = self.dialogue.scripts[-1].removeprefix(text + "::\n")

    def say(self, name, value):
        self.text(name, value)
        return message(name)

    def terminal(self, name, value):
        self.blocks[name] = self.say(name, value) + END

    def missing_badges(self, count, *, rival=False):
        prefix = "BarryNeedBadge" if rival else "GymNeedBadge"
        return "".join(special("HasLocalBadge", index) + branch("FALSE", prefix + str(index))
                       for index in range(count))

    def source(self):
        return self.preamble + "\n".join(f"{label(name)}::\n{body.rstrip()}\n"
                                        for name, body in self.blocks.items())


def leaders(scripts):
    for index, ((name, code, _, _, badge, _), city) in enumerate(zip(GYMS, BADGE_CITIES, strict=True)):
        dialogue = LEADERS[name]
        actor = "Leader" + name
        for suffix, value in (("Intro", dialogue.intro), ("Defeat", dialogue.defeat),
                              ("Badge", f"You earned the {badge} Badge!"), ("TM", dialogue.tm),
                              ("Revisit", dialogue.revisit), ("Rematch", dialogue.prompt),
                              ("RematchDefeat", dialogue.rematch_defeat), ("AfterRematch", dialogue.after_rematch)):
            scripts.text(actor + suffix, value, defeat=suffix.endswith("Defeat"))
        scripts.blocks[actor] = (LOCK + special("GymReady", index) + branch("FALSE", actor + "Locked")
                                 + defeated(code, actor + "Reward") + message(actor + "Intro")
                                 + battle(code, actor + "Defeat") + jump(actor + "Reward"))
        scripts.blocks[actor + "Reward"] = (
            special("HasLocalBadge", index, result="VAR_0x8006") + special("GymReward", index)
            + branch(4, actor + "Locked")
            + f"\tcall_if_eq VAR_0x8006, FALSE, {label(actor + 'Badge')}\n"
            + branch(0, "GymFull") + branch(3, actor + "Rematch")
            + "\tplayfanfare MUS_OBTAIN_TMHM\n" + message(actor + "TM") + "\twaitfanfare\n" + END
        )
        scripts.blocks[actor + "Badge"] = ("\tplayfanfare MUS_OBTAIN_BADGE\n"
                                           f"\tmessage {label(actor + 'Badge')}Text\n"
                                           "\twaitmessage\n\twaitfanfare\n\twaitbuttonpress\n\treturn\n")
        scripts.blocks[actor + "Rematch"] = (
            message(actor + "Revisit") + f"\tcall {label('GymCareerGreeting')}\n"
            + message(actor + "Rematch", "MSGBOX_YESNO") + branch("NO", "GymEnd")
            + battle(code, actor + "RematchDefeat")
            + "\tspecialvar VAR_RESULT, GetBattleOutcome\n" + branch("B_OUTCOME_WON", "GymEnd", op="ne")
            + message(actor + "AfterRematch") + END
        )
        meetings = {"Fantina": story_flag(129, "ContestHallReminder", when="FALSE"),
                    "Volkner": story_flag(130, "FlintReminder", when="FALSE")
                    + story_flag(131, "LighthouseReminder", when="FALSE")}
        scripts.blocks[actor + "Locked"] = (scripts.missing_badges(index) + meetings.get(name, "")
                                             + scripts.say(actor + "Locked", dialogue.locked) + END)
        leader = "Crasher Wake" if name == "Wake" else name
        if index < len(GYMS) - 1:
            scripts.terminal("GymNeedBadge" + str(index),
                             f"You still need the {badge} Badge. Visit {leader} at the {city} Gym first.")
        scripts.terminal("BarryNeedBadge" + str(index),
                         f"BARRY: You're still missing the {badge} Badge. I'll be here after you've taken "
                         f"on the {city} Gym. Give them a good battle!")

    scripts.blocks["GymCareerGreeting"] = ("\tspecialvar VAR_RESULT, HorizonM5_CareerTitleTier\n"
                                            + branch(1, "GymRegionalGreeting") + branch(2, "GymWorldGreeting")
                                            + "\treturn\n")
    scripts.blocks["GymRegionalGreeting"] = scripts.say(
        "GymRegionalGreeting", "A Regional Champion back on my Gym floor. Your team has covered a lot of ground "
        "since our first match.") + "\treturn\n"
    scripts.blocks["GymWorldGreeting"] = scripts.say(
        "GymWorldGreeting", "Welcome back, World Champion! We've been practicing since we saw you battle at "
        "the World Stadium. Give us the same focus you gave them.") + "\treturn\n"
    scripts.terminal("GymFull", "Your Badge is already recorded. Your Bag is full, so I'll hold the TM here "
                     "for you. Come back after you've made room.")
    scripts.blocks.pop("GymLocked")
    scripts.blocks.pop("GymLockedText")


def mine(scripts):
    tree = scripts.tree
    room = read(tree / "data/maps/Sinnoh_OREBURGH_MINE_B2F/map.json")
    events = room["object_events"]
    roark = next(e for e in events if e["script"] == label("MineRoark"))
    rock_id, rock = next((i, e) for i, e in enumerate(events, 1) if e["script"] == label("RoarkDemoRock"))
    x, y = point(roark)
    east, north = (x + 1, y), (x, y - 1)
    layout = next(entry for entry in read(tree / "data/layouts/layouts.json")["layouts"]
                  if entry["id"] == room["layout"])
    cells = (tree / layout["blockdata_filepath"]).read_bytes()
    occupied = {point(e) for e in events + room["warp_events"]}
    for tx, ty in (east, north):
        if ((tx, ty) in occupied or not (0 <= tx < layout["width"] and 0 <= ty < layout["height"])
                or unpack_from("<H", cells, 2 * (ty * layout["width"] + tx))[0] & 0xFC00 != 0x3000):
            raise ValueError(f"Oreburgh Mine demo cannot stage its rock at {(tx, ty)}")

    scripts.blocks["MineRoark"] = (
        LOCK + scripts.say("MineRoark", "ROARK: Come see how a miner works a seam. I'll put a loose piece "
                           "where you can see what I'm doing.")
        + f"\tcall {label('MineRoarkStage')}\n"
        + scripts.say("MineRoarkDemo", "ROARK: See where the dark bands meet? A miner starts there so the "
                      "rest of the wall stays put. Watch the seam. One quick strike!")
        + "\tclosemessage\n" + move("MineRoarkBreak", str(rock_id)) + special("MeetLeader", 128) + "\twaitse\n"
        + f"\tsetobjectxyperm {rock_id}, {rock['x']}, {rock['y']}\n\tfaceplayer\n"
        + scripts.say("MineRoarkDeparture", "ROARK: See how the two halves came apart? Put what you saw to use "
                      "if you have Rock Smash. I'll head back to Oreburgh Gym. Come try that same eye for a gap "
                      "against my team.") + jump("LeaderDeparture")
    )
    scripts.blocks["MineRoarkStage"] = ("\tgetplayerxy VAR_0x8006, VAR_0x8007\n"
                                         + branch(east[0], "MineRoarkStageNorth", var="VAR_0x8006"))
    for location, (rx, ry), facing in (("MineRoarkStage", east, "Right"), ("MineRoarkStageNorth", north, "Up")):
        # The Morti cave separates the legacy actor and rock. Bring the same
        # object into view during the scene and restore its template on exit.
        scripts.blocks[location] = scripts.blocks.get(location, "") + (
            f"\tsetobjectxyperm {rock_id}, {rx}, {ry}\n\taddobject {rock_id}\n"
            f"\tsetobjectxy {rock_id}, {rx}, {ry}\n" + move("LeaderFace" + facing) + "\treturn\n"
        )
    scripts.blocks["MineRoarkBreak"] = "\trock_smash_break\n\tstep_end\n"
    scripts.blocks["LeaderFaceRight"] = "\tface_right\n\tstep_end\n"
    scripts.blocks["LeaderFaceUp"] = "\tface_up\n\tstep_end\n"
    scripts.text("RoarkDemoRock", "There's a thin crack across this stone. Roark is working deeper in the mine.")


def introductions(scripts):
    mine(scripts)
    scripts.blocks["LeaderTurnAway"] = "\tface_away_player\n\tdelay_16\n\tstep_end\n"
    scripts.blocks["LeaderDeparture"] = (move("LeaderTurnAway") + "\tfadescreen FADE_TO_BLACK\n"
                                          "\tremoveobject VAR_LAST_TALKED\n\tfadescreen FADE_FROM_BLACK\n" + END)
    scripts.blocks["ContestFantina"] = (
        LOCK + scripts.say("ContestFantina", "FANTINA: You came for a badge? I was just watching the dancers "
                           "rehearse their entrances. They learn to pick a mark out of a dark room. My Gym asks "
                           "you to do the same. Light the lamps, then let the symbols choose your doors. "
                           "You won't need Flash. I'll be waiting on the other side.")
        + special("MeetLeader", 129) + branch("FALSE", "ContestHallReminder") + jump("LeaderDeparture")
    )
    scripts.blocks["Flint"] = (
        LOCK + special("HasLocalBadge", 7) + branch("TRUE", "FlintReady")
        + story_flag(131, "FlintGymHint") + story_flag(130, "FlintRepeats")
        + scripts.say("Flint", "FLINT: You're the contender who came through Mt. Coronet? "
                      "I'm Flint of the Elite Four. My friend Volkner keeps tinkering with the Gym because he "
                      "can't find a battle worth opening it for. He's up at Vista Lighthouse. "
                      "Ask him what he'd do if a challenger finally made the trip worthwhile.")
        + special("MeetLeader", 130) + END
    )
    scripts.terminal("FlintReady", "FLINT: Volkner said you had him leaning over the rail to see what came next. "
                     "Bring that team to the League, if it's ready. I'll have a seat waiting by the fire.")
    scripts.terminal("FlintGymHint", "FLINT: Saw Volkner go by on his way to the Gym. He was almost running. "
                     "Go give him the match he went back for!")
    scripts.terminal("FlintRepeats", "FLINT: Take the raised walk to Vista Lighthouse. Volkner's looking out to "
                     "sea. Tell him I sent you if he gives you that stare of his.")
    scripts.blocks["LighthouseVolkner"] = (
        LOCK + story_flag(130, "FlintReminder", when="FALSE")
        + move("LeaderFaceUp")
        + scripts.say("LighthouseVolkner", "VOLKNER: From here you can see the lights along the League approach. "
                      "I used to stare that way and think I'd have to go there for a decent battle.")
        + "\tfaceplayer\n"
        + scripts.say("LighthouseVolknerChallenge", "Flint sent you up here? He never could leave well enough "
                      "alone. All right. I'll give the Sunyshore Gym one more serious match. "
                      "Set the gears turning, and come find me in the third room.")
        + special("MeetLeader", 131) + branch("FALSE", "FlintReminder") + jump("LeaderDeparture")
    )
    scripts.terminal("ContestHallReminder", "FANTINA: Come see me in the Contest Hall lobby before taking on "
                     "the Gym. I want to explain the lights before you step on my stage.")
    scripts.terminal("FlintReminder", "VOLKNER: Flint's out in Sunyshore City. Talk to him before you ask me "
                     "for a match. He'll tell you what brought me up here.")
    scripts.terminal("LighthouseReminder", "VOLKNER: Meet me at Vista Lighthouse before we battle. "
                     "I'd like a word about the Gym while we can hear ourselves think.")


def side_trainers(scripts):
    for name, (intro, defeat, done) in SIDE_TRAINERS.items():
        index = int(name[-1])
        clock = name.startswith("Clock")
        trainer = ("CLOCK_" if clock else "TERRACE_") + str(index)
        scripts.text(name + "Defeat", defeat, defeat=True)
        scripts.blocks[name] = (LOCK + defeated(trainer, name + "Won") + scripts.say(name + "Intro", intro)
                                + battle(trainer, name + "Defeat") + jump(name + "Won"))
        update = special("ClockWin", index) + "\tspecial DrawWholeMapView\n" if clock else ""
        scripts.blocks[name + "Won"] = update + scripts.say(name + "Done", done) + END
    for index, text in enumerate(LAMP_TEXT):
        scripts.text(f"Lamp{index}", text)


def rival(scripts):
    for index, (name, trainer, _, _, badge_count) in enumerate(BARRY):
        entry = RIVAL[name]
        actor = "Barry" + name
        scripts.text(actor + "Defeat", entry.defeat, defeat=True)
        scripts.blocks[actor] = (LOCK + special("BarryReady", index) + branch("FALSE", actor + "Locked")
                                 + defeated(trainer, actor + "Done") + move("BarryNotice")
                                 + f"\tcall {label(actor)}Battle\n" + jump(actor + "Done"))
        scripts.blocks[actor + "Battle"] = ("\tplaybgm MUS_HORIZON_ENCOUNTER_BARRY, FALSE\n"
                                             + scripts.say(actor + "Intro", entry.intro)
                                             + battle(trainer, actor + "Defeat") + "\treturn\n")
        scripts.terminal(actor + "Done", entry.done)
        scripts.blocks[actor + "Locked"] = (scripts.missing_badges(badge_count, rival=True)
                                             + scripts.say(actor + "Locked", entry.locked) + END)
    scripts.blocks["BarryNotice"] = "\temote_exclamation_mark\n\tdelay_16\n\tstep_end\n"


def install(tree):
    path = tree / "data/scripts/horizon_sinnoh_gyms.inc"
    original = path.read_text()
    scripts = GymScripts(tree, original)
    leaders(scripts)
    introductions(scripts)
    side_trainers(scripts)
    rival(scripts)
    # Also handle saves made past an exit before the prologue was enforced.
    for actor in ("Barry203", "MineRoark", "LeaderRoark"):
        guard = "".join(f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
                        "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM8_SinnohRedirect\n" for bit in (235, 228))
        scripts.blocks[actor] = guard + scripts.blocks[actor]
    path.write_text(GUARD + scripts.source() + ".endif\n")
    return {
        "leaders": len(GYMS), "rivals": len(BARRY), "text_labels": sorted(scripts.dialogue.texts),
        "max_line_px": scripts.dialogue.max_width,
    }
