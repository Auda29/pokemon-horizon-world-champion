"""Stage the Johto campaign on the existing M5 maps and save layout."""

import re

from .johto_hns_m5 import horizon_map_dir_name
from .johto_living_m5 import Terrain, add_object, flag_values, read
from .kanto_living_m5 import Dialogue
from .johto_m84b_dialogue import (
    ELITE_DIALOGUE, GATE_NOTICES, GIFT_DIALOGUE, GYM_DIALOGUE, GYM_LOCKED, OPENING, RIVAL,
)
from .johto_story import GYMS, PICKUPS
from .pilot import append, write_json

PREFIX = "HorizonM84b_"
ALPHA = "HorizonM2b_"
STORY = "HorizonM4_"
LOCK = "\tlock\n\tfaceplayer\n"
END = "\tgoto HorizonM2b_Release\n"
GUEST = "\tspecialvar VAR_RESULT, HorizonM3_IsGuestHere\n"
GUARD = "\t.ifdef HorizonM5Enabled\n"
STUB = re.compile(
    r"violet city chapter complete|save and keep exploring here|show me the trust|"
    r"well fought! the next door|a field skill for your travels|you've trained your team well|"
    r"already know it\? enjoy a candy|there is still work to do in johto|"
    r"welcome to johto|johto services are open|placeholder|TODO|"
    r"teach (?:cut|fly|surf|flash|strength|rock smash|whirlpool|waterfall) (?:to|with)",
    re.I,
)
SILVER = {
    "AzaleaSilver": ("SILVER_AZALEA", ("Zubat", "Gastly", "Chikorita")),
    "BurnedSilver": ("SILVER_BURNED_TOWER", ("Gastly", "Magnemite", "Zubat", "Chikorita")),
    "RoadSilver": ("SILVER_VICTORY_ROAD", ("Sneasel", "Kadabra", "Magneton", "Golbat", "Chikorita")),
}
ROCKETS = {
    "Proton": ("SlowpokeWell_B1F", "PROTON", 0x4AE),
    "Petrel": ("RocketHQ_B3F", "PETREL", 0x4AF),
    "Ariana": ("RocketHQ_B2F", "ARIANA", 0x4F9),
    "Archer": ("RadioTower_ObservationDeck", "ROCKET_CLIMAX", 0x4FA),
}


def audit_text(label, value):
    value = re.sub(r"\\[npl]", " ", value)
    if match := STUB.search(value):
        raise ValueError(f"{label}: obsolete Johto dialogue: {match[0]}")
    if re.search(r"\bGiovanni\b", value, re.I) and label not in (
        STORY + "Text_Archer", PREFIX + "Text_ArcherSilphFirst",
        "HorizonM23_PastFatherText", "HorizonM23_PastRadioText", "HorizonM23_PastChallengeText",
        "HorizonM23_PastDefeatText", "HorizonM23_PastVictoryText", "HorizonM23_PastFarewellText",
    ):
        raise ValueError(f"{label}: Giovanni can only appear in Archer's broadcast appeal or Celebi's flashback")


def guarded(old, new):
    return GUARD + new + "\t.else\n" + old + "\t.endif\n"


def text_label(name):
    return name if name.startswith("Horizon") else PREFIX + "Text_" + name


def message(name, mode="MSGBOX_DEFAULT"):
    return f"\tmsgbox {text_label(name)}, {mode}\n"


def goto(name):
    label = name if name.startswith("Horizon") else PREFIX + name
    return f"\tgoto {label}\n"


def result(value, name):
    return f"\tgoto_if_eq VAR_RESULT, {value}, {name if name.startswith('Horizon') else PREFIX + name}\n"


def story_flag(bit, name, *, missing=False):
    if not bit.startswith("HORIZON_"):
        bit = "HORIZON_M4_FLAG_" + bit
    if missing:
        return (f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM2b_GetStoryFlag\n"
                + result("FALSE", name))
    label = name if name.startswith("Horizon") else PREFIX + name
    return f"\tjohto_if_flag {bit}, {label}\n"


def set_story(bit):
    return f"\tjohto_set_flag HORIZON_M4_FLAG_{bit}\n"


def opponent(code):
    return "TRAINER_HORIZON_JOHTO_" + code


def battle(trainer, defeat):
    return f"\ttrainerbattle_no_intro {trainer}, {text_label(defeat)}\n"


def defeated(trainer, name):
    return f"\tgoto_if_defeated {trainer}, {name if name.startswith('Horizon') else PREFIX + name}\n"


def award_badge(name):
    return ("\tplayfanfare MUS_OBTAIN_BADGE\n"
            f"\tmessage {text_label(name)}\n\twaitmessage\n\twaitfanfare\n\twaitbuttonpress\n")


def move_actor(local, movement):
    return f"\tapplymovement {local}, {PREFIX}{movement}\n\twaitmovement {local}\n"


class Campaign:
    def __init__(self, tree):
        scripts = tree / "data/scripts"
        self.paths = [scripts / f"horizon_{name}.inc"
                      for name in ("johto_alpha", "johto_story", "kanto_campaign", "m84_johto")]
        self.sources = {p: p.read_text() for p in self.paths}
        self.dialogue = Dialogue(tree)
        self.texts = {}
        self.blocks = []
        self.tree = tree
        self.actors = {}
        self.appended = []
        self.rooms = {}
        self.terrain = Terrain(tree)

    def replace(self, path, old, new):
        if self.sources[path].count(old) != 1:
            raise ValueError(f"{path.name}: expected one Johto hook for {old!r}")
        self.sources[path] = self.sources[path].replace(old, guarded(old, new))

    def insert_after(self, path, anchor, body):
        self.replace(path, anchor, anchor + body)

    def dispatch(self, path, label, name, *, local=False):
        # Keep the original label visible to the event tables and M5 tooling.
        anchor = f"{label}{':' if local else '::'}\n"
        source = self.sources[path]
        if source.count(anchor) != 1:
            raise ValueError(f"{path.name}: missing script {label}")
        self.sources[path] = source.replace(anchor, anchor + GUARD + goto(name) + "\t.endif\n")

    def block(self, name, body):
        self.blocks.append(f"{PREFIX}{name}::\n{body.rstrip()}")

    def text(self, name, value, *, replace=False):
        label = text_label(name)
        audit_text(label, value)
        if replace:
            pattern = rf"(?m)^{label}::?\n((?:\t.string [^\n]*\n)+)"
            (path,) = (p for p, source in self.sources.items() if re.search(pattern, source))
            match = re.search(pattern, self.sources[path])
            # Use the same label for tooling and keep the original string outside M5.
            self.dialogue.text(label, value)
            self.dialogue.scripts.pop()
            text = self.dialogue.texts[label]
            original = match[1]
            self.sources[path] = (self.sources[path][:match.start()] + f"{label}::\n"
                                  + guarded(original, f'\t.string "{text}$"\n') + self.sources[path][match.end():])
        else:
            self.dialogue.text(label, value)
        self.texts[label] = value

    def say(self, name, value, mode="MSGBOX_DEFAULT"):
        self.text(name, value)
        return message(name, mode)

    def room(self, name):
        path = self.tree / "data/maps" / horizon_map_dir_name(name) / "map.json"
        if path not in self.rooms:
            self.rooms[path] = read(path)
        return path, self.rooms[path]

    def find_actor(self, room, script, name):
        _, data = self.room(room)
        (lid,) = (i for i, obj in enumerate(data["object_events"], 1) if obj.get("script") == script)
        obj = data["object_events"][lid - 1]
        self.actors[name] = dict(obj, map=data["id"], local_id=lid)
        return obj

    def add_actor(self, room, anchor, graphics, name, *, trainer=False, script=None, **fields):
        _, data = self.room(room)
        floor = self.terrain.floor(data)
        entry = add_object(data, floor.place_event(anchor, trainer=trainer), graphics, script or PREFIX + name,
                           **fields)
        if len(data["object_events"]) > 64 or any(obj["script"] == "HorizonWorld_Envoy"
                                                  for obj in data["object_events"]):
            raise ValueError(f"{room}: story actor conflicts with Continue templates")
        self.appended.append(entry)
        self.actors[name] = entry
        return entry

    def write(self):
        for path, source in self.sources.items():
            path.write_text(source)
        for path, data in self.rooms.items():
            write_json(path, data)
        path = "data/scripts/horizon_m84b_johto.inc"
        source = self.dialogue.scripts + self.blocks
        (self.tree / path).write_text(".ifdef HorizonM5Enabled\n" + "\n\n".join(source) + "\n.endif\n")
        append(self.tree / "data/event_scripts.s", f'\t.include "{path}"')


def field_offer(c, path, name, action, intro, candy):
    # Select once. The item fanfare uses VAR_0x8000 as scratch space.
    select = f"\tsetvar VAR_0x8004, {action}\n\tspecialvar VAR_0x8000, HorizonM4_JohtoGift\n"
    give = "\tgiveitem VAR_0x8000\n"
    c.replace(path, select + give + result("FALSE", "HorizonM2b_Release"),
              select + f"\tgoto_if_eq VAR_0x8000, ITEM_RARE_CANDY, {PREFIX}{name}Candy\n"
              + intro + goto(name + "Deliver")
              + f"{PREFIX}{name}Candy:\n" + c.say(name + "Candy", candy)
              + f"{PREFIX}{name}Deliver:\n" + give + result("FALSE", "HorizonM2b_BagFull"))


def opening(c):
    alpha = c.paths[0]
    for name, value in OPENING.items():
        c.text(ALPHA + "Text_" + name, value, replace=True)
    for name, value in {
        "OakGuest": "OAK: There you are! I wondered when your travels would bring you to my friend's door. "
                    "You've already got the Pokédex I gave you in Pallet.\n"
                    "I hope these pages have room for a few more surprises.",
        "ElmGuestEgg": "ELM: Oak tells me you came all the way from Kanto. "
                       "The egg must have had quite a journey in your care.\n"
                       "I want to compare its shell to the samples Oak brought. "
                       "Take a walk up Sprout Tower in Violet City while I set up the lamp.",
        "SilverGuest": "SILVER: Remember me from Pallet? My Pokémon came from Oak's lab. "
                       "Elm and his shelf can stay out of it.\n"
                       "You followed me all the way to Johto. Show me what you learned on the trip.",
        "TowerSilverGuest": "SILVER: The Elder asked if my starter had ever come to me on its own. "
                            "I took it from Oak back in Pallet. I told him that much.\n"
                            "I didn't stay to hear the rest. I've got my own way of training.",
        "ElderLiIntro": "ELDER LI: Do you hear the beam moving above us? "
                        "A stiff beam would have snapped long ago.\n"
                        "I asked the boy in black to think about that. "
                        "Let's see what you and your partner do when the floor begins to sway.",
        "CherryRevisit": "SILVER: I've got a lot of training to do. "
                         "Don't expect me to wait up for you next time.",
    }.items():
        c.text(name, value)
    c.insert_after(alpha, "HorizonM2b_ElmReturned:\n", GUEST + result("TRUE", "ElmGuestEgg"))
    c.block("ElmGuestEgg", message("ElmGuestEgg") + END)
    # National Dex is global. Existing Johto saves get the short repeat greeting.
    c.replace(alpha, "\tgoto_if_set FLAG_SYS_NATIONAL_DEX, HorizonM2b_OakReturn\n",
              GUEST + result("TRUE", "OakGuest") + "\tgoto_if_set FLAG_SYS_NATIONAL_DEX, HorizonM2b_OakReturn\n")
    c.block("OakGuest", message("OakGuest") + "\treturn\n")
    c.block("CherrySilver", LOCK + story_flag("HORIZON_M2B_FLAG_MYSTERY_EGG", "CherryReady")
            + GUEST + result("TRUE", "CherryWaitingGuest") + message("CherryWaiting") + END)
    c.text("CherryWaiting", "SILVER: So Elm picked you. Did you choose the strongest one, or just the one "
           "that liked you best?\nGo on. You've got an Egg to fetch. I've got a score to settle.")
    c.block("CherryWaitingGuest", c.say("CherryWaitingGuest",
            "SILVER: Still running errands for professors? I've still got the partner I took from Oak. "
            "Bring that Egg back safely. Then we'll battle.") + END)
    c.block("CherryReady", defeated("TRAINER_SILVER", "CherryRevisit")
            + "\tplaybgm MUS_HORIZON_ENCOUNTER_RIVAL, FALSE\n" + GUEST + result("TRUE", "CherryGuest")
            + story_flag("HORIZON_M8_JOHTO_SILVER_THEFT", "CherryRetry")
            + "\tjohto_set_flag HORIZON_M8_JOHTO_SILVER_THEFT\n"
            + message(ALPHA + "Text_SilverChallenge") + goto("CherryBattle"))
    c.block("CherryRetry", c.say("CherryRetry", "SILVER: Back for another try? My partner and I are ready.")
            + goto("CherryBattle"))
    c.block("CherryGuest", message("SilverGuest") + goto("CherryBattle"))
    c.block("CherryBattle", battle("TRAINER_SILVER", ALPHA + "Text_SilverDefeat")
            + message(ALPHA + "Text_SilverAfter") + END)
    c.block("CherryRevisit", message("CherryRevisit") + END)
    c.replace(alpha, "\tmsgbox HorizonM2b_Text_TowerSilver, MSGBOX_DEFAULT\n",
              "\tcall " + PREFIX + "TowerSilverIntro\n")
    c.block("TowerSilverIntro", GUEST + result("TRUE", "TowerSilverGuest")
            + message(ALPHA + "Text_TowerSilver") + "\treturn\n")
    c.block("TowerSilverGuest", message("TowerSilverGuest") + "\treturn\n")
    field_offer(c, alpha, "Flash", 4,
                c.say("FlashOffer", "ELDER LI: You kept your footing. Take this Flash guide to light your way in the dark."),
                "ELDER LI: You already know Flash. Take a Rare Candy for the partner who guided you here.")
    berry = "\tgiveitem ITEM_ORAN_BERRY\n"
    c.replace(alpha, berry + result("FALSE", "HorizonM2b_Release"),
              c.say("BerryOffer", "I picked this Oran Berry this morning. Here, take it for your Pokémon!")
              + berry + result("FALSE", "HorizonM2b_BagFull"))
    c.insert_after(alpha, "\tgoto_if_defeated TRAINER_HORIZON_ELDER_LI, HorizonM2b_ElderReward\n",
                   message("ElderLiIntro"))
    c.replace(alpha, message(ALPHA + "Text_PickupCall"),
              "\tplayse SE_POKENAV_CALL\n" + message(ALPHA + "Text_PickupCall")
              + "\tplayse SE_POKENAV_HANG_UP\n")
    c.insert_after(alpha, "\tcall_if_eq VAR_RESULT, FALSE, HorizonM2b_PostHandoffScene\n",
                   GUEST + result("TRUE", "GuestHandoff"))
    c.block("GuestHandoff", "\treturn\n")
    # Guests receive the same onward directions on the first exit.
    c.replace(alpha, "\tmsgbox HorizonM2b_Text_PostHandoff, MSGBOX_DEFAULT\n",
              message(ALPHA + "Text_PostHandoff") + GUEST
              + f"\tcall_if_eq VAR_RESULT, TRUE, {PREFIX}GuestDirections\n")
    c.block("GuestDirections", message(ALPHA + "Text_Complete") + "\treturn\n")
    for room, actor, name in (
        ("Route30_MrPokemonsHouse", "MrPokemon", "MrPokemon"), ("Route30_MrPokemonsHouse", "Oak", "Oak"),
        ("NewBarkTown_ElmsLab", "Elm", "Elm"), ("VioletCity_Mart", "Assistant", "Assistant"),
        ("SproutTower_3F", "TowerSilver", "TowerSilver"), ("SproutTower_3F", "ElderLi", "ElderLi"),
    ):
        c.find_actor(room, ALPHA + actor, name)


TM_OFFERS = {
    "Falkner": "FALKNER: Take this TM for Roost. Even the best fliers need a rest.",
    "Bugsy": "BUGSY: I learned a trick from my bugs. Here, take this U-turn TM!",
    "Whitney": "WHITNEY: Here! I saved this Attract TM for you.",
    "Morty": "MORTY: Take this TM. It holds the power of Shadow Ball.",
    "Chuck": "CHUCK: Here, try my favorite TM! Focus Punch takes patience.",
    "Jasmine": "JASMINE: I'd like you to have this Iron Tail TM.",
    "Pryce": "PRYCE: Take this Ice Beam TM as a reminder of our battle.",
    "Clair": "CLAIR: There's one more thing I owe you. Take this Dragon Claw TM.",
}


def gyms(c):
    alpha, story = c.paths[:2]
    for index, (name, room, tm, badge, needed) in enumerate(GYMS):
        legacy = ALPHA if index == 0 else STORY
        path = alpha if index == 0 else story
        rematch = opponent(name.upper() + "_REMATCH")
        intro, defeat, description, revisit, prompt, rematch_defeat, after = GYM_DIALOGUE[name]
        locked = name + "Locked"
        if name in GYM_LOCKED:
            c.block(locked, c.say(locked, GYM_LOCKED[name]) + END)
        trainer = "TRAINER_" + ("HORIZON_" if name == "Jasmine" else "") + name.upper()
        receipt = "HORIZON_M2B_FLAG_TM51" if index == 0 else f"TM_BASE + {index}"
        gift = name + "TM"
        reward = name + "Earned"
        c.find_actor(room, legacy + name, name)
        c.dispatch(path, legacy + name, name)
        intro_label = legacy + "Text_" + ("FalknerChallenge" if index == 0 else name)
        defeat_label = legacy + "Text_" + name + "Defeat"
        if index != 0 and name != "Clair":
            defeat_label = name + "Defeat"
        c.text(intro_label, intro, replace=True)
        c.text(defeat_label, defeat, replace=defeat_label.startswith("Horizon"))
        if index == 0:
            needed = "HORIZON_M2B_FLAG_FLASH"
            c.text(ALPHA + "Text_FalknerTower", GYM_LOCKED[name], replace=True)
            c.text(ALPHA + "Text_FalknerRoost", description, replace=True)
        elif name == "Chuck":
            needed = "CIANWOOD_SWITCH"
            c.text(STORY + "Text_ChuckWaterfall", GYM_LOCKED[name], replace=True)
        if name == "Clair":
            c.block(name, LOCK + story_flag(receipt, name + "Revisit")
                    + story_flag("CLAIR", "ClairReminder") + story_flag(needed, locked, missing=True)
                    + defeated(trainer, reward) + message(intro_label) + battle(trainer, defeat_label) + goto(reward))
            c.block(reward, set_story("CLAIR") + move_actor("VAR_LAST_TALKED", "LookAway")
                    + c.say("ClairRefuses", "CLAIR: I heard the call go wrong. I still can't put a badge "
                            "in your hand while I feel like this.\nGo to the shrine in Dragon's Den. "
                            "The Elder can tell you what my pride won't let me say.") + END)
            c.block("ClairReminder", c.say("ClairReminder", "CLAIR: Follow the water into Dragon's Den. "
                                          "The Elder is waiting at the shrine.") + END)
        else:
            c.block(name, LOCK + (story_flag(needed, locked, missing=True) if needed else "")
                    + story_flag(receipt, name + "Revisit") + defeated(trainer, reward)
                    + message(intro_label) + battle(trainer, defeat_label) + goto(reward))
            badge_label = ALPHA + "Text_ZephyrBadge" if index == 0 else STORY + "Text_" + name + "Badge"
            c.text(badge_label, f"You earned the {badge} Badge!", replace=True)
            select_badge = f"\tsetvar VAR_0x8004, {index}\n"
            compose = ("\tcall " + PREFIX + "WhitneyComposes\n" if name == "Whitney" else "")
            c.block(reward, select_badge + "\tspecialvar VAR_RESULT, HorizonM4_HasJohtoBadge\n"
                    + result("TRUE", gift) + compose + select_badge
                    + "\tspecialvar VAR_RESULT, HorizonM4_GrantJohtoBadge\n"
                    + f"\tcall_if_eq VAR_RESULT, TRUE, {PREFIX}{name}Badge\n" + goto(gift))
            c.block(name + "Badge", award_badge(badge_label) + "\treturn\n")
            tm_line = ALPHA + "Text_FalknerRoost" if index == 0 else gift
            if index != 0:
                c.text(tm_line, description)
            mark = "\tjohto_set_flag " + (receipt if index == 0 else "HORIZON_M4_FLAG_" + receipt) + "\n"
            c.block(gift, c.say(gift + "Offer", TM_OFFERS[name])
                    + f"\tgiveitem ITEM_TM_{tm}\n" + result("FALSE", "HorizonM2b_BagFull")
                    + mark + message(tm_line) + END)
            if index != 0:
                c.text(STORY + "Text_" + name + "Done", revisit, replace=True)
        c.block(name + "Revisit", c.say(name + "Revisit", revisit)
                + "\tcall " + PREFIX + "ChampionGreeting\n"
                + c.say(name + "Rematch", prompt, "MSGBOX_YESNO") + result("NO", "HorizonM2b_Release")
                + battle(rematch, name + "RematchDefeat")
                + c.say(name + "AfterRematch", after) + END)
        c.text(name + "RematchDefeat", rematch_defeat)
    c.block("WhitneyComposes", move_actor("VAR_LAST_TALKED", "LookAway")
            + c.say("WhitneyTears", "WHITNEY: I promised myself I wouldn't cry if we lost. "
                    "Miltank, wait. Can you stand here with me a second?")
            + "\tfaceplayer\n"
            + c.say("WhitneyReady", "WHITNEY: Okay. I can do this. "
                    "You and your team were great. Here, you earned it.") + "\treturn\n")
    c.block("ChampionGreeting", "\tspecialvar VAR_RESULT, HorizonM5_CareerTitleTier\n"
            + result(1, "RegionalGreeting") + result(2, "WorldGreeting") + "\treturn\n")
    c.block("RegionalGreeting", c.say("RegionalGreeting", "A Regional Champion came back to my Gym. "
                                     "Let's give the town a battle worth talking about.") + "\treturn\n")
    c.block("WorldGreeting", c.say("WorldGreeting", "Welcome back, World Champion. "
                                  "My team and I still have something to show you.") + "\treturn\n")

    shrine = "DragonsDen_Shrine"
    c.find_actor(shrine, STORY + "Elder", "Elder")
    clair_gfx = c.actors["Clair"]["graphics_id"].removeprefix("OBJ_EVENT_GFX_")
    clair = c.add_actor(shrine, (9, 10), clair_gfx, "DenClair", flag="FLAG_TEMP_1")
    clair_id = clair["local_id"]
    c.block("DenClair", "\tend\n")
    path, _ = c.room(shrine)
    map_scripts = path.with_name("scripts.inc")
    source = map_scripts.read_text()
    map_scripts.write_text(source.replace("\t.byte 0", GUARD
                           + f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {PREFIX}DenLoad\n"
                           + f"\tmap_script MAP_SCRIPT_ON_RESUME, {PREFIX}DenResume\n"
                           + "\t.endif\n\t.byte 0", 1))
    c.block("DenLoad", "\tsetflag FLAG_TEMP_1\n\tend\n")
    c.block("DenResume", f"\tsetflag FLAG_TEMP_1\n\tremoveobject {clair_id}\n\tend\n")
    c.block("DenClairEnter", f"\tclosemessage\n\tclearflag FLAG_TEMP_1\n\taddobject {clair_id}\n"
            + move_actor(clair_id, "DenEnterMovement") + "\treturn\n")
    c.block("DenClairExit", "\tclosemessage\n" + move_actor(clair_id, "DenExitMovement")
            + f"\tsetflag FLAG_TEMP_1\n\tremoveobject {clair_id}\n\tfadedefaultbgm\n\treturn\n")
    c.block("DenEnterMovement", "\twalk_left\n\tface_player\n\tstep_end\n")
    c.block("DenExitMovement", "\twalk_right\n\tstep_end\n")
    c.dispatch(story, STORY + "Elder", "DenTrial")
    first = ("ELDER: A dragon trusts the Trainer who can hear it breathe. "
             "If it stumbles in a battle you could win, would you call it back to keep it safe?")
    c.text(STORY + "Text_ElderQuestion", first, replace=True)
    c.block("DenTrial", LOCK + story_flag("TM_BASE + 7", "DenDone")
            + story_flag("CLAIR", "DenLocked", missing=True)
            + "\tsetvar VAR_0x8004, 7\n\tspecialvar VAR_RESULT, HorizonM4_HasJohtoBadge\n"
            + result("TRUE", "DenRetryTM") + message(STORY + "Text_ElderQuestion", "MSGBOX_YESNO")
            + result("NO", "DenTryAgain")
            + c.say("DenRespect", "ELDER: A rival sent a partner into battle you don't understand. "
                    "Would you try to learn how it fights before judging it?", "MSGBOX_YESNO")
            + result("NO", "DenTryAgain")
            + c.say("DenTrust", "ELDER: Your dragon hears a danger you don't see. "
                    "Would you trust its warning even if it meant turning back?", "MSGBOX_YESNO")
            + result("NO", "DenTryAgain")
            + f"\tcall {PREFIX}DenClairEnter\n"
            + "\tplaybgm MUS_HORIZON_CLAIR, FALSE\n"
            + c.say("DenRecognition", "ELDER: A dragon grows strong beside someone who listens. "
                    "Clair, I think you've heard enough.\n"
                    "CLAIR: I heard it all. I made you come here because I couldn't admit I'd lost. "
                    "Your team has earned the last badge.")
            + "\tsetvar VAR_0x8004, 7\n\tspecialvar VAR_RESULT, HorizonM4_GrantJohtoBadge\n"
            + result("FALSE", "DenClairLeave") + award_badge(STORY + "Text_ElderBadge") + goto("DenTM"))
    c.text(STORY + "Text_ElderBadge", "You earned the Rising Badge!\nAll eight Johto Badges are yours.", replace=True)
    c.block("DenRetryTM", f"\tcall {PREFIX}DenClairEnter\n" + goto("DenTM"))
    c.block("DenTM", c.say("ClairTMOffer", TM_OFFERS["Clair"])
            + "\tgiveitem ITEM_TM_DRAGON_CLAW\n" + result("FALSE", "DenFull")
            + set_story("TM_BASE + 7") + c.say("ClairTM", GYM_DIALOGUE["Clair"][2])
            + f"\tcall {PREFIX}DenClairExit\n" + goto("DenDone"))
    c.block("DenFull", message(ALPHA + "Text_BagFull") + goto("DenClairLeave"))
    c.block("DenClairLeave", f"\tcall {PREFIX}DenClairExit\n" + END)
    c.block("DenTryAgain", c.say("DenTryAgain", "ELDER: Sit by the water a while. "
                                "Think about a time your partners wanted something you didn't. "
                                "We can begin again when you're ready.") + END)
    c.block("DenLocked", c.say("DenLocked", "ELDER: See Clair at Blackthorn Gym first. "
                              "She sends her challengers here when they are ready.") + END)
    c.text(STORY + "Text_ElderDone", "ELDER: Show your badge case at the Victory Road gate. "
           "Keep your partners close as you climb to Indigo.", replace=True)
    c.block("DenDone", message(STORY + "Text_ElderDone") + END)


def gates(c):
    # Talking to the obstacle and attempting to cross the map boundary
    # should both explain the same missing prerequisite.
    for bit, target in (("CUT", "IlexDoor"), ("BOTTLE", "TreeDoor")):
        c.replace(c.paths[1], story_flag(bit, STORY + "StoryWait", missing=True),
                  story_flag(bit, target, missing=True))
    checks = {
        "MortyDoor": (("BURNED_RIVAL", "BeastsDoor"),),
        "JasmineDoor": (("POTION", "AmphyDoor"), ("AMPHY", "RemedyDoor")),
        "PryceDoor": (("ARIANA", "SignalDoor"), ("PETREL", "ArianaDoor"), ("RAGE", "PetrelDoor")),
        "TreeDoor": (("BOTTLE", "BottleDoor"),),
    }
    for name, notice in GATE_NOTICES.items():
        branch = "".join(story_flag(bit, target) for bit, target in checks.get(name, ()))
        if name == "IceDoor":
            # The crossing, the merchant and his step scene share the same advice.
            c.text(name, notice)
            c.block(name, "\tlockall\n\tcall HorizonM84b_IceAdvice\n" + END)
            c.block("IceAdvice", "\tspecialvar VAR_RESULT, HorizonM4_RadioTowerOpen\n"
                    + result("FALSE", "AdviceRadioDoor") + story_flag("SIGNAL", "AdvicePryce", missing=True)
                    + message(name) + "\treturn\n")
            c.block("AdvicePryce", "".join(story_flag(bit, "Advice" + target)
                                          for bit, target in checks["PryceDoor"])
                    + message("PryceDoor") + "\treturn\n")
            for target in ("RadioDoor", "SignalDoor", "ArianaDoor", "PetrelDoor"):
                c.block("Advice" + target, message(target) + "\treturn\n")
            continue
        c.block(name, branch + c.say(name, notice, "MSGBOX_SIGN") + "\tend\n")
    for leader in ("Will", "Koga", "Bruno", "Karen", "Lance"):
        name = leader + "Door"
        notice = ("Defeat Champion Lance to enter the Indigo Hall of Fame." if leader == "Lance"
                  else f"INDIGO LEAGUE\nBeat {leader} to open this door.")
        c.block(name, c.say(name, notice, "MSGBOX_SIGN") + "\tend\n")

    # The same gatehouse templates are also present in old saves.
    # Dispatch by local ID so they keep their original scripts on Continue.
    _, room = c.room("VictoryRoad_Gatehouse")
    guards = [(o["x"], o["y"]) for o in room["object_events"] if o["script"] == STORY + "Guard"]
    if guards != [(9, 14), (9, 6), (12, 6)]:
        raise ValueError(f"Unexpected Victory Road guards: {guards}")
    c.dispatch(c.paths[1], STORY + "Guard", "InspectBadges")
    c.block("InspectBadges", LOCK
            + "\tgoto_if_eq VAR_LAST_TALKED, 2, HorizonM84b_SilverGuard\n"
            + "\tgoto_if_eq VAR_LAST_TALKED, 3, HorizonM84b_LeagueGuard\n"
            + "\tspecialvar VAR_RESULT, HorizonKanto_CountBadges\n" + result(8, "BadgeClear")
            + "\tspecialvar VAR_RESULT, HorizonM4_CountJohtoBadges\n" + result(8, "BadgeClear")
            + "\tcall HorizonM84b_BadgeReport\n" + END)
    c.block("BadgeReport", c.say("BadgeGuard", "I check badge cases for Victory Road. Bring all 8 Johto Badges or all 8 Kanto Badges. "
                    "I can't combine the two sets.") + goto("JohtoCount"))
    for region, special, target in (("Johto", "HorizonM4_CountJohtoBadges", "KantoCount"),
                                    ("Kanto", "HorizonKanto_CountBadges", "HorizonM2b_Return")):
        c.block(region + "Count", f"\tspecialvar VAR_RESULT, {special}\n"
                + "".join(result(i, region + f"Need{8 - i}") for i in range(8)) + goto("HorizonM2b_Return"))
        for n in range(1, 9):
            name = region + f"Need{n}"
            c.block(name, c.say(name, f"Your {region} set needs {n} more " + ("badge." if n == 1 else "badges."))
                    + goto(target))
    c.block("BadgeClear", c.say("BadgeClear", "You're cleared for Victory Road. Take the north door.") + END)
    c.block("SilverGuard", "\tspecialvar VAR_RESULT, HorizonKanto_CanEnterMtSilver\n"
            + result("TRUE", "SilverClear")
            + c.say("SilverGuard", "I watch the west road to Mt. Silver. You need all 8 Kanto Badges, all 8 Johto Badges "
                    "and an Indigo League victory.") + goto("HorizonKanto_SilverDoor"))
    c.block("SilverClear", c.say("SilverClear", "All sixteen badges and an Indigo win! Take Route 28 west to Mt. Silver.") + END)
    c.block("LeagueGuard", "\tspecialvar VAR_RESULT, HorizonM4_HasIndigoVictory\n"
            + result("TRUE", "IndigoClear")
            + c.say("LeagueGuard", "I keep the Indigo League records. Qualify with 8 Kanto or 8 Johto Badges, "
                    "then beat Will, Koga, Bruno, Karen and Champion Lance.") + END)
    c.block("IndigoClear", c.say("IndigoClear", "Your victory over Lance is in the Indigo Hall of Fame.") + END)

    alpha = c.paths[0]
    c.dispatch(alpha, ALPHA + "ReturnToElm", "Route30")
    c.block("Route30", story_flag("HORIZON_M2B_FLAG_MYSTERY_EGG", "Route30Egg", missing=True)
            + GUEST + result("TRUE", "Route30Elm")
            + defeated("TRAINER_SILVER", "Route30Elm") + goto("Route30Silver"))
    c.block("Route30Elm", message(ALPHA + "Text_ReturnToElm", "MSGBOX_SIGN") + "\tend\n")


def rivals(c):
    story = c.paths[1]
    cherry = c.add_actor("CherrygroveCity", (60, 16), "HORIZON_SILVER", "CherrySilver", trainer=True)
    c.dispatch(c.paths[0], ALPHA + "Silver", "CherryApproach")
    # x=64 is the last city tile. The hedge at (61,8) makes the
    # northern lane accessible from below only at x=62.
    if (cherry["x"], cherry["y"]) != (60, 11):
        raise ValueError("Cherrygrove approach needs a new origin")
    c.block("CherryApproach", "\tlockall\n\tgetplayerxy VAR_0x8004, VAR_0x8005\n"
            + "".join(f"\tgoto_if_eq VAR_0x8005, {y}, {PREFIX}CherryLane{y}\n" for y in range(8, 12))
            + goto("HorizonM2b_Release"))
    for y in range(8, 12):
        steps = "\twalk_up\n" * min(2, 11 - y) + "\twalk_right\n"
        if y == 8:
            steps += "\twalk_right\n\twalk_up\n"
        c.block(f"CherryPath{y}", steps + "\tface_right\n\tstep_end\n")
        c.block(f"CherryLane{y}", "\tapplymovement LOCALID_PLAYER, Common_Movement_FaceLeft\n"
                + move_actor(cherry["local_id"], f"CherryPath{y}")
                + "\twaitmovement LOCALID_PLAYER\n" + goto("CherryReady"))

    c.add_actor("RadioTower_1F", (12, 8), "HORIZON_SILVER", "GoldenrodSilver")
    c.block("GoldenrodSilver", LOCK + story_flag("ROCKET_CLIMAX", "GoldenrodSilverAfter")
            + "\tspecialvar VAR_RESULT, HorizonM4_RadioTowerOpen\n"
            + result("FALSE", "GoldenrodSilverBefore") + GUEST + result("TRUE", "GoldenrodSilverGuest")
            + c.say("GoldenrodSilverHome", "SILVER: Rocket took the tower. I came to throw them out. "
                    "Then I heard Lance asking what I'd do if my team stopped trusting me.\n"
                    "I thought about the partner I took from Elm. I didn't have an answer.") + END)
    c.block("GoldenrodSilverGuest", c.say("GoldenrodSilverGuest",
            "SILVER: You came all the way from Pallet to hear Rocket on every radio? "
            "I was about to storm upstairs.\nLance asked if my team would follow me by choice. "
            "I keep thinking about the partner I took from Oak.") + END)
    c.block("GoldenrodSilverBefore", c.say("GoldenrodSilverBefore",
            "SILVER: I've seen Rocket uniforms near the tower. "
            "If they want the whole town to hear them, they're going to hear from me first.") + END)
    c.block("GoldenrodSilverAfter", c.say("GoldenrodSilverAfter",
            "SILVER: Back to music. Good. I still owe Lance an answer. "
            "I'm taking my team to Victory Road. I'll ask them to climb it with me.") + END)
    c.add_actor("AzaleaTown", (13, 16), "HORIZON_SILVER", "AzaleaSilver", trainer=True)
    c.find_actor("BurnedTower_1F", STORY + "BurnedSilver", "BurnedSilver")
    c.add_actor("VictoryRoad_3F", (16, 11), "HORIZON_SILVER", "RoadSilver", trainer=True)
    c.dispatch(story, STORY + "BurnedSilver", "BurnedSilver")
    for name, (code, _) in SILVER.items():
        intro, defeat, after, revisit = RIVAL[name]
        trainer = opponent(code)
        if name == "BurnedSilver":
            c.text(STORY + "Text_BurnedSilver", intro, replace=True)
            c.text(STORY + "Text_BurnedSilverDone", revisit, replace=True)
            intro_label, revisit_label = STORY + "Text_BurnedSilver", STORY + "Text_BurnedSilverDone"
            prerequisite = story_flag("BURNED_RIVAL", name + "Legacy")
            c.block(name + "Legacy", f"\tsettrainerflag {trainer}\n" + goto(name + "Revisit"))
        else:
            intro_label, revisit_label = name, name + "Revisit"
            c.text(intro_label, intro)
            c.text(revisit_label, revisit)
            if name == "AzaleaSilver":
                prerequisite = story_flag("PROTON", name + "Wait", missing=True)
                c.block(name + "Wait", c.say(name + "Wait", "SILVER: The racket from the well is getting "
                                             "on my nerves. I'll be here when it stops.") + END)
            else:
                prerequisite = ""
        c.text(name + "Defeat", defeat)
        c.block(name, LOCK + defeated(trainer, name + "Revisit") + prerequisite
                + f"{PREFIX}{name}Battle:\n\tplaybgm MUS_HORIZON_ENCOUNTER_RIVAL, FALSE\n"
                + message(intro_label) + battle(trainer, name + "Defeat")
                + (set_story("BURNED_RIVAL") if name == "BurnedSilver" else "")
                + "\tplaybgm MUS_HORIZON_RIVAL_EXIT, FALSE\n"
                + c.say(name + "After", after)
                + "\tfadedefaultbgm\n"
                + ("\tclosemessage\n\tfadescreen FADE_TO_BLACK\n\tspecial HorizonSinnoh_ClearStagedActors\n"
                   "\tfadescreen FADE_FROM_BLACK\n" if name == "RoadSilver" else "") + END)
        c.block(name + "Revisit", message(revisit_label) + END)


def rockets(c):
    story = c.paths[1]
    path = c.tree / "include/constants/flags.h"
    flags = flag_values(c.tree)
    flag_source = path.read_text()
    descriptions = {
        "Proton": (None,
                   "PROTON: Every Slowpoke tail we pull up pays for the next job. "
                   "Kurt's down here making trouble, and now he's got company.\n"
                   "Walk away while the ladder's still clear.",
                   "You stopped a whole shipment!",
                   "PROTON: The tails stay here. I'm pulling my crew out before you cost me anything else."),
        "Petrel": ("RAGE",
                   "PETREL: People see a uniform and stop asking questions. "
                   "A shopkeeper's apron upstairs worked just as well.\n"
                   "You found the wire running downstairs. Let's see whether you can follow it past me.",
                   "I was supposed to buy them more time.",
                   "PETREL: The transmitter's on the floor above us. Ariana will have my hide "
                   "for telling you, if she has a crew left by then."),
        "Ariana": ("PETREL",
                   "ARIANA: Petrel left you a trail straight to the power room. "
                   "We built that signal out of six living batteries.\n"
                   "You're going to have to get past me before you go near a single one.",
                   "You got right through our defenses.",
                   "ARIANA: Keep away from the sparking wires. "
                   "I may be leaving, but those Electrode can still blow out the whole room."),
        "Archer": ("SIGNAL",
                   "ARCHER: Every receiver in Johto can hear us now. "
                   "Giovanni will know his people are still here. "
                   "I'll keep this signal on the air until he answers.",
                   "The signal… Was anyone listening?",
                   "ARCHER: I held that frequency open for hours. "
                   "All I got back was static. Shut it down.\n"
                   "Anyone still taking my orders can go home. Team Rocket is finished here."),
    }
    receipt = {}
    for name, (room, bit, flag_id) in ROCKETS.items():
        flag = "FLAG_HIDE_HORIZON_JOHTO_" + name.upper()
        if flags[flag_id] != [f"FLAG_UNUSED_0x{flag_id:X}"]:
            raise ValueError(f"{name}: native hide flag {flag_id:#x} is occupied")
        flag_source = re.sub(rf"(?m)^(#define FLAG_UNUSED_0x{flag_id:X}\s+0x{flag_id:X})[^\n]*",
                             rf"#ifdef HORIZON_M5_WORLD\n#define {flag} 0x{flag_id:X}\n#else\n\1\n#endif", flag_source)
        map_path, _ = c.room(room)
        obj = c.find_actor(room, STORY + name, name)
        if obj["flag"] != "0":
            raise ValueError(f"{room}: {name} has a preexisting hide flag")
        obj["flag"] = flag
        c.actors[name]["flag"] = flag
        lid = c.actors[name]["local_id"]
        receipt[name] = dict(flag=flag, flag_id=flag_id, story_bit=bit)
        c.dispatch(story, STORY + name, name)
        needs, intro, defeat, after = descriptions[name]
        c.text(STORY + "Text_" + name, intro, replace=True)
        c.text(STORY + "Text_" + name + "After", after, replace=True)
        c.text(STORY + "Text_" + name + "Done", f"{name.upper()}'s post is empty.", replace=True)
        defeat_label = STORY + "Text_ArcherDefeat" if name == "Archer" else name + "Defeat"
        c.text(defeat_label, defeat, replace=name == "Archer")
        hide = f"\tsetflag {flag}\n"
        remove = hide + f"\tremoveobject {lid}\n"
        prerequisite = story_flag(needs, name + "Locked", missing=True) if needs else ""
        if name == "Archer":
            prerequisite = ("\tspecialvar VAR_RESULT, HorizonM4_RadioTowerOpen\n"
                            + result("FALSE", name + "Locked") + prerequisite)
        intro_script = (f"\tcall {STORY}ArcherIntro\n" if name == "Archer" else message(STORY + "Text_" + name))
        c.block(name, LOCK + story_flag(bit, name + "Gone") + prerequisite
                + defeated("TRAINER_" + name.upper(), name + "Retreat")
                + "\tplaybgm MUS_HORIZON_ENCOUNTER_ROCKET, FALSE\n"
                + move_actor("VAR_LAST_TALKED", "Notice") + f"{PREFIX}{name}Battle:\n" + intro_script
                + battle("TRAINER_" + name.upper(), defeat_label) + goto(name + "Retreat"))
        c.block(name + "Retreat", set_story(bit)
                + ("\tspecial HorizonKanto_RecordRadioClimax\n" if name == "Archer" else "")
                + message(STORY + "Text_" + name + "After") + "\tclosemessage\n"
                + move_actor("VAR_LAST_TALKED", "LookAway")
                + "\tplayse SE_FLEE\n\tfadescreen FADE_TO_BLACK\n"
                + ("\tspecial HorizonSinnoh_ClearStagedActors\n" if name == "Ariana" else "") + remove
                + "\tfadescreen FADE_FROM_BLACK\n" + END)
        c.block(name + "Gone", remove + END)
        if needs:
            locked_text = {
                "Petrel": "PETREL: Still looking for the source of the noise? Try the Lake of Rage.",
                "Ariana": "ARIANA: Get out. You can take whatever business you have to Petrel downstairs.",
                "Archer": "The broadcast is coming through on every receiver. "
                          "Stop the signal under Mahogany and bring seven Johto Badges.",
            }
            c.block(name + "Locked", c.say(name + "Locked", locked_text[name]) + END)
        map_scripts = map_path.with_name("scripts.inc")
        source = map_scripts.read_text()
        transition = re.search(r"(?m)^\tmap_script MAP_SCRIPT_ON_TRANSITION, (\w+)\n", source)
        if transition:
            source = source.replace(transition[0], guarded(transition[0],
                                    f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {PREFIX}{name}Load\n"))
        else:
            source = source.replace("\t.byte 0", GUARD
                                    + f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {PREFIX}{name}Load\n"
                                    + "\t.endif\n\t.byte 0", 1)
        if "map_script MAP_SCRIPT_ON_RESUME," in source:
            raise ValueError(f"{room}: merge the existing resume script before adding Rocket sync")
        source = source.replace("\t.byte 0", GUARD
                                + f"\tmap_script MAP_SCRIPT_ON_RESUME, {PREFIX}{name}Resume\n"
                                + "\t.endif\n\t.byte 0", 1)
        map_scripts.write_text(source)
        if transition:
            # M5 retires each Electrode only on capture.
            if transition[1] != "HorizonM4_SyncSignal":
                raise ValueError(f"{room}: unexpected transition {transition[1]}")
        c.block(name + "Load", story_flag(bit, name + "SetHidden") + f"\tclearflag {flag}\n\tend\n")
        c.block(name + "SetHidden", hide + "\tend\n")
        c.block(name + "Resume", story_flag(bit, name + "Remove") + "\tend\n")
        c.block(name + "Remove", remove + "\tend\n")
    path.write_text(flag_source)
    c.dispatch(story, STORY + "ArcherIntro", "ArcherIntro")
    c.block("ArcherIntro", "\tspecialvar VAR_RESULT, HorizonKanto_FirstClimax\n"
            + result(1, "ArcherSilphFirst") + message(STORY + "Text_Archer") + "\treturn\n")
    c.block("ArcherSilphFirst", c.say("ArcherSilphFirst", "ARCHER: Silph is lost. Our people came back from Kanto "
           "with the doors closing all around them.\nThe tower still reaches every radio in Johto. "
           "Giovanni will hear us before you take that away too.") + "\treturn\n")
    c.add_actor("RadioTower_ObservationDeck", (9, 8), "GENTLEMAN", "RadioDirector")
    c.block("RadioDirector", LOCK + story_flag("ROCKET_CLIMAX", "RadioDirectorFree")
            + c.say("RadioDirectorTrapped", "DIRECTOR: Archer has the controls. "
                    "I can't get an ordinary broadcast out from here while his signal is live.") + END)
    c.block("RadioDirectorFree", c.say("RadioDirectorFree", "DIRECTOR: Listen. "
                                      "A woman called the station just to say she could hear the music again.\n"
                                      "You gave this town its voice back. Thank you for coming up all those stairs.") + END)
    c.block("Notice", "\temote_exclamation_mark\n\tdelay_16\n\tstep_end\n")
    c.block("LookAway", "\tface_away_player\n\tdelay_16\n\tstep_end\n")
    return receipt


def set_pieces(c):
    story = c.paths[1]
    for name, value in {
        "StoryWait": "There are footsteps and voices nearby. Someone here may know what happened.",
        "StoryGate": GATE_NOTICES["IlexDoor"],
        "Sudowoodo": "Water runs down the trunk. The strange tree pulls up its feet "
                     "and shakes the drops off like a wet dog.\n"
                     "Sudowoodo squares up across the path!",
        "SudowoodoDone": "The north path is open. A few wet footprints mark where the tree stood.",
        "FloristGift": "FLORIST: My sister saw the tree on Route 36 move when it rained. "
                       "She waited for it to bloom and it never did.\n"
                       "Take this SquirtBottle. Give its roots a drink and see which way it leans.",
        "FloristDone": "FLORIST: The tree stood stock-still when I looked at it. "
                       "Can you imagine a Pokémon holding that pose all afternoon?",
        "BeastsDone": "EUSINE: The dust has settled. I can still see the place where Suicune stood. "
                      "We'll meet again somewhere the water runs clear.",
        "Amphy": "JASMINE: Listen. Amphy is trying to breathe and keep the lamp on at the same time. "
                 "The ships can barely see the light tonight.\n"
                 "There's a pharmacy in Cianwood. Will you ask for the medicine? "
                 "I need to stay here with Amphy.",
        "AmphyCure": "JASMINE: Here, Amphy. A little at a time…\n"
                     "Amphy lifts its head. The lamp sweeps across the harbor and a ship answers.\n"
                     "JASMINE: Look at that! I think Amphy can manage the light. "
                     "I'll be in Olivine Gym if you want to stop by.",
        "AmphyDone": "Amphy leans toward you and the lamp flares. "
                     "The boats are following the beam out past the breakwater.",
        "AmphyPokemon": "The glass is warm. Amphy's light grows dimmer each time it breathes. "
                        "Jasmine is sitting beside the lamp.",
        "PharmacyDone": "PHARMACIST: The Amphy Remedy is ready for use. "
                        "Take it up to Jasmine. I'll be thinking about that light tonight.",
        "Rage": "A red fin cuts through the waves. Every time the signal spikes, "
                "Gyarados throws its head back and sets the whole lake rocking.\n"
                "It turns toward you. Brace yourself!",
        "RageLance": "LANCE: I'm Lance, the Indigo Champion. I came to trace a strange radio signal.\n"
                     "It's forcing Magikarp to evolve. See that red Gyarados? "
                     "Please help it while I track down the transmitter.",
        "RageDone": "LANCE: Gyarados can rest now. The signal is strongest just outside "
                    "the little shop in Mahogany.\n"
                    "Watch the floor when you go in. There's a stairway under the counter. "
                    "I'll meet you down there.",
        "Signal": "LANCE: There goes the last Electrode. That hum is finally gone. "
                  "Mahogany can open its Gym again.\n"
                  "Come talk to me before you leave. I owe you something for the trip back.",
        "CianwoodSwitchStopped": "The cascade falls quiet. For a moment you can hear Chuck "
                                 "counting his breaths on the Gym floor below.",
        "CianwoodSwitchAlreadyStopped": "You can hear Chuck moving across the hall. The channel is dry.",
    }.items():
        c.text(STORY + "Text_" + name, value, replace=True)
    for name, _, action, receipt in PICKUPS:
        gift, revisit, candy = GIFT_DIALOGUE[name]
        c.text(STORY + "Text_" + name + "Gift", gift, replace=True)
        c.text(STORY + "Text_" + name + "Done", revisit, replace=True)
        offer = message(STORY + "Text_" + name + "Gift")
        field_offer(c, story, name, action, offer, candy)
        c.replace(story, set_story(receipt) + offer, set_story(receipt))

    ready = "\tgoto_if_ne VAR_RESULT, FALSE, HorizonM4_FlyReady\n"
    c.insert_after(story, ready, c.say("FlyWaiting", "CHUCK'S WIFE: Beat Chuck at Cianwood Gym first. "
                                      "When you have the Storm Badge, I'll show you how to Fly home."))
    check = story_flag("WHIRLPOOL", STORY + "WhirlpoolDone")
    c.replace(story, story_flag("SIGNAL", STORY + "StoryWait", missing=True) + check,
              story_flag("SIGNAL", "WhirlpoolWaiting", missing=True) + check)
    c.block("WhirlpoolWaiting", c.say("WhirlpoolWaiting", "LANCE: Free the six Electrode powering the transmitter. "
                                      "Once the signal stops, I'll show you how to cross a Whirlpool.") + END)

    c.dispatch(story, STORY + "Florist", "Florist")
    c.block("Florist", LOCK + "\tsetvar VAR_0x8004, 2\n\tspecialvar VAR_RESULT, HorizonM4_HasJohtoBadge\n"
            + result("FALSE", "FloristWaiting") + story_flag("BOTTLE", STORY + "FloristDone")
            + message(STORY + "Text_FloristGift")
            + "\tgiveitem ITEM_HORIZON_SQUIRT_BOTTLE\n" + result("FALSE", "HorizonM2b_BagFull")
            + set_story("BOTTLE") + END)
    c.block("FloristWaiting", c.say("FloristWaiting", "FLORIST: My sister saw a tree moving on Route 36. "
                                   "Come back with Whitney's badge and I'll lend you something to try on it.") + END)
    c.dispatch(story, STORY + "Pharmacy", "Pharmacy")
    c.block("Pharmacy", LOCK + story_flag("JASMINE", "PharmacyRecovered")
            + story_flag("AMPHY", "PharmacyWaiting", missing=True)
            + story_flag("POTION", STORY + "PharmacyDone")
            + c.say("SecretPotion", "PHARMACIST: Amphy from the Olivine light? "
                    "The harbor crew used to bring me bottles to refill for it.\n"
                    "Here's the Amphy Remedy. Keep it upright on the crossing. "
                    "Jasmine will know how much to give.")
            + "\tgiveitem ITEM_HORIZON_SECRET_POTION\n" + result("FALSE", "HorizonM2b_BagFull")
            + set_story("POTION") + END)
    c.block("PharmacyWaiting", c.say("PharmacyWaiting", "PHARMACIST: The seas have been rough. "
                                    "I hope Olivine's light holds until morning.") + END)
    c.block("PharmacyRecovered", c.say("PharmacyRecovered",
            "PHARMACIST: I heard Amphy lit up the harbor again! "
            "Jasmine's back at Olivine Gym. Tell her to stop by for tea when the seas are calm.") + END)
    c.insert_after(story, "HorizonM4_AmphyCure::\n", "\tplayse SE_M_THUNDERBOLT2\n")
    removal = "\tremoveobject LOCALID_HORIZON_LIGHTHOUSE_JASMINE\n"
    cure = message(STORY + "Text_AmphyCure")
    c.replace(story, removal + cure + END, cure + removal + END)
    c.dispatch(story, STORY + "Beasts", "Beasts")
    eusine = c.add_actor("BurnedTower_B1F", (16, 15), "HORIZON_EUSINE", "Eusine")
    c.block("Eusine", LOCK + story_flag("BEASTS", "EusineAfter") + goto("BeastsReady"))
    c.block("Beasts", "\tlockall\n" + story_flag("BEASTS", "EusineAfter") + goto("BeastsReady"))
    c.block("BeastsReady", story_flag("BURNED_RIVAL", "BeastsWait", missing=True)
            + message(STORY + "Text_Beasts") + "\tplayse SE_M_TAKE_DOWN\n"
            + "\tsetflag FLAG_HIDE_HORIZON_BEASTS\n\tremoveobject LOCALID_HORIZON_RAIKOU\n"
            + c.say("EnteiLeaps", "Entei shakes ash out of its mane and follows Raikou through the gap. "
                    "You feel the boards overhead jump.")
            + "\tremoveobject LOCALID_HORIZON_ENTEI\n"
            + c.say("SuicuneLeaps", "Suicune pauses beside the broken railing. "
                    "For a moment all you hear is the wind. Then it leaps.")
            + "\tplayse SE_FLEE\n\tremoveobject LOCALID_HORIZON_SUICUNE\n" + set_story("BEASTS")
            + move_actor(eusine["local_id"], "Notice")
            + "\tplaybgm MUS_HORIZON_EUSINE, FALSE\n"
            + c.say("EusineAwakening", "EUSINE: I'm Eusine. I've been tracking Suicune for years.\n"
                    "Its tracks always end at the water. Today I saw it stop and look right at you!\n"
                    "Tell Morty what happened. He'll be back at the Gym.") + "\tfadedefaultbgm\n" + END)
    c.text(STORY + "Text_Beasts", "Three shapes stir beneath the charred beams. "
           "Raikou rises first. One bound takes it through the gap in the wall.", replace=True)
    c.block("EusineAfter", message(STORY + "Text_BeastsDone") + END)
    c.block("BeastsWait", c.say("BeastsWait", "EUSINE: I'm tracking Suicune. Hear those steps overhead? "
                               "Talk to him on the first floor before you come any farther.") + END)
    for room, actor in (
        ("Route36", "Sudowoodo"), ("GoldenrodCity_FlowerShop", "Florist"),
        ("OlivineLighthouse_6F", "Amphy"), ("OlivineLighthouse_6F", "AmphyPokemon"),
        ("CianwoodCity_Mart", "Pharmacy"), ("LakeOfRage", "RageLance"), ("LakeOfRage", "Rage"),
        ("IlexForest", "Cut"), ("EcruteakCity_DanceTheater", "Surf"),
        ("CianwoodCity", "Fly"), ("Route42", "Strength"), ("Route36", "RockSmash"),
        ("RocketHQ_B2F", "Whirlpool"), ("IcePath_1F", "Waterfall"),
        *(("RocketHQ_B2F", f"Electrode{i}") for i in range(1, 7)),
    ):
        c.find_actor(room, STORY + actor, actor)
    _, room = c.room("BurnedTower_B1F")
    for name in ("Suicune", "Raikou", "Entei"):
        (lid,) = (i for i, obj in enumerate(room["object_events"], 1)
                  if obj.get("local_id") == "LOCALID_HORIZON_" + name.upper())
        c.actors[name] = dict(room["object_events"][lid - 1], map=room["id"], local_id=lid)


def residents(c, living):
    for room, sprite, name, value in (
        ("EcruteakCity_DanceTheater", "BEAUTY", "KimonoLore",
         "KIMONO GIRL: When we dance for Ho-Oh, the last step turns toward Tin Tower. "
         "For Lugia we let our sleeves fall like waves around the Whirl Islands.\n"
         "Our elders taught us both dances. The songs are how we remember "
         "which Pokémon took to the sky and which took to the sea."),
        ("OlivineHarbor_Gatehouse", "SAILOR", "AquaHarbor",
         "SAILOR: I work the Olivine crossing. The S.S. Aqua heads out from the pier "
         "to Vermilion when the water is clear.\n"
         "If you go out after dark, look back for Amphy's lamp. "
         "It's the last light you can see before you lose sight of Johto."),
    ):
        _, data = c.room(room)
        (entry,) = (row for row in living["actors"] if row["map"] == data["id"]
                    and row["graphics_id"] == "OBJ_EVENT_GFX_" + sprite)
        c.text(entry["script"] + "_Text", value, replace=True)
        c.actors[name] = entry
        if name == "KimonoLore":
            c.dispatch(c.paths[3], entry["script"], name)
            c.block(name, LOCK + "\tplaybgm MUS_HORIZON_KIMONO_GIRL, FALSE\n"
                    + message(entry["script"] + "_Text") + "\tfadedefaultbgm\n" + END)
    _, data = c.room("AzaleaTown_KurtsHouse")
    (kurt,) = (row for row in living["actors"] if row["map"] == data["id"]
               and row["graphics_id"] == "OBJ_EVENT_GFX_OLD_MAN")
    c.actors["Kurt"] = kurt
    c.dispatch(c.paths[3], kurt["script"], "Kurt")
    c.text(kurt["script"] + "_Text",
           "KURT: The Slowpoke have gone so quiet you'd think the well was empty. "
           "A gang's down there cutting their tails.\n"
           "Take care on the ladder. A Slowpoke can't tell you where it hurts, so look closely.", replace=True)
    c.block("Kurt", LOCK + story_flag("PROTON", "KurtAfter")
            + message(kurt["script"] + "_Text") + END)
    c.block("KurtAfter", c.say("KurtAfter", "KURT: I can hear the Slowpoke breathing down by the water again. "
                              "Sit for a minute and listen. That sound is worth the walk across town.") + END)
    c.text("HorizonKanto_Text_TrainGoldenrod",
           "ATTENDANT: The line to Saffron is clear. "
           "Board the Magnet Train for Kanto?", replace=True)

    c.add_actor("GoldenrodCity_PokemonCenter_1F", (13, 9), "MAN_1", "Bill")
    c.block("Bill", LOCK + c.say("Bill", "BILL: The PC in this Center talks to the one at my cottage "
                                "in Kanto. I came over to see the connection work from this end.\n"
                                "If you leave a Pokémon in a Box here, you can still pick it up after "
                                "the crossing. I wired it that way so a team never has to leave anyone behind.") + END)


def league(c):
    story = c.paths[1]
    for name, (intro, defeat, after) in ELITE_DIALOGUE.items():
        c.find_actor("IndigoPlateau_" + name + "Room", STORY + name, name)
        for label, value in ((name, intro), (name + "Defeat", defeat), (name + "Done", after)):
            c.text(STORY + "Text_" + label, value, replace=True)
    c.text(STORY + "Text_LanceRegionalChampion",
           "LANCE: A Regional Champion at my door! As Indigo Champion, I welcome your challenge.\n"
           "Let's see what all those battles have taught us both.", replace=True)
    c.text(STORY + "Text_LanceWorldChampion",
           "LANCE: World Champion! My dragons remember the lights at the Stadium.\n"
           "Here I defend the Indigo title. Come show us what your team can do on this floor.", replace=True)
    c.text(STORY + "Text_IndigoHall",
           "INDIGO HALL OF FAME\nYour Indigo League victory is on record. "
           "You can save at the Pokémon Center.\n"
           "Earn all 16 Johto and Kanto Badges. Beat Red at the summit of Mt. Silver to qualify for the World Championship.", replace=True)


def audit_legacy_dialogue(c):
    """Include the retained M2b/M4 dialogue in the linked font audit."""
    for path in c.paths[:2]:
        entries = re.findall(r'(?m)^([\w]+_Text_\w+)::?\n((?:\t.string "[^\n]+"\n)+)', c.sources[path])
        for label, strings in entries:
            if label in c.texts:
                continue
            value = "".join(re.findall(r'\t.string "([^\n"]+)"', strings)).removesuffix("$")
            c.text(label, re.sub(r"\\[npl]", "\n", value), replace=True)


def trainers(tree, living):
    header = (tree / "include/horizon_gba_trainer_ids.h").read_text()
    ids = {symbol: int(value) for symbol, value in re.findall(r"^#define (TRAINER_\w+)\s+(\d+)\b", header, re.M)}
    extra = {}
    teams = {name: (code, team) for name, (code, team) in SILVER.items()}
    for name, *_ in GYMS:
        teams[name + "Rematch"] = (name.upper() + "_REMATCH", ("Rattata",))
    portraits = {
        "Falkner": "Horizon Falkner", "Bugsy": "Horizon Bugsy", "Whitney": "Horizon Whitney",
        "Morty": "Horizon Morty", "Chuck": "Horizon Chuck", "Jasmine": "Horizon Jasmine",
        "Pryce": "Horizon Pryce", "Clair": "Horizon Clair",
    }
    for name, (code, party) in teams.items():
        symbol = opponent(code)
        tid = ids[symbol]
        slot = ids["TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST"] + tid - ids["TRAINER_HORIZON_JOHTO_M5_FIRST"]
        if tid in {row["id"] for row in living["trainers"]} or not 936 < slot < 1024:
            raise ValueError(f"{name}: story defeat slot collision")
        silver = name in SILVER
        trainer = "Silver" if silver else name.removesuffix("Rematch")
        portrait = "Horizon Silver" if silver else portraits[trainer]
        gender = "Female" if trainer in ("Whitney", "Jasmine", "Clair") else "Male"
        cls = "Rival" if silver else "Leader"
        ai = "Check Bad Move / Try To Faint / Check Viability" if silver else "Basic Trainer"
        mons = "\n".join(f"\n{mon}\nLevel: 5" for mon in party)
        for path in (tree / "src/data/trainers.party", tree / "test/battle/trainer_control.party"):
            if path.exists():
                append(path, f"=== {symbol} ===\nName: {trainer}\nClass: {cls}\n"
                             f"Pic: {portrait}\nGender: {gender}\nAI: {ai}\n{mons}\n")
        extra[name] = dict(id=tid, symbol=symbol, slot=slot, portrait=portrait)
    extra["CherrySilver"] = dict(id=855, symbol="TRAINER_SILVER", slot=855, portrait="Horizon Silver")
    if len({row["slot"] for row in extra.values()}) != len(extra):
        raise ValueError("Johto story opponents have overlapping save slots")
    return extra


def install(tree, living, palette_budget):
    c = Campaign(tree)
    opening(c)
    gyms(c)
    gates(c)
    rivals(c)
    executives = rockets(c)
    set_pieces(c)
    residents(c, living)
    league(c)
    audit_legacy_dialogue(c)
    opponents = trainers(tree, living)

    for entry in c.appended:
        living["appended"].setdefault(entry["map"], entry["local_id"] - 1)
    (tree / "include/horizon_m84_johto_objects.h").write_text("\n".join(
        f"    case {map_id}: return {count};" for map_id, count in living["appended"].items()) + "\n")

    rooms = c.terrain.rooms | {room["id"]: room for room in c.rooms.values()}
    palettes = palette_budget(tree, rooms)
    if len(palettes) != 151 or max(palettes.values()) > 14:
        raise ValueError("Johto story exceeds the map or OBJ palette budget")
    living["obj_palettes"] = palettes
    living["story_actors"] = c.appended
    c.write()
    return dict(actors=c.actors, trainers=opponents, executives=executives,
                text_labels=sorted(c.texts), max_line_px=c.dialogue.max_width, obj_palettes=palettes)
