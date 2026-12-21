"""Stage Horizon's Sinnoh story on the existing M5 campaign and map events."""

from collections import Counter, defaultdict
import re

from . import sinnoh_m85b_dialogue as content
from .hoenn_legendaries_m5 import GIRATINA_TIER
from .pilot import append
from .sinnoh_campaign import EVENTS, LEAGUE
from .sinnoh_gyms_m5 import install as install_gyms
from .sinnoh_living_m5 import SinnohDialogue, audit_existing_lines, read
from .sinnoh_story import GIFTS

PREFIX = "HorizonSinnoh_"
GUARD = ".ifdef HorizonM5Enabled\n"
END = "\treleaseall\n\tend\n"
HEAL = "\tplayfanfare MUS_HEAL\n\tspecial HealPlayerParty\n\twaitfanfare\n"
CLEAR_CAST = "\tspecial HorizonSinnoh_ClearStagedActors\n"
SYNC_SPEAR = "\tspecial HorizonSinnoh_SyncSpearLegendaries\n"
DISTORT_SUMMIT = ("\tclosemessage\n\tplayse SE_WARP_IN\n"
                  "\twarp MAP_SINNOH_SPEAR_PILLAR_DISTORTED, 255, 14, 20\n\twaitstate\n")
TEXT_ENTRIES = re.compile(r'^([\w]+)::?\n((?:\s*\.string "[^"\n]*"\n)+)', re.M)
RETIRED = (
    "Show me your team!", "A superb battle!", "Would you like a rematch?",
    "Finish the earlier SINNOH GYMS and the local Gym task first.",
    "BARRY: Let us see who is stronger!", "I will train even harder!", "Next time I will win!",
    "Your resolve is powerful!", "Finish the earlier local task first.",
    "Thank you! The next stage of your SINNOH journey is waiting.",
    "A field guide for your journey.", "A gift for your travels! Received {STR_VAR_1}.",
    "Welcome to the SINNOH LEAGUE!", "A magnificent battle!", "You won! Take the next lift.",
)
MULTI_DEFEAT = {
    "JubilifeTag": "JubilifeGruntDefeat",
    "VeilstoneTag": "VeilstoneGruntDefeat",
    "SummitGrunts": "SummitGruntDefeat",
    "SpearTag": "SpearJupiterDefeat",
}


def retired_counts(sources):
    counts = Counter()
    for source in sources:
        for _, body in TEXT_ENTRIES.findall(source):
            value = "".join(re.findall(r'\.string "([^"]*)"', body))
            value = re.sub(r"\\[npl]", " ", value)
            counts.update(stub for stub in RETIRED if stub.casefold() in value.casefold())
    return counts


def story_call(special, bit):
    return f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonSinnoh_{special}\n"


def story_flag(bit):
    return f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"


def branch(value, target, var="VAR_RESULT"):
    return f"\tgoto_if_eq {var}, {value}, {PREFIX}{target}\n"


def movement(actor, action):
    return f"\tapplymovement {actor}, {PREFIX}Scene{action}\n\twaitmovement {actor}\n"


def quake():
    return ("\tclosemessage\n\tsetvar VAR_0x8004, 2\n\tsetvar VAR_0x8005, 1\n"
            "\tsetvar VAR_0x8006, 8\n\tsetvar VAR_0x8007, 4\n\tspecial ShakeCamera\n\twaitstate\n")


class Story:
    def __init__(self, tree):
        self.tree = tree
        self.dialogue = SinnohDialogue(tree)
        self.scripts = []
        self.maps = tree / "data/maps"
        groups = read(self.maps / "map_groups.json")
        self.directories = [name for group in groups["group_order"] for name in groups[group]
                            if name.startswith("Sinnoh_")]
        self.cast_by_map = defaultdict(set)

    def block(self, name, script):
        self.scripts.append(f"{PREFIX}{name}::\n{script}")

    def text(self, name, prose):
        return self.dialogue.text(PREFIX + name + "Text", prose)

    def say(self, name, prose=None, mode="DEFAULT"):
        label = self.text(name, prose) if prose is not None else PREFIX + name + "Text"
        return f"\tmsgbox {label}, MSGBOX_{mode}\n"

    def support(self, name):
        return self.say(name, content.SUPPORT[name])

    def actors(self, room, script):
        return tuple(i for i, row in enumerate(read(self.maps / f"Sinnoh_{room}/map.json")["object_events"], 1)
                     if row["script"] == PREFIX + script)

    def actor(self, room, script):
        actor, = self.actors(room, script)
        return actor

    def stage(self, room, name, graphics, slot, places, *, speech="", skip=None, fallback=""):
        """Use a free on-camera tile and show the line only after its actor spawns."""
        self.cast_by_map[room].add(graphics)
        result = ""
        for x, y in places:
            if not (0 <= slot < 4 and 0 <= x < 128 and 0 <= y < 128):
                raise ValueError(f"Invalid Sinnoh staging slot or coordinate for {name}")
            result += (f"\tsetvar VAR_0x8004, OBJ_EVENT_GFX_{graphics}\n\tsetvar VAR_0x8005, {slot}\n"
                       f"\tsetvar VAR_0x8006, {x}\n\tsetvar VAR_0x8007, {y}\n"
                       "\tspecialvar VAR_RESULT, HorizonSinnoh_StageActor\n")
            result += branch("TRUE", name + "Visible")
        result += fallback + f"\tgoto {PREFIX}{skip or name + 'Exit'}\n{PREFIX}{name}Visible:\n"
        return result + speech + f"{PREFIX}{name}Exit:\n"

    def say_as(self, room, name, graphics, slot, *places, fallback=""):
        return self.stage(room, name, graphics, slot, places, fallback=fallback, speech=(
            movement(224 + slot, "FacePlayer") + self.support(name)))

    def intro_scene(self, label):
        if label == "JubilifeTag":
            return (
                self.say_as("JUBILIFE_CITY", "JubilifeAssistant", "WOMAN_1", 0, (57, 28), (57, 30))
                + self.stage("JUBILIFE_CITY", "JubilifeGruntTwo", "HORIZON_GALACTIC_GRUNT_F", 1, ((56, 30), (56, 28)))
                + self.say_as("JUBILIFE_CITY", "JubilifeGrunt", "HORIZON_GALACTIC_GRUNT_M", 2, (56, 29), (57, 31))
            )
        if label == "Library":
            room = "CANALAVE_LIBRARY_3F"
            return (movement(self.actor(room, "LibraryBarry"), "FacePlayer") + self.say("LibraryBarry")
                    + quake() + self.support("LibraryQuake")
                    + movement(self.actor(room, "LibraryAssistant"), "FacePlayer") + self.say("LibraryAssistant"))
        if label == "AcuityWitness":
            return (movement(self.actor("LAKE_ACUITY_LOW_WATER", "AcuityBarry"), "Notice")
                    + self.support("AcuityBarryScene"))
        if label == "MarshBomb":
            return "\tplayse SE_M_EXPLOSION\n" + quake()
        if label == "Assembly":
            return self.say_as("GALACTIC_HQ_HALL", "AssemblyCyrus", "HORIZON_CYRUS", 0, (15, 6), (16, 6))
        if label == "SummitGrunts":
            return self.say_as("SPEAR_PILLAR", "SummitBarry", "HORIZON_BARRY", 0, (14, 31), (13, 30))
        if label == "SpearTag":
            return (self.support("SpearJupiter")
                    + movement(self.actor("SPEAR_PILLAR", "SpearBarry"), "FacePlayer") + self.say("SpearBarry"))
        return ""

    def completion_scene(self, label, result):
        if label == "WindworksMars":
            return result + "\tplayse SE_SUCCESS\n"
        if label == "EternaJupiter":
            return result + self.say_as("TEAM_GALACTIC_ETERNA_BUILDING_4F", "EternaBikeOwner", "MAN_2", 0,
                                        (6, 8), (8, 8), fallback=self.support("EternaBikeNote"))
        if label == "VeilstoneTag":
            return result + self.say_as("VEILSTONE_CITY", "VeilstoneLooker", "HORIZON_LOOKER", 0, (11, 46), (12, 49))
        if label == "ReleaseTrio":
            room = "GALACTIC_HQ_CONTROL_ROOM"
            trio = (("UXIE", ((14, 5), (14, 6), (14, 4))), ("MESPRIT", ((15, 5), (15, 6))),
                    ("AZELF", ((16, 5), (16, 6))))
            return ("\tplayse SE_UNLOCK\n"
                    + "".join(self.stage(room, f"Release{species.title()}", f"SPECIES({species})", i, places)
                              for i, (species, places) in enumerate(trio))
                    + result + self.support("ReleaseTrioFlight") + "\tclosemessage\n\tplayse SE_WARP_IN\n\tdelay 24\n")
        if label == "DistortionCyrus":
            return (result + movement(self.actor("DISTORTION_WORLD_B7F", "DistortionCynthia"), "FacePlayer")
                    + self.support("DistortionCynthiaArrival"))
        return result

    def spear_pan(self, name):
        # Approach is possible on either side of the tag pair or from the
        # north or south. All four faces must see the same altar framing.
        return (f"\tcall_if_eq VAR_0x800B, 21, {PREFIX}Scene{name}14\n"
                f"\tcall_if_eq VAR_0x800B, 22, {PREFIX}Scene{name}15\n"
                f"\tcall_if_eq VAR_0x800B, 23, {PREFIX}Scene{name}16\n"
                "\twaitmovement LOCALID_CAMERA\n")

    def spear_rift(self, result):
        # The camera stops at the altar for separate shots. Each legendary
        # fills much of OBJ tile memory with its compressed overworld sheet.
        room = "SPEAR_PILLAR"
        dialga, palkia = (self.actor(room, name) for name in ("BoundDialga", "BoundPalkia"))
        objects = read(self.maps / f"Sinnoh_{room}/map.json")["object_events"]
        restore = {actor: f"\tsetobjectxyperm {actor}, {objects[actor - 1]['x']}, {objects[actor - 1]['y']}\n"
                   for actor in (dialga, palkia)}
        # Camera updates spawn templates inside the viewport. Keep the two
        # large sheets out of those updates and restore their anchors on exit.
        park = {actor: f"\tremoveobject {actor}\n\tsetobjectxyperm {actor}, 0, {index}\n"
                for index, actor in enumerate((dialga, palkia))}
        return ("\tclosemessage\n\tgetplayerxy VAR_0x800A, VAR_0x800B\n\tspecial SpawnCameraObject\n"
                + park[dialga] + park[palkia] + self.spear_pan("Altar")
                + self.stage(room, "SpearCyrus", "HORIZON_CYRUS", 0, ((14, 6), (13, 6)),
                             speech=self.support("SpearCyrus"))
                + restore[dialga] + f"\taddobject {dialga}\n" + result
                + "\tclosemessage\n" + park[dialga] + restore[palkia] + f"\taddobject {palkia}\n" + self.say("BoundPalkia")
                + "\tclosemessage\n" + park[palkia] + quake()
                + self.stage(room, "SpearGiratina", "SPECIES(GIRATINA_ORIGIN)", 1, ((14, 8), (13, 9)))
                + "\tplaymoncry SPECIES_GIRATINA_ORIGIN, 0\n"
                + self.support("SpearRift") + "\tclosemessage\n\tplayse SE_WARP_IN\n\tdelay 24\n"
                + CLEAR_CAST + self.spear_pan("Return") + "\tspecial RemoveCameraObject\n"
                + SYNC_SPEAR + restore[dialga] + restore[palkia] + HEAL
                + self.say("SpearPortalDirections", "CYNTHIA: The summit is shifting! Stay close. "
                           "We can follow Giratina through the portal ahead.")
                + DISTORT_SUMMIT)

    def event(self, row):
        name, room, _, _, bit, _, _, a, b, partner, _ = row
        intro, defeat, complete, locked, done = content.CAMPAIGN[name]
        script = "\tlockall\n\tfaceplayer\n" + story_call("StoryReady", bit)
        script += branch(0, name + "Locked") + branch(2, name + "Done")
        if name == "VeilstoneTag":
            script += self.stage(room, "VeilstoneGruntA", "HORIZON_GALACTIC_GRUNT_M", 0, ((9, 47), (9, 49)))
            script += self.stage(room, "VeilstoneGruntB", "HORIZON_GALACTIC_GRUNT_F", 1, ((10, 47), (10, 49)))
        if name in ("SummitGrunts", "SpearTag", "Cheryl", "MeadowGrunt", "WorksKey", "HQCyrus", "HQSaturn"):
            script += f"{PREFIX}{name}Approach:\n"
        if a:
            script += "\tplaybgm MUS_HORIZON_ENCOUNTER_GALACTIC, FALSE\n"
        script += self.say(name + "Intro", intro) + self.intro_scene(name)
        # EventSnippet_RevealTrainer needs the live actor through battle entry.
        if name not in ("MeadowGrunt", "WorksKey"):
            script += CLEAR_CAST
        if a:
            defeat_label = self.text(name + "Defeat", defeat)
            if b:
                second = self.text(name + "DefeatB", content.SUPPORT[MULTI_DEFEAT[name]])
                script += (f"\tgoto_if_defeated {a}, {PREFIX}{name}CheckB\n\tgoto {PREFIX}{name}Battle\n"
                           f"{PREFIX}{name}CheckB:\n\tgoto_if_defeated {b}, {PREFIX}{name}Complete\n"
                           f"{PREFIX}{name}Battle:\n"
                           f"\tmulti_fixed_2_vs_2 {a}, {defeat_label}, {b}, {second}, PARTNER_HORIZON_{partner}\n"
                           "\tspecialvar VAR_RESULT, GetBattleOutcome\n"
                           f"\tgoto_if_ne VAR_RESULT, B_OUTCOME_WON, {PREFIX}StoryBlackout\n")
            else:
                script += (f"\tgoto_if_defeated {a}, {PREFIX}{name}Complete\n"
                           f"\ttrainerbattle_no_intro {a}, {defeat_label}\n")
        script += f"{PREFIX}{name}Complete:\n"
        if a:
            # A resumed reward can skip the battle and its usual map music reset.
            script += "\tfadedefaultbgm\n"
        script += story_call("StoryComplete", bit)
        script += branch(0, name + "Locked") + branch(3, "StoryFull")
        if name in ("SummitGrunts", "SpearTag"):
            script += "".join(f"\tremoveobject {actor}\n" for actor in self.actors(room, name))
        result = self.say(name + "Result", complete)
        script += f"\tcall_if_ne VAR_0x8005, ITEM_NONE, {PREFIX}KeyFanfare\n"
        script += self.spear_rift(result) if name == "SpearTag" else self.completion_scene(name, result)
        if name == "Cheryl":
            script += HEAL
        if name in ("MeadowGrunt", "WorksKey"):
            script += f"\tremoveobject {self.actor(room, name)}\n"
        elif name not in ("Cheryl", "RowanDebrief", "SummitGrunts", "SpearTag"):
            script += "\tremoveobject VAR_LAST_TALKED\n"
        self.block(name, script + CLEAR_CAST + END)
        self.block(name + "Locked", self.say(name + "Locked", locked) + END)
        heal = HEAL if name == "Cheryl" else ""
        greeting = "\tcall HorizonM5_ProfessorGreeting\n" if name == "RowanDebrief" else ""
        self.block(name + "Done", greeting + self.say(name + "Done", done) + heal + END)

    def support_actors(self):
        for name, resolved, unlocked in (
            ("LibraryBarry", (198, 199), 147),
            ("LibraryAssistant", (198, 199), 147),
            ("AcuityBarry", (159,), 149),
            ("SpearBarry", (175,), 174),
            ("SpearCynthia", (197,), None),
        ):
            script = "".join(story_flag(bit) + branch("TRUE", name + "After") for bit in resolved)
            if name in ("LibraryBarry", "LibraryAssistant"):
                progress = name + "Progress"
                script += story_flag(150 if name == "LibraryBarry" else 149) + branch("TRUE", progress)
                self.block(progress, self.say(progress, content.SUPPORT[progress], "NPC") + "\tend\n")
            if name == "SpearBarry":
                script = (story_flag(198) + branch("TRUE", "SpearBarrySafe")
                          + story_flag(199) + branch("TRUE", "SpearBarrySafe") + script)
                self.block("SpearBarrySafe", self.say("SpearBarrySafe", content.SUPPORT["SpearBarrySafe"], "NPC") + "\tend\n")
            if unlocked is not None:
                script += story_flag(unlocked) + branch("FALSE", name + "Before")
                self.block(name + "Before", self.say(name + "Before", content.SUPPORT[name + "Before"], "NPC") + "\tend\n")
            self.block(name, script + self.say(name, content.SUPPORT[name], "NPC") + "\tend\n")
            if name == "SpearBarry":
                # Saves made on the old summit after the tag battle can still join Cynthia.
                self.block(name + "After", "\tlockall\n\tfaceplayer\n" + self.say(name + "After",
                           "BARRY: There! I can see Cynthia by the portal. Let's catch up!") + DISTORT_SUMMIT + END)
            else:
                self.block(name + "After", self.say(name + "After", content.SUPPORT[name + "After"], "NPC") + "\tend\n")
        for name in ("BoundDialga", "BoundPalkia"):
            self.block(name, story_flag(175) + branch("TRUE", "SpearLegendariesGone")
                       + self.say(name, content.SUPPORT[name], "NPC") + "\tend\n")
        self.block("SpearLegendariesGone", SYNC_SPEAR + "\tend\n")
        self.block("GiratinaIntervention", self.say("GiratinaIntervention", content.SUPPORT["GiratinaIntervention"], "NPC") + "\tend\n")
        gravity = "DISTORTION_WORLD_1F"
        self.block("GravityCynthia", "\tlockall\n" + self.say_as(gravity, "GravityCynthia", "HORIZON_CYNTHIA", 0,
                                                                  (15, 16), (17, 16)) + CLEAR_CAST + END)
        family = "\tlockall\n\tfaceplayer\n" + story_flag(135)
        self.block("WindworksFamily", family + branch("FALSE", "WindworksFamilyWaiting")
                   + self.support("WindworksFamily")
                   + self.say_as("VALLEY_WINDWORKS_BUILDING", "WindworksFather", "SCIENTIST_1", 0, (13, 5), (11, 6))
                   + CLEAR_CAST + END
                   + f"{PREFIX}WindworksFamilyWaiting:\n\treleaseall\n\tgoto HorizonM85_WindworksFamily\n")

    def league(self):
        for i, name in enumerate(LEAGUE):
            label = "League" + name
            intro, defeat, won, locked, done = LEAGUE_DIALOGUE[name]
            script = "\tlockall\n\tfaceplayer\n" + story_call("LeagueReady", i)
            script += branch("TRUE", label + "Challenge")
            script += branch(hex(0x101 + i) if i < 4 else "0x8105", label + "Done", "VAR_HORIZON_SINNOH_LEAGUE")
            script += f"\tgoto {PREFIX}{label}Locked\n{PREFIX}{label}Challenge:\n"
            cue = "CHAMPION" if name == "Cynthia" else "ELITE"
            script += f"\tplaybgm MUS_HORIZON_ENCOUNTER_{cue}, FALSE\n"
            if name == "Cynthia":
                script += "\tspecialvar VAR_RESULT, HorizonM5_CareerTitleTier\n"
                script += branch(1, label + "RegionalIntro") + branch(2, label + "WorldIntro")
            script += self.say(label + "Intro", intro)
            if name == "Cynthia":
                for tier, value in CYNTHIA_TITLES.items():
                    script += (f"\tgoto {PREFIX}{label}Battle\n{PREFIX}{label}{tier}Intro:\n"
                               + self.say(label + tier + "Champion", value))
                script += f"{PREFIX}{label}Battle:\n"
            script += f"\ttrainerbattle_no_intro {1912 + i}, {self.text(label + 'Defeat', defeat)}\n"
            script += story_call("LeagueWin", i) + branch("FALSE", label + "Locked")
            self.block(label, script + self.say(label + "Won", won) + END)
            self.block(label + "Locked", self.say(label + "Locked", locked) + END)
            self.block(label + "Done", self.say(label + "Done", done) + END)

        self.block("LeagueEntry", "\tlockall\n\tfaceplayer\n\tspecialvar VAR_RESULT, HorizonSinnoh_LeagueBegin\n"
                   + branch("FALSE", "LeagueEntryLocked") + self.say("LeagueEntry", LEAGUE_ENTRY) + END)
        self.block("LeagueEntryLocked", (f"\tgoto_if_defeated 1921, {PREFIX}LeagueEntryBadges\n"
                                          + self.say("LeagueEntryLocked", LEAGUE_LOCKED) + END))
        self.block("LeagueEntryBadges", self.say("LeagueEntryBadges", LEAGUE_BADGES) + END)
        self.block("HallOfFame", "\tlockall\n\tfaceplayer\n"
                   + branch("0x8105", "HallOfFameRecord", "VAR_HORIZON_SINNOH_LEAGUE")
                   + f"\tgoto {PREFIX}HallOfFameLocked\n{PREFIX}HallOfFameRecord:\n"
                   + self.say("HallOfFame", HALL)
                   + "\tspecialvar VAR_RESULT, HorizonSinnoh_CommitHall\n"
                   + branch("FALSE", "HallOfFameLocked") + "\twaitstate\n\tend\n")
        self.block("HallOfFameLocked", self.say("HallOfFameLocked", HALL_LOCKED) + END)

    def write(self, name, prefix=""):
        path = self.tree / f"data/scripts/horizon_sinnoh_{name}.inc"
        path.write_text(GUARD + prefix + "\n".join(self.dialogue.scripts + self.scripts) + "\n.endif\n")
        self.dialogue.scripts.clear()
        self.scripts.clear()

    def campaign(self):
        from .world_championship_m5 import replace_once

        path = self.tree / "data/scripts/horizon_sinnoh_campaign.inc"
        source = path.read_text().split(f"{PREFIX}JubilifeTagIntroText::\n", 1)[0]
        for name in ("GravityWaterfall", *(f"{kind}{i}" for kind in ("LakeCue", "BoulderReset") for i in range(3))):
            start = source.index(f"{PREFIX}{name}Text::\n")
            end = source.index("\n\n", start) + 2
            source = source[:start] + source[end:]
            self.text(name, content.SUPPORT[name])
        for row in EVENTS:
            self.event(row)
        self.block("KeyFanfare", "\tplayfanfare MUS_OBTAIN_ITEM\n"
                   + f"\tcall_if_eq VAR_0x8005, ITEM_MACH_BIKE, {PREFIX}BikeReceipt\n\twaitfanfare\n\treturn\n")
        self.block("BikeReceipt", self.say("BikeReceipt", "You received a Mach Bike!") + "\treturn\n")
        self.support_actors()
        self.league()
        self.block("RowanRevisit", "\tcall HorizonM5_ProfessorGreeting\n"
                   + self.support("RowanRevisit") + END)
        # Work backwards so later receipts on an older save take priority.
        advice = ""
        for bit, next_step in VALOR_ADVICE:
            label = f"ValorAfter{bit}"
            advice += story_flag(bit) + branch("TRUE", label)
            self.block(label, self.say(next_step) + "\treturn\n")
        self.block("ValorAdvice", advice + self.say("GateJubilife") + "\treturn\n")
        for label, prose in VALOR_TEXT.items():
            self.text(label, prose)
        for label in ("CampaignLoad", "CampaignEnter"):
            self.block(label + "Script", f"\tspecial {PREFIX}{label}\n\tend\n")
        self.block("StoryFull", self.say("StoryFull", "Your Bag has no room for this. Make space and come back to finish here.") + END)
        self.block("StoryBlackout", CLEAR_CAST + "\tspecial SetCB2WhiteOut\n\tend\n")
        for name, text in GATE_NOTICES.items():
            label = "Gate" + name
            steps = ""
            if name == "Rowan":
                self.text(label, text)
                self.block(label, "\tlockall\n\tcall HorizonSinnoh_ValorAdvice\n" + END)
                continue
            if name == "LeagueRun":
                steps = "".join(branch(hex(0x100 + i), "GateNext" + leader, "VAR_HORIZON_SINNOH_LEAGUE")
                                for i, leader in enumerate(LEAGUE))
            self.block(label, steps + self.say(label, text, "SIGN") + "\tend\n")
        tier = ", ".join(map(str, GIRATINA_TIER))
        intro = self.text("Giratina", content.SUPPORT["Giratina"])
        self.block("Giratina", "\tspecialvar VAR_RESULT, HorizonSinnoh_GiratinaReady\n"
                   + branch("FALSE", "GiratinaCheckDone")
                   + f"\thorizon_static_battle SPECIES_GIRATINA_ORIGIN, {tier}, {intro}, "
                     f"BattleSetup_StartLegendaryBattle, {PREFIX}GiratinaEnd\n"
                   + "\tspecial HorizonSinnoh_GiratinaResult\n"
                   + "".join(branch(outcome, "GiratinaWithdraw") for outcome in
                             ("B_OUTCOME_WON", "B_OUTCOME_RAN", "B_OUTCOME_PLAYER_TELEPORTED",
                              "B_OUTCOME_MON_TELEPORTED")))
        self.block("GiratinaEnd", "\trelease\n\tend\n")
        self.block("GiratinaWithdraw", self.say("GiratinaWithdraw", "Giratina fades into shadow.\nReturn here to try again.")
                   + f"\tgoto {PREFIX}GiratinaEnd\n")
        self.block("GiratinaCheckDone", "\tlock\n\tfaceplayer\n" + story_flag(197) + branch("TRUE", "GiratinaDone")
                   + self.support("GiratinaLocked") + f"\tgoto {PREFIX}GiratinaEnd\n")
        self.block("GiratinaDone", self.support("GiratinaDone") + f"\tgoto {PREFIX}GiratinaEnd\n")
        self.block("SceneFacePlayer", "\t.byte MOVEMENT_ACTION_FACE_PLAYER, MOVEMENT_ACTION_STEP_END\n")
        self.block("SceneNotice", "\t.byte MOVEMENT_ACTION_EMOTE_EXCLAMATION_MARK, MOVEMENT_ACTION_STEP_END\n")
        for name, direction in (("Altar", "UP"), ("Return", "DOWN")):
            for distance in (14, 15, 16):
                self.block(f"Scene{name}{distance}", f"\tapplymovement LOCALID_CAMERA, {PREFIX}Scene{name}Walk{distance}\n\treturn\n")
            self.block(f"Scene{name}Walk16", f"\t.byte MOVEMENT_ACTION_WALK_FAST_{direction}\n")
            self.block(f"Scene{name}Walk15", f"\t.byte MOVEMENT_ACTION_WALK_FAST_{direction}\n")
            self.block(f"Scene{name}Walk14", f"\t.rept 14\n\t.byte MOVEMENT_ACTION_WALK_FAST_{direction}\n\t.endr\n"
                       "\t.byte MOVEMENT_ACTION_STEP_END\n")
        self.write("campaign", source)

        # Use the standing Rowan for the debrief and its revisit. The guest
        # prologue retains its original dispatch while the crisis is unresolved.
        rowan = self.tree / "data/scripts/horizon_m3.inc"
        anchor = "\tgoto_if_eq VAR_RESULT, 1, HorizonSinnoh_RowanDebrief\n"
        replace_once(rowan, anchor, anchor + branch(2, "RowanDebriefDone")
                     + story_flag("HORIZON_ENTRY_PROLOGUE") + branch("TRUE", "RowanRevisit"))

        summit = self.maps / "Sinnoh_SPEAR_PILLAR/scripts.inc"
        transition = "Sinnoh_SPEAR_PILLAR_MapScripts_Enter"
        replace_once(summit, f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {transition}\n",
                     f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {transition}\n"
                     f"\tmap_script MAP_SCRIPT_ON_RESUME, {PREFIX}SpearSync\n")
        replace_once(summit, "\tspecial HorizonSinnoh_CampaignEnter\n\tend\n",
                     "\tspecial HorizonSinnoh_CampaignEnter\n"
                     f"{PREFIX}SpearSync:\n" + SYNC_SPEAR + "\tend\n")

    def gifts(self):
        for i, (name, _, _, _, mirror) in enumerate(GIFTS):
            label = "Gift" + name
            first, candy, locked, done, full = content.GIFTS[name]
            script = "\tlockall\n\tfaceplayer\n" + story_call("DeliverGift", i)
            script += branch(0, label + "Full") + branch(3, label + "Done") + branch(4, label + "Locked")
            if mirror:
                script += "\tremoveobject VAR_LAST_TALKED\n"
            script += branch("ITEM_RARE_CANDY", label + "Candy", "VAR_0x8005")
            self.block(label, script + "\tplayfanfare MUS_OBTAIN_TMHM\n"
                       + self.say(label + "First", first) + "\twaitfanfare\n" + END)
            for outcome, value in (("Candy", candy), ("Locked", locked), ("Done", done), ("Full", full)):
                text = self.say(label + outcome, value)
                if outcome == "Candy":
                    text = "\tplayfanfare MUS_OBTAIN_ITEM\n" + text + "\twaitfanfare\n"
                self.block(label + outcome, text + END)
        self.block("RockClimbHiker", "\tlockall\n\tfaceplayer\n" + story_call("HasGift", 6)
                   + branch("TRUE", "RockClimbHikerFound") + self.support("RockClimbHikerLost") + END)
        self.block("RockClimbHikerFound", self.support("RockClimbHikerFound") + END)
        self.write("gifts")

    def palette_budget(self):
        # Temporary object events leave the linked layouts unchanged. Budget
        # their palette tags separately in the rooms where they can appear.
        from .world_championship_m5 import overworld_palette_budget

        rooms = {}
        for name, cast in self.cast_by_map.items():
            room = read(self.maps / f"Sinnoh_{name}/map.json")
            if name == "SPEAR_PILLAR":
                # The two summit fights occupy different camera windows. The
                # altar pan runs after both opposing parties are removed.
                room["object_events"] = [actor for actor in room["object_events"]
                                         if actor["script"] not in (PREFIX + "SummitGrunts", PREFIX + "SpearTag")]
                cast = cast | {"BOY_1"}
            room["object_events"].extend({"graphics_id": "OBJ_EVENT_GFX_" + graphics} for graphics in sorted(cast))
            rooms[name] = room
        palettes = overworld_palette_budget(self.tree, rooms)
        if max(palettes.values()) > 14:
            raise ValueError(f"Sinnoh cutscene OBJ palette budget exceeded: {palettes}")
        return palettes


def install(tree, living):
    if set(content.CAMPAIGN) != {row[0] for row in EVENTS} or set(content.GIFTS) != {row[0] for row in GIFTS}:
        raise ValueError("Sinnoh dialogue and progression table differ")
    paths = [tree / f"data/scripts/horizon_sinnoh_{name}.inc" for name in ("gyms", "campaign", "gifts")]
    retired = retired_counts(path.read_text() for path in paths)
    story = Story(tree)
    gyms = install_gyms(tree)
    story.campaign()
    story.gifts()
    if remaining := retired_counts(path.read_text() for path in paths):
        raise ValueError(f"Retired Sinnoh story dialogue remains staged: {remaining}")
    append(tree / "data/specials.inc", "#ifdef HORIZON_M5_WORLD\n"
           "\tdef_special HorizonSinnoh_HasLocalBadge\n"
           "\tdef_special HorizonSinnoh_StageActor\n"
           "\tdef_special HorizonSinnoh_ClearStagedActors\n"
           "\tdef_special HorizonSinnoh_SyncSpearLegendaries\n#endif")
    widths = audit_existing_lines(tree, story.directories, story.dialogue, living["gift_name_width"])
    living["legacy_widths"] = widths
    living["max_line_px"] = max(living["max_line_px"], *widths.values())
    return dict(events=[row[0] for row in EVENTS], gifts=[row[0] for row in GIFTS], league=list(LEAGUE),
                gyms=gyms, retired=dict(retired), text_labels=sorted(story.dialogue.texts),
                max_line_px=living["max_line_px"], scene_obj_palettes=story.palette_budget())


VALOR_ADVICE = (
    (198, "GateRowan"), (197, "GateSpring"), (200, "GateGiratina"), (195, "GateCynthia"),
    (194, "GateCyrus"), (175, "ValorRift"), (159, "GateSummit"), (157, "GateTrio"),
    (156, "GateControl"), (151, "GateGalactic"), (150, "GateDepot"), (149, "ValorAcuity"),
    (148, "ValorVerity"), (147, "ValorCavern"), (145, "ValorLibrary"), (143, "ValorCelestic"),
    (141, "GateCharm"), (140, "ValorCynthia"), (139, "ValorChase"), (138, "ValorMarsh"),
    (137, "ValorVeilstone"), (136, "GateBike"), (135, "GateCheryl"), (132, "GateMars"),
)
VALOR_TEXT = {
    "ValorRift": "Follow Cynthia through the rift at Spear Pillar. Help the lake trio in the Distortion World.",
    "ValorAcuity": "Check on Barry at Lake Acuity, west of Snowpoint City.",
    "ValorVerity": "Team Galactic is at Lake Verity. Help the professor and his assistant there.",
    "ValorCavern": "Team Galactic drained Lake Valor. Search the cavern in the lake bed.",
    "ValorLibrary": "Meet the research team on the third floor of Canalave Library.",
    "ValorCelestic": "Investigate the ruins in Celestic Town. Take the Old Charm to the elder.",
    "ValorCynthia": "Look for Cynthia here at Valor Lakefront. She can help the Psyduck on Route 210.",
    "ValorChase": "Catch the Galactic grunt on Route 213 before he gets away!",
    "ValorMarsh": "Check the entrance to the Great Marsh in Pastoria City for Team Galactic.",
    "ValorVeilstone": "Help the professor's assistant outside the Galactic warehouse in Veilstone.",
}


GATE_NOTICES = {
    **{"Next" + name: f"SINNOH LEAGUE\nBeat {name} to use the next lift." for name in LEAGUE},
    "Refusal": "VICTORY ROAD\nAll 8 Sinnoh Badges required.",
    "LeagueRun": "SINNOH LEAGUE\nBeat Barry and register at the lobby desk. Win each Elite Four match in order to use the next lift.",
    "Hall": "HALL OF FAME\nDefeat Champion Cynthia to enter.",
    "Jubilife": "Team Galactic blocks Route 204.\nReturn to Jubilife City.\nHelp Professor Rowan and his assistant drive them away.",
    "Works": "VALLEY WINDWORKS LOCKED\nYou need the Works Key.\nTeam Galactic has it. Look in Floaroma Meadow.",
    "Mars": "Rescue the scientist from Mars\ninside Valley Windworks.",
    "Cheryl": "Cheryl is waiting near the south entrance of Eterna Forest. Walk with her to the north exit.",
    "Surf": "You need Surf and the Fen Badge to cross Route 218.",
    "Strength": "You need Strength and the Mine Badge to move the boulders below.",
    "Champion": "Only the Sinnoh Champion may pass. Defeat Cynthia at the Pokémon League first.",
    "Bike": "CYCLING ROAD\nThe bike shop owner must reopen the road. Rescue him from Jupiter atop Eterna's Galactic building.",
    "Charm": "Help the Psyduck on Route 210, then collect the Old Charm from Cynthia for the elder in Celestic Town.",
    "Depot": "The basement needs a Depot Key. Meet Looker in the Galactic warehouse in Veilstone after Lake Acuity.",
    "Galactic": "A Galactic Key fits this lock. Search B2F beneath the Veilstone warehouse.",
    "Control": "The control room is sealed. Attend the assembly, then face Cyrus on the fourth floor of Galactic HQ.",
    "Trio": "The trail to Spear Pillar is blocked. Defeat Saturn and release the lake trio in the Galactic HQ control room.",
    "Summit": "The rift is sealed. Join Barry\non Spear Pillar.\nDefeat the Galactic grunts, then face Mars and Jupiter.",
    "Boulders": "Use Strength on all three boulders.\nThe lake Pokémon mark the pits.",
    "Cyrus": "Cyrus is still in the Distortion World. Defeat him on B7F to reach Giratina.",
    "Cynthia": "Speak with Cynthia on B7F before you enter Giratina's chamber.",
    "Giratina": "Face Giratina to open the way back to Sendoff Spring.",
    "Spring": "Talk to Cynthia at Sendoff Spring before taking Spring Path.",
    "Rowan": "Report to Rowan in Sandgem Town\nto open the road to Sunyshore.",
}


LEAGUE_DIALOGUE = {
    "Aaron": (
        "AARON: A trainer from across the sea! Watch closely. A Bug team can change the pace "
        "of a battle before you've even noticed its wings.",
        "AARON: You saw how the whole colony moved. I couldn't catch you looking at just one of us.",
        "AARON: Tell the trainers back home how hard these little partners fought. Take the lift to Bertha. "
        "She can make solid ground feel a lot less solid.",
        "AARON: Check in with the League attendant first. I open the challenge once your eight Sinnoh badges "
        "and the duel with Barry are on record.",
        "AARON: My match is in the books. Bertha is waiting past the next lift.",
    ),
    "Bertha": (
        "BERTHA: Sit with your feet flat on the floor for a moment. That steady feeling is what I teach my team. "
        "Now let's see how you do when the ground starts moving.",
        "BERTHA: Your footing held. A long journey has taught you when to plant your feet.",
        "BERTHA: You left yourself room to adapt, even under pressure. Hold on to that patience. "
        "Flint will try to make you spend it all at once.",
        "BERTHA: This room comes after Aaron. Beat his team in the current League challenge, then take his lift here.",
        "BERTHA: You have my win on record. Flint and his partners are just up the lift.",
    ),
    "Flint": (
        "FLINT: Word from Sunyshore is that Volkner's looking forward to battles again. I've been waiting "
        "to meet the traveler who did that. Let's see how hot a streak you've brought up here!",
        "FLINT: There it is! That's the spark Volkner was telling me about!",
        "FLINT: I came into that one at full heat and you're still standing. Lucian is next. Watch the quiet "
        "ones. They can burn through a plan without raising their voices.",
        "FLINT: Bertha has the match before mine. Her lift opens after you beat her on this League run.",
        "FLINT: That fight still has my ears ringing. Lucian's lift is ready when you are.",
    ),
    "Lucian": (
        "LUCIAN: I was marking a passage about foresight. A trainer who crosses regions has seen more "
        "than one way to win. Show me which of those lessons you'll use on a Psychic team.",
        "LUCIAN: I read the opening. The last move belonged entirely to you.",
        "LUCIAN: That's the fourth victory in this challenge. I'll keep your page marked. Go see Cynthia. "
        "She has been expecting this chapter for some time.",
        "LUCIAN: You'll need a victory over Flint in this run. His lift leads to my room as soon as the match is recorded.",
        "LUCIAN: You've finished the Elite Four. Cynthia is through the next lift.",
    ),
    "Cynthia": (
        "CYNTHIA: I first knew you as a trainer passing through Sinnoh. By the time we stood at Spear Pillar, "
        "I knew I could trust you to take the next step beside me. Here, we both get to see where your journey has led.",
        "CYNTHIA: Your team answered you to the very last move. I couldn't have asked for a finer challenge.",
        "CYNTHIA: The title of Sinnoh Champion is yours. I want the Hall to remember each of the partners "
        "who brought you here. Come with me beyond the next doors.",
        "CYNTHIA: Finish the four matches in this challenge first. The lift from Lucian's room leads here when you're ready.",
        "CYNTHIA: The match is settled. Bring your partners through the hall so we can record what you did together.",
    ),
}
CYNTHIA_TITLES = {
    "Regional": "CYNTHIA: Welcome, Regional Champion. You already know how a region leaves its mark on a team. "
                "I'm curious what you and your partners will carry away from Sinnoh.",
    "World": "CYNTHIA: World Champion. Last time I heard that title, a whole stadium was cheering you. "
             "Here I can hear the footsteps of your team. I remember how steady they were at the summit.",
}
LEAGUE_ENTRY = ("ATTENDANT: Eight Sinnoh badges and a victory over Barry. Everything is in order. "
                "The lifts will open in turn as you win. Aaron has the first room. Good luck, contender.")
LEAGUE_LOCKED = ("ATTENDANT: Bring all eight Sinnoh badges and finish your match with Barry here at the League. "
                 "I'll open Aaron's lift once both are on record.")
LEAGUE_BADGES = "ATTENDANT: Barry's match is on record. Bring all eight Sinnoh badges and I can start your League challenge."
HALL = ("CYNTHIA: Welcome to the Sinnoh Hall of Fame, Champion. Take a moment to look at your partners. "
        "The League will record this team, just as it stood with you today. Wherever you travel next, "
        "there will always be a place for this journey here.")
HALL_LOCKED = "CYNTHIA: This record is for a completed Sinnoh League challenge. Finish your current match with me first."
