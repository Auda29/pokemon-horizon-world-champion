#!/usr/bin/env python3
"""Exercise the M5 Stadium, regional services and cold FLASH1M Continue."""

import argparse
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import zlib

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFont
except ModuleNotFoundError:
    Image = ImageChops = ImageDraw = ImageFont = None

from ds_to_gba import world_championship_m5 as stadium
from gba_build import digest
from gba_m2a_verify import SETFLAG, SETVAR
from gba_m2b_verify import ELDER_LI, FALKNER, SECURE_OFFSET, SILVER, unpack_mon
from gba_m3_verify import (
    A, ARRIVALS, B, DOWN, HOENN, JOHTO, KANTO, LEFT, PROFESSORS, REGIONS, RIGHT, SINNOH, START, UP, region_offset,
)
from gba_m4_hoenn_verify import MGBA, ROM_NAME, require
from gba_m4_johto_verify import GUEST_HOUSES as _M4_GUEST_HOUSES, INDIGO_CENTER
from gba_save_restart_test import FLASH_BYTES, HZSV_BYTES, HZSV_OFFSET, Game, elf_symbols, flash_hzsv, validate_hzsv

if Image is not None:
    from gba_m4_kanto_verify import DIRECTIONS, capture, frame_buffer, fresh_process, symbols
    from gba_m4_sinnoh_battery import archive_flash, native_save, sector_sizes
    from gba_m4_sinnoh_campaign_verify import train
    from gba_m4_sinnoh_gyms_verify import interact as gym_interact, walk as gym_walk
    from gba_m4_sinnoh_verify import STEP, SinnohRuntimeGame, floor_path
else:
    SinnohRuntimeGame = Game

# M5.5g HnS Johto & M5.5h Morti Sinnoh coordinate overrides (never mutate frozen M3/M4 verifier modules).
_M4_ELM_SPOT = PROFESSORS[JOHTO]
PROFESSORS = (("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 4, UP), PROFESSORS[KANTO])
GUEST_HOUSES = _M4_GUEST_HOUSES | {
    KANTO: ("MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F", 8, 3, DOWN),
    JOHTO: ("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F", 2, 3, UP),
    SINNOH: ("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F", 2, 4, UP),
}
JOHTO_PIER = ("MAP_JOHTO_OLIVINE_HARBOR", 18, 6, UP)
INDIGO_RESPAWN = (19, 12)

LOBBY, QUARTER, SEMI, FINAL, GRAND, HALL, PLAZA = stadium.MAP_IDS
STATE, SEED, RETURN = 0x40FA, 0x40FB, 0x40FC
GFX_VAR = 0x401F
FOLLOWER = 0xFE
SPEAR_PILLAR = "MAP_SINNOH_SPEAR_PILLAR"
PYRAMID_FLOOR = "MAP_BATTLE_FRONTIER_BATTLE_PYRAMID_FLOOR"
# Linked M5 SaveBlock1 offset and size of each ObjectEventTemplate.
OBJECT_TEMPLATES_OFFSET, OBJECT_TEMPLATE_SIZE = 0xC3C, 24
EXP_SHARE, KEY_ITEMS, EXP_SHARE_OFFSET = 461, 4, 400
ROWAN_LAB = ("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5, UP)
BIRCH_LAB = ("MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB", 6, 5, UP)
PORTS = (
    "MAP_JOHTO_OLIVINE_HARBOR", "MAP_SSANNE_EXTERIOR",
    "MAP_SLATEPORT_CITY_HARBOR", "MAP_SINNOH_CANALAVE_HARBOR",
)
REGIONAL_CENTERS = (
    ("MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F", INDIGO_RESPAWN),
    ("MAP_VERMILION_CITY_POKEMON_CENTER_1F", (7, 4)),
    ("MAP_SLATEPORT_CITY_POKEMON_CENTER_1F", (7, 4)),
    ("MAP_SINNOH_CANALAVE_CITY_POKECENTER_1F", (7, 4)),
)
PINNED_ROMS = {
    "m2a": "57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e",
    "m2b": "b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc",
    "m3": "d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98",
    "m4": "d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1",
}
CONTENDERS = {
    "Steven": (2927, "STEVEN", (80, 80, 81, 81, 82, 82)),
    "Blue": (2928, "BLUE", (80, 80, 81, 81, 82, 82)),
    "Lance": (2929, "LANCE", (83, 83, 84, 84, 85, 85)),
    "Wallace": (2930, "WALLACE", (83, 83, 84, 84, 85, 85)),
    "Cynthia": (2931, "HORIZON_CYNTHIA", (86, 86, 87, 87, 87, 88)),
    "Red": (2932, "RED", (88, 88, 89, 89, 89, 90)),
}
CANONICAL = ("Steven", "Lance", "Cynthia", "Red")
CHALLENGER = ("Blue", "Wallace", "Cynthia", "Red")
REWARDS = ((1, 4), (0, 54))  # Ball pocket / MASTER BALL and item pocket / SACRED ASH.
HOENN_GYMS = (
    ("Roxanne", "MAP_RUSTBORO_CITY_GYM", 5, 2),
    ("Brawly", "MAP_DEWFORD_TOWN_GYM", 4, 3),
    ("Wattson", "MAP_MAUVILLE_CITY_GYM", 5, 2),
    ("Flannery", "MAP_LAVARIDGE_TOWN_GYM_1F", 13, 9),
    ("Norman", "MAP_PETALBURG_CITY_GYM", 4, 2),
    ("Winona", "MAP_FORTREE_CITY_GYM", 15, 2),
    ("Tate & Liza", "MAP_MOSSDEEP_CITY_GYM", 23, 7),
    ("Juan", "MAP_SOOTOPOLIS_CITY_GYM_1F", 8, 2),
)
HOENN_ELITE = ("Sidney", "Phoebe", "Glacia", "Drake")
REGIONAL_CHAMPION_INTROS = {
    "Cynthia": ("HorizonSinnoh_LeagueCynthiaIntroText", "HorizonSinnoh_LeagueCynthiaRegionalChampionText",
                "HorizonSinnoh_LeagueCynthiaWorldChampionText"),
    "Lance": ("HorizonM4_Text_Lance", "HorizonM4_Text_LanceRegionalChampion", "HorizonM4_Text_LanceWorldChampion"),
    "Wallace": ("EverGrandeCity_ChampionsRoom_Text_IntroSpeech", "EverGrandeCity_ChampionsRoom_Text_RegionalChampion",
                "EverGrandeCity_ChampionsRoom_Text_WorldChampion"),
}
OVERWORLD_CAPTURES = (
    ("Kanto · Professor Oak", "MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB", "PROF_OAK"),
    ("Kanto · Brock", "MAP_PEWTER_CITY_GYM", "BROCK"),
    ("Kanto · Janine", "MAP_FUCHSIA_CITY_GYM", "HORIZON_JANINE"),
    ("Johto · Professor Elm", "MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", "HORIZON_ELM"),
    ("Johto · Falkner", "MAP_JOHTO_VIOLET_CITY_GYM", "HORIZON_FALKNER"),
    ("Johto · Silver", "MAP_JOHTO_BURNED_TOWER_1F", "HORIZON_SILVER"),
    ("Johto · Clair", "MAP_JOHTO_BLACKTHORN_CITY_GYM", "HORIZON_CLAIR"),
    ("Indigo Plateau · Will", "MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM", "HORIZON_WILL"),
    ("Indigo Plateau · Karen", "MAP_JOHTO_INDIGO_PLATEAU_KAREN_ROOM", "HORIZON_KAREN"),
    ("Johto · Archer", "MAP_JOHTO_RADIO_TOWER_OBSERVATION_DECK", "HORIZON_ARCHER"),
    ("Sinnoh · Professor Rowan", ROWAN_LAB[0], "HORIZON_ROWAN"),
    ("Sinnoh · Barry", "MAP_SINNOH_ROUTE_203", "HORIZON_BARRY"),
    ("Sinnoh · Roark", "MAP_SINNOH_OREBURGH_CITY_GYM", "HORIZON_ROARK"),
    ("Sinnoh · Volkner", "MAP_SINNOH_SUNYSHORE_CITY_GYM_ROOM_3", "HORIZON_VOLKNER"),
    ("Sinnoh · Cyrus", "MAP_SINNOH_GALACTIC_HQ_4F", "HORIZON_CYRUS"),
    ("Galactic Warehouse · Looker", "MAP_SINNOH_VEILSTONE_CITY_GALACTIC_WAREHOUSE", "HORIZON_LOOKER"),
    ("Galactic HQ · Looker", "MAP_SINNOH_GALACTIC_HQ_HALL", "HORIZON_LOOKER"),
    ("Spear Pillar · Mars and Jupiter", SPEAR_PILLAR, "HORIZON_MARS"),
    ("Iron Island · Riley", "MAP_SINNOH_IRON_ISLAND", "HORIZON_RILEY"),
)
CAREER_SYMBOLS = {
    *(map_id for _, map_id, _, _ in HOENN_GYMS),
    *(f"MAP_EVER_GRANDE_CITY_{name.upper()}S_ROOM" for name in HOENN_ELITE),
    "MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE", "MAP_JOHTO_SPROUT_TOWER_3F",
    "MAP_JOHTO_VIOLET_CITY_GYM",
    "MAP_JOHTO_CIANWOOD_CITY_GYM", "MAP_JOHTO_VICTORY_ROAD_GATEHOUSE",
    "MAP_JOHTO_AZALEA_TOWN_GYM", "MAP_JOHTO_ECRUTEAK_CITY_GYM",
    "MAP_JOHTO_MAHOGANY_TOWN_GYM", "MAP_JOHTO_BLACKTHORN_CITY_GYM",
    "MAP_JOHTO_CHERRYGROVE_CITY_MART", "MAP_JOHTO_ROUTE44",
    "MAP_JOHTO_ICE_PATH_1F", "MAP_JOHTO_ICE_PATH_B1F",
    "MAP_JOHTO_ICE_PATH_B2F", "MAP_JOHTO_ICE_PATH_B3F",
    "MAP_JOHTO_BLACKTHORN_CITY", "MAP_JOHTO_VICTORY_ROAD_2F",
    "MAP_JOHTO_VICTORY_ROAD_3F", "MAP_JOHTO_INDIGO_PLATEAU",
    "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F",
    "MAP_EVER_GRANDE_CITY_HALL1", "MAP_EVER_GRANDE_CITY_HALL2",
    "MAP_EVER_GRANDE_CITY_HALL3", "MAP_EVER_GRANDE_CITY_HALL5",
    "SPECIAL_HorizonM5_SpecialQualificationNumbers", "HorizonWorld_BoardText",
    "gFieldCamera", "sFieldCameraOffset", "gTotalCameraPixelOffsetX", "gTotalCameraPixelOffsetY",
    "sSecondaryTilesetAnimCallback",
}
EXTRA = set("""
    SCR_OP_SETTRAINERFLAG gTrainerBattleParameter gStringVar1 gStringVar2 gStringVar3 gBattle_BG0_Y gHoFSaveBuffer gSprites
    gDisplayedStringBattle gBattlerSpriteIds SpriteCallbackDummy gTrainers gBattlePartners
    TRAINER_PIC_HORIZON_CYNTHIA gTrainerPicInfo
    gTrainerFrontPic_HorizonCynthia gTrainerPalette_HorizonCynthia
    gTrainerBackPic_HorizonBarry gTrainerBackPicPalette_HorizonBarry sBackAnims_Kanto
    gPartnerTrainerId gBattleTypeFlags
    gObjectEventPic_HorizonCynthia gObjectEventPal_HorizonCynthia sPicTable_HorizonCynthia
    sSaveSlotLayout sStartMenuCursorPos gBattleOutcome gPlayerAvatar
    Task_HandleYesNoInput Task_HandleScrollingMultichoiceInput Task_BuyMenu Task_ShopMenu
    Task_BuyHowManyDialogueHandleInput
    Task_PCMainMenu Task_PokeStorageMain Task_MoveRelearner_HandleInput CB2_DoHallOfFameScreen
    Task_Hof_DisplayPlayer HorizonWorld_QualificationNumbersText HorizonWorld_SealGreeting
    HorizonWorld_QualificationStatusText HorizonWorld_MartStock
    HorizonWorld_RoundFinishedText HorizonWorld_RewardFullText
    HorizonWorld_PlazaInscription HorizonWorld_PlazaChampionInscription
    HorizonWorld_PlazaSpectatorChampionText
    CB2_TrainerCard Task_DoCardFlipTask Task_BagMenu_HandleInput
    HorizonM3_Text_GuestRest HorizonM4_Text_GuestUseHarbor
    HorizonM5_Text_GuestChampion HorizonM5_Text_GuestWorldChampion
    HorizonM5_Text_ProfessorChampion HorizonM5_Text_ProfessorWorldChampion
    HorizonM2b_Text_ElmViolet HorizonKanto_Text_OakRevisit
    LittlerootTown_ProfessorBirchsLab_Text_CountlessPokemonAwait HorizonM3_Text_RowanWaiting
    MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB
    MAP_JOHTO_MT_SILVER_SUMMIT MAP_KANTO_ROUTE28_LINK MAP_ANCIENT_TOMB MAP_DESERT_RUINS MAP_SINNOH_CANALAVE_HARBOR MAP_SINNOH_ROUTE_216
    gFontNormalLatinGlyphWidths gFontNormalLatinGlyphs
    EventScript_UseRockClimb
    PetalburgCity_Gym_Text_WallyThankYouAndNormanGivesPokeBall
    PetalburgCity_Gym_Text_BerkePostBadge
    SCR_OP_GOTO SCR_OP_LOCKALL SCR_OP_MESSAGE SCR_OP_WAITMESSAGE
    SCR_OP_WAITBUTTONPRESS SCR_OP_RELEASEALL SCR_OP_SPECIAL SPECIAL_DrawWholeMapView
""".split()) | {"OBJ_EVENT_GFX_" + data[1] for data in CONTENDERS.values()} | {
    f"HorizonWorld_{script}Text" for _, _, _, script in stadium.PLAZA_ACTORS[1:]
} | {
    f"HorizonWorld_{name.upper()}{kind}" for name in CONTENDERS for kind in ("Intro", "DefenseIntro")
} | {label for labels in REGIONAL_CHAMPION_INTROS.values() for label in labels}
EXTRA |= {"TRAINER_PIC_" + pic.upper().replace(" ", "_") for pic in stadium.REGIONAL_PORTRAITS.values()}
EXTRA |= {f"gTrainer{kind}_Horizon" + "".join(word.title() for word in slug.split("_"))
          for slug in (*stadium.HEARTGOLD_PORTRAITS, *stadium.PLATINUM_PORTRAITS)
          for kind in ("FrontPic", "Palette")}



def release(bundle, profile):
    receipt = json.loads((bundle / "receipt.json").read_text())
    require(receipt["profile"] == profile, f"Expected a published {profile} bundle at {bundle}")
    rom = bundle / ROM_NAME
    for path in (rom, rom.with_suffix(".elf")):
        require(digest(path) == receipt["sha256"][path.name], f"Receipt mismatch for {path.name}")
    return rom, receipt


def encoded(value):
    """Pinned Emerald glyphs for decimal numbers and the two status labels."""
    return bytes(0xA1 + int(c) if c.isdigit() else 0xD5 + ord(c) - ord("a") for c in value)


def dialogue_bytes(text):
    glyphs = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", range(0xBB, 0xEF), strict=True))
    glyphs.update({" ": 0, "ß": 0x15, "é": 0x1B, "!": 0xAB, "?": 0xAC, ".": 0xAD,
                   "-": 0xAE, "…": 0xB0, "'": 0xB4, ",": 0xB8, ":": 0xF0,
                   "Ä": 0xF1, "Ö": 0xF2, "Ü": 0xF3, "ä": 0xF4, "ö": 0xF5, "ü": 0xF6,
                   "\n": 0xFE, "\r": 0xFB})
    return bytes(glyphs[char] for char in text)


def assert_dialogue_width(game, text):
    widths = game.gba.read(game.symbols["gFontNormalLatinGlyphWidths"], 256)
    lines = dialogue_lines(text)
    pixels = [sum(widths[char] for char in line) for line in lines]
    require(pixels and max(pixels) <= 208, f"Dialogue exceeds 208 pixels: {pixels} ({text!r})")
    return pixels


def dialogue_lines(text):
    return text.split(b"\xff", 1)[0].replace(b"\xfa", b"\xfe").replace(b"\xfb", b"\xfe").split(b"\xfe")


def assert_hall_caption(game, frame, *, world):
    widths = game.gba.read(game.symbols["gFontNormalLatinGlyphWidths"], 256)
    glyphs = game.symbols["gFontNormalLatinGlyphs"]
    if getattr(game, "lang", "en") == "de":
        title = "WELTMEISTER!" if world else "LIGA-CHAMP!"
        rows = ((title, 121), ("HERZLICHEN GLÜCKWUNSCH!", 137))
    else:
        title = "WORLD CHAMPION!" if world else "LEAGUE CHAMPION!"
        rows = ((title, 121), ("CONGRATULATIONS!", 137))
    for text, y in rows:
        # Match the displayed foreground ink against the cartridge's linked
        # FONT_NORMAL glyphs. The white window and light-gray shadow are excluded.
        actual = frame.crop((12, y, 160, y + 15)).convert("L").point(
            lambda color: 255 if color < 140 else 0).convert("1")
        expected = Image.new("1", actual.size)
        origin = 4
        for glyph in dialogue_bytes(text):
            tile = game.gba.read(glyphs + 64 * glyph, 64)
            for gy in range(15):
                for gx in range(widths[glyph]):
                    offset = ((gy // 8) * 2 + gx // 8) * 16 + (gy % 8) * 2
                    row, = struct.unpack_from("<H", tile, offset)
                    color = (row >> (14 - 4 * (gx % 8 // 2) - 2 * (gx % 2))) & 3
                    if color == 1:
                        expected.putpixel((origin + gx, gy), 255)
            origin += widths[glyph]
        require(actual.tobytes() == expected.tobytes(), f"Native Hall did not render {text}")


def assert_battle_intro(game, expected):
    def message():
        return game.gba.read(game.symbols["gDisplayedStringBattle"], 160).split(b"\xff", 1)[0]

    def normalized():
        return b" ".join(line.replace(b"\x39", b" ") for line in dialogue_lines(message()) if line)

    expected = dialogue_bytes(expected).replace(b"\x00", b" ")
    # Normalize encoded regular and nonbreaking spaces as well as native wraps.
    game.wait(lambda: normalized().replace(b"\x00", b" ") == expected,
              "native battle challenge text", 4800)
    text = message()
    require(len([line for line in dialogue_lines(text) if line]) <= 2,
            f"Native challenge needs more than two rows: {text!r}")
    game.gba.step(430)
    return assert_dialogue_width(game, text)


def morti_gym_walk(game, target, *, pads=(), landing=None):
    """Plan against the live map grid using the map's real dimensions, then press direction keys."""
    from collections import deque

    target = tuple(target)
    current = (game.location()[0] << 8) | game.location()[1]
    map_key = next(k for k, v in game.symbols.items() if k.startswith("MAP_") and v == current)
    portals = {(w["x"], w["y"]) for w, _ in game.compiled_warps(map_key)}
    portals.update(pads)
    layout = game.read("gMapHeader")
    width, height = struct.unpack("<II", game.gba.read(layout, 8))
    directions = ((1, 0, RIGHT), (-1, 0, LEFT), (0, 1, DOWN), (0, -1, UP))
    for _ in range(200):
        start = game.tile()
        if start == target:
            return
        occupied = ({game.object_tile(i) for i in range(1, 16)} | portals) - {None, target, start}
        queue = deque([start])
        paths = {start: []}
        while queue and target not in paths:
            x, y = queue.popleft()
            e0 = game.map_entry((x, y)) >> 12
            for dx, dy, key in directions:
                p = (x + dx, y + dy)
                if p in paths or p in occupied or not (0 <= p[0] < width and 0 <= p[1] < height):
                    continue
                entry = game.map_entry(p)
                if entry & 0xC00:
                    continue
                if p != target and (game.attribute(p) & 0xFF) in (0x20, 0x54, 0x55, 0x56, 0x57):
                    continue
                e1 = entry >> 12
                if e0 not in (0, 15) and e1 not in (0, 15) and e0 != e1:
                    continue
                paths[p] = paths[(x, y)] + [key]
                queue.append(p)
        require(target in paths, f"No live Morti gym floor route {start} -> {target} on {map_key}")
        key = paths[target][0]
        if pads:
            # Lift landings can change the facing between steps.
            from gba_m165_verify import step
            if landing and len(paths[target]) == 1:
                step(game, key, landing)
                return
            step(game, key)
        else:
            game.face_for_step(key)
            game.gba.press(key, 8)
            game.gba.step(28)
        require(game.tile() != start, f"Physical step toward {target} stopped at {start} on {map_key}")
    raise ValueError(f"Morti gym walk did not reach {target} on {map_key}")


def approach_gym_trainer(game, actor, tid):
    if tid == 1969:
        # The east corridor enters this trainer's sight before the
        # southern approach. Let the native sight script start the fight.
        morti_gym_walk(game, (10, 15))
        return 0
    morti_gym_walk(game, (actor["x"], actor["y"] + 1))
    game.face_for_step(UP)
    return A


def enter_canalave_gym(game, conversion):
    game.warp("MAP_SINNOH_CANALAVE_CITY_GYM", 17, 21)
    if "m165" in conversion["m5_world"]:
        from ds_to_gba.dungeons_m165 import LIFTS
        pads = {p for pair in LIFTS for p in pair}
        for source, landing in LIFTS:
            morti_gym_walk(game, source, pads=pads, landing=landing)
        morti_gym_walk(game, (2, 3), pads=pads)


def morti_gym_interact(game, point, facing=UP):
    morti_gym_walk(game, point)
    game.face_for_step(facing)
    game.gba.press(A)
    game.wait(game.field_control, "Morti Gym interaction", 1800, A)
    game.gba.step(16)


def morti_sinnoh_actor(entry, conversion):
    abms = conversion["m5_world"]["sinnoh_polish"]["actors_by_map_script"]
    row = abms.get(f"{entry['map']}:{entry['script']}")
    if row is None:
        return entry
    return entry | {"x": row["x"], "y": row["y"], "local_id": row["local_id"]}


TARGETS = (5, 9, 13, 17, 21, 25, 29, 33, 37, 38, 39, 40, 42, 43, 44, 45, 47,
           48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 62, 63, 64, 66)


def target_level(badges, count):
    return 78 if count == 3 else TARGETS[badges] + 4 * count


class WorldGame(SinnohRuntimeGame):
    piers = (JOHTO_PIER, *getattr(SinnohRuntimeGame, "piers", ())[1:])

    def __init__(self, gba, symbols):
        super().__init__(gba, symbols)
        # M8 drivers load different subsets of the ELF. Read the actual
        # sailor position so the same driver can still write legacy saves.
        if "gMapGroups" in symbols and "MAP_SSANNE_EXTERIOR" in symbols:
            group, number = divmod(symbols["MAP_SSANNE_EXTERIOR"], 256)
            table = self.read("gMapGroups", offset=4 * group)
            header = gba.read32(gba.core, table + 4 * number)
            events = gba.read32(gba.core, header + 4)
            sailor = gba.read32(gba.core, events + 4)
            if struct.unpack("<hh", gba.read(sailor + 4, 4)) == (31, 9):
                self.piers = (JOHTO_PIER, ("MAP_SSANNE_EXTERIOR", 32, 9, LEFT), *self.piers[2:])

    def starter_menu(self, region, row, opened=None):
        from ds_to_gba.opening_m8_m5 import ELM_TABLE, OAK_TABLE

        self.gba.press(A)
        menu = "Task_HandleMultichoiceInput"
        self.wait(lambda: self.task(menu) is not None or self.field_control(), "professor introduction", 4800, A)
        if self.task(menu) is not None and any(
                self.gba.read(self.symbols["gStringVar4"], len(prefix)) == prefix
                for prefix in (dialogue_bytes("Short introduction?"), dialogue_bytes("Kurzfassung?"))):
            self.gba.step(24)
            self.gba.press(A)  # Default NO keeps the complete home ceremony.
            self.settle("full professor introduction", 4800)
        if self.task(menu) is not None:
            # Historical cartridges still use the professor's menu.
            self.gba.step(24)
            if opened:
                opened()
            for _ in range(row):
                self.gba.press(DOWN)
        else:
            require(not self.flag(region, 227), "Professor committed a choice before the table")
            self.gba.step(24)
            _, x = (ELM_TABLE if region == JOHTO else OAK_TABLE)[row]
            self.face_actor(x, 4)
            self.gba.press(A)
            self.wait(lambda: self.task("Task_HandleYesNoInput") is not None, "table confirmation", 900)
            self.gba.step(20)
            if opened:
                opened()
        self.gba.press(A)
        # M5's opening can include the full starter ceremony and Silver scene.
        self.settle(f"{REGIONS[region]} starter handoff", frames=4800)
        require(self.flag(region, 227), f"{REGIONS[region]} did not deliver its starter")

    def return_from_twinleaf(self, home):
        self.at(GUEST_HOUSES[SINNOH])
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleYesNoInput") is not None, "Twinleaf emergency return offer", 1200, A)
        self.gba.step(12)
        self.gba.press(A)
        home_towns = ("MAP_JOHTO_NEW_BARK_TOWN", "MAP_PALLET_TOWN")
        target = self.piers[home][0] if self.discovered(home) else home_towns[home]
        self.wait(lambda: self.field_control() and self.map_is(target), "Twinleaf emergency return", 1800, A)

    def watch_report(self, from_left=False, report_opened=None, barry_opened=None):
        # Watch the Morti room's TV from (4, 2). Barry arrives from the stairs to the east.
        self.at((ARRIVALS[SINNOH], 4, 2, UP))
        require(self.guest_barry_tile() is None, "Barry was already in the guest room")
        self.gba.press(A)
        self.wait(lambda: self.message_is("HorizonM3_Text_Report"), "Twinleaf TV report", 900)
        if report_opened is not None:
            report_opened()
        self.wait(lambda: self.message_is("HorizonM3_Text_BarryVisit"), "Barry enters after the report", 1800, A)
        actual = self.guest_barry_tile()
        require(self.map_is(ARRIVALS[SINNOH]) and actual == (5, 2),
                f"Barry reached {actual} instead of (5, 2) in the Morti guest room")
        if barry_opened is not None:
            barry_opened()
        self.wait(self.field_control, "Barry leaves the guest room", 1200, A)
        require(self.guest_barry_tile() is None, "Barry remained in the guest room")
        require(all(self.flag(SINNOH, flag) for flag in (226, 233, 234)), "The TV and Barry intro flags were not set")

    def visit_sinnoh(self, from_left=False):
        rival = ("MAP_SINNOH_TWINLEAF_TOWN_RIVAL_HOUSE_1F", 5, 5, UP)
        self.at(rival)
        self.talk("HorizonM3_Text_BarryNeedsTV")
        self.watch_report(from_left=from_left)
        self.at((ARRIVALS[SINNOH], 4, 2, UP))
        self.talk("HorizonM3_Text_Report", forbidden="HorizonM3_Text_BarryVisit")
        require(self.guest_barry_tile() is None, "Rewatching the TV brought Barry back")
        self.at(rival)
        self.talk("HorizonM3_Text_BarryVisit")
        self.at(("MAP_SINNOH_LAKE_VERITY", 38, 37, UP))
        self.choose(2, "Lake Verity starter menu")
        self.yes("confirm Piplup")
        self.wait(lambda: self.callback("CB2_InitBattle"), "Barry's production battle", 1700, A)
        self.wait(self.field_control, "Barry battle finish", 7000, A)
        require(self.flag(SINNOH, 235), "Barry's battle did not complete")
        barry_id = 864
        trainer_byte = 512 + SINNOH * 128 + barry_id // 8
        require(self.record()[trainer_byte] & (1 << (barry_id % 8)), "Barry's Sinnoh trainer bit was not saved")
        self.at(ROWAN_LAB)
        self.talk("HorizonM3_Text_RowanDone")
        require(self.flag(SINNOH, 228), "Rowan did not complete the Sinnoh prologue")

    @property
    def map_id(self):
        group, number = self.location()[:2]
        return group * 256 + number

    def at(self, spot, setup=b""):
        if spot == _M4_ELM_SPOT:
            spot = PROFESSORS[JOHTO]
        return super().at(spot, setup)

    def attribute(self, point):
        block = self.rom_map_entry(point)
        layout = self.read("gMapHeader")
        is_frlg = bool(self.gba.read8(self.gba.core, layout + 24))
        limit = 640 if is_frlg else 512
        mt = block & 0x3FF
        tileset = self.gba.read32(self.gba.core, layout + (16 if mt < limit else 20))
        attributes = self.gba.read32(self.gba.core, tileset + 16)
        idx = mt if mt < limit else mt - limit
        if is_frlg:
            return self.gba.read32(self.gba.core, attributes + 4 * idx)
        return self.gba.read16(self.gba.core, attributes + 2 * idx)

    def campaign_actor(self, entry):
        name, x, y = entry["map"], entry["x"], entry["y"]
        layout_ptr = None
        is_frlg = False
        # Try direct orthogonal adjacency first, then distance-2 across MB_COUNTER (0x80).
        for dist in (1, 2):
            for dx, dy, facing in ((0, 1, UP), (0, -1, DOWN), (1, 0, LEFT), (-1, 0, RIGHT)):
                sx, sy = x + dx * dist, y + dy * dist
                self.warp(name, sx, sy)
                if layout_ptr is None:
                    layout_ptr = self.read("gMapHeader")
                    is_frlg = bool(self.gba.read8(self.gba.core, layout_ptr + 24))
                tile = self.rom_map_entry((sx, sy))
                if tile & 0xC00:
                    continue
                if not is_frlg and (self.attribute((sx, sy)) & 0x300) == 0x200:
                    continue
                if dist == 2 and (self.attribute((x + dx, y + dy)) & 0xFF) != 0x80:
                    continue
                elevation = self.rom_map_entry((x, y)) >> 12
                if elevation not in (0, 15) and (tile >> 12) not in (0, 15, elevation):
                    continue
                self.gba.press(facing, 8)
                if self.tile() == (sx, sy):
                    return
        raise ValueError(f"No usable approach to {entry}")

    def wait_indigo_save_prompt(self):
        self.wait(lambda: self.task("SaveGameTask") is not None
                  and self.read("sSaveDialogCallback") & ~1 == self.symbols["SaveConfirmInputCallback"],
                  "native Indigo Hall of Fame Save prompt", 3000, A)
        require(self.map_is(INDIGO_CENTER) and self.tile() == INDIGO_RESPAWN,
                f"Hall of Fame opened Save outside Indigo Center respawn {INDIGO_RESPAWN}: {self.tile()}")

    def career_target(self):
        return target_level(sum(mask.bit_count() for mask in self.badges()), self.record()[13].bit_count())

    def wallace_level(self):
        return min(85, self.career_target() + 11)

    def indigo_run(self):
        counter = self.read("gSaveCounter")
        self.warp("MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM", 6, 11)
        for index, name in enumerate(("Will", "Koga", "Bruno", "Karen", "Lance")):
            actor = self.symbols["story_actors"][name]
            x, y = self.tile()
            if x != 6 and y >= 11:
                self.walk_opening("U")
                x, y = self.tile()
            self.walk_opening(("L" * max(0, x - 6)) + ("R" * max(0, 6 - x)))
            self.walk_opening("U" * (y - actor["y"] - 1))
            self.gba.press(UP, 16)
            self.gba.press(A)
            self.wait(lambda: self.callback("CB2_InitBattle"), f"{name} battle", 1800, A)
            self.gba.step(40)
            sizes = [self.party(i, enemy=True)[84] for i in range(6)]
            count = sum(bool(level) for level in sizes)
            expect = self.career_target()
            require(sizes[count - 1] == min(85, expect + (11 if name == "Lance" else 7)), f"{name} ace scaling: {sizes}")
            self.wait(self.field_control, f"defeat {name}", 18000, A)
            require(self.read("gBattleOutcome", 8) == 1, f"{name} battle was not won")
            require(self.record()[512 + (876 + index) // 8] & (1 << ((876 + index) % 8)),
                    f"{name} did not record a regional trainer flag")
            self.walk_opening("R" + "U" * (self.tile()[1] - 3) + "L")
            self.gba.step(18, UP)
            if name != "Lance":
                next_room = ("Koga", "Bruno", "Karen", "Lance")[index]
                self.wait(lambda: self.field_control()
                          and self.map_is("MAP_JOHTO_INDIGO_PLATEAU_" + next_room.upper() + "_ROOM"),
                          f"door after {name}", 1200)
        self.wait(lambda: self.message_is("HorizonM4_Text_IndigoHall"), "Indigo Hall of Fame", 1800)
        require(self.flag(JOHTO, 212) and self.record()[13] == 2, "Indigo victory or qualification policy failed")
        self.wait_indigo_save_prompt()
        require(self.read("gSaveCounter") == counter, "Indigo saved before confirmation")
        self.gba.step(2)
        self.gba.press(A)
        self.wait(self.field_control, "finish the confirmed Indigo Hall of Fame Save", 1800, A)
        self.check_indigo_center_idle(counter + 1)
        require(all(not self.record()[512 + trainer // 8] & (1 << (trainer % 8))
                    for trainer in range(876, 881)), "Indigo did not reset the gauntlet for a rematch")

    def init_career(self, home):
        self.new_game(home)
        self.at(PROFESSORS[home])
        self.starter_menu(home, 1)
        for region in range(4):
            self.grant_campaign_badges(region, 8)
        if home == JOHTO:
            self.qualify_johto_checkpoint()
        self.at(PROFESSORS[home])
        self.grant_pass(home)
        train(self)
        self.set_qualifications(0)

    def set_qualifications(self, mask):
        block, _ = self.blocks()
        record = bytearray(self.record())
        record[13] = mask
        struct.pack_into("<I", record, 8, zlib.crc32(record[:8] + record[12:]))
        self.write(block + HZSV_OFFSET, record)

    def titles(self):
        return sum(self.flag(HOENN, 208 + bit) << bit for bit in range(8))

    def heal_slots(self):
        return [self.record()[region_offset(region) + 68] for region in range(4)]

    def native_heal_map(self):
        group, number = self.gba.read(self.blocks()[0] + 0x1C, 2)
        return group * 256 + number

    def literal_message_is(self, name):
        # Match multi-page literals up to the native gStringVar4 capacity.
        literal = self.gba.read(self.symbols[name], 0x3E8)
        text, end, _ = literal.partition(b"\xff")
        require(end, f"{name}: linked dialogue exceeds the field message buffer")
        expected = text + end
        return self.gba.read(self.symbols["gStringVar4"], len(expected)) == expected

    def money(self):
        block1, block2 = self.blocks()
        return (self.gba.read32(self.gba.core, block1 + 0x490)
                ^ self.gba.read32(self.gba.core, block2 + 0x44))

    def rewards(self):
        return [self.item_count(pocket, item) for pocket, item in REWARDS]

    def set_fixture_moves(self, moves, slot=0, *, train_partner=False):
        mon = bytearray(self.party(slot))
        pid, ot, data, growth, attacks, _, _ = unpack_mon(mon)
        struct.pack_into("<4H", data, attacks, *moves)
        data[attacks + 8:attacks + 12] = bytes(99 if move else 0 for move in moves)
        if train_partner:
            exp = struct.unpack_from("<I", data, growth + 4)[0]
            struct.pack_into("<I", data, growth + 4, (exp & ~0x1FFFFF) | 1059860)
            mon[84] = 100
            struct.pack_into("<7H", mon, 86, *([999] * 7))
        struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 0xFFFF)
        struct.pack_into("<12I", mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack("<12I", data)))
        self.write(self.symbols["gParties"] + 100 * slot, mon)

    def choose_storage_party_lead(self):
        self.wait(lambda: self.task("Task_PokeStorageMain") is not None, "native Pokémon picker", 2400, A)
        # The cursor opens at the top left of Box 1. Its party button is below
        # the fifth box row.
        for _ in range(5):
            self.gba.press(DOWN)
            self.gba.step(12)
        self.gba.press(A)
        self.gba.step(45)
        self.gba.press(A)
        self.gba.step(24)
        self.gba.press(A)

    def settle(self, name, frames=1200):
        self.wait(self.field_control, name, frames, A)
        self.gba.step(30)

    def yes(self, name, *, accept=True, advance=False):
        self.wait(lambda: self.task("Task_HandleYesNoInput") is not None, name, 2400, A if advance else 0)
        self.gba.step(20)
        self.gba.press(A if accept else B)

    def menu(self, row, name, *, advance=False):
        self.wait(lambda: any(self.task(task) is not None for task in (
            "Task_HandleMultichoiceInput", "Task_HandleScrollingMultichoiceInput")), name, 2400, A if advance else 0)
        self.gba.step(20)
        for _ in range(abs(row)):
            self.gba.press(DOWN if row >= 0 else UP)
        self.gba.press(A)

    def open_start_action(self, action, *, confirm=True):
        self.wait(lambda: self.task("Task_ShowStartMenu") is not None, "native Start menu", 1200, START)
        self.gba.step(20)
        actions = self.gba.read(self.symbols["sCurrentStartMenuActions"], self.read("sNumStartMenuActions", 8))
        target, cursor = actions.index(action), self.read("sStartMenuCursorPos", 8)
        for _ in range(abs(target - cursor)):
            self.gba.press(DOWN if target > cursor else UP)
        if confirm:
            self.gba.press(A)
        return tuple(actions)

    def walk_to(self, point):
        layout = self.read("gMapHeader")
        width, height = struct.unpack("<II", self.gba.read(layout, 8))
        cells = [self.map_entry((x, y)) for y in range(height) for x in range(width)]
        occupied = {self.object_tile(i) for i in range(1, 16)}
        events = self.read("gMapHeader", offset=4)
        count = self.gba.read8(self.gba.core, events)
        templates = self.gba.read32(self.gba.core, events + 4)
        if count:
            data = self.gba.read(templates, 24 * count)
            occupied.update(struct.unpack_from("<hh", data, 24 * i + 4) for i in range(count))
        path = floor_path(dict(width=width, height=height, blocks=cells, attributes=[0]*1024),
                          self.tile(), tuple(point), occupied)
        start_map = self.map_id
        for first, target in zip(path, path[1:]):
            key = STEP[target[0] - first[0], target[1] - first[1]]
            for _ in range(40):
                if self.tile() != first or self.map_id != start_map:
                    break
                self.gba.step(keys=key)
            self.gba.step(24)
            require(self.map_id == start_map and self.tile() == target,
                    f"Walking stalled on {start_map:#06x} at {self.tile()} -> {target}")
            # A post-League Match Call can start when a field step finishes.
            self.wait(lambda: self.field_control() and self.field_state()["settled"], f"walk to {target}", 1200, A)
        return len(path) - 1

    def face_actor(self, x, y, approach=None):
        approach = (x, y + 1) if approach is None else tuple(approach)
        steps = self.walk_to(approach)
        dx, dy = x - approach[0], y - approach[1]
        self.face_for_step(STEP[(dx > 0) - (dx < 0), (dy > 0) - (dy < 0)])
        return steps

    def envoy(self, row, *, walk=True):
        if walk:
            self.warp(row["header"], *row["entry"])
        elif not self.map_is(row["header"]):
            self.warp(row["header"], *row["approach"])
        self.face_actor(*row["position"], row["approach"])
        require(self.object_tile(row["local_id"]) == tuple(row["position"]), "Envoy is missing")
        self.gba.press(A)

    def refusal(self, mask):
        badges = sum(n.bit_count() for n in self.badges())
        if mask:
            self.wait(lambda: self.message_is("HorizonWorld_SealGreeting"), "earned seal greeting", 900)
        self.wait(lambda: self.message_is("HorizonWorld_QualificationNumbersText"),
                  "badge and target report", 1500, A if mask else 0)
        report = self.gba.read(self.symbols["gStringVar4"], 160).split(b"\xff", 1)[0]
        require(encoded(str(badges)) in report, "Envoy printed the wrong badge count")
        digits = encoded(str(target_level(badges, mask.bit_count())))
        require(report.endswith(digits), "Envoy printed the wrong target level")
        expected = [encoded("earned" if mask & (1 << bit) else "missing") + b"\xff" for bit in range(3)]
        self.wait(lambda: all(self.gba.read(self.symbols[f"gStringVar{bit + 1}"], len(word)) == word
                              for bit, word in enumerate(expected)), "exact qualification status", 1500, A)
        self.settle("qualification refusal")
        require(not self.map_is(PLAZA), "Unqualified player boarded for the Stadium")

    def board(self, envoy):
        self.envoy(envoy, walk=False)
        self.yes("Stadium charter offer", advance=True)
        self.settle("board Stadium charter")
        self.check_boarding(envoy)

    def check_boarding(self, envoy):
        require(self.map_id == 0x5306 and self.save_variable(RETURN) == self.symbols[envoy["header"]],
                "Envoy did not record the departure and land on the Plaza pier")
        self.assert_field_state("north-facing Plaza pier arrival", PLAZA, stadium.PLAZA_PIER, UP, 3)
        require(self.native_heal_map() == self.symbols[LOBBY], "Stadium respawn was not set")

    def enter_lobby(self):
        x, y = stadium.PLAZA_DOOR
        self.walk_to((x, y + 1))
        self.face_for_step(UP)
        self.gba.press(UP)
        self.wait(lambda: self.map_is(LOBBY) and self.field_control(), "native Stadium entrance", 1200)
        self.assert_field_state("north-facing Lobby arrival", LOBBY, stadium.LOBBY_ENTRY, UP, 3)

    def leave_lobby(self, mat_x=8):
        self.walk_to((mat_x, 11))
        self.face_for_step(DOWN)
        self.gba.press(DOWN)
        self.wait(lambda: self.map_is(PLAZA) and self.field_control(), "native Stadium south exit", 1200)
        x, y = stadium.PLAZA_DOOR
        self.assert_field_state("south-facing Plaza doorstep", PLAZA, (x, y + 1), DOWN, 3)

    def plaza_monument(self, title=0):
        self.face_actor(*stadium.PLAZA_PLAQUE)
        self.gba.press(A)
        text = "HorizonWorld_PlazaChampionInscription" if title else "HorizonWorld_PlazaInscription"
        self.wait(lambda: self.message_is(text), "Plaza Monument inscription", 1200)
        if title:
            player_name = self.gba.read(self.blocks()[1], 8).split(b"\xff", 1)[0]
            inscription = self.gba.read(self.symbols["gStringVar4"], 160).split(b"\xff", 1)[0]
            require(inscription[16:].startswith(player_name) and inscription.endswith(encoded(str(title))),
                    "Plaza Monument did not show the player and current title count")
        self.settle("close Plaza Monument")

    def plaza_spectator(self, index, *, champion=False):
        x, y, _, script = stadium.PLAZA_ACTORS[index]
        self.face_actor(x, y, (x, y - 1) if index in (1, 2) else (x, y + 1))
        self.visible_actor(index + 1, (x, y))
        if champion:
            self.gba.press(A)
            name = self.gba.read(self.blocks()[1], 8).split(b"\xff", 1)[0]
            # The linked text starts with the two-byte {PLAYER} placeholder.
            text = self.gba.read(self.symbols["HorizonWorld_PlazaSpectatorChampionText"] + 2, 16)
            expected = name + text
            self.wait(lambda: self.gba.read(self.symbols["gStringVar4"], len(expected)) == expected,
                      "Plaza spectator congratulates the player by name", 1200)
            self.settle("close champion spectator dialogue")
        else:
            self.talk(f"HorizonWorld_{script}Text")

    def register(self, seed=None):
        self.face_actor(8, 3)
        self.gba.press(A)
        if seed is None:
            self.yes("canonical entry confirmation", advance=True)
        else:
            self.menu(seed, "title defense bracket")
        self.settle("registrar warp")
        require(self.map_is(QUARTER) and self.save_variable(STATE) == 1, "Registrar did not open round one")
        require(self.save_variable(SEED) == (0 if seed is None else seed if seed < 2 else self.titles() % 2),
                "Registrar chose the wrong bracket")

    def charter(self, menu_row, expected, heal_map):
        if self.map_is(PLAZA):
            self.face_actor(*stadium.PLAZA_ACTORS[0][:2])
            self.visible_actor(1, stadium.PLAZA_ACTORS[0][:2])
        else:
            require(self.map_is(LOBBY), "Expected a Stadium charter desk")
            self.face_actor(12, 9)
        self.gba.press(A)
        self.menu(menu_row, "charter destination")
        self.settle("regional charter arrival")
        require(self.map_is(expected) and self.native_heal_map() == heal_map,
                f"Charter expected {expected} and heal {heal_map:#06x}, "
                f"got map {self.map_id:#06x} and heal {self.native_heal_map():#06x}")
        layout = self.read("gMapHeader")
        width, height = struct.unpack("<II", self.gba.read(layout, 8))
        cx, cy = self.tile()
        require(0 <= cx < width and 0 <= cy < height and not (self.map_entry((cx, cy)) & 0xC00),
                f"Charter arrival at {expected} ({cx}, {cy}) is out of bounds or solid ({width}x{height})")

    def verify_contender(self, name):
        _, gfx, _ = CONTENDERS[name]
        expected = self.symbols[f"OBJ_EVENT_GFX_{gfx}"]
        actor = self.visible_actor(1, (7, 5))
        require(struct.unpack_from("<H", actor, 4)[0] == expected
                and self.save_variable(GFX_VAR) == expected, f"{name} object did not synchronize")
        if name == "Cynthia":
            self.verify_cynthia_field_graphics(actor, "World Stadium")

    def verify_cynthia_field_graphics(self, actor, label):
        sprite = self.gba.read(self.symbols["gSprites"] + 68 * actor[35], 68)
        require(struct.unpack_from("<H", actor, 4)[0] == self.symbols["OBJ_EVENT_GFX_HORIZON_CYNTHIA"]
                and struct.unpack_from("<I", sprite, 12)[0] == self.symbols["sPicTable_HorizonCynthia"],
                f"{label}: Cynthia did not load her linked field graphics")

    def visible_actor(self, local_id, position):
        objects = self.gba.read(self.symbols["gObjectEvents"], 16 * 36)
        actors = [objects[offset:offset + 36] for offset in range(0, len(objects), 36)
                  if objects[offset] & 1 and objects[offset + 8] == local_id]
        require(len(actors) == 1 and self.object_tile(local_id) == tuple(position),
                f"Object {local_id} was missing or duplicated at {position}")
        sprite = self.gba.read(self.symbols["gSprites"] + 68 * actors[0][35], 68)
        images = struct.unpack_from("<I", sprite, 12)[0]
        require(0x08000000 <= images < 0x0A000000 and sprite[62] & 5 == 1,
                f"Object {local_id} does not have a visible sprite with linked frames")
        return actors[0]

    def stadium_intro(self, name, shot, out):
        title = "DefenseIntro" if self.titles() else "Intro"
        intro = f"HorizonWorld_{name.upper()}{title}"
        self.gba.press(A)
        self.wait(lambda: self.literal_message_is(intro), f"Stadium {name} {title}", 1200)
        if title == "Intro":
            if getattr(self, "lang", "en") == "en":
                expected = dialogue_bytes(stadium.FIRST_CHALLENGE_INTROS[name.upper()].replace(r"\n", "\n")) + b"\xff"
                require(self.gba.read(self.symbols[intro], len(expected)) == expected,
                        f"Stadium {name} first-challenge dialogue differs from the authored intro")
                assert_dialogue_width(self, expected)
            else:
                raw = self.gba.read(self.symbols[intro], 256)
                actual = raw.split(b"\xff", 1)[0] + b"\xff"
                require(len(actual) > 1, f"Stadium {name} localized intro is empty")
                assert_dialogue_width(self, actual)
        self.gba.step(140)  # Let both lines finish printing.
        capture(shot, out, f"stadium-{name.lower()}-{title.lower()}")

    def round(self, name, room, shot, out, *, lose=False, screenshot=True):
        require(self.map_is(room), f"{name} entered the wrong arena")
        state = self.save_variable(STATE)
        self.walk_to((7, 3))
        self.verify_contender(name)
        require(self.map_entry((7, 2)) & 0xC00, "North door opened before victory")
        self.face_for_step(UP)
        self.gba.press(UP, 2)
        self.settle("closed north door")
        require(self.map_is(room) and self.tile() == (7, 3), "Unbeaten arena allowed passage through its north door")
        self.face_actor(7, 5)
        if screenshot:
            capture(shot, out, name.lower())
        self.prepare_campaign_party()
        party = self.symbols["gParties"]
        if name == "Red" and not lose:
            # The diagnostic lead needs coverage for Red's Thick Fat Rest Snorlax.
            self.set_fixture_moves((396, 0, 0, 0))  # Aura Sphere.
        if lose:
            # Put the lead one hit from fainting and give it Explosion as its
            # only move, so either side's first damaging turn ends the battle.
            self.set_fixture_moves((153, 0, 0, 0))  # Explosion.
            self.write(party + 86, struct.pack("<H", 1))
            self.write(party + 90, struct.pack("<5H", *([1] * 5)))
            for slot in range(1, 6):
                self.write(party + 100 * slot + 86, b"\x00\x00")
        else:
            # Keep this scripted-input fixture out of recovery and setup loops.
            self.write(party + 96, struct.pack("<H", 4095))
        self.stadium_intro(name, shot, out)
        self.wait(lambda: self.callback("CB2_InitBattle"), f"{name} native trainer battle", 2400, A)
        if name == "Cynthia" and screenshot:
            cynthia = bytes(0xBB + ord(c) - ord("A") for c in "CYNTHIA")
            self.wait(lambda: cynthia in self.gba.read(self.symbols["gDisplayedStringBattle"], 160),
                      "Cynthia's battle introduction", 4800)
            self.gba.step(20)
            picture = self.symbols["TRAINER_PIC_HORIZON_CYNTHIA"]
            sprites = self.gba.read(self.symbols["gSprites"], 64 * 68)
            portraits = [sprites[i:i + 68] for i in range(0, len(sprites), 68)
                         if sprites[i + 62] & 5 == 1 and struct.unpack_from("<H", sprites, i + 6)[0] == picture]
            require(len(portraits) == 1, "Cynthia's authentic trainer picture is missing during the intro")
            tile = struct.unpack_from("<H", portraits[0], 4)[0] & 0x3FF
            pixels = self.gba.read(0x06010000 + tile * 32, 2048)
            require(sha256(pixels).hexdigest() == self.symbols["cynthia_battle_pixels_sha256"],
                    "Cynthia's displayed battle pixels differ from the converted Platinum portrait")
            capture(shot, out, "cynthia_battle")
        self.wait(lambda: self.read("gBattle_BG0_Y", 16) == 160, f"{name} lead sent out", 4800, A)
        trainer, _, levels = CONTENDERS[name]
        require(self.read("gTrainerBattleParameter", 16, 2) == trainer, f"{name} trainer ID did not match")
        require(tuple(self.party(slot, enemy=True)[84] for slot in range(6)) == levels,
                f"{name} six native party levels did not match")
        try:
            self.settle(f"{name} battle result", 18000)
        except ValueError:
            capture(shot, out, name.lower() + "-battle-stalled")
            raise
        outcome = self.read("gBattleOutcome", 8)
        require(outcome == (2 if lose else 1), f"{name} native battle outcome was {outcome}")
        hp, max_hp = struct.unpack_from("<HH", self.party(), 86)
        require(hp == max_hp and hp > 1, f"{name} did not heal the party after battle")
        if lose:
            require(self.map_is(LOBBY) and self.save_variable(STATE) == 0, "Whiteout did not reset to lobby")
            return
        require(self.save_variable(STATE) == state + 1, "Victory did not advance one round")
        require(not self.map_entry((7, 2)) & 0xC00, "Victory did not open the north door")
        self.walk_to((7, 3))
        self.face_for_step(UP)
        self.gba.step(24, UP)
        destination = stadium.MAP_IDS[state + 1]
        self.wait(lambda: self.map_is(destination) and self.field_control(), f"{name} north exit", 1800, A)
        self.gba.step(30)

    def ceremony(self, shot, out, title, *, full_bag=False):
        require(self.map_is(HALL) and self.save_variable(STATE) == 5, "Championship ceremony was premature")
        self.face_actor(7, 5)
        before = self.rewards()
        if full_bag:
            self.walk_to((7, 11))
            self.face_for_step(DOWN)
            self.gba.step(24, DOWN)
            self.wait(lambda: self.map_is(LOBBY) and self.field_control(), "leave the Hall with the ceremony pending", 1800)
            require(self.map_is(LOBBY) and self.save_variable(STATE) == 5, "Leaving Hall lost the pending ceremony")
            self.face_actor(8, 3)
            self.gba.press(A)
            self.menu(0, "resume pending ceremony")
            self.settle("return to the Hall of Champions")
            require(self.map_is(HALL) and self.save_variable(STATE) == 5, "Registrar did not resume the pending ceremony")
            self.face_actor(7, 5)
            self.campaign_bag_full()
        capture(shot, out, "hall-of-champions")
        counter = self.read("gSaveCounter")
        self.gba.press(A)
        if full_bag:
            self.wait(lambda: self.message_is("HorizonWorld_RewardFullText"), "gift notice", 3600, A)
        self.finish_ceremony(shot, out, title, before, counter, pending=full_bag)
        if full_bag:
            self.free_prize_slot(0)
            self.claim_prizes(before)

    def free_prize_slot(self, pocket):
        # The Hall save can rekey and move the Bag. Resolve the new pointer.
        slots, packed = struct.unpack("<IH", self.gba.read(self.symbols["gBagPockets"] + 8*pocket, 6))
        key = self.gba.read16(self.gba.core, self.blocks()[1]+0x44)
        self.write(slots + ((packed & 1023)-1)*4, struct.pack("<HH", 0, key))

    def claim_prizes(self, before):
        for attempt in range(2):
            self.face_actor(8, 3)
            self.gba.press(A)
            self.menu(3, "cancel defense after gift check", advance=attempt == 0)
            self.settle("return to Lobby after gift check")
            require(self.flag(HOENN, 201) and self.rewards() == [n+1 for n in before]
                    and self.titles() == 1 and self.save_variable(STATE) == 0,
                    "Registrar lost or duplicated a prize or title")

    def finish_ceremony(self, shot, out, title, before, counter, *, pending=False):
        self.wait(lambda: self.callback("CB2_DoHallOfFameScreen"), "World Hall of Fame callback", 3600, A)
        self.wait(lambda: self.task("Task_Hof_DisplayPlayer") is not None,
                  "record native Hall of Fame team", 10000, A)
        teams = self.read("gHoFSaveBuffer")
        species = unpack_mon(self.party())[5]
        for i in range(title):
            # A native Hall team has six 24-byte records, with species at byte 8.
            entry_species = self.gba.read16(self.gba.core, teams + 144 * i + 8) >> 1
            require(entry_species == species, f"Native Hall of Fame lacks winning team {i + 1}")
        self.gba.step(320)
        assert_hall_caption(self, shot(), world=True)
        capture(shot, out, f"hall-of-fame-title-{title}")
        self.gba.press(A)
        self.settle("return from Hall of Fame", 3000)
        require(self.map_is(LOBBY) and self.read("gSaveCounter") == counter + 1, "Hall did not save and return to lobby")
        require(self.titles() == title and self.flag(HOENN, 200) and self.flag(HOENN, 201) == (not pending)
                and self.save_variable(STATE) == 0, "Hall title/reward flags did not commit")
        require(self.rewards() == [count + (title == 1 and not pending) for count in before], "First-clear reward duplicated or missing")

    def battle(self, label, trainer=None, *, key=A, double=False, intro=None):
        self.prepare_campaign_party()
        if double:
            # BoxPokemon byte 19 contains hasSpecies and isEgg.
            partner = next((slot for slot in range(1, 6) if self.party(slot)[19] & 6 == 2), None)
            require(partner is not None, "Tate and Liza need a second career Pokémon")
            self.set_fixture_moves((58, 0, 0, 0), slot=partner, train_partner=True)
        self.gba.press(key)
        if intro is not None:
            self.wait(lambda: self.literal_message_is(intro), f"{label} introduction", 1200)
        self.wait(lambda: self.callback("CB2_InitBattle"), f"{label} production battle", 2400, A)
        if trainer is not None:
            require(self.read("gTrainerBattleParameter", 16, 2) == trainer, f"{label} started the wrong trainer")
        self.settle(f"{label} victory and field control", 18000)
        require(self.read("gBattleOutcome", 8) == 1, f"{label} did not end in a native victory")
        self.wait(self.field_control, f"{label} follow-up", 3600, A)

    def checkpoint(self, private, out, label):
        snapshot = native_save(self)
        before = dict(map=self.map_id, tile=self.tile(), state=self.save_variable(STATE),
                      seed=self.save_variable(SEED), titles=self.titles(), rewards=self.rewards(),
                      regional_heals=self.heal_slots(), native_heal=self.native_heal_map(),
                      qualifications=self.record()[13], badges=self.badges(), save_counter=snapshot["save_counter"])
        return before, archive_flash(private, snapshot, out, label, sector_sizes(self))

    def check_checkpoint(self, before):
        require(self.map_id == before["map"] and self.tile() == tuple(before["tile"]), "Cold Continue moved the player")
        require(self.read("gSaveCounter") == before["save_counter"], "Cold Continue loaded a different FLASH generation")
        require((self.save_variable(STATE), self.save_variable(SEED), self.titles(), self.rewards())
                == (before["state"], before["seed"], before["titles"], before["rewards"]), "Cold Continue lost the bracket")
        require((self.heal_slots(), self.native_heal_map(), self.record()[13], self.badges())
                == (before["regional_heals"], before["native_heal"], before["qualifications"], before["badges"]),
                "Cold Continue lost regional data")
        validate_hzsv(self.record())


class CareerGame(WorldGame):
    """Run the release's story with travel and party fixtures only."""

    def wait(self, condition, label, frames, keys=0):
        wait = super().wait
        if keys:
            return wait(condition, label, frames, keys)

        def ready():
            if condition():
                return True
            if self.task("ExecuteMatchCall") is not None:
                # The continuous career has a registered PokéNav and can
                # receive a call after a route step. Registration scripts can
                # display a second field message after the call task ends.
                wait(lambda: self.field_control() and self.task("ExecuteMatchCall") is None,
                     "finish incoming PokéNav call and return to field control", 3600, A)
            return False

        return wait(ready, label, frames)

    def write(self, address, data):
        record = self.read("gSaveBlock1Ptr") + HZSV_OFFSET
        require(address >= record + HZSV_BYTES or address + len(data) <= record,
                "The continuous career cannot write HZSV directly")
        super().write(address, data)

    def prepare_campaign_party(self):
        super().prepare_campaign_party()
        if sum(mask.bit_count() for mask in self.badges()) >= 16:
            # Ice Beam cannot reliably beat Glacia's Thick Fat recovery.
            # Dragon Pulse has no immunity in the Gen IV type chart.
            self.set_fixture_moves((406, 0, 0, 0))
            self.write(self.symbols["gParties"] + 96, struct.pack("<H", 4095))

    def interact_at(self, spot, label):
        self.warp(spot[0], *spot[1:3])
        self.face_for_step(spot[3])
        self.gba.press(A)
        self.settle(label)

    def scene(self, actor):
        self.campaign_actor(actor)
        self.gba.press(A)
        self.settle(actor["script"])

    def badge(self, checks, region, index, name, before):
        expected = 1 << index
        require(not before[region] & expected, f"{name} badge was already present")
        before[region] |= expected
        require(self.badges() == before, f"{name} did not earn exactly its own badge: {self.badges()}")
        add(checks, f"career badge {name}", region=region, badges=self.badges())


def open_game(private, ids, driver=WorldGame):
    require(Image is not None, "M5 runtime verification requires Pillow")
    gba = MGBA(private)
    shot = frame_buffer(gba)
    gba.reset(gba.core)
    return driver(gba, ids), shot


def add(checks, label, **data):
    checks.append(dict(case=label, result="pass", **data))
    print("PASS", label, flush=True)


def live_object(game, local_id):
    group, number, *_ = game.location()
    match = struct.pack("<Bbb", local_id, number, group)
    objects = game.gba.read(game.symbols["gObjectEvents"], 16 * 36)
    return next((objects[i:i + 36] for i in range(0, len(objects), 36)
                 if objects[i] & 1 and objects[i + 8:i + 11] == match), None)


def verify_cynthia(rom, ids, conversion):
    data = rom.read_bytes()

    def read(address, size):
        offset = address - 0x08000000
        require(0 <= offset <= len(data) - size, "Cynthia graphics pointer outside release ROM")
        return data[offset:offset + size]

    checks = []
    picture = ids["TRAINER_PIC_HORIZON_CYNTHIA"]
    front, = struct.unpack("<I", read(ids["gTrainerPicInfo"] + picture * 8, 4))
    image, palette = struct.unpack("<II", read(front, 8))
    require((image, palette) == (ids["gTrainerFrontPic_HorizonCynthia"], ids["gTrainerPalette_HorizonCynthia"]),
            "TRAINER_PIC_HORIZON_CYNTHIA does not link the Platinum portrait and palette")
    require(sha256(read(palette, 32)).hexdigest() == conversion["battle"]["palette_sha256"],
            "Cynthia's linked battle palette differs from the conversion")
    add(checks, "Platinum Cynthia battle picture and palette", trainer_pic=picture)
    frames, size, relative = struct.unpack("<IHBx", read(ids["sPicTable_HorizonCynthia"], 8))
    require(frames == ids["gObjectEventPic_HorizonCynthia"] and (size, relative) == (256, 1),
            "Cynthia's native 16x32 relative field frames are not linked")
    require(sha256(read(frames, 9 * 256)).hexdigest() == conversion["overworld"]["pixels_sha256"]
            and sha256(read(ids["gObjectEventPal_HorizonCynthia"], 32)).hexdigest()
            == conversion["overworld"]["palette_sha256"], "Cynthia's linked field pixels or palette differ")
    add(checks, "Platinum Cynthia nine overworld frames and palette",
        object_gfx=ids["OBJ_EVENT_GFX_HORIZON_CYNTHIA"], source_frames=conversion["overworld"]["source_frames"])
    return checks


def sprite_sheet_contact_sheet(out, sprites):
    columns, width, height = 4, 176, 142
    sheet = Image.new("RGB", (columns * width, height * ((len(sprites) + columns - 1) // columns)), "#18232b")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=13)
    for i, (name, donor, frames, palette) in enumerate(sprites):
        x, y = i % columns * width + 10, i // columns * height + 6
        draw.text((x, y), f"{name} · {donor}", fill="#f2f7fa", font=font)
        colors = [(channel << 3) | (channel >> 2) for word in struct.unpack("<16H", palette)
                  for channel in (word & 31, word >> 5 & 31, word >> 10 & 31)]
        for pose, facing in enumerate(("South", "North", "West")):
            left, top = x + pose * 52, y + 18
            frame = Image.new("P", (16, 32))
            frame.putpalette(colors)
            frame.info["transparency"] = 0
            pixels = frame.load()
            raw = frames[pose]
            for tile in range(8):
                for row in range(8):
                    for column in range(4):
                        byte = raw[32 * tile + 4 * row + column]
                        px, py = tile % 2 * 8 + 2 * column, tile // 2 * 8 + row
                        pixels[px, py], pixels[px + 1, py] = byte & 15, byte >> 4
            for cy in range(0, 96, 12):
                for cx in range(0, 48, 12):
                    draw.rectangle((left + cx, top + cy, left + cx + 11, top + cy + 11),
                                   fill=("#e1e9ed", "#b0c1c9")[(cx // 12 + cy // 12) % 2])
            pose_image = frame.convert("RGBA").resize((48, 96), Image.Resampling.NEAREST)
            sheet.paste(pose_image, (left, top), pose_image)
            draw.text((left + 3, top + 97), facing, fill="#f2f7fa", font=font)
    sheet.save(out / "m55a3_overworld_sheet.png")


def overworld_contact_sheet(out, screens):
    columns, width, height = 3, 736, 520
    sheet = Image.new("RGB", (columns * width, height * ((len(screens) + columns - 1) // columns)), "#18232b")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=19)
    for i, (label, frame) in enumerate(screens.items()):
        x, y = i % columns * width + 8, i // columns * height + 6
        draw.text((x, y), label, fill="#f2f7fa", font=font)
        sheet.paste(frame.resize((720, 480), Image.Resampling.NEAREST), (x, y + 28))
    sheet.save(out / "m55a3_ingame_sheet.png")


def verify_overworld(rom, ids, conversion, out):
    """Audit the linked templates and then exercise their sprite copies in mGBA."""
    world = conversion["m5_world"]
    actors = world["overworld_actors"]
    used = {a["graphics_id"] for a in actors}
    targets = {actor[key] for actor in actors for key in ("map", "script")}
    ids = ids | elf_symbols(rom.with_suffix(".elf").read_bytes(), used | targets | set("""
        gObjectEventGraphicsInfoPointers sObjectEventSpritePalettes sSpritePaletteTags
        sAnimTable_Standard gPlttBufferUnfaded gPlttBufferFaded
        MAP_SSANNE_CAPTAINS_OFFICE HorizonKanto_Cut OBJ_EVENT_GFX_CAPTAIN OBJ_EVENT_GFX_SAILOR
    """.split()))
    data = rom.read_bytes()

    def read(address, size):
        offset = address - 0x08000000
        require(0 <= offset <= len(data) - size, f"Overworld pointer {address:#x} outside release ROM")
        return data[offset:offset + size]

    def ptr(address):
        return struct.unpack("<I", read(address, 4))[0]

    def map_header(map_id):
        group, number = divmod(map_id, 256)
        return ptr(ptr(ids["gMapGroups"] + group * 4) + number * 4)

    palette_table = {}
    for offset in range(0, 256 * 8, 8):
        address, tag = struct.unpack("<IH2x", read(ids["sObjectEventSpritePalettes"] + offset, 8))
        if tag == 0x11FF:  # OBJ_EVENT_PAL_TAG_NONE in the pinned engine.
            break
        palette_table.setdefault(tag, read(address, 32))
    else:
        raise ValueError("Missing overworld palette table sentinel")

    checks = []
    captain_gfx = ids["OBJ_EVENT_GFX_CAPTAIN"]
    captain_info = ptr(ids["gObjectEventGraphicsInfoPointers"] + captain_gfx * 4)
    captain_events = ptr(map_header(ids["MAP_SSANNE_CAPTAINS_OFFICE"]) + 4)
    captain_templates = read(ptr(captain_events + 4), read(captain_events, 1)[0] * 24)
    captain, = (offset for offset in range(0, len(captain_templates), 24)
                if struct.unpack_from("<I", captain_templates, offset + 16)[0] == ids["HorizonKanto_Cut"])
    expected_gfx = captain_gfx if captain_info else ids["OBJ_EVENT_GFX_SAILOR"]
    require(struct.unpack_from("<H", captain_templates, captain + 1)[0] == expected_gfx,
            "S.S. Anne Captain uses the wrong linked graphics")
    add(checks, "S.S. Anne Captain graphics match linked availability", captain_info=captain_info,
        object_gfx=expected_gfx)

    native = {}
    for gfx in used:
        info = read(ptr(ids["gObjectEventGraphicsInfoPointers"] + ids[gfx] * 4), 32)
        tag, _, size, width, height = struct.unpack_from("<5H", info, 2)
        images, = struct.unpack_from("<I", info, 28)
        require((size, width, height) == (256, 16, 32), f"{gfx} has invalid dimensions")
        base, stride, relative = struct.unpack("<IHBx", read(images, 8))
        require(stride == size and tag in palette_table, f"{gfx} has invalid frame or palette data")
        poses = tuple(read(base + i * stride if relative else ptr(images + i * 8), size) for i in range(3))
        native[gfx] = (tag, images, poses)

    sprites, allocated = [], set()
    for slug, report in world["overworld"].items():
        gfx = report["graphics_id"]
        tag, images, _ = native[gfx]
        info = ptr(ids["gObjectEventGraphicsInfoPointers"] + ids[gfx] * 4)
        address, size, relative = struct.unpack("<IHBx", read(images, 8))
        require((size, relative, ptr(info + 24)) == (256, 1, ids["sAnimTable_Standard"])
                and tag == report["palette_tag"] and tag not in allocated,
                f"{gfx} has invalid animation data or a duplicate palette tag")
        allocated.add(tag)
        frames = tuple(read(address + i * size, size) for i in range(9))
        palette = palette_table[tag]
        require(sha256(b"".join(frames)).hexdigest() == report["pixels_sha256"]
                and sha256(palette).hexdigest() == report["palette_sha256"],
                f"{gfx} linked tiles or palette differ from the staged conversion")
        name = {"wake": "Crasher Wake", "sinnoh_jasmine": "Jasmine", "rowan": "Professor Rowan",
                "elm": "Professor Elm", "galactic_grunt_m": "Grunt M", "galactic_grunt_f": "Grunt F"}.get(
                    slug, slug.replace("_", " ").title())
        sprites.append((name, "HGSS" if report["donor"] == "heartgold" else "Platinum", frames, palette))
    tag, _, poses = native["OBJ_EVENT_GFX_HORIZON_CYNTHIA"]
    sprites.append(("Cynthia", "Platinum", poses, palette_table[tag]))
    add(checks, "Every staged overworld sheet links nine frames and a unique OBJ palette",
        sprites=len(allocated))
    sprite_sheet_contact_sheet(out, sprites)

    maps, camera_tiles = {}, {}
    for actor in actors:
        map_id = ids[actor["map"]]
        header = map_header(map_id)
        events = ptr(header + 4)
        count = read(events, 1)[0]
        local_id = actor["local_id"]
        require(0 < local_id <= count, f"{actor['map']} missing actor {local_id}")
        template = read(ptr(events + 4) + (local_id - 1) * 24, 24)
        require(struct.unpack_from("<BHxhh", template) == (local_id, ids[actor["graphics_id"]], actor["x"], actor["y"]),
                f"{actor['map']} {actor['script']} compiled template differs from M5 staging")
        require(struct.unpack_from("<I", template, 16)[0] == ids[actor["script"]],
                f"{actor['map']} object {local_id} links the wrong script")
        flag, = struct.unpack_from("<H", template, 20)
        layout = ptr(header)
        width, height = struct.unpack("<II", read(layout, 8))
        if map_id not in camera_tiles:
            blocks = read(ptr(layout + 12), width * height * 2)
            occupied = {struct.unpack("<hh", read(ptr(events + 4) + i * 24 + 4, 4)) for i in range(count)}
            warps = read(events + 1, 1)[0]
            occupied.update(struct.unpack("<hh", read(ptr(events + 8) + i * 8, 4)) for i in range(warps))
            camera_tiles[map_id] = {(i % width, i // width) for i, (block,) in enumerate(struct.iter_unpack("<H", blocks))
                                    if not block & 0xC00 and (i % width, i // width) not in occupied}
        maps.setdefault(actor["map"], []).append(actor | dict(flag_id=flag))
    budget = world["overworld_palette_budget"]
    require(budget.keys() == maps.keys() and max(budget.values()) <= 16, "Invalid staged story map palette budget")
    add(checks, "Every staged overworld actor matches its linked map template", actors=len(actors), maps=len(maps))

    def inspect(game, actor):
        gfx = actor["graphics_id"]
        label = f"{actor['map']} {gfx} #{actor['local_id']}"
        obj = live_object(game, actor["local_id"])
        require(obj is not None, label + " failed to spawn")
        require(struct.unpack_from("<H", obj, 4)[0] == ids[gfx] and obj[35] < 64,
                label + " loaded the wrong object graphics or sprite")
        sprite = game.gba.read(ids["gSprites"] + obj[35] * 68, 68)
        tag, images, poses = native[gfx]
        require(sprite[62] & 5 == 1 and struct.unpack_from("<I", sprite, 12)[0] == images,
                label + " does not have the expected visible frame table")
        attr2, = struct.unpack_from("<H", sprite, 4)
        frame = game.gba.read(0x06010000 + (attr2 & 0x3FF) * 32, 256)
        slot = attr2 >> 12
        palette_offset = 512 + slot * 32
        # Weather and time can tint the hardware palette. Verify both the
        # untinted source and the actual copy transferred to OBJ palette RAM.
        require(frame in poses and any(frame), label + " has corrupt OBJ VRAM tiles")
        require(game.gba.read(ids["sSpritePaletteTags"] + slot * 2, 2) == struct.pack("<H", tag)
                and game.gba.read(ids["gPlttBufferUnfaded"] + palette_offset + 2, 30) == palette_table[tag][2:]
                and game.gba.read(0x05000000 + palette_offset + 2, 30)
                == game.gba.read(ids["gPlttBufferFaded"] + palette_offset + 2, 30),
                label + " has a missing or overwritten OBJ palette")
        return slot

    wanted = {(map_id, "OBJ_EVENT_GFX_" + gfx): label for label, map_id, gfx in OVERWORLD_CAPTURES}
    screens = {}
    offsets = ((2, 2), (-2, 2), (2, 1), (-2, 1), (2, 0), (-2, 0), (0, 2), (1, 1), (-1, 1),
               (2, -1), (-2, -1), (0, -2), (0, 1), (1, 0), (-1, 0), (0, -1))
    with tempfile.TemporaryDirectory(prefix="m55a3-overworld-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.init_career(KANTO)
            # Camera placements for the sprite sheet can enter an ordinary
            # Gym sight line. Leave the story and puzzle battles untouched.
            if "sinnoh_parity" in world:
                from gba_m85_verify import clear_sinnoh
                game.warp("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5)
                clear_sinnoh(game)
            for map_id, entries in maps.items():
                # Blue leaves Route 22 for Viridian Gym at seven local badges.
                if map_id == "MAP_ROUTE22":
                    game.grant_campaign_badges(KANTO, 6)
                verified = set()
                for actor in entries:
                    if actor["local_id"] in verified:
                        continue
                    candidates = ((actor["x"] + dx, actor["y"] + dy) for dx, dy in offsets)
                    point = next((point for point in candidates if point in camera_tiles[ids[map_id]]), None)
                    require(point is not None, f"{map_id} has no camera position for {actor['script']}")
                    x, y = point
                    game.warp(map_id, x, y)
                    near = [entry for entry in entries if abs(entry["x"] - x) <= 5 and abs(entry["y"] - y) <= 3]
                    # Activate hidden scene templates through the same engine
                    # command used by authored events, without completing battles.
                    setup = bytearray()
                    for entry in near:
                        if live_object(game, entry["local_id"]) is None and entry["flag_id"]:
                            setup += struct.pack("<BHBH", 0x2A, entry["flag_id"], 0x55, entry["local_id"])
                    if setup:
                        game.run_fixture(setup)
                    game.gba.step(20)
                    slots = {}
                    for entry in near:
                        slot = inspect(game, entry)
                        tag = native[entry["graphics_id"]][0]
                        require(slots.setdefault(slot, tag) == tag, f"{map_id} has conflicting live OBJ palettes")
                        verified.add(entry["local_id"])
                    for entry in near:
                        label = wanted.get((map_id, entry["graphics_id"]))
                        if label:
                            if label.startswith("Spear Pillar"):
                                require(any(e["graphics_id"] == "OBJ_EVENT_GFX_HORIZON_JUPITER" for e in near),
                                        "Both Spear Pillar commanders must render in the capture")
                            screens.setdefault(label, shot())
                if map_id == "MAP_ROUTE22":
                    game.grant_campaign_badges(KANTO, 8)
                add(checks, f"{map_id} live overworld IDs, OBJ VRAM and palette slots", actors=len(verified))
        finally:
            game.gba.close()
    require(len(screens) == len(wanted), "Incomplete live overworld contact sheet")
    overworld_contact_sheet(out, {label: screens[label] for label, _, _ in OVERWORLD_CAPTURES})
    return checks


def select_tag_party(game):
    """Choose the first three members in the native multi-battle party menu."""
    game.gba.step(210)
    for i in range(3):
        game.gba.press(A, 30)
        game.gba.press(A, 35)
        if i < 2:
            game.gba.press(DOWN, 20)


def verify_regional_portraits(rom, ids, world):
    """Audit every named party slot and every converted palette in the ROM."""
    data = rom.read_bytes()
    checks = []

    def read(address, size):
        offset = address - 0x08000000
        require(0 <= offset <= len(data) - size, "Regional portrait pointer outside ROM")
        return data[offset:offset + size]

    reports = world["portraits"] | {"cynthia": world["cynthia"]["battle"]}
    require(len(reports) == 36 and world["regional_portraits"] == stadium.REGIONAL_PORTRAITS,
            "Incomplete regional portrait conversion or party coverage")
    epilogue = world.get("m24", {})
    if epilogue:
        require(set(epilogue["portraits"]) == {"cheryl", "riley", "mira", "marley", "buck"},
                "Missing Battleground portrait")
        reports.update(epilogue["portraits"])
    for slug, report in reports.items():
        picture = ids["TRAINER_PIC_HORIZON_" + slug.upper()]
        front, = struct.unpack("<I", read(ids["gTrainerPicInfo"] + picture * 8, 4))
        image, palette = struct.unpack("<II", read(front, 8))
        name = "Horizon" + "".join(word.title() for word in slug.split("_"))
        require((image, palette) == (ids["gTrainerFrontPic_" + name], ids["gTrainerPalette_" + name])
                and sha256(read(palette, 32)).hexdigest() == report["palette_sha256"],
                f"{slug}: wrong linked trainer graphics or palette")
        add(checks, f"{slug} authentic portrait and palette linked", trainer_pic=picture)

    back, = struct.unpack("<I", read(ids["gTrainerPicInfo"] + ids["TRAINER_PIC_HORIZON_BARRY"] * 8 + 4, 4))
    require(back != 0, "Barry partner backPic is null (question-mark fallback)")
    image, = struct.unpack("<I", read(back + 4, 4))
    size, relative = struct.unpack("<HB", read(back + 8, 3))
    palette, animation = struct.unpack("<II", read(back + 12, 8))
    report = world["barry_back"]
    require((image, size, relative, palette, animation) ==
            (ids["gTrainerBackPic_HorizonBarry"], 2048, 1, ids["gTrainerBackPicPalette_HorizonBarry"], ids["sBackAnims_Kanto"])
            and sha256(read(image, 5 * 2048)).hexdigest() == report["pixels_sha256"]
            and sha256(read(palette, 32)).hexdigest() == report["palette_sha256"],
            "Barry's five-frame back sheet, palette or native throwing animation is corrupt")
    add(checks, "Barry five authentic back frames and Kanto throwing animation linked")

    # Pinned expansion ABI: sizeof(Trainer)=52, trainerPic is u8 at +32.
    # Difficulty 0 is an empty sentinel; Normal/Hard occupy the next two rows.
    require(max(ids["TRAINER_PIC_HORIZON_" + slug.upper()] for slug in reports) < 256,
            "TrainerPicID no longer fits the pinned one-byte ABI")
    trainers = epilogue.get("trainers", ())
    portraits = world["regional_portraits"] | {t["symbol"]: t["portrait"] for t in trainers}
    trainer_ids = world["regional_trainer_ids"] | {t["symbol"]: t["id"] for t in trainers}
    for table, count, portraits, trainer_ids in (
        ("gTrainers", trainer_table_count(world), portraits, trainer_ids),
        ("gBattlePartners", max(5, max(world["partner_ids"].values()) + 1), world["partner_portraits"], world["partner_ids"]),
    ):
        for symbol, pic in portraits.items():
            picture = ids["TRAINER_PIC_" + pic.upper().replace(" ", "_")]
            populated = 0
            for difficulty in range(3):
                trainer = read(ids[table] + (difficulty * count + trainer_ids[symbol]) * 52, 52)
                if struct.unpack_from("<I", trainer, 8)[0]:
                    require(trainer[32] == picture, f"{symbol}: placeholder or wrong portrait in difficulty {difficulty}")
                    populated += 1
            require(populated, f"{symbol}: trainer party missing")
            add(checks, f"{symbol} portrait coverage", trainer=trainer_ids[symbol], trainer_pic=picture)
    return checks


def trainer_table_count(world):
    """Include the appended opponents when locating the linked difficulty banks."""
    route_trainers = world.get("johto_living", {}).get("trainers", ())
    story_trainers = world.get("johto_story", {}).get("trainers", {}).values()
    dungeons = world.get("johto_m92", world.get("johto_m92_expansion", {}))
    dungeon_trainers = dungeons.get("trainers", ())
    restored = [a for key in ("johto_parity", "sinnoh_parity") for a in world.get(key, {}).get("actors", ()) if "id" in a]
    epilogue = [t for key in ("m23", "m24") for t in world.get(key, {}).get("trainers", ())]
    return max((row["id"] for row in (*route_trainers, *story_trainers, *dungeon_trainers, *restored, *epilogue)),
               default=2932) + 1


def linked_trainer_count(ids):
    """Normal starts one bank after the sentinel. Pre-M23 ROMs lack the epilogue."""
    if "HorizonM24_Barry" in ids:
        return 3166
    return 3156 if "HorizonM23_Silver" in ids else 3152


def verify_barry_partner(game, shot, ids, world, actor, commanders, out):
    """Use Spear Pillar's real interaction, partner controller and throw DMA."""
    game.prepare_campaign_party()
    game.gba.press(A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "Spear Pillar real tag entry", 2400, A)
    require(game.read("gBattleTypeFlags") & 0x400000
            and game.read("gPartnerTrainerId", 16) == trainer_table_count(world) + world["partner_ids"]["PARTNER_HORIZON_BARRY"]
            and game.read("gTrainerBattleParameter", 16, 2) == actor["opponents"][0],
            "Spear Pillar did not select the real Barry partner")
    intro_widths = assert_battle_intro(game, "COMMANDER Mars and COMMANDER Jupiter challenge you!")
    capture(shot, out, "m58-spear-tag-intro")

    def partner():
        for i in range(64):
            sprite = game.gba.read(ids["gSprites"] + i * 68, 68)
            images, = struct.unpack_from("<I", sprite, 12)
            if sprite[62] & 5 == 1 and images and game.gba.read(images, 4) == struct.pack("<I", ids["gTrainerBackPic_HorizonBarry"]):
                return i, sprite
        return None

    game.wait(lambda: partner() is not None and
              struct.unpack_from("<I", partner()[1], 28)[0] & ~1 == ids["SpriteCallbackDummy"],
              "Barry partner slide-in with authentic back sprite", 4800)
    game.gba.step(90)
    require(partner() is not None, "Barry disappeared before the intro capture")
    _, sprite = partner()
    require(struct.unpack_from("<hh", sprite, 32) == (90, 80),
            "Barry back sprite is not at the player partner intro position")
    report = world["barry_back"]
    observed = set()

    def check_frame(sprite):
        attr2, = struct.unpack_from("<H", sprite, 4)
        pixels = game.gba.read(0x06010000 + (attr2 & 0x3FF) * 32, 2048)
        digest = sha256(pixels).hexdigest()
        require(digest in report["frame_sha256"], "Barry OBJ VRAM contains a question mark or corrupt throw frame")
        require(game.gba.read(0x05000200 + (attr2 >> 12) * 32 + 2, 30) ==
                game.gba.read(ids["gTrainerBackPicPalette_HorizonBarry"] + 2, 30),
                "Barry partner OBJ palette differs from Platinum conversion")
        observed.add(report["frame_sha256"].index(digest))

    check_frame(sprite)
    capture(shot, out, "barry-partner")
    # Sample each rendered frame, including all ball-throw poses. mGBA's DMA
    # and palette memory are read after each real emulated frame.
    for frame in range(3600):
        game.gba.step(keys=A if frame % 12 < 2 else 0)
        current = partner()
        if current is None:
            break
        check_frame(current[1])
    require(observed == set(range(5)), f"Barry throw skipped back frames: {sorted(observed)}")
    game.settle("Spear Pillar tag victory", 25000)
    require(game.read("gBattleOutcome", 8) == 1 and game.flag(SINNOH, actor["receipt"]),
            "Spear Pillar tag battle did not finish and record its receipt")
    require(all(game.object_tile(entry["local_id"]) is None for entry in commanders),
            "Spear Pillar commanders remained after the tag battle")
    return dict(case="Spear Pillar Barry partner intro and every throwing frame match native OBJ pixels/palette",
                result="pass", frames=sorted(observed), commanders=len(commanders),
                intro_widths=intro_widths, pixels_sha256=report["frame_sha256"])


def verify_portrait_battles(rom, ids, conversion, out):
    """Launch native trainer battles on regional maps and inspect OBJ VRAM."""
    checks = []
    world = conversion["m5_world"]
    kanto = conversion["m4_kanto"]["campaign"]["actors"]
    johto = ids["story_actors"]
    sinnoh = conversion["m4_sinnoh_runtime"]
    gyms = sinnoh["gym_registry"]["actors"]
    campaign = sinnoh["campaign_registry"]["actors"]
    cases = (
        ("Kanto · FRLG Brock", "TRAINER_HORIZON_KANTO_BROCK", kanto["Brock"]),
        ("Kanto · HGSS Janine", "TRAINER_HORIZON_KANTO_JANINE", kanto["Janine"]),
        ("Johto · HGSS Falkner", "TRAINER_FALKNER", johto["Falkner"]),
        ("Johto · HGSS Silver", "TRAINER_SILVER", johto["BurnedSilver"]),
        ("Indigo · HGSS Karen", "TRAINER_KAREN", johto["Karen"]),
        ("Johto · HGSS Archer", "TRAINER_ARCHER", johto["Archer"]),
        ("Sinnoh · Platinum Roark", "TRAINER_HORIZON_SINNOH_ROARK", morti_sinnoh_actor(gyms["LeaderRoark"], conversion)),
        ("Sinnoh · Platinum Barry", "TRAINER_HORIZON_SINNOH_BARRY_203", morti_sinnoh_actor(gyms["Barry203"], conversion)),
        ("Sinnoh · Platinum Cyrus", "TRAINER_HORIZON_SINNOH_CYRUS_HQ", morti_sinnoh_actor(campaign["HQCyrus"], conversion)),
        ("Sinnoh League · Cynthia", "TRAINER_HORIZON_SINNOH_CYNTHIA", morti_sinnoh_actor(campaign["LeagueCynthia"], conversion)),
    )
    with tempfile.TemporaryDirectory(prefix="m55a2-portraits-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.init_career(KANTO)
            reports = world["portraits"] | {"cynthia": world["cynthia"]["battle"]}
            for label, symbol, actor in cases:
                game.campaign_actor(actor)
                game.prepare_campaign_party()
                rival = world.get("johto_story", {}).get("trainers", {}).get("BurnedSilver")
                if symbol == "TRAINER_SILVER" and rival:
                    trainer, pic = rival["id"], rival["portrait"]
                else:
                    trainer = world["regional_trainer_ids"][symbol]
                    pic = world["regional_portraits"][symbol]
                picture = ids["TRAINER_PIC_" + pic.upper().replace(" ", "_")]
                # trainerbattle_no_intro through the production script command:
                # skip defeat flag check, play music, continue after victory.
                script = struct.pack("<BBB H III B H III II B", 0x5C, 0x94, 0,
                                     trainer, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
                game.start_fixture(script)
                game.wait(lambda: game.callback("CB2_InitBattle"), label + " battle entry", 2400, A)
                require(game.read("gTrainerBattleParameter", 16, 2) == trainer, label + " wrong opponent")

                def portrait():
                    sprites = game.gba.read(ids["gSprites"], 64 * 68)
                    matches = [sprites[i:i + 68] for i in range(0, len(sprites), 68)
                               if sprites[i + 62] & 5 == 1 and struct.unpack_from("<H", sprites, i + 6)[0] == picture
                               and struct.unpack_from("<I", sprites, i + 28)[0] & ~1 == ids["SpriteCallbackDummy"]]
                    return matches[0] if len(matches) == 1 else None

                game.wait(lambda: portrait() is not None, label + " complete trainer slide-in", 4800)
                game.gba.step(90)  # Finish the challenge text before capturing it.
                sprite = portrait()
                require(sprite is not None, label + " trainer disappeared")
                attr2, = struct.unpack_from("<H", sprite, 4)
                pixels = game.gba.read(0x06010000 + (attr2 & 0x3FF) * 32, 2048)
                front, = struct.unpack("<I", game.gba.read(ids["gTrainerPicInfo"] + picture * 8, 4))
                palette, = struct.unpack("<I", game.gba.read(front + 4, 4))
                require(game.gba.read(0x05000200 + (attr2 >> 12) * 32 + 2, 30) == game.gba.read(palette + 2, 30),
                        label + " displayed palette is corrupt or faded")
                if pic.startswith("Horizon "):
                    slug = pic[8:].lower().replace(" ", "_")
                    require(sha256(pixels).hexdigest() == reports[slug]["pixels_sha256"],
                            label + " displayed pixels differ from the staged donor conversion")
                require(len(set(pixels)) > 8, label + " empty/corrupt front sprite")
                capture(shot, out, "portrait-" + symbol.lower())
                add(checks, label + " live trainer ID, OBJ pixels and palette", trainer=trainer,
                    trainer_pic=picture, pixels_sha256=sha256(pixels).hexdigest())
                game.settle(label + " victory", 25000)
                require(game.read("gBattleOutcome", 8) == 1, label + " did not finish in victory")
            for name, raw_entry, cam_offset in (
                ("cynthia-eterna", sinnoh["gift_registry"]["Cut"], (1, -1)),
                ("cynthia-league", campaign["LeagueCynthia"], (2, 1)),
            ):
                entry = morti_sinnoh_actor(raw_entry, conversion)
                game.campaign_actor(entry)
                # Stand to one side so the player's head cannot hide her coat/feet.
                game.warp(entry["map"], entry["x"] + cam_offset[0], entry["y"] + cam_offset[1])
                actor = game.visible_actor(entry["local_id"], (entry["x"], entry["y"]))
                game.verify_cynthia_field_graphics(actor, entry["map"])
                capture(shot, out, name)
        except ValueError:
            shot().save(out / "portraits-stalled.png")
            raise
        finally:
            game.gba.close()
    return checks


def verify_villain_intros(rom, ids, world, out):
    cases = (
        ("TRAINER_ARCHER", "archer", "EXECUTIVE Archer"),
        ("TRAINER_ARIANA", "ariana", "EXECUTIVE Ariana"),
        ("TRAINER_PETREL", "petrel", "EXECUTIVE Petrel"),
        ("TRAINER_PROTON", "proton", "EXECUTIVE Proton"),
        ("TRAINER_HORIZON_SINNOH_STORY_1936", "galactic_grunt_m", "GALACTIC Grunt"),
        ("TRAINER_HORIZON_SINNOH_STORY_1945", "galactic_grunt_f", "GALACTIC Grunt"),
        ("TRAINER_HORIZON_SINNOH_MARS_WINDWORKS", "mars", "COMMANDER Mars"),
        ("TRAINER_HORIZON_SINNOH_JUPITER_ETERNA", "jupiter", "COMMANDER Jupiter"),
        ("TRAINER_HORIZON_SINNOH_SATURN_VALOR", "saturn", "COMMANDER Saturn"),
        ("TRAINER_HORIZON_SINNOH_CYRUS_HQ", "cyrus", "BOSS Cyrus"),
    )
    checks = []
    with tempfile.TemporaryDirectory(prefix="m58-villain-intros-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            for symbol, slug, name in cases:
                game.gba.reset(game.gba.core)
                game.new_game(KANTO)
                game.at(PROFESSORS[KANTO])
                game.starter_menu(KANTO, 1)
                trainer = world["regional_trainer_ids"][symbol]
                # The engine's trainerbattle_no_intro command reaches the
                # standard native portrait and battle introduction.
                game.start_fixture(struct.pack("<BBB H III B H III II B", 0x5C, 0x94, 0,
                                               trainer, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
                game.wait(lambda: game.callback("CB2_InitBattle"), name + " battle entry", 2400, A)
                widths = assert_battle_intro(game, f"You are challenged by {name}!")
                capture(shot, out, "m58-villain-" + slug)
                add(checks, f"Native {slug} challenge uses {name}", trainer=trainer, widths=widths)
        finally:
            game.gba.close()
    return checks


def verify_field_hints_and_petalburg(rom, ids, out):
    from gba_m56_playtest import _read_flag, _set_hzsv_badges, _set_hzsv_field_actions, load_rom_grid

    checks = []
    with tempfile.TemporaryDirectory(prefix="m58-field-dialogue-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids, WorldMapGame)
        try:
            game.init_career(KANTO)
            game.set_fixture_moves((33, 45, 0, 0))

            def expect_prompt(text, label):
                expected = dialogue_bytes(text) + b"\xff"
                game.wait(lambda: not game.field_control()
                          and game.gba.read(ids["gStringVar4"], len(expected)) == expected, label, 900)
                game.gba.step(260)
                require(not game.field_control() and game.task("Task_HandleYesNoInput") is None,
                        label + " did not leave the denial message open")
                printed = game.gba.read(ids["gStringVar4"], len(expected))
                require(printed == expected, label + " changed to a different message")
                return assert_dialogue_width(game, printed)

            def interact(spot, script=None):
                if script is None:
                    game.at(spot)
                    game.gba.press(A)
                else:
                    game.warp(*spot[:3])
                    game.start_fixture(struct.pack("<BI", ids["SCR_OP_GOTO"], ids[script]))

            rock_climb = "EventScript_UseRockClimb"
            for name, spot, script, acquisition, badge_mask, denial in (
                ("cut", ("MAP_VERMILION_CITY", 18, 22, DOWN), None, 1, 2, "Kanto's Cascade Badge"),
                ("rock-climb", ("MAP_JOHTO_NEW_BARK_TOWN", 20, 12, UP), rock_climb,
                 1 << 9, 128, "Kanto's Earth Badge"),
            ):
                _set_hzsv_field_actions(game, acquisition)
                _set_hzsv_badges(game, (0, 0, 0, 0))
                interact(spot, script)
                widths = expect_prompt(f"You need {denial}.", f"{name} denied without {denial}")
                capture(shot, out, f"m58-{name}-denied")
                add(checks, f"Acquired {name} names {denial} when denied", widths=widths)
                game.settle("close badge hint")

                _set_hzsv_badges(game, (0, badge_mask, 0, 0))
                interact(spot, script)
                game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, f"{name} authorized", 1400, A)
                game.gba.step(40)
                capture(shot, out, f"m58-{name}-authorized")
                game.gba.press(B)
                game.settle("dismiss approved field action")
                add(checks, f"Matching Kanto badge opens the {name} prompt with no HM move")

            from gba_m56_playtest import prepare_sinnoh_cliff
            prepare_sinnoh_cliff(game, rom.read_bytes(), ids, redraw=True)

            _set_hzsv_field_actions(game, 0)
            for badge_mask in (64, 0):
                _set_hzsv_badges(game, (0, 0, 0, badge_mask))
                game.gba.press(A)
                widths = expect_prompt("The cliff is steep.\nA Pokémon may be able to climb it.",
                                       "physical A on the Sinnoh slope without Rock Climb")
                if badge_mask:
                    capture(shot, out, "h04_rockclimb_unacquired_physical")
                add(checks, f"Physical A explains unacquired Rock Climb (Icicle Badge={bool(badge_mask)})",
                    widths=widths)
                game.settle("close Rock Climb message")

            _set_hzsv_field_actions(game, 1 << 9)
            game.gba.press(A)
            widths = expect_prompt("You need Sinnoh's Icicle Badge.", "physical A on the Sinnoh slope without its badge")
            add(checks, "Physical A with acquired Rock Climb shows the Icicle Badge hint", widths=widths)
            game.settle("close Icicle Badge hint")

            _set_hzsv_badges(game, (0, 0, 0, 64))
            game.gba.press(A)
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "physical Rock Climb prompt", 1200, A)
            prompt = dialogue_bytes("The cliff is steep.\nWould you like to use Rock Climb?") + b"\xff"
            require(game.gba.read(ids["gStringVar4"], len(prompt)) == prompt,
                    "Physical A did not open the Rock Climb prompt")
            add(checks, "Physical A with Rock Climb and the Icicle Badge offers to climb")
            game.gba.press(B)
            game.settle("dismiss physical Rock Climb prompt")

            _set_hzsv_badges(game, (0, 0, 0, 0))
            border = ("MAP_KANTO_ROUTE28_LINK", 2, 22, UP)
            interact(border, rock_climb)
            widths = expect_prompt("You need Johto's Rising Badge\nor Kanto's Earth Badge.", "border Rock Climb")
            add(checks, "Border Rock Climb names both valid badges", widths=widths)
            game.settle("close border hint")
            for badges in ((128, 0, 0, 0), (0, 128, 0, 0)):
                _set_hzsv_badges(game, badges)
                interact(border, rock_climb)
                game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "border badge accepted", 1400, A)
                game.gba.press(B)
                game.settle("dismiss border prompt")
                add(checks, "Border Rock Climb accepts " + ("Johto's Rising Badge" if badges[0] else "Kanto's Earth Badge"))

            game.warp("MAP_PALLET_TOWN", 11, 8)
            _set_hzsv_field_actions(game, 0)
            _set_hzsv_badges(game, (0, 4, 0, 0))
            without_fly = game.open_start_action(MENU_WORLD_MAP, confirm=False)
            require(MENU_FLY not in without_fly, "The Thunder Badge alone added Fly to the Start menu")
            game.gba.press(B)
            game.wait(game.field_control, "close Start menu in Pallet Town", 300)
            add(checks, "Pallet Town Start menu omits unacquired Fly even with the Thunder Badge")

            _set_hzsv_field_actions(game, 1 << 1)
            _set_hzsv_badges(game, (0, 0, 0, 0))
            actions = game.open_start_action(MENU_FLY)
            expected = list(without_fly)
            expected.insert(expected.index(MENU_WORLD_MAP), MENU_FLY)
            require(actions == tuple(expected), f"Wrong Start menu action order with Fly: {actions}")
            widths = expect_prompt("You need Kanto's Thunder Badge.", "Fly selected without the Thunder Badge")
            require(game.task("Task_ShowStartMenu") is None and game.read("sStartMenuWindowId", 8) == 0xFF,
                    "The Start menu stayed open during the Fly badge hint")
            capture(shot, out, "h04_fly_start_hint")
            game.settle("close Fly badge hint")
            add(checks, "Selecting Start menu Fly in Pallet Town shows the Thunder Badge hint and restores field control",
                actions=actions, widths=widths)

            _set_hzsv_badges(game, (0, 4, 0, 0))
            require(game.open_start_action(MENU_FLY) == actions, "The Thunder Badge changed Start menu order")
            game.map_screen(False)
            game.gba.press(B)
            game.wait(lambda: game.task("Task_ShowStartMenu") is not None, "Fly map returns to Start menu", 300)
            game.gba.step(20)
            game.gba.press(B)
            game.wait(game.field_control, "close Start menu after canceling Fly", 300)
            add(checks, "Selecting Start menu Fly with the Thunder Badge opens the Fly map")

            for map_id, x, y in (("MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB", 6, 8), ("MAP_ANCIENT_TOMB", 8, 25)):
                game.warp(map_id, x, y)
                require(MENU_FLY not in game.open_start_action(MENU_WORLD_MAP, confirm=False),
                        f"Fly appeared in the Start menu at {map_id}")
                game.gba.press(B)
                game.wait(game.field_control, "close Start menu on a non-flyable map", 300)
                add(checks, f"Start menu omits acquired Fly at {map_id}")

            # The last column is the native FLAG_SYS_REGI*_PUZZLE_COMPLETED flag.
            for name, map_id, tile, action, mask, badge, flag in (
                ("flash", "MAP_ANCIENT_TOMB", (8, 25), 1 << 4, 2, "Knuckle", 0x8B2),
                ("rocksmash", "MAP_DESERT_RUINS", (6, 23), 1 << 5, 4, "Dynamo", 0x8B0),
            ):
                game.warp(map_id, *tile)
                game.face_for_step(DOWN)
                closed_door = game.map_entry((8, 20))
                require(not _read_flag(game, flag), f"{map_id} puzzle was already completed")

                _set_hzsv_field_actions(game, 0)
                _set_hzsv_badges(game, (0, 0, mask, 0))
                game.gba.press(A)
                game.gba.step(120)
                require(game.field_control() and not _read_flag(game, flag)
                        and game.map_entry((8, 20)) == closed_door, f"{map_id} reacted without the acquired action")
                add(checks, f"Physical A at {map_id} leaves the puzzle closed without the acquired action", tile=tile)

                _set_hzsv_field_actions(game, action)
                _set_hzsv_badges(game, (0, 0, 0, 0))
                game.gba.press(A)
                widths = expect_prompt(f"You need Hoenn's {badge} Badge.", f"{map_id} badge hint")
                require(not _read_flag(game, flag) and game.map_entry((8, 20)) == closed_door,
                        f"{map_id} puzzle opened before earning its badge")
                capture(shot, out, f"h04_tomb_{name}_hint")
                game.settle("close tomb badge hint")
                add(checks, f"Physical A at {map_id} shows the {badge} Badge hint and restores field control",
                    tile=tile, widths=widths)

                _set_hzsv_badges(game, (0, 0, mask, 0))
                game.gba.press(A)
                game.wait(lambda: _read_flag(game, flag) and game.field_control(), f"{map_id} puzzle opens", 900)
                require(game.map_entry((8, 20)) != closed_door, f"{map_id} puzzle flag set without opening the door")
                add(checks, f"Physical A opens the {map_id} puzzle with the acquired action and {badge} Badge", tile=tile)

            game.warp("MAP_PETALBURG_CITY_GYM", 4, 4)
            for speaker, label, page in (
                ("norman", "WallyThankYouAndNormanGivesPokeBall", 1),
                ("berke", "BerkePostBadge", 0),
            ):
                pointer = ids["PetalburgCity_Gym_Text_" + label]
                text = game.gba.read(pointer, 256)
                widths = assert_dialogue_width(game, text)
                game.start_fixture(struct.pack("<BBIBBB", ids["SCR_OP_LOCKALL"], ids["SCR_OP_MESSAGE"], pointer,
                                               ids["SCR_OP_WAITMESSAGE"], ids["SCR_OP_WAITBUTTONPRESS"],
                                               ids["SCR_OP_RELEASEALL"]))
                game.gba.step(380)
                if page:
                    game.gba.press(A)
                    game.gba.step(390)
                capture(shot, out, f"m58-petalburg-{speaker}")
                game.settle("close Petalburg dialogue")
                add(checks, f"Petalburg {speaker.title()} renders linked dialogue within 208 pixels", widths=widths)
        finally:
            game.gba.close()
    return checks


def save_at_summit(private, ids, out, *, legacy):
    from gba_m56_playtest import _set_hzsv_badges, _set_hzsv_field_actions

    game, shot = open_game(private, ids)
    try:
        game.new_game(KANTO)
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 1)
        _set_hzsv_badges(game, (255,) * 4)
        _set_hzsv_field_actions(game, 1 << 9)
        game.warp("MAP_JOHTO_MT_SILVER_SUMMIT", 10, 9 if legacy else 10)
        if not legacy:
            game.walk_opening("U")
        require(game.tile() == (10, 9), f"Summit Save fixture moved to {game.tile()}")
        saved = native_save(game)
        game.gba.step(30)
        if not legacy:
            capture(shot, out, "m58-summit-saved")
        return saved, os.getpid()
    finally:
        game.gba.close()


def continue_at_summit(private, ids, before, out, *, legacy):
    game, shot = open_game(private, ids)
    try:
        after = Game.continue_game(game)
        expected = (10, 10) if legacy else (10, 9)
        require(game.map_is("MAP_JOHTO_MT_SILVER_SUMMIT") and game.tile() == expected,
                f"Summit Continue returned to {game.tile()}, expected {expected}")
        require(after == before | {"position": expected} and game.badges() == [255] * 4
                and struct.unpack_from("<H", game.record(), 404)[0] == 1 << 9,
                "Summit Continue changed the saved HZSV or FLASH generation")
        game.gba.step(35)
        capture(shot, out, "m58-summit-legacy-loaded" if legacy else "m58-summit-loaded")
        return os.getpid()
    finally:
        game.gba.close()


def verify_summit_continue(rom, ids, out, *, old_rom=None, old_ids=None):
    with tempfile.TemporaryDirectory(prefix="m58-summit-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(old_rom or rom, private)
        legacy = old_rom is not None
        saved, write_pid = fresh_process(save_at_summit, private, old_ids or ids, out, legacy=legacy)
        if legacy:
            shutil.copyfile(rom, private)
        read_pid = fresh_process(continue_at_summit, private, ids, saved, out, legacy=legacy)
        require(write_pid != read_pid, "Summit Continue reused the saving process")
        checks = []
        add(checks, "Legacy M4 summit cliff relocates on M5 Continue" if legacy
            else "Current Mt. Silver (10,9) survives cold Continue with 32 badges and Rock Climb",
            saved=saved["position"], continued=(10, 10) if legacy else (10, 9),
            write_pid=write_pid, read_pid=read_pid)
        return checks


def save_spear_companion_victories(private, ids, world, campaign, out):
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.init_career(KANTO)
        game.campaign_flag(SINNOH, campaign["SummitGrunts"]["prerequisite"], True)
        for label, (x, y, facing) in (("SummitGrunts", (15, 33, UP)), ("SpearTag", (15, 23, UP))):
            story = campaign[label]
            lead, companion = [actor for actor in world["overworld_actors"]
                               if actor["map"] == SPEAR_PILLAR and actor["script"] == story["script"]]
            game.warp(SPEAR_PILLAR, x, y)
            game.face_for_step(facing)
            require(game.flag(SINNOH, story["prerequisite"]) and not game.flag(SINNOH, story["receipt"]),
                    f"{label} fixture did not unlock the original battle")
            for actor in (lead, companion):
                game.visible_actor(actor["local_id"], (actor["x"], actor["y"]))
            if label == "SpearTag":
                checks.append(verify_barry_partner(game, shot, ids, world, story, (lead, companion), out))
            else:
                game.battle(label, story["opponents"][0])
            require(game.flag(SINNOH, story["receipt"])
                    and all(game.object_tile(actor["local_id"]) is None for actor in (lead, companion)),
                    f"{label} via its companion did not record victory and remove both actors")
            game.warp(SPEAR_PILLAR, x, y)
            require(all(game.object_tile(actor["local_id"]) is None for actor in (lead, companion)),
                    f"{label} actors reappeared after the map reloaded")
            add(checks, f"Spear Pillar {label} via companion removes both actors through reload",
                lead=lead["local_id"], companion=companion["local_id"])
        return checks, native_save(game), os.getpid()
    finally:
        game.gba.close()


def continue_spear_companion_victories(private, ids, before, actors, receipts):
    game, _ = open_game(private, ids)
    try:
        require(Game.continue_game(game) == before and game.map_is(SPEAR_PILLAR),
                "Cold Continue lost the saved Spear Pillar victories")
        require(all(game.flag(SINNOH, receipt) for receipt in receipts)
                and all(game.object_tile(local_id) is None for local_id in actors),
                "Cold Continue restored defeated Spear Pillar actors")
        return os.getpid()
    finally:
        game.gba.close()


def verify_spear_companion_battles(rom, ids, conversion, out):
    world = conversion["m5_world"]
    campaign = conversion["m4_sinnoh_runtime"]["campaign_registry"]["actors"]
    receipts = [campaign[label]["receipt"] for label in ("SummitGrunts", "SpearTag")]
    scripts = {campaign[label]["script"] for label in ("SummitGrunts", "SpearTag")}
    actors = [actor["local_id"] for actor in world["overworld_actors"]
              if actor["map"] == SPEAR_PILLAR and actor["script"] in scripts]
    with tempfile.TemporaryDirectory(prefix="m55a3-spear-victories-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        checks, before, write_pid = fresh_process(save_spear_companion_victories, private, ids, world, campaign, out)
        read_pid = fresh_process(continue_spear_companion_victories, private, ids, before, actors, receipts)
        require(write_pid != read_pid, "Spear Pillar Continue reused the saving process")
        add(checks, "Spear Pillar's four defeated actors stay gone on cold Continue",
            actors=actors, write_pid=write_pid, read_pid=read_pid)
        return checks


def portrait_contact_sheet(out):
    cases = (
        ("Kanto · FRLG Brock", "trainer_horizon_kanto_brock"),
        ("Kanto · HGSS Janine", "trainer_horizon_kanto_janine"),
        ("Johto · HGSS Falkner", "trainer_falkner"),
        ("Johto · HGSS Silver", "trainer_silver"),
        ("Indigo · HGSS Karen", "trainer_karen"),
        ("Johto · HGSS Archer", "trainer_archer"),
        ("Sinnoh · Platinum Roark", "trainer_horizon_sinnoh_roark"),
        ("Sinnoh · Platinum Barry", "trainer_horizon_sinnoh_barry_203"),
        ("Sinnoh · Platinum Cyrus", "trainer_horizon_sinnoh_cyrus_hq"),
        ("Sinnoh League · Cynthia", "trainer_horizon_sinnoh_cynthia"),
        ("Eterna City · Cynthia overworld", "cynthia-eterna"),
        ("Sinnoh League · Cynthia overworld", "cynthia-league"),
        ("Spear Pillar · Barry partner back sprite", "barry-partner"),
    )
    sheet = Image.new("RGB", (3 * 736, 5 * 516), (238, 240, 243))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 20)
    except OSError:
        font = ImageFont.load_default()
    for i, (label, name) in enumerate(cases):
        x, y = i % 3 * 736 + 8, i // 3 * 516 + 28
        filename = name if name.startswith(("cynthia-", "barry-partner")) else "portrait-" + name
        with Image.open(out / (filename + ".png")) as frame:
            sheet.paste(frame.resize((720, 480), Image.Resampling.NEAREST), (x, y))
        draw.text((x, y - 24), label, fill=(20, 25, 30), font=font)
    sheet.save(out / "m55a2_ingame_sheet.png")


def johto_career(game, checks, story):
    actors = game.symbols["story_actors"]
    game.new_game(JOHTO)
    require(game.badges() == [0] * 4 and game.record()[13:16] == b"\x00\x01\x00",
            "Career did not start from a clean New Game at content epoch 1")
    game.at(PROFESSORS[JOHTO])
    game.starter_menu(JOHTO, 1)
    train(game)
    from gba_m84_verify import clear_ordinary
    clear_ordinary(game)
    game.interact_at(("MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE", 5, 5, UP), "Mr. Pokémon's Mystery Egg")
    game.warp("MAP_JOHTO_CHERRYGROVE_CITY", 64, 9)
    game.battle("Cherrygrove Silver", SILVER, key=RIGHT)
    game.interact_at(PROFESSORS[JOHTO], "return the Mystery Egg to Elm")
    require(game.flag(JOHTO, 228), "Elm's prologue did not complete")

    tower = "MAP_JOHTO_SPROUT_TOWER_3F"
    game.interact_at((tower, 11, 7, UP), "Sprout Tower Silver")
    game.warp(tower, 11, 4)
    game.face_for_step(UP)
    game.battle("Elder Li", ELDER_LI)
    before = game.badges()
    game.campaign_actor(actors["Falkner"])
    game.battle("Falkner", FALKNER)
    game.badge(checks, JOHTO, 0, "Falkner", before)

    def fight(name, trainer=None):
        game.campaign_actor(actors[name])
        game.battle(name, trainer)

    def leader(index, name, trainer):
        before = game.badges()
        fight(name, trainer)
        game.badge(checks, JOHTO, index, name, before)

    fight("Proton", 872)
    leader(1, "Bugsy", 865)
    leader(2, "Whitney", 866)
    game.scene(actors["Florist"])
    fight("Sudowoodo")
    fight("BurnedSilver", story.get("trainers", {}).get("BurnedSilver", {}).get("id", SILVER))
    game.scene(actors["Suicune"])
    leader(3, "Morty", 867)
    game.scene(actors["Surf"])

    game.interact_at(("MAP_JOHTO_CIANWOOD_CITY_GYM", 9, 4, UP), "Chuck's waterfall switch")
    leader(4, "Chuck", 868)
    for name in ("LighthouseJasmine", "Pharmacy", "LighthouseJasmine"):
        game.scene(actors[name])
    leader(5, "Jasmine", 869)
    game.repel_warp("MAP_JOHTO_LAKE_OF_RAGE", 32, 35)
    game.face_for_step(UP)
    game.gba.press(A)
    game.yes("Surf on the Lake of Rage", advance=True)
    game.settle("Surf to the Lake of Rage")
    game.walk_opening("U" * 5)
    game.battle("Red Gyarados")
    game.run_fixture(struct.pack("<BHH", SETVAR, 0x4021, 0))  # End the Lake of Rage Repel fixture.
    game.scene(actors["RageLance"])
    fight("Petrel", 873)
    fight("Ariana", 874)
    for i in range(1, 7):
        fight(f"Electrode{i}")
    leader(6, "Pryce", 870)
    fight("Archer", 875)
    before = game.badges()
    fight("Clair", 871)
    require(game.badges() == before, "Clair awarded the Rising Badge before the Den trial")
    game.campaign_actor(actors["Elder"])
    game.gba.press(A)
    questions = ("care", "respect", "trust") if story else ("care",)
    for question in questions:
        game.yes(f"the Dragon's Den Elder's question about {question}", advance=True)
    game.settle("Dragon's Den Rising Badge", 4800)
    game.badge(checks, JOHTO, 7, "Clair and the Elder", before)
    game.at(PROFESSORS[JOHTO])
    game.grant_pass(JOHTO)


def kanto_career(game, registry, checks, trainers, *, two_locks=False):
    from gba_m83_verify import clear_gym_floor

    actors = registry["actors"]
    game.at(game.piers[JOHTO])
    game.sail(JOHTO, KANTO, first=True)
    game.at(PROFESSORS[KANTO])
    game.starter_menu(KANTO, 0)
    clear_gym_floor(game, trainers)
    for index, name in enumerate(("Brock", "Misty", "Surge", "Erika", "Janine", "Sabrina", "Blaine", "Blue")):
        if name == "Surge":
            game.scene(actors["Cut"])
            game.campaign_portal("MAP_VERMILION_CITY", actors[name]["map"])
            if two_locks:
                # Both switches must be pressed without leaving the room.
                def check_bin(index):
                    require(1 <= index <= 15, f"Invalid Vermilion switch {index}")
                    row, col = divmod(index - 1, 5)
                    morti_gym_interact(game, (1 + 2 * col, 11 + 2 * row))

                check_bin(1)
                first = game.save_variable(0x400C)
                if first != 1:
                    check_bin(first)
                check_bin(game.save_variable(0x400D))
                require(game.flag(KANTO, 212), "Vermilion locks did not open")
            else:
                game.interact_at((actors[name]["map"], 5, 11, UP), "Vermilion Gym breaker")
        if name == "Sabrina":
            game.campaign_actor(actors["MoonRocket"])
            game.battle("Mt. Moon Rocket")
            game.interact_at(("MAP_CELADON_CITY_GAME_CORNER", 11, 2, UP), "Celadon Rocket poster")
            game.scene(actors["LiftKey"])
            game.campaign_actor(actors["HideoutBoss"])
            game.battle("Celadon Hideout boss")
            game.scene(actors["CardKey"])
            game.campaign_actor(actors["SilphBoss"])
            game.battle("Silph Co. boss")
            require(game.flag(KANTO, registry["flags"]["SILPH"]), "The Silph rescue did not open Sabrina's Gym")
            game.campaign_portal("MAP_SAFFRON_CITY", actors[name]["map"])
        if name == "Blue":
            game.campaign_portal("MAP_VIRIDIAN_CITY", actors[name]["map"])
        before = game.badges()
        game.campaign_actor(actors[name])
        code = "LT_SURGE" if name == "Surge" else name.upper()
        game.battle(name, registry["trainer_slots"]["TRAINER_HORIZON_KANTO_" + code]["global_id"])
        game.badge(checks, KANTO, index, name, before)
    game.interact_at(PROFESSORS[KANTO], "learn Rock Climb from Oak")
    require(struct.unpack_from("<H", game.record(), 404)[0] & (1 << 9), "Oak did not teach Rock Climb")


def hoenn_career(game, checks, trainer_data):
    game.at(game.piers[KANTO])
    game.sail(KANTO, HOENN, first=True)
    game.visit_hoenn()
    ids = {row["name"]: row["trainer_id"] for row in trainer_data["trainers"]}
    for index, (name, room, x, y) in enumerate(HOENN_GYMS):
        before = game.badges()
        game.campaign_actor(dict(map=room, x=x, y=y, script=name))
        game.battle(name, ids[name], double=name == "Tate & Liza")
        game.badge(checks, HOENN, index, name, before)
        if name == "Norman":
            game.wait(lambda: game.field_control() and game.save_variable(0x4057) == 5,
                      "Wally's father awards Surf after Norman", 4800, A)

    center = "MAP_EVER_GRANDE_CITY_POKEMON_LEAGUE_1F"
    hall = "MAP_EVER_GRANDE_CITY_HALL5"
    game.interact_at((center, 9, 3, UP), "Ever Grande's eight-badge door guard")
    game.campaign_portal(center, hall)
    for index, name in enumerate(HOENN_ELITE):
        room = f"MAP_EVER_GRANDE_CITY_{name.upper()}S_ROOM"
        game.campaign_portal(hall, room)
        game.wait(lambda: game.field_control() and game.save_variable(0x409C) == index + 1,
                  name + " entrance scene", 1800)
        game.face_actor(6, 5)
        game.battle(name, ids[name])
        # The victory script opens this door in the live grid.
        require(not game.map_entry((6, 2)) & 0xC00, f"{name} did not open the north door")
        game.walk_to((6, 3))
        game.face_for_step(UP)
        game.gba.step(24, UP)
        hall = f"MAP_EVER_GRANDE_CITY_HALL{index + 1}"
        game.wait(lambda: game.map_is(hall) and game.field_control(), name + " north exit", 1800)
    game.prepare_campaign_party()
    game.start_wallace()
    game.finish_wallace()
    game.finish_credits(game.read("gSaveCounter") + 1)
    require(game.record()[13] == 2, "Wallace and the Hoenn Hall did not earn the first qualification")
    add(checks, "career qualification Hoenn League Wallace", qualifications=2)


def red_career(game, registry, checks, maps=None):
    red = registry["actors"]["Red"]
    gatehouse = "MAP_JOHTO_VICTORY_ROAD_GATEHOUSE"
    game.campaign_portal(gatehouse, "MAP_JOHTO_VICTORY_ROAD_1F")
    game.prepare_campaign_party()
    game.indigo_run()
    require(game.flag(JOHTO, 212) and game.record()[13] == 2, "Indigo did not earn the Mt. Silver gate")
    game.campaign_portal(gatehouse, "MAP_KANTO_ROUTE28_LINK")
    # M9.2 restores the complete cave climb before the original summit.
    if maps is not None:
        from gba_m92_verify import journey
        journey(game, maps, red["map"])
    else:
        game.campaign_portal("MAP_KANTO_ROUTE28_LINK", red["map"])
    # HnS MtSilver_SummitDay_hns provides a continuous open snow path up to Red at (10, 6).
    red_tile = game.object_tile(1) or (10, 6)
    steps_north = max(0, game.tile()[1] - (red_tile[1] + 1))
    if steps_north:
        game.walk_opening("U" * steps_north)
    game.face_for_step(UP)
    game.battle("Mt. Silver Red", registry["trainer_slots"]["TRAINER_HORIZON_KANTO_RED"]["global_id"])
    require(game.record()[13] == 3, "Mt. Silver Red did not award the second qualification")
    add(checks, "career qualification Indigo League and Mt. Silver Red", qualifications=3,
        hall_dialogue="HorizonM4_Text_IndigoHall")


def sinnoh_sunyshore_story(game, conversion, checks):
    runtime = conversion["m4_sinnoh_runtime"]
    actors = {k: morti_sinnoh_actor(v, conversion) for k, v in runtime["campaign_registry"]["actors"].items()}
    # Debrief is now dispatched by the permanent professor at his usual desk.
    actors["RowanDebrief"] = morti_sinnoh_actor(actors["RowanDebrief"] | {"script": "HorizonM3_Rowan"}, conversion)
    rooms = runtime["maps"]
    by_header = {row["header"]: key for key, row in rooms.items()}

    def story(label):
        actor = actors[label]
        if actor["opponents"]:
            game.campaign_actor(actor)
            game.battle(label, actor["opponents"][0])
        else:
            game.scene(actor)
        require(game.flag(SINNOH, actor["receipt"]), f"Sinnoh story did not record {label}")

    for label in (
        "JubilifeTag", "MeadowGrunt", "WorksKey", "WindworksMars", "Cheryl", "EternaJupiter",
        "VeilstoneTag", "MarshBomb", "Chase213", "SecretPotion", "Psyduck", "OldCharm",
        "CelesticGrunt", "Mural", "CelesticCyrus", "Library", "ValorSaturn", "VerityMars",
        "AcuityWitness", "StorageKey", "GalacticKey", "Assembly", "HQCyrus", "HQSaturn",
        "ReleaseTrio", "SummitGrunts", "SpearTag",
    ):
        story(label)
        if label == "Cheryl":
            # Step directly across Eterna Forest's east exit (70, 27) into Route 205 North without
            # portal()'s preliminary probe warp onto (70, 27), which parks escort Cheryl on the exit tile.
            game.warp(actors[label]["map"], 69, 27)
            game.face_for_step(RIGHT)
            game.gba.step(45, RIGHT)
            game.wait(lambda: game.map_is(by_header["ROUTE_205_NORTH"]) and game.field_control(),
                      "Eterna Forest Cheryl exit -> Route 205 North", 1200)

    gifts = {k: morti_sinnoh_actor(v, conversion) for k, v in runtime["gift_registry"].items()}
    game.scene(gifts["Strength"])
    require(game.record()[404] & (1 << 3), "Riley did not grant Strength for the Distortion World")
    for i, (x, hole) in enumerate(((8, 6), (12, 12), (16, 18))):
        room = by_header[f"DISTORTION_WORLD_B{i + 3}F"]
        game.warp(room, x, 15)
        for y in range(15, 11, -1):
            gym_interact(game, (x, y))
        if hole < x:
            for step in range(x - hole):
                gym_interact(game, (x + 1 - step, 10), LEFT)
        elif hole > x:
            for step in range(hole - x):
                gym_interact(game, (x - 1 + step, 10), RIGHT)
        require(game.flag(SINNOH, 192 + i), "Distortion World did not accept a boulder delivery")
    story("DistortionCyrus")
    story("DistortionCynthia")
    giratina = actors["Giratina"]
    approach = by_header["DISTORTION_WORLD_B7F"]
    game.portal(approach, rooms[approach]["warps"][1], giratina["map"])
    game.campaign_actor(giratina)
    game.battle("Origin Giratina")
    require(game.flag(SINNOH, 197), "The Giratina battle did not resolve the Distortion World")
    story("SpringCynthia")
    story("RowanDebrief")
    add(checks, "career Galactic and Distortion World story opened Sunyshore")


def sinnoh_gyms(game, conversion, checks):
    if "sinnoh_parity" in conversion["m5_world"]:
        from gba_m85_verify import clear_sinnoh
        clear_sinnoh(game)
    runtime = conversion["m4_sinnoh_runtime"]
    registry = runtime["gym_registry"]
    actors = {k: morti_sinnoh_actor(v, conversion) for k, v in registry["actors"].items()}
    for label in ("MineRoark", "ContestFantina"):
        game.scene(actors[label])
    leader_approaches = {
        "Roark": (6, 6),
        "Gardenia": (6, 5),
        "Fantina": (5, 4),
        "Maylene": (4, 4),
        "Wake": (8, 6),
        "Byron": (2, 3),
        "Candice": (8, 3),
        "Volkner": (5, 3),
    }
    for gym in registry["gyms"]:
        badge, name, room = gym["badge"], gym["name"], gym["map"]
        before = game.badges()
        if name in ("Roark", "Gardenia"):
            game.warp(room, 6, 13 if name == "Roark" else 17)
            prefix, count, first_id = ("TerraceTrainer", 2, 1970) if name == "Roark" else ("ClockTrainer", 3, 1967)
            for i in range(count):
                actor = actors[prefix + str(i)]
                key = approach_gym_trainer(game, actor, first_id+i)
                game.battle(prefix + str(i), first_id + i, key=key)
        elif name == "Fantina":
            rooms = ("MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
                     "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
                     "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_2", room)
            game.warp(rooms[0], 5, 6)
            for i, destination in enumerate(rooms[1:]):
                morti_gym_interact(game, (5, 6))
                x = 3 if i == 1 else 5
                morti_gym_walk(game, (x, 3))
                game.probe_step(checks, f"career Fantina lit door {i + 1}", UP, destination,
                                (5, 7), 0, facing=DOWN, settle=180)
        elif name == "Maylene":
            game.warp(room, 5, 26)
            for x in (8, 11):
                for y in (17, 15, 13):
                    morti_gym_interact(game, (x, y))
        elif name == "Wake":
            game.warp(room, 8, 17)
            for point, facing, x in (((3, 17), UP, 3), ((8, 11), RIGHT, 8), ((13, 9), RIGHT, 13)):
                morti_gym_interact(game, point, facing)
                if game.tile() != (x, 9):
                    morti_gym_walk(game, (x, 9))
        elif name == "Byron":
            enter_canalave_gym(game, conversion)
        elif name == "Candice":
            game.warp(room, 8, 24)
            for i, x in enumerate((6, 10)):
                morti_gym_walk(game, (x, 20))
                game.probe_step(checks, f"career Candice snowball {i + 1}", UP, room, (x, 8), 3, settle=240)
                if i == 0:
                    game.probe_step(checks, "career Candice return slide", DOWN, room, (x, 20), 3, settle=240)
        elif name == "Volkner":
            sinnoh_sunyshore_story(game, conversion, checks)
            for label in ("Flint", "LighthouseVolkner"):
                game.scene(actors[label])
            rooms = [f"MAP_SINNOH_SUNYSHORE_CITY_GYM_ROOM_{i}" for i in (1, 2, 3)]
            game.warp(rooms[0], 4, 19)
            for i, x in enumerate((4, 7, 1)):
                for _ in range(i + 1):
                    morti_gym_interact(game, (5, 17))
                morti_gym_walk(game, (x, 8))
                game.probe_step(checks, f"career Volkner gear bridge {i + 1}", UP, rooms[i], (x, 7), 3)
                if i < 2:
                    morti_gym_walk(game, (4, 3))
                    game.face_for_step(UP)
                    game.gba.press(UP, 8)
                    game.wait(lambda: game.map_is(rooms[i + 1]) and game.field_control(),
                              "Volkner next gear room", 1800)
        morti_gym_walk(game, leader_approaches[name])
        game.face_for_step(UP)
        game.battle(name, 1904 + badge)
        game.badge(checks, SINNOH, badge, name, before)


def sinnoh_league(game, conversion, checks, shot, out):
    runtime = conversion["m4_sinnoh_runtime"]
    gym = {k: morti_sinnoh_actor(v, conversion) for k, v in runtime["gym_registry"]["actors"].items()}
    actors = {k: morti_sinnoh_actor(v, conversion) for k, v in runtime["campaign_registry"]["actors"].items()}
    names = runtime["campaign_registry"]["league"]
    center = actors["LeagueEntry"]["map"]
    game.campaign_actor(gym["BarryLeague"])
    game.battle("Sinnoh League Barry", 1921)
    game.scene(actors["LeagueEntry"])
    require(game.save_variable(0x40DC) == 0x100, "Sinnoh League did not open its first round")
    previous = center
    for i, name in enumerate(names):
        actor = actors["League" + name]
        lift = f"MAP_SINNOH_POKEMON_LEAGUE_ELEVATOR_TO_{'CHAMPION' if name == 'Cynthia' else name.upper()}_ROOM"
        game.campaign_portal(previous, lift)
        game.campaign_portal(lift, actor["map"])
        game.campaign_actor(actor)
        intro = REGIONAL_CHAMPION_INTROS["Cynthia"][1] if name == "Cynthia" else None
        game.battle("Sinnoh League " + name, 1912 + i, intro=intro)
        require(game.save_variable(0x40DC) == (0x8105 if name == "Cynthia" else 0x101 + i),
                f"Sinnoh League did not advance after {name}")
        previous = actor["map"]

    require(game.record()[13] == 3, "Cynthia granted qualification before the regional Hall")
    hallway = "MAP_SINNOH_POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME"
    hall = actors["HallOfFame"]
    game.campaign_portal(previous, hallway)
    game.campaign_portal(hallway, hall["map"])
    game.campaign_actor(hall)
    game.gba.press(A)
    game.wait(lambda: game.callback("CB2_DoHallOfFameScreen"), "Sinnoh Hall of Fame", 2400, A)
    require(game.record()[13] == 7, "Sinnoh Hall did not award the third qualification")
    game.wait(lambda: game.task("Task_Hof_DisplayPlayer") is not None, "Sinnoh Hall team presentation", 8000, A)
    game.gba.step(320)
    assert_hall_caption(game, shot(), world=False)
    capture(shot, out, "m58-sinnoh-league-hall")
    add(checks, "Sinnoh Hall displays LEAGUE CHAMPION!")
    game.wait(lambda: game.task("Task_CreditsTheEnd6") is not None, "Sinnoh Hall credits", 40000, A)
    game.gba.press(A)
    Game.continue_game(game)
    require(game.map_is(center) and game.record()[13] == 7 and game.badges() == [255] * 4,
            "Sinnoh Hall Continue lost the continuous career")
    add(checks, "career qualification Sinnoh League Cynthia and Hall", qualifications=7)


def play_career(private, ids, conversion, trainer_data, out):
    game, shot = open_game(private, ids, CareerGame)
    checks = []
    try:
        kanto = conversion["m4_kanto"]["campaign"]
        sinnoh = conversion["m4_sinnoh_runtime"]
        envoy = conversion["m5_world"]["envoys"][3]
        johto_career(game, checks, conversion["m5_world"].get("johto_story", {}))
        kanto_career(game, kanto, checks, conversion["m5_world"]["kanto_living"]["trainers"],
                     two_locks="m165" in conversion["m5_world"])
        hoenn_career(game, checks, trainer_data)
        maps = None
        if conversion["m5_world"].get("johto_m92"):
            from gba_m85_verify import LinkedMaps
            maps = LinkedMaps(private.read_bytes(), private.with_suffix(".elf").read_bytes(), ids)
        red_career(game, kanto, checks, maps)
        game.prepare_campaign_party()
        game.at(game.piers[HOENN])
        game.sail(HOENN, SINNOH, first=True)
        game.visit_sinnoh(from_left=False)
        sinnoh_gyms(game, conversion, checks)

        require(game.badges() == [255] * 4 and game.record()[13] == 3, "Expected 32 badges and two qualifications")
        game.envoy(envoy)
        game.refusal(3)
        add(checks, "career Envoy refusal at 32 badges and two qualifications", badges=32, target=74)
        sinnoh_league(game, conversion, checks, shot, out)
        # Read the production total and target through the same linked special
        # used by the Envoy. The boarding offer itself is checked separately.
        game.run_fixture(struct.pack("<BH", 0x25, ids["SPECIAL_HorizonM5_SpecialQualificationNumbers"]))
        for index, value in ((1, 32), (2, 78)):
            expected = encoded(str(value)) + b"\xff"
            require(game.gba.read(ids[f"gStringVar{index}"], len(expected)) == expected,
                    f"Production qualification special did not report {value}")
        game.envoy(envoy)
        game.wait(lambda: game.message_is("HorizonWorld_BoardText"), "Envoy's first boarding offer", 1200)
        game.yes("career Stadium charter offer", advance=True)
        game.settle("career World Stadium arrival")
        game.check_boarding(envoy)
        game.enter_lobby()
        add(checks, "career Stadium charter at 32 badges and three qualifications", badges=32, target=78)

        game.register()
        for contender, room in zip(CANONICAL, stadium.MAP_IDS[1:5], strict=True):
            game.round(contender, room, shot, out)
            add(checks, f"career canonical {contender}")
        require(game.map_id == 0x5305, "The canonical career did not reach Hall of Champions")
        game.ceremony(shot, out, 1)
        add(checks, "career Hall of Champions, first prizes, Hall of Fame and Title #1")
        before, save = game.checkpoint(private, out, "continuous-career-title-1")
        require(before["badges"] == [255] * 4 and before["qualifications"] == 7 and before["titles"] == 1,
                "Final career save does not contain all 32 badges, the three qualifications and title #1")
        return checks, before, save, os.getpid()
    except ValueError:
        shot().save(out / "career-stalled.png")
        raise
    finally:
        game.gba.close()


# Authentic M4 walkable departure tiles for maps whose layouts were overhauled in M5.5g/M5.5h.
_M4_RELOCATED_ENVOY_SAVES = {
    "MAP_JOHTO_OLIVINE_HARBOR": (27, 23),
    "MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F": (11, 23),
}


def save_at_future_envoy(private, ids, envoy, follower_on_tile, retired_attendant=False, player_on_tile=False):
    game, _ = open_game(private, ids)
    try:
        game.new_game(JOHTO)
        SinnohRuntimeGame.at(game, _M4_ELM_SPOT)
        game.starter_menu(JOHTO, 1)
        relocated = envoy["header"] in _M4_RELOCATED_ENVOY_SAVES
        if relocated:
            game.warp(envoy["header"], *_M4_RELOCATED_ENVOY_SAVES[envoy["header"]])
            key = UP
        else:
            dx, dy = [p - a for p, a in zip(envoy["position"], envoy["approach"], strict=True)]
            key = STEP[dx, dy]
            game.warp(envoy["header"], *envoy["approach"])
            if follower_on_tile or player_on_tile:
                game.walk_to(envoy["position"])
                if not player_on_tile:
                    game.walk_to(envoy["approach"])
                else:
                    key = STEP[-dx, -dy]
        game.face_for_step(key)
        expected = (10, 12) if retired_attendant else None
        require(game.object_tile(envoy["local_id"]) == expected, "Source ROM has the wrong Canalave attendant state")
        if follower_on_tile:
            require(game.object_tile(FOLLOWER) == tuple(envoy["position"]),
                    "Canalave regression save did not place the follower on the future Envoy tile")
        snapshot = native_save(game)
        require(game.field_state()["facing"] == DIRECTIONS[key], "The M4 writer did not face the future Envoy")
        return snapshot, DIRECTIONS[key], os.getpid()
    finally:
        game.gba.close()


def continue_at_restored_envoy(private, ids, envoy, before, facing, label, out, follower_on_tile, player_on_tile=False):
    game, shot = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        require(state["save_counter"] == before["save_counter"] and game.record() == bytes.fromhex(before["hzsv"]),
                "Envoy restore changed the saved career")
        player = game.field_state()
        approach, position = tuple(envoy["approach"]), tuple(envoy["position"])
        relocated = envoy["header"] in _M4_RELOCATED_ENVOY_SAVES
        require(player["position"] == player["object_position"] and player["map_id"] == ids[envoy["header"]],
                f"Continue player and camera disagree on {envoy['header']}: {player}")
        require(game.object_tile(FOLLOWER) != position, "Follower overlaps the Envoy on Continue")
        approach_steps = deferred_spawn_steps = 0
        if relocated:
            layout = game.read("gMapHeader")
            width, height = struct.unpack("<II", game.gba.read(layout, 8))
            cx, cy = player["position"]
            landing = game.compiled_warps(envoy["header"])[0][0]
            require((cx, cy) == (landing["x"], landing["y"]) and 0 <= cx < width and 0 <= cy < height
                    and not (game.map_entry((cx, cy)) & 0xC00),
                    f"M4 to M5 Envoy relocation did not land on the walkable entrance: {player}")
            approach_steps = game.face_actor(*position, approach)
        else:
            saved_tile = position if player_on_tile else approach
            require(player["facing"] == facing and player["position"] == saved_tile,
                    f"Continue changed the saved Envoy approach: {player}")
        if player_on_tile:
            require(game.object_tile(envoy["local_id"]) is None, "Envoy entered the saved player's tile")
            game.gba.press(RIGHT)
            game.wait(lambda: game.field_state()["settled"] and game.tile() == approach
                      and game.object_tile(envoy["local_id"]) == position, "Envoy spawns once the player steps off", 300)
            deferred_spawn_steps = 1
            game.face_for_step(LEFT)
            for _ in range(120):
                require(game.object_tile(FOLLOWER) != position, "Follower overlaps the deferred Envoy")
                game.gba.step()
            actor = game.gba.read(ids["gObjectEvents"], 16 * 36)
            require(any(actor[i] & 1 and actor[i + 8] == FOLLOWER and actor[i + 1] & 0x20
                        for i in range(0, len(actor), 36)) and game.object_tile(FOLLOWER) == approach,
                    "Follower was not tucked onto the player")
        require(game.object_tile(FOLLOWER) != position, "Follower overlaps the restored Envoy")
        game.visible_actor(envoy["local_id"], envoy["position"])
        capture(shot, out, label)
        game.gba.step(1, A)
        interaction = ("after M4 to M5 relocation" if relocated else
                       "after deferred spawn" if player_on_tile else "from the first controllable frame")
        game.wait(lambda: game.message_is("HorizonWorld_QualificationNumbersText"),
                  f"Envoy dialogue {interaction}", 1500)
        game.refusal(0)
        require(game.tile() == approach, "Envoy interaction moved the player")
        dx, dy = [p - a for p, a in zip(envoy["position"], approach, strict=True)]
        game.gba.step(20, STEP[dx, dy])
        require(game.tile() == approach, "The restored Envoy did not block its tile")
        if follower_on_tile or player_on_tile:
            east = (approach[0] + 1, approach[1])
            for key, target, trailing in ((RIGHT, east, approach), (LEFT, approach, east)):
                # Hold through the turn or bump animation and release as soon
                # as the player commits to the requested step.
                for _ in range(64):
                    game.gba.step(keys=key if game.tile() == trailing else 0)
                    require(game.object_tile(FOLLOWER) != position, "Follower stepped onto the restored Envoy")
                require(game.tile() == target and game.field_state()["settled"],
                        f"Player did not finish one step toward {target}")
                game.visible_actor(FOLLOWER, trailing)
                game.visible_actor(envoy["local_id"], position)
        return os.getpid(), approach_steps, deferred_spawn_steps
    finally:
        game.gba.close()


def upgrade_envoys(old_rom, old_ids, rom, ids, envoys, out, *, retired_attendant=False):
    checks = []
    canalave = next(envoy for envoy in envoys if envoy["header"] == "MAP_SINNOH_CANALAVE_HARBOR")
    cases = ([(canalave, True, False), (canalave, False, True)] if retired_attendant else
             [(envoy, False, False) for envoy in envoys] + [(canalave, True, False)])
    with tempfile.TemporaryDirectory(prefix="m5-envoy-upgrade-") as directory:
        for envoy, follower_on_tile, player_on_tile in cases:
            private = Path(directory) / ROM_NAME
            battery = private.with_suffix(".sav")
            battery.unlink(missing_ok=True)
            shutil.copyfile(old_rom, private)
            before, facing, write_pid = fresh_process(save_at_future_envoy, private, old_ids, envoy, follower_on_tile,
                                                      retired_attendant, player_on_tile)
            flash = battery.read_bytes()[:FLASH_BYTES]
            require(flash_hzsv(flash, before["save_counter"]).hex() == before["hzsv"],
                    "M4 FLASH1M does not contain the Envoy approach save")
            shutil.copyfile(rom, private)
            version = "m44a" if retired_attendant else "m4"
            suffix = "-player-on-tile" if player_on_tile else "-follower-on-tile" if follower_on_tile else ""
            case = envoy["map"] + suffix
            read_pid, approach_steps, deferred_spawn_steps = fresh_process(
                continue_at_restored_envoy, private, ids, envoy, before, facing,
                version + "-to-m5-envoy-" + case, out, follower_on_tile, player_on_tile)
            require(write_pid != read_pid, "Envoy Continue reused the saving process")
            if envoy["header"] in _M4_RELOCATED_ENVOY_SAVES:
                prefix = "M4 to M5 Envoy relocation "
            else:
                prefix = "M4.4a to M5 Envoy " if retired_attendant else "M4 to M5 first-frame Envoy "
            add(checks, prefix + case, approach_steps=approach_steps, deferred_spawn_steps=deferred_spawn_steps,
                deferred_idle_frames=120 if player_on_tile else 0,
                follower_reemerged=follower_on_tile or player_on_tile,
                write_pid=write_pid, read_pid=read_pid, sha256=sha256(flash).hexdigest())
    return checks


def _spear_approach(actor, mode):
    x, y = actor["x"], actor["y"]
    return ((x + 1, y), LEFT) if mode == "adjacent" else ((x, y + 1), UP)


def save_at_future_spear_companion(private, ids, actor, mode, leads):
    game, _ = open_game(private, ids)
    try:
        game.new_game(JOHTO)
        SinnohRuntimeGame.at(game, _M4_ELM_SPOT)
        game.starter_menu(JOHTO, 1)
        if mode == "relocation":
            tile, facing = (28, 15), UP
        else:
            position = (actor["x"], actor["y"])
            tile, facing = _spear_approach(actor, mode)
            if mode == "player":
                tile, facing = position, DOWN
        # The Morti fixture tiles are solid in the old DS layout. Stage the
        # position via an event warp, then let the M4 menu write native FLASH1M.
        game.warp(SPEAR_PILLAR, *tile)
        game.face_for_step(facing)
        if actor is not None:
            require(game.object_tile(actor["local_id"]) is None, "M4 already has the companion")
        old_graphics = {}
        for lead in leads:
            local_id = lead["local_id"]
            if mode != "relocation":
                # The M4 actor starts outside this camera view. Use setobjectxyperm
                # and addobject to save it live at the fixture tile with its M4 graphics.
                lead_position = (lead["x"], lead["y"])
                game.run_fixture(struct.pack("<BHHHBH", 0x63, local_id, *lead_position, 0x55, local_id))
                require(game.object_tile(local_id) == lead_position, f"M4 did not stage summit actor {local_id}")
            obj = live_object(game, local_id)
            require(obj is not None, f"M4 missing original summit actor {local_id}")
            old_graphics[local_id] = struct.unpack_from("<H", obj, 4)[0]
        if mode == "follower":
            objects = game.gba.read(ids["gObjectEvents"], 16 * 36)
            offset = next(i for i in range(0, len(objects), 36) if objects[i] & 1 and objects[i + 8] == FOLLOWER)
            # Seed all three saved follower coordinates so Continue receives the exact overlap.
            game.write(ids["gObjectEvents"] + offset + 12, struct.pack("<hh", position[0] + 7, position[1] + 7) * 3)
            require(game.object_tile(FOLLOWER) == position, "Follower did not occupy the future companion tile")
        before = native_save(game)
        require(before["position"] == tile and game.field_state()["facing"] == DIRECTIONS[facing],
                f"M4 did not save the requested Spear Pillar fixture {mode}")
        return before, old_graphics, os.getpid()
    finally:
        game.gba.close()


def _spear_template(game, actor):
    local_id = actor["local_id"]
    template = game.gba.read(
        game.blocks()[0] + OBJECT_TEMPLATES_OFFSET + (local_id - 1) * OBJECT_TEMPLATE_SIZE,
        OBJECT_TEMPLATE_SIZE)
    gfx = game.symbols[actor["graphics_id"]]
    require(template[0] == local_id and struct.unpack_from("<H", template, 1)[0] == gfx
            and struct.unpack_from("<I", template, 16)[0] == game.symbols[actor["script"]],
            f"Spear Pillar Continue kept stale template data for object {local_id}")
    return gfx, struct.unpack_from("<hh", template, 4)


def _verify_spear_actor_sprite(game, actor, mode):
    local_id = actor["local_id"]
    ids = game.symbols
    label = f"{mode}: Spear Pillar object {local_id}"
    obj = game.visible_actor(local_id, (actor["x"], actor["y"]))
    require(obj[35] < 64 and struct.unpack_from("<H", obj, 4)[0] == ids[actor["graphics_id"]],
            f"{label} has the wrong live graphics")
    sprite = game.gba.read(ids["gSprites"] + obj[35] * 68, 68)
    images, = struct.unpack_from("<I", sprite, 12)
    require(images == ids[actor["frame_table"]], f"{label} loaded the wrong sprite")
    base, stride, relative = struct.unpack("<IHBx", game.gba.read(images, 8))
    require((stride, relative) == (256, 1), f"{label} has an invalid relative frame descriptor")
    attr2, = struct.unpack_from("<H", sprite, 4)
    tiles = game.gba.read(0x06010000 + (attr2 & 0x3FF) * 32, stride)
    require(any(tiles) and any(tiles == game.gba.read(base + index * stride, stride) for index in range(9)),
            f"{label} did not upload its tiles to OBJ VRAM")


def continue_at_restored_spear_companion(private, ids, actor, mode, actors, before, old_graphics, label, out):
    game, shot = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        player = game.field_state()
        require(state["save_counter"] == before["save_counter"] and state["hzsv"] == before["hzsv"]
                and game.map_is(SPEAR_PILLAR) and player["position"] == player["object_position"],
                f"M5 Continue changed the M4 Spear Pillar career or lost player sync: {player}")
        for candidate in actors:
            gfx, position = _spear_template(game, candidate)
            if candidate["local_id"] in old_graphics:
                require(gfx != old_graphics[candidate["local_id"]], "Continue kept original M4 summit graphics")
                if mode != "relocation":
                    _verify_spear_actor_sprite(game, candidate, mode)
            if candidate["local_id"] >= 11:
                require(position == (candidate["x"], candidate["y"]), "Continue lost a companion template position")

        if mode == "relocation":
            cx, cy = player["position"]
            layout = game.read("gMapHeader")
            width, height = struct.unpack("<II", game.gba.read(layout, 8))
            warp = game.compiled_warps(SPEAR_PILLAR)[0][0]
            require((cx, cy) != before["position"] and (cx, cy) == (warp["x"], warp["y"])
                    and 0 <= cx < width and 0 <= cy < height and not (game.map_entry((cx, cy)) & 0xC00),
                    f"M4 Spear Pillar historical save did not relocate to its walkable entrance: {player}")
            return os.getpid(), sha256(capture(shot, out, label).tobytes()).hexdigest()

        local_id = actor["local_id"]
        position = (actor["x"], actor["y"])
        approach, direction = _spear_approach(actor, mode)
        saved_tile = position if mode == "player" else approach
        require(player["position"] == saved_tile and player["facing"] == DIRECTIONS[DOWN if mode == "player" else direction],
                f"Continue changed the {mode} Spear Pillar fixture: {player}")
        if mode != "player":
            require(game.object_tile(FOLLOWER) != position, f"Follower occupies the companion tile on {mode} Continue")

        game.wait(lambda: not game.read("gPaletteFade", 8, 15) & 0x80, "Spear Pillar visible field", 180)
        if mode == "player":
            require(game.object_tile(local_id) is None, "Companion spawned on the saved player")
            frame = capture(shot, out, label)
            game.gba.step(1, DOWN)
            for _ in range(120):
                if game.object_tile(local_id) == position:
                    require(position not in (game.tile(), game.object_tile(FOLLOWER)),
                            "Deferred companion overlapped the player or follower")
                game.gba.step()
            require(game.tile() == approach and game.field_state()["settled"],
                    "Player did not step off the deferred companion tile")
            game.face_for_step(direction)

        _verify_spear_actor_sprite(game, actor, mode)
        require(game.object_tile(FOLLOWER) != position, "Follower overlaps the restored companion")
        if mode in ("player", "follower"):
            follower = live_object(game, FOLLOWER)
            require(follower is not None and follower[1] & 0x20 and game.object_tile(FOLLOWER) == approach,
                    f"{mode}: follower was not tucked onto the player")
        if mode != "player":
            frame = capture(shot, out, label)
        game.gba.step(1, direction)
        game.gba.step(20)
        require(game.tile() == approach and game.object_tile(local_id) == position,
                f"{mode}: input entered the restored companion's solid tile")
        # Make room for the tucked follower and prove it visibly trails on safe tiles.
        for point in ((approach[0], approach[1] + 1), approach):
            trailing = game.tile()
            game.walk_to(point)
            game.visible_actor(FOLLOWER, trailing)
            require(game.object_tile(FOLLOWER) != position, "Follower reappeared on the restored companion")
        return os.getpid(), sha256(frame.tobytes()).hexdigest()
    finally:
        game.gba.close()


def upgrade_spear_pillar(old_rom, old_ids, rom, ids, world, out):
    graphics = {row["graphics_id"]: "sPicTable_" + row["symbol"] for row in world["overworld"].values()}
    actors = [actor | dict(frame_table=graphics[actor["graphics_id"]])
              for actor in world["overworld_actors"] if actor["map"] == SPEAR_PILLAR]
    leads = {actor["graphics_id"].removeprefix("OBJ_EVENT_GFX_HORIZON_"): actor
             for actor in actors if actor["local_id"] < 11}
    companions = {actor["graphics_id"].removeprefix("OBJ_EVENT_GFX_HORIZON_"): actor
                  for actor in actors if actor["local_id"] >= 11}
    require(set(leads) == {"BARRY", "MARS", "GALACTIC_GRUNT_M"} and set(companions) == {"JUPITER", "GALACTIC_GRUNT_F"},
            "Missing a Spear Pillar upgrade fixture")
    needed = {actor[key] for actor in actors for key in ("graphics_id", "script", "frame_table")}
    ids = ids | elf_symbols(rom.with_suffix(".elf").read_bytes(), needed)
    checks = []
    captures = set()
    cases = ((None, "relocation", tuple(leads)), ("JUPITER", "adjacent", ("BARRY", "MARS")),
             ("JUPITER", "player", ()), ("JUPITER", "follower", ()),
             ("GALACTIC_GRUNT_F", "player", ()), ("GALACTIC_GRUNT_F", "follower", ("GALACTIC_GRUNT_M",)))
    with tempfile.TemporaryDirectory(prefix="m55a3-spear-upgrade-") as directory:
        private = Path(directory) / ROM_NAME
        battery = private.with_suffix(".sav")
        for name, mode, lead_names in cases:
            actor = companions.get(name)
            battery.unlink(missing_ok=True)
            shutil.copyfile(old_rom, private)
            before, old_graphics, write_pid = fresh_process(save_at_future_spear_companion, private, old_ids,
                                                           actor, mode, [leads[lead_name] for lead_name in lead_names])
            flash = battery.read_bytes()[:FLASH_BYTES]
            require(flash_hzsv(flash, before["save_counter"]).hex() == before["hzsv"],
                    "M4 FLASH1M does not contain the Spear Pillar save")
            shutil.copyfile(rom, private)
            case = f"{name.lower()}-{mode}" if name else mode
            label = f"m4-to-m5-spear-{case}"
            read_pid, pixels = fresh_process(continue_at_restored_spear_companion, private, ids, actor, mode,
                                             actors, before, old_graphics, label, out)
            require(write_pid != read_pid, "Spear Pillar Continue reused the saving process")
            require(pixels not in captures, f"Spear Pillar {case} repeated an earlier capture")
            captures.add(pixels)
            add(checks, f"M4 to M5 Spear Pillar {case}", saved_tile=before["position"], capture=label + ".png",
                capture_sha256=pixels, old_graphics=old_graphics, write_pid=write_pid, read_pid=read_pid,
                sha256=sha256(flash).hexdigest())
    return checks


def pyramid_templates(game, *, compiled=False):
    events = game.gba.read32(game.gba.core, game.compiled_header(PYRAMID_FLOOR) + 4)
    count = game.gba.read(events, 1)[0]
    address = (game.gba.read32(game.gba.core, events + 4) if compiled
               else game.blocks()[0] + OBJECT_TEMPLATES_OFFSET)
    return {i: (local_id, graphics, script)
            for i, (local_id, graphics, script) in enumerate(struct.iter_unpack(
                "<BH13xI4x", game.gba.read(address, count * OBJECT_TEMPLATE_SIZE)))
            if local_id}


def rest_in_battle_pyramid(private, ids):
    game, _ = open_game(private, ids)
    try:
        game.new_game(JOHTO)
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 1)
        initial = native_save(game)
        # Stage a selected party and run the stock Pyramid init and floor seed.
        game.write(ids["gParties"] + 100, game.party() * 2)
        game.write(ids["gPartiesCount"], b"\x03")
        game.write(ids["gSelectedOrderFromParty"], b"\x01\x02\x03")
        # frontier_set FRONTIER_DATA_SELECTED_MON_ORDER
        init_floor = struct.pack("<BHHBHHBH", SETVAR, 0x8004, 2, SETVAR, 0x8005, 4,
                                 0x25, ids["SPECIAL_CallFrontierUtilFunc"])
        # pyramid_init and pyramid_seedfloor
        init_floor += b"".join(struct.pack("<BHHBH", SETVAR, 0x8004, command,
                                           0x25, ids["SPECIAL_CallBattlePyramidFunction"])
                               for command in (0, 6))
        game.warp(PYRAMID_FLOOR, 1, 1, init_floor)
        game.settle("generated Battle Pyramid floor")
        before = pyramid_templates(game)
        placeholders = pyramid_templates(game, compiled=True)
        item_ball = ids["OBJ_EVENT_GFX_ITEM_BALL"]
        trainer_script, item_script = ids["BattlePyramid_TrainerBattle"], ids["BattlePyramid_FindItemBall"]
        require({script for _, _, script in before.values()} == {trainer_script, item_script},
                "Pyramid did not generate both trainers and item balls")
        for i, (local_id, graphics, script) in before.items():
            require(local_id == placeholders[i][0] and script != placeholders[i][2]
                    and script == (item_script if graphics == item_ball else trainer_script),
                    f"Pyramid template {local_id} does not exercise same-ID placeholder replacement")
        require(any(graphics != item_ball and graphics != placeholders[i][1]
                    for i, (_, graphics, _) in before.items()), "Pyramid did not generate a different trainer graphic")

        game.open_start_action(10)  # MENU_ACTION_REST_FRONTIER
        game.wait(lambda: game.literal_message_is("gText_BattlePyramidConfirmRest"), "Pyramid Rest prompt", 1200)
        game.wait(lambda: game.read("sSaveDialogCallback") & ~1 == ids["SaveConfirmInputCallback"],
                  "Pyramid Rest confirmation", 1200, A)
        game.gba.press(A)
        game.wait(lambda: game.read("sSaveDialogCallback") & ~1 == ids["SaveOverwriteInputCallback"],
                  "Pyramid Rest overwrite confirmation", 1200, A)
        game.gba.press(A)
        game.wait(lambda: game.read("sSaveDialogCallback") & ~1 == ids["SaveSuccessCallback"],
                  "Pyramid Rest saved to FLASH1M", 1200)
        state = game.snapshot()
        require(state["save_counter"] == initial["save_counter"] + 1 and game.map_is(PYRAMID_FLOOR),
                "Pyramid Rest did not write a new floor save")
        return state, before, os.getpid()
    finally:
        game.gba.close()


def continue_in_battle_pyramid(private, ids, before, templates):
    game, _ = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        require(game.map_is(PYRAMID_FLOOR) and state["position"] == before["position"]
                and state["save_counter"] == before["save_counter"] and state["hzsv"] == before["hzsv"],
                "Cold Continue did not restore the Battle Pyramid Rest save")
        restored = pyramid_templates(game)
        require(restored == templates, f"Cold Continue changed generated Pyramid templates: {restored} vs {templates}")
        return os.getpid()
    finally:
        game.gba.close()


def verify_battle_pyramid_continue(rom, ids):
    checks = []
    with tempfile.TemporaryDirectory(prefix="m5-pyramid-continue-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        before, templates, write_pid = fresh_process(rest_in_battle_pyramid, private, ids)
        flash = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        require(flash_hzsv(flash, before["save_counter"]).hex() == before["hzsv"],
                "FLASH1M does not contain the Battle Pyramid Rest save")
        read_pid = fresh_process(continue_in_battle_pyramid, private, ids, before, templates)
        require(write_pid != read_pid, "Pyramid Continue reused the saving process")
        add(checks, "Battle Pyramid Rest to cold Continue preserves generated trainer and item ball templates",
            templates=templates, write_pid=write_pid, read_pid=read_pid, sha256=sha256(flash).hexdigest())
    return checks


def services(game, shot, out, checks):
    game.face_actor(3, 2, (3, 4))
    game.write(game.symbols["gParties"] + 86, struct.pack("<H", 1))
    game.gba.press(A)
    game.yes("lobby nurse", advance=True)
    game.settle("lobby nurse heal", 3600)
    require(struct.unpack_from("<H", game.party(), 86)[0] > 1, "Lobby nurse did not heal the party")
    add(checks, "native nurse and Stadium respawn")

    game.walk_to((6, 2))
    game.face_for_step(UP)
    game.gba.press(A)
    game.menu(0, "lobby PC", advance=True)
    game.wait(lambda: game.task("Task_PCMainMenu") is not None, "native PC storage", 2400, A)
    game.gba.step(60)
    game.gba.press(B)
    game.wait(lambda: game.task("Task_HandleMultichoiceInput") is not None, "return to PC terminal", 2400)
    game.wait(game.field_control, "turn off PC", 1200, B)
    game.gba.step(30)
    add(checks, "native PC storage")

    game.face_actor(14, 2, (14, 4))
    money = game.money()
    before = game.item_count(0, 472)  # Leftovers, the first item in the World stock.
    game.gba.press(A)
    game.wait(lambda: game.task("Task_ShopMenu") is not None, "native Poké Mart options", 1800)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_BuyMenu") is not None, "World Prep Mart Buy list", 2400)
    game.gba.step(45)
    stock = game.gba.read(game.symbols["HorizonWorld_MartStock"], (len(stadium.MART_ITEMS) + 1) * 2)
    require(len(set(struct.unpack(f"<{len(stadium.MART_ITEMS) + 1}H", stock))) == len(stadium.MART_ITEMS) + 1,
            "World Prep Mart did not link distinct items")
    capture(shot, out, "prep-mart")
    game.gba.press(A)
    game.wait(lambda: game.task("Task_BuyHowManyDialogueHandleInput") is not None,
              "native item quantity", 1800, A)
    game.gba.press(A)
    game.wait(lambda: game.item_count(0, 472) == before + 1, "complete Leftovers purchase", 1800, A)
    game.wait(lambda: game.task("Task_BuyMenu") is not None, "return to Mart Buy list", 1800, A)
    require(game.money() < money, "Prep Mart purchase did not spend Pokédollars")
    game.wait(lambda: game.task("Task_ShopMenu") is not None, "return to Mart options", 2400, B)
    game.wait(game.field_control, "close World Prep Mart", 1800, B)
    game.gba.step(30)
    add(checks, "native Prep Mart stock and Leftovers purchase", items=len(stadium.MART_ITEMS))

    game.set_fixture_moves((58, 0, 0, 0))
    money = game.money()
    for row in (0, 1):
        before = unpack_mon(game.party())[-1]
        game.face_actor(3, 6)
        game.gba.press(A)
        game.menu(row, "native Move Reminder menu")
        game.choose_storage_party_lead()
        game.wait(lambda: game.task("Task_MoveRelearner_HandleInput") is not None,
                  "native move reminder list", 2400, A)
        game.gba.step(20)
        game.wait(lambda: unpack_mon(game.party())[-1] != before, "learn the selected reminder move", 3600, A)
        game.wait(lambda: game.task("Task_HandleScrollingMultichoiceInput") is not None,
                  "return from native Move Reminder", 2400, A)
        game.wait(game.field_control, "close Move Reminder", 1200, B)
        game.gba.step(30)
    require(game.money() == money, "Move Reminder charged for a lesson")
    add(checks, "native Move Reminder taught a level-up move and an egg move for free")

    for x, row, move in ((5, -3, 34), (11, -6, 203)):  # Body Slam and Endure.
        game.face_actor(x, 8)
        money = game.money()
        game.gba.press(A)
        # The tutor lists initially highlight Cancel below the eight moves.
        game.menu(-1, "World Move Tutor move list")
        game.yes("4,000 Pokédollar lesson", accept=False)
        game.settle("cancel World Move Tutor")
        require(game.money() == money, "Declining a lesson deducted money")

        game.set_fixture_moves((58, 0, 0, 0))
        game.gba.press(A)
        game.menu(row, "select a teachable World tutor move")
        game.yes("confirm 4,000 Pokédollar lesson")
        game.choose_storage_party_lead()
        game.settle("finish the native World tutor lesson", 3600)
        require(move in unpack_mon(game.party())[-1] and game.money() == money - 4000,
                "Tutor did not teach the selected move for exactly 4,000 Pokédollars")
    add(checks, "both native tutors taught a move for 4,000 Pokédollars and declined without payment")


def career_card(game, shot, out, *, capture_pages=False):
    game.open_start_action(4)  # Player name / Trainer Card.
    game.wait(lambda: game.callback("CB2_TrainerCard"), "Trainer Card front callback", 1200)
    game.gba.step(75)
    front = capture(shot, out, "trainer-card-front") if capture_pages else shot()

    def flip(key, side):
        game.gba.press(key)
        game.wait(lambda: game.task("Task_DoCardFlipTask") is not None, f"flip to Trainer Card {side}", 60)
        game.wait(lambda: game.task("Task_DoCardFlipTask") is None, f"Trainer Card {side} drawn", 300)
        game.gba.step(20)

    flip(A, "back")
    back = capture(shot, out, "trainer-card-back") if capture_pages else shot()
    require(front.tobytes() != back.tobytes(), "Trainer Card flip did not change the page")
    flip(B, "front")
    # The play-time colon blinks, so compare the portrait and bottom badge row.
    area = (32, 116, 226, 145)
    require(shot().crop(area).tobytes() == front.crop(area).tobytes(), "Flipping back changed the Trainer Card front")
    game.gba.press(B)
    game.wait(game.field_control, "close the Start menu after the Trainer Card", 1200, B)
    game.gba.step(20)
    return back


def career_card_and_bag(game, shot, out, checks):
    require(game.badges() == [255] * 4 and game.record()[13] == 7 and game.titles() == 2,
            "Trainer Card capture needs a completed World Champion career")
    if not game.item_count(KEY_ITEMS, EXP_SHARE):
        game.run_fixture(struct.pack("<BHH", 0x44, EXP_SHARE, 1))
    require(game.item_count(KEY_ITEMS, EXP_SHARE) == 1, "Exp. Share did not enter the Key Items pocket")
    game.open_start_action(2)  # Bag.
    game.wait(lambda: game.task("Task_BagMenu_HandleInput") is not None, "native field Bag", 1200)
    for _ in range(5):
        if game.read("gBagPosition", 8, 5) == KEY_ITEMS:
            break
        game.gba.press(RIGHT)
        game.gba.step(40)
    require(game.read("gBagPosition", 8, 5) == KEY_ITEMS, "Could not open the Key Items pocket")
    # Use the live list's scroll offset to reach the Exp. Share.
    pocket = game.symbols["gBagPockets"] + 8 * KEY_ITEMS
    slots, packed = struct.unpack("<IH", game.gba.read(pocket, 6))
    items = [item for item, _ in struct.iter_unpack("<HH", game.gba.read(slots, (packed & 0x3FF) * 4)) if item]
    target = items.index(EXP_SHARE)
    cursor = game.read("gBagPosition", 16, 8 + KEY_ITEMS * 2)
    cursor += game.read("gBagPosition", 16, 8 + (5 + KEY_ITEMS) * 2)
    for _ in range(abs(target - cursor)):
        game.gba.press(DOWN if target > cursor else UP)
    game.gba.step(30)
    capture(shot, out, "exp-share-desc")
    before = game.record()[EXP_SHARE_OFFSET]
    game.gba.press(A)
    game.gba.step(30)
    game.gba.press(A)
    game.wait(lambda: game.record()[EXP_SHARE_OFFSET] == 1 - before, "use Exp. Share from the Bag", 1200)
    game.wait(game.field_control, "return from Bag after the toggle", 1800, B)
    game.gba.step(25)
    add(checks, "native Bag displays the Exp. Share description and toggles sharing", pocket=KEY_ITEMS, item=EXP_SHARE)

    first_back = career_card(game, shot, out, capture_pages=not before)
    # Reopen at the selected Exp. Share to compare the rendered ON and OFF rows.
    game.open_start_action(2)
    game.wait(lambda: game.task("Task_BagMenu_HandleInput") is not None, "reopen Bag to toggle sharing", 1200)
    game.gba.step(30)
    game.gba.press(A)
    game.gba.step(30)
    game.gba.press(A)
    game.wait(lambda: game.record()[EXP_SHARE_OFFSET] == before, "restore Exp. Share setting", 1200)
    game.wait(game.field_control, "return from Bag to the Trainer Card", 1800, B)
    game.gba.step(25)
    second_back = career_card(game, shot, out, capture_pages=bool(before))
    bbox = ImageChops.difference(first_back, second_back).getbbox()
    require(bbox and 142 <= bbox[0] < bbox[2] <= 232 and 121 <= bbox[1] < bbox[3] <= 136,
            f"Changing Exp. Share should redraw only its visible Trainer Card row, got {bbox}")
    add(checks, "Trainer Card front, World Champion career back and live Exp. Share row",
        badges=32, target=78, qualifications=3, titles=2, exp_share_pixels=bbox)


def first_stage(private, ids, envoys, out):
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.init_career(JOHTO)
        for row in envoys:
            game.set_qualifications(0)
            game.envoy(row)
            game.refusal(0)
            capture(shot, out, "envoy-" + row["map"])
            add(checks, "reachable Envoy " + row["map"])
        for mask in range(1, 7):
            game.set_qualifications(mask)
            game.envoy(envoys[0], walk=False)
            game.refusal(mask)
            add(checks, f"refusal for qualification mask {mask:#05b}")
        game.set_qualifications(7)
        game.board(envoys[0])
        game.gba.step(160)
        px, py = stadium.PLAZA_PIER
        game.walk_to((px + 2, py))
        game.face_for_step(UP)
        game.visible_actor(1, stadium.PLAZA_ACTORS[0][:2])
        game.visible_actor(len(stadium.PLAZA_ACTORS) + 1, stadium.PLAZA_SHIP)
        pier = capture(shot, out, "plaza-pier")
        add(checks, "Envoy lands north-facing on Plaza pier with captain and ship")
        ocean = (0, 120, 40, 154)
        game.gba.step(16)
        require(pier.crop(ocean).tobytes() != shot().crop(ocean).tobytes(), "Plaza ocean is not animating")
        for x, approach_x, direction in ((11, 12, LEFT), (17, 16, RIGHT)):
            for y, metatile in ((20, 0x321E), (21, 0x3626)):
                require(game.rom_map_entry((x, y)) == game.map_entry((x, y)) == metatile,
                        f"Incorrect pier post tile at {(x, y)}")
            game.walk_to((approach_x, 20))
            game.walk_to((x, 20))
            game.walk_to((approach_x, 21))
            game.face_for_step(direction)
            game.gba.step(20, direction)
            require(game.tile() == (approach_x, 21), f"Player entered the pier post base at {(x, 21)}")
        reachable = stadium.validate_plaza(stadium.plaza_rows())
        add(checks, "both pier caps preserve the walk-under aisles and both post bases block movement",
            reachable=reachable)
        game.walk_to((px, py + 1))
        game.face_for_step(DOWN)
        game.gba.step(24, DOWN)
        game.gba.press(A)
        game.assert_field_state("solid Plaza seawall", PLAZA, (px, py + 1), DOWN, 3)
        add(checks, "native animated ocean and solid seawall at the south pier")
        game.plaza_monument()
        capture(shot, out, "plaza-center")
        add(checks, "physical pre-title Plaza Monument inscription")
        for index in range(1, len(stadium.PLAZA_ACTORS)):
            game.plaza_spectator(index)
            add(checks, f"physical {stadium.PLAZA_ACTORS[index][3]} spectator dialogue")
        x, y = stadium.PLAZA_DOOR
        game.walk_to((x, y + 1))
        game.face_for_step(UP)
        capture(shot, out, "plaza-entrance")
        game.enter_lobby()
        add(checks, "physical Plaza door arrives north-facing in Lobby")
        for mat in (8, 9):
            game.leave_lobby(mat)
            add(checks, f"physical Lobby south mat {mat} exits in front of Stadium")
            if mat == 8:
                game.enter_lobby()
        game.walk_to((14, 19))
        game.walk_to((14, 18))
        game.visible_actor(FOLLOWER, (14, 19))
        add(checks, "Pokémon follows a normal step on the Stadium Plaza")
        before, save = game.checkpoint(private, out, "plaza")
        before.update(player=game.field_state(), follower=game.object_tile(FOLLOWER), hzsv=game.record())
        require(before["follower"] is not None, "Plaza Save fixture did not have a follower")
        game.visible_actor(FOLLOWER, before["follower"])
        return checks, before, save, os.getpid()
    finally:
        game.gba.close()


def lobby_stage(private, ids, before, out):
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.continue_field(shot, out, "plaza-cold")
        game.check_checkpoint(before)
        require(game.field_state() == before["player"] and game.record() == before["hzsv"],
                "Cold Plaza Continue changed the avatar or HZSV")
        game.visible_actor(FOLLOWER, before["follower"])
        for index, (x, y, _, _) in enumerate(stadium.PLAZA_ACTORS[1:], 2):
            game.visible_actor(index, (x, y))
        add(checks, "cold Plaza Continue preserves player, follower, spectators and HZSV v3")
        game.enter_lobby()
        block1, block2 = game.blocks()
        key = game.gba.read32(game.gba.core, block2 + 0x44)
        game.write(block1 + 0x490, struct.pack("<I", key ^ 300000))
        game.walk_to((8, 6))
        capture(shot, out, "lobby")
        services(game, shot, out, checks)
        before, save = game.checkpoint(private, out, "lobby")
        return checks, before, save, os.getpid()
    finally:
        game.gba.close()


def semifinal_stage(private, ids, before, out):
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.continue_field(shot, out, "lobby-cold")
        game.check_checkpoint(before)
        add(checks, "cold Stadium Lobby")
        train(game)
        game.register()
        game.round("Steven", QUARTER, shot, out)
        add(checks, "canonical Steven quarterfinal with first-challenge introduction")
        game.walk_to((7, 6))
        game.verify_contender("Lance")
        before, save = game.checkpoint(private, out, "semifinal")
        return checks, before, save, os.getpid()
    finally:
        game.gba.close()


def crown_stage(private, ids, before, out):
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.continue_field(shot, out, "semifinal-cold")
        game.check_checkpoint(before)
        game.require_cleared_map_view()
        game.verify_contender("Lance")
        add(checks, "cold Semifinal with Lance and active round")
        train(game)
        for contender, room in zip(CANONICAL[1:], stadium.MAP_IDS[2:5], strict=True):
            game.round(contender, room, shot, out)
            add(checks, f"canonical {contender} with first-challenge introduction")
        game.ceremony(shot, out, 1, full_bag=True)
        add(checks, "full-bag retry, first-clear prizes, and first Hall of Fame title")
        before, save = game.checkpoint(private, out, "champion-lobby")
        return checks, before, save, os.getpid()
    finally:
        game.gba.close()


def defense_stage(private, ids, before, envoys, out):
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.continue_field(shot, out, "champion-lobby-cold")
        game.check_checkpoint(before)
        add(checks, "cold champion Lobby and first title reward")
        train(game)
        game.register(1)
        for contender, room in zip(CHALLENGER, stadium.MAP_IDS[1:5], strict=True):
            game.round(contender, room, shot, out, screenshot=contender not in CANONICAL)
            add(checks, f"challenger {contender} with title-defense introduction")
        game.ceremony(shot, out, 2)
        add(checks, "second Hall of Fame title without duplicate prize")
        game.leave_lobby()
        game.plaza_monument(2)
        game.plaza_spectator(1, champion=True)
        add(checks, "Plaza Monument and spectator recognize the player and live title count")
        game.enter_lobby()

        game.register(2)
        game.round("Steven", QUARTER, shot, out, screenshot=False)
        game.round("Lance", SEMI, shot, out, lose=True, screenshot=False)
        require(game.badges() == [255] * 4 and game.record()[13] == 7 and game.titles() == 2,
                "Whiteout changed the career")
        game.register(2)
        add(checks, "Steven and Lance title-defense introductions, native loss and immediate re-entry")
        game.walk_to((7, 12))
        game.face_for_step(DOWN)
        game.gba.press(DOWN, 2)
        game.yes("south door forfeit confirmation")
        game.settle("south door forfeit")
        require(game.map_is(LOBBY) and game.save_variable(STATE) == 0, "South door did not forfeit to lobby")
        game.register(2)
        add(checks, "physical south door forfeit and immediate re-entry")
        game.walk_to((7, 12))
        game.face_for_step(DOWN)
        game.gba.press(DOWN, 2)
        game.yes("finish retry through south door")
        game.settle("back to lobby for charter")

        # Register a distinct regional heal location using each existing Center's normal arrival hook.
        heal_maps = []
        for region, (center, point) in enumerate(REGIONAL_CENTERS):
            # Stage post-qualification guest progression. Visiting the dock
            # below still runs its native discovery hook.
            game.campaign_flag(region, 225, True)  # Arrival.
            game.campaign_flag(region, 228, True)  # Prologue completion.
            game.warp(center, *point)
            heal_maps.append(game.native_heal_map())
        heals = game.heal_slots()
        require(all(heals), "Seeded career did not register the four regional heal slots")
        for region, port in enumerate(PORTS):
            game.warp(port, *game.piers[region][1:3])
        require(all(game.discovered(region) for region in range(4)), "Missing native harbor discovery")
        for region, (port, heal) in enumerate(zip(PORTS, heal_maps, strict=True)):
            game.board(envoys[region])
            game.charter(region, port, heal)
            require(game.heal_slots() == heals, "Stadium charter replaced a regional heal slot")
            add(checks, f"native Plaza charter back to {port}")
        game.board(envoys[4])
        game.charter(4, envoys[4]["header"], heal_maps[0])
        add(checks, "exact Indigo departure fallback")
        game.board(envoys[2])
        game.enter_lobby()
        game.charter(2, PORTS[2], heal_maps[2])
        add(checks, "native Lobby charter desk returns to Slateport")
        before, save = game.checkpoint(private, out, "post-charter-harbor")
        career_card_and_bag(game, shot, out, checks)
        return checks, before, save, os.getpid()
    finally:
        game.gba.close()


def continue_checkpoint(private, ids, before, out, capture_name, case):
    game, shot = open_game(private, ids)
    try:
        game.continue_field(shot, out, capture_name)
        game.check_checkpoint(before)
        checks = []
        add(checks, case)
        return checks, os.getpid()
    finally:
        game.gba.close()


def travel_orders(rom, ids, envoys):
    checks = []
    for home in (JOHTO, KANTO):
        with tempfile.TemporaryDirectory(prefix="m5-orders-") as directory:
            private = Path(directory) / ROM_NAME
            shutil.copyfile(rom, private)
            game, _ = open_game(private, ids)
            try:
                game.visit_all_regions(home, home)
                for region in range(4):
                    game.grant_campaign_badges(region, 8)
                    game.warp(PORTS[region], *game.piers[region][1:3])
                require(all(game.discovered(region) for region in range(4)), "Regional harbor discovery regressed")
                for origin in range(4):
                    for target in range(4):
                        if origin == target:
                            continue
                        game.at(game.piers[origin])
                        game.sail(origin, target, first=False)
                        add(checks, f"home {home} native ferry row {target - (target > origin)} from {origin} to {target}")
                current = home
                for order in permutations(range(3)):
                    mask = 0
                    for bit in order:
                        target = (0, 2, 3)[bit]
                        if target != current:
                            game.at(game.piers[current])
                            game.sail(current, target, first=False)
                            current = target
                        mask |= 1 << bit
                        game.set_qualifications(mask)
                        row = envoys[(4, 2, 3)[bit]]
                        if mask != 7:
                            game.envoy(row, walk=False)
                            game.refusal(mask)
                        else:
                            previous_heal = game.native_heal_map()
                            game.board(row)
                            game.charter(4, row["header"], previous_heal)
                    add(checks, f"home {home} qualification order {order}")
            finally:
                game.gba.close()
    return checks


def verify_champion_intros(rom, ids, conversion, out):
    checks = []
    sinnoh = conversion["m4_sinnoh_runtime"]
    cynthia = morti_sinnoh_actor(sinnoh["campaign_registry"]["actors"]["LeagueCynthia"], conversion)
    cut = morti_sinnoh_actor(sinnoh["gift_registry"]["Cut"], conversion)
    lance = conversion["m5_world"]["johto_polish"]["story_actors"]["Lance"]

    def verify_cynthia_actor(game, entry):
        actor = game.visible_actor(entry["local_id"], (entry["x"], entry["y"]))
        game.verify_cynthia_field_graphics(actor, entry["map"])
        add(checks, f"{entry['map']} Cynthia field graphics")

    with tempfile.TemporaryDirectory(prefix="m5-champion-intros-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        for tier, qualifications in enumerate((0, 1, 7)):
            private.with_suffix(".sav").unlink(missing_ok=True)
            game, shot = open_game(private, ids)
            try:
                game.init_career(KANTO)
                game.set_qualifications(qualifications)
                game.campaign_flag(HOENN, 200, tier == 2)
                game.campaign_flag(HOENN, 208, tier == 2)
                game.set_fixture_moves((406, 0, 0, 0))  # Dragon Pulse.
                game.write(ids["gParties"] + 96, struct.pack("<H", 4095))
                game.campaign_party = game.party()

                if tier == 0:
                    game.campaign_actor(cut)
                    verify_cynthia_actor(game, cut)
                game.run_fixture(struct.pack("<BHH", SETVAR, 0x40DC, 0x104))
                game.campaign_actor(cynthia)
                if tier == 0:
                    verify_cynthia_actor(game, cynthia)
                intro = REGIONAL_CHAMPION_INTROS["Cynthia"][tier]
                game.battle("Sinnoh League Cynthia", 1916, intro=intro)
                require(game.save_variable(0x40DC) == 0x8105, "Cynthia did not open the way to Sinnoh's Hall")
                add(checks, f"Sinnoh Cynthia tier {tier} introduction and League victory", dialogue=intro)

                game.campaign_actor(lance)
                intro = REGIONAL_CHAMPION_INTROS["Lance"][tier]
                game.battle("Indigo Lance", intro=intro)
                require(game.record()[512 + 880 // 8] & (1 << (880 % 8)),
                        "Lance did not record the Indigo trainer victory")
                add(checks, f"Indigo Lance tier {tier} introduction and League victory", dialogue=intro)

                game.prepare_campaign_party()
                if tier == 0:
                    game.start_wallace()
                else:
                    game.warp("MAP_EVER_GRANDE_CITY_HALL4", 5, 3)
                    game.gba.step(35, UP)
                    intro = REGIONAL_CHAMPION_INTROS["Wallace"][tier]
                    game.wait(lambda: game.map_is("MAP_EVER_GRANDE_CITY_CHAMPIONS_ROOM")
                              and game.literal_message_is(intro), f"Wallace tier {tier} introduction", 1800)
                game.wait(lambda: game.callback("CB2_InitBattle"), "Hoenn Wallace battle", 1600, A)
                game.gba.step(40)
                require(game.read("gTrainerBattleParameter", 16, 2) == 335
                        and game.party(5, enemy=True)[84] == (77, 81, 85)[tier],
                        f"Wallace tier {tier} did not start the correct scaled battle")
                game.wait(lambda: game.map_is("MAP_EVER_GRANDE_CITY_HALL_OF_FAME")
                          and game.message_is("HorizonM4_Text_HoennQualification"), "Hoenn Hall qualification", 15000, A)
                require(game.read("gBattleOutcome", 8) == 1, "Wallace battle did not end in a win")
                counter = game.read("gSaveCounter") + 1
                game.wait(lambda: game.task("Task_Hof_DisplayPlayer") is not None, "Hoenn Hall team presentation", 8000, A)
                require(game.read("gSaveCounter") == counter and game.record()[13] == (qualifications | 2)
                        and game.titles() == int(tier == 2),
                        f"Wallace's Hall did not save Hoenn's qualification and preserve tier {tier}")
                add(checks, f"Hoenn Wallace tier {tier} introduction, League victory and Hall",
                    dialogue=REGIONAL_CHAMPION_INTROS["Wallace"][tier])

                if tier == 0:
                    game.gba.step(320)
                    assert_hall_caption(game, shot(), world=False)
                    capture(shot, out, "m58-hoenn-league-hall")
                    add(checks, "Hoenn Hall displays LEAGUE CHAMPION!")
                    # Ranked play seeds the canonical bracket on a first run.
                    # Stage the alternate rounds to cover Blue and Wallace's pre-title lines.
                    game.wait(lambda: game.task("Task_CreditsTheEnd6") is not None, "Hoenn Hall credits", 36000, A)
                    game.gba.press(A)
                    Game.continue_game(game)
                    require(game.map_is("MAP_EVER_GRANDE_CITY_POKEMON_CENTER_1F") and game.tile() == (7, 4),
                            "Hoenn Hall did not Continue inside Ever Grande Center")
                    game.set_qualifications(7)
                    game.warp("MAP_HORIZON_WORLD_STADIUM_QUARTERFINAL", 7, 9,
                              struct.pack("<BHHBHH", SETVAR, STATE, 1, SETVAR, SEED, 1))
                    for name, room in zip(CHALLENGER[:2], (QUARTER, SEMI), strict=True):
                        game.round(name, room, shot, out, screenshot=False)
                        add(checks, f"Stadium {name} first-challenge introduction and alternate round advancement")
            finally:
                game.gba.close()
    return checks


def verify_shared_world(rom, ids, out):
    elf = rom.with_suffix(".elf").read_bytes()
    # M13.1 distinguishes a completed prologue from a later lab visit.
    rowan = ("HorizonSinnoh_RowanRevisitText" if b"HorizonSinnoh_RowanRevisitText\0" in elf
             else "HorizonM3_Text_RowanDone")
    ids = ids | elf_symbols(elf, {"HorizonM8_Text_JohtoGuest", rowan})
    checks = []
    with tempfile.TemporaryDirectory(prefix="m5-shared-world-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.new_game(KANTO)
            game.at(PROFESSORS[KANTO])
            game.starter_menu(KANTO, 1)
            game.qualify(KANTO)
            game.at(PROFESSORS[KANTO])
            game.grant_pass(KANTO)
            game.at(game.piers[KANTO])
            game.sail(KANTO, JOHTO, first=True)

            def title_tier(tier):
                game.set_qualifications((0, 1, 7)[tier])
                game.campaign_flag(HOENN, 200, tier == 2)  # World Champion.
                game.campaign_flag(HOENN, 208, tier == 2)  # First World title.

            for tier, greeting in enumerate(("HorizonM8_Text_JohtoGuest", "HorizonM5_Text_GuestChampion",
                                            "HorizonM5_Text_GuestWorldChampion")):
                title_tier(tier)
                if tier == 2:
                    game.warp(PORTS[JOHTO], *game.piers[JOHTO][1:3])
                require(game.discovered(JOHTO) == (tier == 2), "Guest host fixture has the wrong harbor state")
                game.at(GUEST_HOUSES[JOHTO])
                game.write(ids["gParties"] + 86, struct.pack("<H", 1))
                game.gba.press(A)
                game.wait(lambda: game.literal_message_is(greeting), f"guest host tier {tier} greeting", 1200)
                if tier == 2:
                    game.gba.step(240)
                    capture(shot, out, "shared-world-host")
                    game.wait(lambda: game.message_is("HorizonM4_Text_GuestUseHarbor"),
                              "World Champion host redirect to discovered harbor", 1200, A)
                    game.settle("World Champion host finishes the redirect")
                else:
                    game.yes("guest host crossing offer", accept=tier == 1, advance=True)
                    game.settle("guest host finishes the crossing offer")
                destination = game.piers[KANTO][0] if tier == 1 else GUEST_HOUSES[JOHTO][0]
                require(game.map_is(destination), f"Guest host tier {tier} changed the return destination")
                require(struct.unpack_from("<H", game.party(), 86)[0] > 1, f"Guest host tier {tier} did not heal")
                add(checks, f"guest host tier {tier} greeting, heal and return/harbor branch")

            # A qualified visitor can reach a lab before finishing its local story.
            game.at(ROWAN_LAB)
            game.gba.press(A)
            game.wait(lambda: game.message_is("HorizonM3_Text_BarryNeedsTV"), "Rowan's pre-prologue advice", 1200)
            game.settle("Rowan directs the visitor to the TV")
            add(checks, "World Champion visiting Rowan before the prologue gets the TV prerequisite")

            for region in (JOHTO, HOENN, SINNOH):
                for flag in (225, 227, 228):  # Arrival, starter, prologue completion.
                    game.campaign_flag(region, flag, True)
            game.campaign_flag(SINNOH, 235, True)  # Barry defeated at Lake Verity.
            birch_setup = struct.pack("<BHHBHBHBH", SETVAR, 0x4084, 5,    # Pokédex received.
                                      0x2A, 0x12F, 0x29, 0x380, 0x2A, 0x2D1)
            labs = (
                ("Elm", PROFESSORS[JOHTO], "HorizonM2b_Text_ElmViolet", b""),
                ("Oak", PROFESSORS[KANTO], "HorizonKanto_Text_OakRevisit", b""),
                ("Rowan", ROWAN_LAB, rowan, b""),
                ("Birch", BIRCH_LAB, "LittlerootTown_ProfessorBirchsLab_Text_CountlessPokemonAwait", birch_setup),
            )
            for professor, spot, normal, setup in labs:
                for tier, greeting in enumerate((None, "HorizonM5_Text_ProfessorChampion",
                                                "HorizonM5_Text_ProfessorWorldChampion")):
                    title_tier(tier)
                    game.at(spot, setup)
                    before = game.record()
                    game.write(ids["gStringVar4"], b"\xff" * 16)
                    game.gba.press(A)
                    if greeting:
                        game.wait(lambda: game.literal_message_is(greeting), f"{professor} tier {tier} greeting", 1200)
                        game.wait(lambda: game.message_is(normal), f"{professor} tier {tier} ordinary lab dialogue", 1200, A)
                    else:
                        game.wait(lambda: game.message_is(normal), f"{professor} ordinary lab dialogue", 1200, A)
                    game.settle(f"{professor} tier {tier} lab interaction")
                    require(game.map_is(spot[0]) and game.record() == before,
                            f"{professor} tier {tier} changed location or career progress")
                    add(checks, f"{professor} revisit tier {tier} preserves normal lab dialogue and progression")
        except ValueError:
            shot().save(out / "shared-world-stalled.png")
            raise
        finally:
            game.gba.close()
    return checks


def undiscovered_departure(rom, ids, envoy):
    with tempfile.TemporaryDirectory(prefix="m5-departure-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, _ = open_game(private, ids)
        try:
            game.init_career(KANTO)
            game.set_qualifications(7)
            game.warp(envoy["header"], *envoy["entry"])
            require(not any(game.discovered(region) for region in range(4)), "Fixture discovered a regional harbor")
            game.board(envoy)
            game.charter(0, envoy["header"], ids[envoy["header"]])
            require(not any(game.discovered(region) for region in range(4)), "Fallback discovered a regional harbor")
            checks = []
            add(checks, "departure fallback with zero discovered regional ports")
            return checks
        finally:
            game.gba.close()


def historical_continue(rom, ids, fixtures):
    checks = []
    with tempfile.TemporaryDirectory(prefix="m5-legacy-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        for fixture in fixtures:
            data = fixture.read_bytes()[:FLASH_BYTES]
            private.with_suffix(".sav").write_bytes(data)
            game, _ = open_game(private, ids)
            try:
                snapshot = Game.continue_game(game)
                source = flash_hzsv(data, snapshot["save_counter"])
                record = game.record()
                require(source[12:16] == record[12:16] and source[14:16] == b"\x01\x00"
                        and all(source[region_offset(r)] == record[region_offset(r)] for r in range(4)),
                        f"{fixture.name}: Continue changed home, badges, qualifications or content epoch")
                add(checks, f"historical FLASH1M {fixture.name}", sha256=sha256(data).hexdigest(),
                    map=f"{game.map_id:#06x}", pid=os.getpid())
            except (ValueError, OSError) as exc:
                checks.append(dict(case=f"historical FLASH1M {fixture.name}", result="fail", error=str(exc)))
                print("FAIL", fixture.name, exc, flush=True)
            finally:
                game.gba.close()
    return checks


def verify_career(rom, ids, conversion, trainer_data, out):
    with tempfile.TemporaryDirectory(prefix="m5-career-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        elf = rom.with_suffix(".elf").read_bytes()
        ids = ids | elf_symbols(elf, {"ExecuteMatchCall"})
        if conversion["m5_world"].get("johto_m92"):
            from gba_m86_verify import linked_ids
            private.with_suffix(".elf").write_bytes(elf)
            # Keep the verifier's normalized callback symbols when adding the
            # M9 dungeon symbols from the raw ELF.
            ids = linked_ids(elf) | ids
        checks, before, save, write_pid = fresh_process(play_career, private, ids, conversion, trainer_data, out)
        results, read_pid = fresh_process(
            continue_checkpoint, private, ids, before, out,
            "continuous-career-title-1-cold", "cold continuous career Lobby and first title reward")
        require(write_pid != read_pid, "Career Continue reused the saving process")
        checks.extend(results)
        add(checks, "FLASH1M continuous 32-badge championship career", save=save, write_pid=write_pid, read_pid=read_pid)
        return checks


def build_early_batteries(pinned, out):
    """Write untouched-source M2a/M2b batteries using their release test routes."""
    from gba_m2a_verify import M2A_SYMBOLS, STARTERS as HOENN_STARTERS, M2aGame
    from gba_m2b_verify import CHECKPOINT_SYMBOLS, MAP_IDS, STARTERS as JOHTO_STARTERS, JohtoGame
    from gba_save_restart_test import SYMBOLS

    class JohtoArchiveGame(JohtoGame):
        def train_starter(self):
            super().train_starter()
            # Writing the old-format checkpoint is the purpose of this run.
            # Keep the existing walking and battle route independent of combat RNG.
            self.write(self.symbols["gParties"] + 86, struct.pack("<7H", *([999] * 7)))

        def fight_north(self, trainer, party=()):
            # The final approach is a real step on Sprout Tower's encounter
            # floor. Suppress a wild encounter between that step and talking
            # to the trainer; the native trainer battle and win flag still run.
            block, _ = self.blocks()
            self.write(block + 0x13F4 + 2 * (0x4021 - 0x4000), struct.pack("<H", 250))
            return super().fight_north(trainer, party)

    batteries = out / "legacy-input"
    batteries.mkdir(exist_ok=True)
    paths = []
    sources = (
        ("m2a", M2aGame, HOENN_STARTERS, M2A_SYMBOLS, {}),
        ("m2b", JohtoArchiveGame, ("fresh", *JOHTO_STARTERS), CHECKPOINT_SYMBOLS, MAP_IDS),
    )
    for bundle, (profile, driver, scenarios, required, map_ids) in zip(pinned[:2], sources, strict=True):
        rom, _ = release(bundle, profile)
        ids = elf_symbols(rom.with_suffix(".elf").read_bytes(), SYMBOLS | required) | map_ids
        with tempfile.TemporaryDirectory(prefix="m5-early-batteries-") as directory:
            private = Path(directory) / ROM_NAME
            shutil.copyfile(rom, private)
            for scenario in scenarios:
                battery = private.with_suffix(".sav")
                battery.unlink(missing_ok=True)
                gba = MGBA(private)
                try:
                    saved = driver(gba, ids, scenario).new_game_and_save()
                finally:
                    gba.close()
                flash = battery.read_bytes()[:FLASH_BYTES]
                require(flash_hzsv(flash, saved["save_counter"]).hex() == saved["hzsv"],
                        f"{profile} {scenario} native save differs from live HZSV")
                path = batteries / f"{profile}-{scenario}-legacy.sav"
                path.write_bytes(flash)
                paths.append(path)
    return paths


def contact_sheet(out, envoys):
    panels = [
        ("Stadium Plaza · South Pier", "plaza-pier"),
        ("Stadium Plaza · Monument", "plaza-center"),
        ("Stadium Plaza · Entrance", "plaza-entrance"),
        ("World Stadium Lobby", "lobby"),
        ("Quarterfinal · Steven", "steven"), ("Quarterfinal · Blue", "blue"),
        ("Semifinal · Lance", "lance"), ("Semifinal · Wallace", "wallace"),
        ("Final · Cynthia", "cynthia"), ("Final · Cynthia battle", "cynthia_battle"), ("Grand Final · Red", "red"),
        ("Hall of Champions", "hall-of-champions"), ("World Hall of Fame", "hall-of-fame-title-1"),
        *((row["map"], "envoy-" + row["map"]) for row in envoys),
    ]
    sheet = Image.new("RGB", (480 * 3, 348 * ((len(panels) + 2) // 3)), "#192332")
    draw = ImageDraw.Draw(sheet)
    for i, (caption, filename) in enumerate(panels):
        x, y = 480 * (i % 3), 348 * (i // 3)
        draw.text((x + 8, y + 6), caption, fill="white")
        with Image.open(out / (filename + ".png")) as frame:
            sheet.paste(frame.resize((480, 320), Image.Resampling.NEAREST), (x, y + 25))
    sheet.save(out / "m5_world_championship_sheet.png")


def polish_contact_sheet(out):
    panels = (
        ("Stadium Plaza pier", "plaza-pier"),
        ("Exp. Share in the Bag", "exp-share-desc"),
        ("Trainer Card front", "trainer-card-front"),
        ("Trainer Card back", "trainer-card-back"),
        ("Guest-house host", "shared-world-host"),
    )
    sheet = Image.new("RGB", (1440, 1536), "#192332")
    draw = ImageDraw.Draw(sheet)
    for i, (caption, name) in enumerate(panels):
        x, y = 720 * (i % 2), 512 * (i // 2)
        draw.text((x + 8, y + 8), caption, fill="white")
        with Image.open(out / (name + "-3x.png")) as frame:
            sheet.paste(frame, (x, y + 32))
    sheet.save(out / "m55a1_sheet.png")


MAP_SELECT, MAP_R, MAP_L = 0x004, 0x100, 0x200
MENU_POKENAV, MENU_FLY, MENU_WORLD_MAP = 3, 15, 16
OPTIONS_BUTTON_MODE_OFFSET, OPTIONS_BUTTON_MODE_L_EQUALS_A = 0x13, 2
ATLAS_LANDMARKS = ("JOHTO", "KANTO", "HOENN", "SINNOH", "INDIGO", "STADIUM")
ATLAS_CYCLE = (JOHTO, 4, KANTO, HOENN, SINNOH, 5)
ATLAS_SYMBOLS = {
    "CB2_WorldMap", "CB2_FlyMap", "sWorldMapLandmark", "sWorldMapStatus", "sRegionMap",
    "sWorldMapPoints", "sWorldMapCursor",
    "CB_HandleM5RegionalInput", "CB_HandleFlyMapInput",
    "sFlyMap", "sM5Browsing", "sM5BrowseRegion", "sStartMenuWindowId", "gWindows",
    "SpriteCB_WorldPlayerIcon", "SpriteCB_PlayerIconMapFull", "SpriteCB_FlyDestIcon",
    "SpriteCB_CityZoomText", "sPokedexAreaScreen",
    "gRegionMapEntries", "SPECIAL_EnableNationalPokedex", "Task_HandlePokedexInput", "Task_HandleInfoScreenInput", "Task_HandlePokedexAreaScreenInput",
    "sCurrentMapMusic", "gMPlayInfo_BGM", "gPokenavResources", "GetRegionMapCallback", "GetMenuHandlerCallback",
    "MAP_JOHTO_NEW_BARK_TOWN", "MAP_JOHTO_CHERRYGROVE_CITY", "MAP_JOHTO_INDIGO_PLATEAU",
    "MAP_PALLET_TOWN", "MAP_LITTLEROOT_TOWN", "MAP_SINNOH_TWINLEAF_TOWN", "MAP_JOHTO_MT_SILVER_SUMMIT",
    "MAP_JOHTO_GOLDENROD_CITY", "MAP_JOHTO_ECRUTEAK_CITY", "MAP_SINNOH_JUBILIFE_CITY",
    "MAP_SINNOH_HEARTHOME_CITY", "MAP_SINNOH_VEILSTONE_CITY",
}


def atlas_text(text):
    glyphs = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 /+-.",
                      (*range(0xBB, 0xD5), *range(0xA1, 0xAB), 0x00, 0xBA, 0x2E, 0xAE, 0xAD), strict=True))
    return bytes(glyphs[char] for char in text.rstrip())


class WorldMapGame(WorldGame):
    def pokenav_menu_is(self, callback):
        base = self.read("gPokenavResources")
        return base and self.gba.read32(self.gba.core, base) & ~1 == self.symbols[callback]

    def open_pokenav_map(self):
        self.open_start_action(MENU_POKENAV)
        self.gba.step(140)
        self.gba.press(A)
        self.wait(lambda: self.pokenav_menu_is("GetRegionMapCallback"), "PokéNav Region Map", 240)
        self.gba.step(100)

    def close_pokenav_map(self):
        self.gba.press(B)
        self.wait(lambda: self.pokenav_menu_is("GetMenuHandlerCallback"), "B reopens PokéNav main menu", 240)
        self.gba.step(100)
        self.gba.press(B)
        self.wait(lambda: self.task("Task_ShowStartMenu") is not None, "B closes PokéNav to Start menu", 300)
        self.gba.step(2)
        self.gba.press(B)
        self.wait(self.field_control, "close PokéNav", 300)

    def map_screen(self, browse=None):
        def ready():
            if browse is None:
                return self.callback("CB2_WorldMap") and not self.read("gPaletteFade", 8, 15) & 0x80
            fly_map = self.read("sFlyMap")
            callback = "CB_HandleM5RegionalInput" if browse else "CB_HandleFlyMapInput"
            return (self.callback("CB2_FlyMap") and fly_map
                    and self.gba.read32(self.gba.core, fly_map) & ~1 == self.symbols[callback])

        self.wait(ready, "world overview" if browse is None else "regional map", 300)
        self.gba.step(4)
        if browse is None:
            lang = getattr(self, "lang", "en")
            tiles, tilemap, _ = stadium.world_map_assets(lang=lang)
            require(self.gba.read(0x06000000, len(tiles)) == tiles
                    and self.gba.read(0x0600F800, len(tilemap)) == tilemap
                    and not any(self.gba.read(0x06008000, 32)),
                    "World Map VRAM or the transparent overlay tile is corrupt")

    def map_sprites(self, name):
        callback = self.symbols[name]
        data = self.gba.read(self.symbols["gSprites"], 64 * 0x44)
        sprites = []
        for offset in range(0, len(data), 0x44):
            if data[offset + 0x3E] & 1 and struct.unpack_from("<I", data, offset + 0x1C)[0] & ~1 == callback:
                x, y = struct.unpack_from("<hh", data, offset + 0x20)
                sprites.append((x, y, bool(data[offset + 0x3E] & 4)))
        return sprites

    def choose_landmark(self, landmark):
        current = self.read("sWorldMapLandmark", 8)
        count = (ATLAS_CYCLE.index(landmark) - ATLAS_CYCLE.index(current)) % len(ATLAS_CYCLE)
        for _ in range(count):
            self.gba.press(MAP_R)
        require(self.read("sWorldMapLandmark", 8) == landmark, "World Map shoulder cycle is incorrect")

    def expected_map_status(self, choice):
        badge_counts = [value.bit_count() for value in self.badges()]
        qualifications = self.record()[13]
        name = ATLAS_LANDMARKS[choice]
        if getattr(self, "lang", "en") == "de":
            if choice == 4:
                return f"INDIGO-LIGA  J+K {sum(badge_counts[:2])}/16", "ROT " + ("OK" if qualifications & 1 else "--")
            if choice == 5:
                state = "OFFEN" if qualifications == 7 else "GESPERRT"
                return "WELTSTADION  " + state, f"QUALIF. {qualifications.bit_count()}/3  TITEL {self.titles()}"
            harbor = self.discovered(choice)
            port = ("OLIVIANA" if harbor else "HAFEN", "ORANIA", "GRAPHITPORT", "FLEETBURG")[choice]
            detail = port + (" OK" if harbor else " --")
            if choice >= HOENN:
                detail += "  " + name + (" OK" if qualifications & (1 << (choice - 1)) else " --")
            return f"{name}  ORDEN {badge_counts[choice]}/8", detail
        if choice == 4:
            return f"INDIGO LEAGUE  J+K {sum(badge_counts[:2])}/16", "RED " + ("OK" if qualifications & 1 else "--")
        if choice == 5:
            state = "OPEN" if qualifications == 7 else "LOCKED"
            return "WORLD STADIUM  " + state, f"QUALS {qualifications.bit_count()}/3  TITLES {self.titles()}"

        harbor = self.discovered(choice)
        port = ("OLIVINE" if harbor else "HARBOR", "VERMILION", "SLATEPORT", "CANALAVE")[choice]
        detail = port + (" OK" if harbor else " --")
        if choice >= HOENN:
            detail += "  " + name + (" OK" if qualifications & (1 << (choice - 1)) else " --")
        return f"{name}  BADGES {badge_counts[choice]}/8", detail

    def assert_map_status(self, choice):
        require(self.read("sWorldMapLandmark", 8) == choice, f"Wrong landmark, expected {ATLAS_LANDMARKS[choice]}")
        cursor = self.read("sWorldMapCursor", 8)
        require(cursor < 64, "World Map cursor was not allocated")
        sprite = self.gba.read(self.symbols["gSprites"] + cursor * 0x44, 0x44)
        point = stadium.WORLD_MAP_LANDMARKS[ATLAS_LANDMARKS[choice]]
        require(sprite[0x3E] & 1 and not sprite[0x3E] & 4 and struct.unpack_from("<hh", sprite, 0x20) == point,
                f"World Map cursor missing or off center at {ATLAS_LANDMARKS[choice]} {point}")
        lines = self.gba.read(self.symbols["sWorldMapStatus"], 64)
        actual = tuple(lines[i:i + 32].split(b"\xff", 1)[0] for i in (0, 32))
        expected = self.expected_map_status(choice)
        require(actual == tuple(map(atlas_text, expected)), f"Status for {expected} differs from HZSV: {actual}")
        return expected

    def regional_name(self):
        pointer = self.read("sRegionMap")
        return self.gba.read(pointer + 4, 20).split(b"\xff", 1)[0].rstrip(b"\x00")

    def regional_cursor_cell(self):
        x, y = struct.unpack("<HH", self.gba.read(self.read("sRegionMap") + 0x54, 4))
        return x - 1, y - 2  # Native cursor coordinates start at (1, 2).

    def move_regional_cursor(self, target):
        x, y = self.regional_cursor_cell()
        dx, dy = target[0] - x, target[1] - y
        for _ in range(abs(dx)):
            self.gba.press(RIGHT if dx > 0 else LEFT, 6)
        for _ in range(abs(dy)):
            self.gba.press(DOWN if dy > 0 else UP, 6)
        require(self.regional_cursor_cell() == tuple(target), f"Regional cursor missed {target}")

    def assert_regional_map(self, region, name, *, player=False, visited=True):
        self.map_screen(True)
        require(self.read("sM5BrowseRegion", 8) == region, f"Wrong regional map, expected {region}")
        require(self.regional_name() == atlas_text(name), f"Wrong regional cursor label at {name}: {self.regional_name()}")
        require(bool(self.map_sprites("SpriteCB_PlayerIconMapFull")) == player, "Wrong regional player marker visibility")
        if visited:
            require(self.map_sprites("SpriteCB_FlyDestIcon"), "Visited destination markers are missing")

    def world_head(self, landmark):
        x, y = stadium.WORLD_MAP_LANDMARKS[ATLAS_LANDMARKS[landmark]]
        # Observe both phases of the blink, then capture with the player visible.
        for hidden in (True, False):
            self.wait(lambda: self.map_sprites("SpriteCB_WorldPlayerIcon") == [(x, y - 15, hidden)],
                      f"player head at {ATLAS_LANDMARKS[landmark]} (hidden={hidden})", 60)
        self.gba.step(2)


def world_map_contact_sheet(out, panels, filename="m55a4_sheet.png"):
    columns, width, height = 3, 736, 520
    sheet = Image.new("RGB", (columns * width, height * ((len(panels) + columns - 1) // columns)), "#142638")
    font = ImageFont.load_default(size=20)
    draw = ImageDraw.Draw(sheet)
    for i, (caption, shot) in enumerate(panels.items()):
        x, y = i % columns * width + 8, i // columns * height + 6
        draw.text((x, y), caption, fill="#f3e5b7", font=font)
        sheet.paste(shot.resize((720, 480), Image.Resampling.NEAREST), (x, y + 28))
    sheet.save(out / filename)


def pokenav_header_parts(frame):
    # Sample the sprite lettering away from the border and spinning PokéNav icon.
    return frame.crop((130, 1, 184, 13)), frame.crop((184, 1, 204, 13))


def regional_pixel(point):
    return point[0] * 8 + 12, point[1] * 8 + 20


def verify_route28_map_position(game, shot, out, checks):
    route = "MAP_KANTO_ROUTE28_LINK"
    cell = (1, 8)
    marker = regional_pixel(cell)
    game.warp(route, 14, 24)
    for mode, action, browse in (("town_map", MENU_WORLD_MAP, True), ("fly", MENU_FLY, False)):
        game.open_start_action(action)
        if browse:
            game.map_screen()
            game.assert_map_status(KANTO)
            game.gba.press(A)
        game.map_screen(browse)
        name, cursor = game.regional_name(), game.regional_cursor_cell()
        player = game.map_sprites("SpriteCB_PlayerIconMapFull")
        require(name == atlas_text("ROUTE 28") and cursor == cell and [sprite[:2] for sprite in player] == [marker],
                f"Route 28 {mode} opened with label {name}, cursor {cursor}, and player {player}")
        game.gba.step(45)
        game.wait(lambda: game.map_sprites("SpriteCB_PlayerIconMapFull") == [(*marker, False)],
                  f"visible Route 28 marker on {mode}", 40)
        capture(shot, out, f"route28_{mode}_after")
        add(checks, f"Route 28 {mode} opens with the cursor and player on ROUTE 28", cell=cell, player_marker=marker)
        game.gba.press(B)
        if browse:
            game.map_screen()
        else:
            game.wait(lambda: game.task("Task_ShowStartMenu") is not None, "Fly cancel restores Start menu", 300)
            game.gba.step(30)
        game.gba.press(B)
        game.wait(lambda: game.field_control() and game.map_is(route), f"return from Route 28 {mode}", 300)


ATLAS_STOPS = {
    "johto": """NEW_BARK_TOWN GOLDENROD_CITY NATIONAL_PARK ECRUTEAK_CITY TIN_TOWER OLIVINE_CITY
                WHIRL_ISLANDS MT_MORTAR DARK_CAVE LAKE_OF_RAGE BLACKTHORN_CITY INDIGO_PLATEAU
                MT_SILVER ROUTE_28 ROUTE_32 SPROUT_TOWER RUINS_OF_ALPH UNION_CAVE SLOWPOKE_WELL
                ILEX_FOREST BURNED_TOWER OLIVINE_LIGHTHOUSE ICE_PATH DRAGONS_DEN TOHJO_FALLS VICTORY_ROAD""",
    "sinnoh": """TWINLEAF_TOWN JUBILIFE_CITY CANALAVE_CITY IRON_ISLAND FULLMOON_ISLAND FLOAROMA_TOWN
                 VALLEY_WINDWORKS ETERNA_CITY ETERNA_FOREST HEARTHOME_CITY MT_CORONET SPEAR_PILLAR
                 DISTORTION_WORLD VEILSTONE_CITY SENDOFF_SPRING TURNBACK_CAVE PASTORIA_CITY SUNYSHORE_CITY
                 VICTORY_ROAD POKEMON_LEAGUE ROUTE_224 SNOWPOINT_CITY SNOWPOINT_TEMPLE FIGHT_AREA
                 SURVIVAL_AREA RESORT_AREA STARK_MOUNTAIN GREAT_MARSH_GATE LOST_TOWER LAKE_VERITY
                 LAKE_ACUITY LAKE_VALOR POKEMON_MANSION TROPHY_GARDEN SOLACEON_RUINS""",
    "kanto": "CERULEAN_CAVE SEAFOAM_ISLANDS POWER_PLANT KANTO_VICTORY_ROAD INDIGO_PLATEAU KANTO_ROUTE_28 JOHTO_MT_SILVER",
    "hoenn": "SOUTHERN_ISLAND SKY_PILLAR HORIZON_WORLD_STADIUM",
}


def atlas_capture(game, frame, out, slug):
    folder = out / "atlas"
    folder.mkdir(exist_ok=True)
    # OAM palette numbers for all allocated sprites, including blinking pins.
    sprites = game.gba.read(game.symbols["gSprites"], 64 * 0x44)
    banks = {sprites[i + 5] >> 4 for i in range(0, len(sprites), 0x44) if sprites[i + 0x3E] & 1}
    require(len(banks) <= 14, f"{slug} uses {len(banks)} OBJ palettes")
    game.chart_palettes[slug] = sorted(banks)
    frame.resize((720, 480), Image.Resampling.NEAREST).save(folder / (slug + ".png"))


def visit_chart_stops(game, shot, out, region, row, checks):
    """Use D-pad input, including both projections of the shared border."""
    required = set(ATLAS_STOPS[region].split())
    require(required <= row["points"].keys(), f"Missing {region} landmark {required - row['points'].keys()}")
    stops = row["points"] if region in ("johto", "sinnoh") else required
    for name in sorted(stops, key=lambda n: row["points"][n][::-1]):
        point = row["points"][name]
        game.move_regional_cursor(point)
        game.gba.step(12)
        index = row["section_indices"][name]
        entry = game.symbols["gRegionMapEntries"] + index * 8
        label = game.gba.read(game.gba.read32(game.gba.core, entry + 4), 20).split(b"\xff")[0]
        active, kind = struct.unpack("<HB", game.gba.read(game.read("sRegionMap"), 3))
        require(active == index and kind and label and game.regional_name() == label,
                f"{region} {point} expected {name} ({index}, {label}), got {active}, {kind}, {game.regional_name()}")
        atlas_capture(game, shot(), out, f"town-{region}-" + name.lower().replace("_", "-"))
        add(checks, f"Town Map cursor selects {region} {name}", cell=point, section=index)


def verify_linked_charts(rom, charts, checks):
    """Check all four grids and the actual headers, including floors without a popup."""
    from gba_m56_playtest import _elf_symbols, parse_all_elf_map_symbols, read_rom_map_header_meta
    from gba_m9_verify import linked_maps

    elf = rom.with_suffix(".elf").read_bytes()
    data = rom.read_bytes()
    layouts = dict(johto="sJohtoFlyLayout", sinnoh="sSinnohFlyLayout",
                   kanto="sRegionMapSections_Kanto", hoenn="sRegionMap_MapSectionLayout")
    symbols = {k: v for k, v, _, _ in _elf_symbols(elf)
               if k in ("gMapGroups", "gRegionMapEntries", *layouts.values()) or k.startswith("MAPSEC_")}
    require(symbols["MAPSEC_NONE"] == 440 and symbols["MAPSEC_SINNOH_GREAT_MARSH_GATE"] == 441
            and symbols["MAPSEC_SINNOH_LOST_TOWER"] == 442, "M5 named section numbers or sentinel changed")
    slots = dict(linked_maps(data, symbols["gMapGroups"], _elf_symbols(elf)))
    require(len(slots) == linked_roster_totals(parse_all_elf_map_symbols(elf), elf)[0], "Unexpected linked map count for the M10 atlas")
    headers = {n: read_rom_map_header_meta(data, symbols["gMapGroups"], packed)["mapsec"]
               for n, packed in parse_all_elf_map_symbols(elf).items() if packed in slots}
    linked = set(headers.values())
    # The FRLG versions of the Plateau and Victory Road are unlinked.
    # Their Kanto projections lead to the same Johto league and cave.
    border = {"INDIGO_PLATEAU": "JOHTO_INDIGO_PLATEAU", "KANTO_VICTORY_ROAD": "JOHTO_VICTORY_ROAD"}
    for region, row in charts.items():
        grid = struct.unpack_from("<420H", data, symbols[layouts[region]] - 0x08000000)
        expected = [symbols["MAPSEC_NONE"]] * 420
        for key, cells in row["cells"].items():
            index = row["section_indices"][key]
            playable = symbols["MAPSEC_" + border[key]] if region == "kanto" and key in border else index
            require(playable in linked, f"{region} {key} has no playable map")
            for x, y in cells:
                require(expected[y*28+x] == symbols["MAPSEC_NONE"], f"{region} overlapping cell {x}, {y}")
                expected[y*28+x] = index
        require(grid == tuple(expected), f"Linked {region} grid differs from the packed chart")
        for key in ATLAS_STOPS[region].split():
            if key in ("JOHTO_MT_SILVER", "ROUTE_28"):  # Cross-border aliases use their home coordinates.
                continue
            index = row["section_indices"][key]
            anchor = struct.unpack_from("<2B", data, symbols["gRegionMapEntries"] + index * 8 - 0x08000000)
            require(anchor == tuple(row["points"][key]), f"{region} {key} marker is off its section")
        add(checks, f"All 420 {region} cells agree with the linked chart and have playable destinations",
            destinations=len(row["cells"]), occupied=sum(map(len, row["cells"].values())))
        if "bindings" not in row:
            continue
        actual = {name: idx for name, idx in headers.items() if name.startswith(f"MAP_{region.upper()}_")}
        require(actual == {name: symbols[section] for name, section in row["bindings"].items()},
                f"{region} linked headers differ from the final map registry")
        for section in set(row["bindings"].values()):
            idx = symbols[section]
            parent = row["parents"].get(section, {}).get("parent", section)
            x, y = struct.unpack_from("<2B", data, symbols["gRegionMapEntries"] + idx * 8 - 0x08000000)
            require(grid[y*28+x] == symbols[parent], f"Missing {section} at ({x}, {y})")
        add(checks, f"Every linked {region} header resolves to its landmark or parent", maps=len(actual))


def verify_regional_entries(game, regional, checks):
    for region, row in regional.items():
        for name in row["points"]:
            index = row["section_indices"][name]
            entry = game.gba.read(game.symbols["gRegionMapEntries"] + index * 8, 4)
            expected = [1, 8, 1, 1] if name == "ROUTE_28" else row["dimensions"][name]
            require(entry == bytes(expected), f"Linked {region} {name} has misplaced cursor/Fly dimensions: {entry}")
        for name, parent in row["parents"].items():
            entry = game.gba.read(game.symbols["gRegionMapEntries"] + parent["index"] * 8, 4)
            require(entry == bytes([*parent["grid"], 1, 1]), f"Linked parent pin for {name} is misplaced")
        require(row["tiles"] <= 256 and row["palette_base"] == 112 and row["palette_colors"] <= 48,
                f"Invalid {region} affine tile or palette budget")
        add(checks, f"linked {region} entries align every city, route, landmark and parent with staged art",
            points=len(row["points"]), parents=len(row["parents"]), tiles=row["tiles"], colors=row["palette_colors"])


def verify_regional_art(game, region, row, checks, label, *, dex=False):
    bg = 3 if dex else 2
    control = game.gba.read16(game.gba.core, 0x04000008 + bg * 2)
    char_base = 0x06000000 + (control >> 2 & 3) * 0x4000
    map_base = 0x06000000 + (control >> 8 & 31) * 0x800
    gfx = game.gba.read(char_base, row["tiles"] * 64)
    tilemap = game.gba.read(map_base, 2048 if dex else row["map_size"][0] ** 2)
    palette = game.gba.read(0x05000000 + 112 * 2, 48 * 2)
    require(sha256(gfx).hexdigest() == row["pixels_sha256"], f"{label} {region} tiles are garbled")
    require(sha256(tilemap).hexdigest() == row["dex_tilemap_sha256" if dex else "tilemap_sha256"],
            f"{label} {region} tilemap has the wrong stride or screen-entry format")
    require(sha256(palette).hexdigest() == row["palette_sha256"], f"{label} {region} palette is corrupt")
    require(control >> 14 == (0 if dex else {32: 1, 64: 2}[row["map_size"][0]]), f"{label} {region} background has the wrong dimensions")
    add(checks, f"{label} {region} full-color live VRAM, palette and map stride", bg=bg, tiles=row["tiles"])


def verify_fly_marker_centers(game, region, row, checks, *, north=False):
    cells = [row["points"][name] for name in row["fly_points"]]
    if north:
        cells.append((21, 6))
    expected = sorted(regional_pixel(cell) for cell in cells)
    actual = sorted(sprite[:2] for sprite in game.map_sprites("SpriteCB_FlyDestIcon"))
    require(actual == expected, f"{region} Fly icons drift off city centers: {actual} != {expected}")
    add(checks, f"{region} every visited Fly icon is centered on its own city/Center square", points=len(expected))


def verify_wide_city_fly(game, region, row, origin, checks, *, split_league=False):
    for name in row["fly_points"]:
        if len(row["cells"][name]) < 2 or name.startswith("ROUTE_"):
            continue
        section = row["section_indices"][name]
        city = name.replace("_", " ")
        destination = row["fly_points"][name]["map"]
        for i, cell in enumerate(row["cells"][name]):
            label = "center" if i == 0 else f"extension {i}"
            # Since M16.1 the two League cells have independent visit flags.
            league = split_league and region == "sinnoh" and name == "POKEMON_LEAGUE"
            game.warp(*origin)
            game.open_start_action(MENU_FLY)
            game.map_screen(False)
            game.move_regional_cursor(cell)
            active_section, section_type = struct.unpack("<HB", game.gba.read(game.read("sRegionMap"), 3))
            require(active_section == section and section_type == 2  # MAPSECTYPE_CITY_CANFLY
                    and game.regional_name() == atlas_text(city),
                    f"{region} Fly cursor did not select visited {city} at {cell}")
            game.gba.press(A)
            game.wait(lambda: game.field_control() and game.map_is(destination),
                      f"Fly to {city} from its {label} cell", 1200, A)
            if league:
                landing = {(21, 6): (16, 14), (21, 7): (11, 59)}[tuple(cell)]
                require(game.tile() == landing, f"League Fly {cell} landed at {game.tile()}")
            add(checks, f"Fly {city} {label} cell names the city and lands there", cell=cell, map=destination)


def verify_dex_regional_map(game, shot, region, row, out, checks):
    # Register Zubat, a wild species in both regions, ahead of the starter.
    block, _ = game.blocks()
    index, bit = divmod(41 - 1, 8)
    offset = block + 0x316C + index  # SaveBlock1.dexSeen
    game.write(offset, bytes([game.gba.read8(game.gba.core, offset) | (1 << bit)]))
    game.open_start_action(0)
    game.wait(lambda: game.task("Task_HandlePokedexInput") is not None, "Pokédex list", 600)
    game.gba.step(60)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_HandleInfoScreenInput") is not None, "Pokédex information", 600)
    game.gba.step(60)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_HandlePokedexAreaScreenInput") is not None, "Pokédex Area", 600)
    game.gba.step(100)
    verify_regional_art(game, region, row, checks, "Pokédex Area", dex=True)
    area = game.read("sPokedexAreaScreen")
    count = game.gba.read16(game.gba.core, area + 0x110)
    require(0 < count <= 64, f"{region} Pokédex has no encounters or overflowed the area list")
    sections = [v for _, _, v in struct.iter_unpack("<BBH", game.gba.read(area + 0x10, count * 4))]
    require(len(set(sections)) == count and set(sections) <= set(row["section_indices"].values()),
            f"{region} Pokédex has duplicate or unreachable section highlights")
    # Full glow is tile 16 of palette 10. Ignore the surrounding edge tiles.
    glow = struct.unpack("<640H", game.gba.read(area + 0x116, 1280))
    expected = {(y+2)*32+x+1 for name, cells in row["cells"].items()
                if row["section_indices"][name] in sections for x, y in cells}
    require({i for i, tile in enumerate(glow) if tile == 0xA010} == expected,
            f"{region} Pokédex encounter glow is offset from the native chart")
    add(checks, f"Pokédex Area highlights {region} encounter cells", sections=count, cells=len(expected))
    capture(shot, out, "dex-" + region)
    atlas_capture(game, shot(), out, "dex-" + region)
    # Area -> information -> list -> field. HGSS's tab navigation may return
    # directly to the list; stop as soon as the field menu has been restored.
    for _ in range(5):
        game.gba.press(B)
        game.gba.step(100)
        if game.field_control() or game.task("Task_ShowStartMenu") is not None:
            break
    if game.task("Task_ShowStartMenu") is not None:
        game.gba.press(B)
    game.wait(game.field_control, "close Pokédex Area", 600)


def verify_world_map(rom, ids, out):
    checks, panels = [], {}
    world = json.loads(rom.with_name("receipt.json").read_text())["conversion"]["m5_world"]
    regional = world["regional_maps"]
    charts = regional | world["native_charts"]
    verify_linked_charts(rom, charts, checks)
    boot_maps = (
        ("MAP_JOHTO_NEW_BARK_TOWN", 20, 12), ("MAP_PALLET_TOWN", 10, 19),
        ("MAP_LITTLEROOT_TOWN", 6, 11), ("MAP_SINNOH_TWINLEAF_TOWN", 14, 11),
        ("MAP_JOHTO_INDIGO_PLATEAU", 11, 9), (PLAZA, *stadium.PLAZA_PIER),
    )
    with tempfile.TemporaryDirectory(prefix="m55a4-map-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids, WorldMapGame)
        try:
            game.new_game(JOHTO)
            game.chart_palettes = {}
            # The GBA's APCS ABI rounds each two-byte WorldMapPoint up to a word.
            raw = game.gba.read(ids["sWorldMapPoints"], 4 * len(ATLAS_LANDMARKS))
            points = dict(zip(ATLAS_LANDMARKS, struct.iter_unpack("<BBxx", raw), strict=True))
            require(points == stadium.WORLD_MAP_LANDMARKS,
                    "Linked World Map landmarks differ from the chart")
            add(checks, "All six linked World Map points match the renderer in landmark enum order")
            verify_regional_entries(game, regional, checks)
            actions = game.open_start_action(MENU_WORLD_MAP)
            require(0 not in actions and MENU_POKENAV not in actions,
                    "Fresh player should be able to open World Map before Pokédex and PokéNav")
            game.map_screen()
            game.world_head(JOHTO)
            require(game.assert_map_status(JOHTO) == ("JOHTO  BADGES 0/8", "HARBOR --"), "Wrong fresh Johto status")
            game.choose_landmark(5)
            require(game.assert_map_status(5)[0] == "WORLD STADIUM  LOCKED", "Fresh Stadium should be locked")
            panels["Locked World Stadium"] = shot()
            game.gba.press(B)
            game.wait(game.field_control, "return to New Bark bedroom", 300)
            add(checks, "minute-one World Map with neither Pokédex nor PokéNav")

            game.at(PROFESSORS[JOHTO])
            game.starter_menu(JOHTO, 1)
            for region, count in enumerate((5, 6, 7, 8)):
                game.grant_campaign_badges(region, count)
            # Authored checkpoint with different live badge counts, ports and visits.
            for region in (JOHTO, HOENN, SINNOH):
                address = game.blocks()[0] + HZSV_OFFSET + region_offset(region) + 36
                transfers = list(struct.unpack("<8I", game.gba.read(address, 32)))
                transfers[transfers.index(0xFFFFFFFF)] = game.pier_ids[region]
                game.write(address, struct.pack("<8I", *transfers))
            game.campaign_flag(HOENN, 208, True)
            game.campaign_flag(HOENN, 210, True)
            game.campaign_flag(SINNOH, 199, True)  # Clear the story blockade before testing Sunyshore Fly.
            game.write(game.blocks()[0] + HZSV_OFFSET + 404, struct.pack("<H", 1 << 1))
            setup = b"".join(struct.pack("<BH", SETFLAG, flag)
                             for flag in sorted({0x860, 0x861, 0x862, 0x493, 0x494, 0x49E, 0x4B0, 0x86F, 0x4D3,
                                                 *(p["flag"] for row in regional.values() for p in row["fly_points"].values())}))
            setup += struct.pack("<BH", 0x25, ids["SPECIAL_EnableNationalPokedex"])
            game.warp(*boot_maps[JOHTO], setup)
            game.set_qualifications(0b011)
            game.gba.step(300)  # The arrival banner must have left the screen.
            field = shot()
            original_grid = game.viewport_words()
            original_music = (game.read("sCurrentMapMusic", 16), game.read("gMPlayInfo_BGM"))
            original_state = game.snapshot()

            actions = game.open_start_action(MENU_WORLD_MAP, confirm=False)
            required_order = (0, 1, 2, MENU_POKENAV, MENU_FLY, MENU_WORLD_MAP, 4, 5, 6, 7)
            require(tuple(action for action in actions if action in required_order) == required_order,
                    f"Fully unlocked Start menu has missing or reordered entries: {actions}")
            window = game.read("sStartMenuWindowId", 8)
            _, left, top, width, height = game.gba.read(ids["gWindows"] + window * 12, 5)
            require(left + width + 1 <= 30 and top + height + 1 <= 20,
                    f"Start menu border clips with {len(actions)} rows")
            panels[f"Start Menu · {len(actions)} entries"] = shot()
            game.gba.press(A)
            game.map_screen()
            game.world_head(JOHTO)
            require(game.assert_map_status(JOHTO)[1] == "OLIVINE OK", "Olivine visit was lost")
            panels["World overview · Johto"] = shot()
            atlas_capture(game, shot(), out, "world-johto")
            shot().resize((720, 480), Image.Resampling.NEAREST).save(out / "m55a4_world_map_3x.png")
            add(checks, "fully populated Start Menu fits World Map, Fly and Exit", actions=actions,
                window=[left, top, width, height])

            game.gba.press(RIGHT)
            game.assert_map_status(4)
            game.gba.press(MAP_L)
            game.assert_map_status(JOHTO)
            for choice in ATLAS_CYCLE[1:]:
                game.gba.press(MAP_R)
                game.assert_map_status(choice)
                game.world_head(JOHTO)
                panels[f"World overview · {ATLAS_LANDMARKS[choice].title()}"] = shot()
                atlas_capture(game, shot(), out, "world-" + ATLAS_LANDMARKS[choice].lower())
            game.gba.press(MAP_R)
            game.assert_map_status(JOHTO)
            add(checks, "D-Pad and both shoulders move between six live World Map landmarks")

            # Enter remote Kanto, cycle directly through Hoenn, Sinnoh and Johto,
            # then return to the same selection in the overview.
            game.choose_landmark(KANTO)
            game.gba.press(A)
            game.assert_regional_map(KANTO, "PALLET TOWN")
            panels["Kanto · viewed from Johto"] = shot()
            visit_chart_stops(game, shot, out, "kanto", charts["kanto"], checks)
            game.gba.press(MAP_R)
            game.assert_regional_map(HOENN, "LITTLEROOT TOWN")
            panels["Hoenn · viewed from Johto"] = shot()
            visit_chart_stops(game, shot, out, "hoenn", charts["hoenn"], checks)
            game.gba.press(MAP_R)
            game.assert_regional_map(SINNOH, "TWINLEAF TOWN")
            panels["Sinnoh · viewed from Johto"] = shot()
            capture(shot, out, "sinnoh-map")
            verify_regional_art(game, "sinnoh", regional["sinnoh"], checks, "World Map")
            verify_fly_marker_centers(game, "sinnoh", regional["sinnoh"], checks)
            game.gba.press(UP)
            game.gba.step(10)
            require(game.regional_name() == atlas_text("ROUTE 201"), "Regional cursor did not name the nearby Sinnoh route")
            points = regional["sinnoh"]["points"]
            x, y = points["HEARTHOME_CITY"]
            for name, cell in (("HEARTHOME CITY", (x + 1, y)), ("ROUTE 209", points["ROUTE_209"]),
                               ("SOLACEON TOWN", points["SOLACEON_TOWN"])):
                game.move_regional_cursor(cell)
                require(game.regional_name() == atlas_text(name), f"Sinnoh regional cursor did not name {name}")
            add(checks, "Sinnoh World Map names Hearthome's east exit, Route 209 and Solaceon in order")
            visit_chart_stops(game, shot, out, "sinnoh", charts["sinnoh"], checks)
            game.gba.press(MAP_R)
            game.assert_regional_map(JOHTO, "NEW BARK TOWN", player=True)
            game.wait(lambda: any(not sprite[2] for sprite in game.map_sprites("SpriteCB_PlayerIconMapFull")),
                      "visible Johto player head for the regional capture", 40)
            game.gba.step(2)  # Let the updated sprite reach OAM and the displayed frame.
            panels["Johto · local player and visited Fly points"] = shot()
            capture(shot, out, "johto-map")
            verify_regional_art(game, "johto", regional["johto"], checks, "World Map")
            verify_fly_marker_centers(game, "johto", regional["johto"], checks)
            game.gba.press(B)
            game.map_screen()
            game.assert_map_status(KANTO)
            game.choose_landmark(4)
            game.gba.press(A)
            game.assert_regional_map(JOHTO, "INDIGO PLATEAU", player=True)
            panels["Indigo Plateau · Johto side"] = shot()
            game.gba.press(MAP_R)
            game.assert_regional_map(KANTO, "INDIGO PLATEAU")
            panels["Indigo Plateau · Kanto side"] = shot()
            game.gba.press(MAP_SELECT)
            game.map_screen()
            game.gba.press(B)
            game.wait(game.field_control, "exit overview to the overworld", 300)
            game.gba.step(30)
            require(game.snapshot() == original_state and game.viewport_words() == original_grid,
                    "Map browsing changed the saved player, HZSV, or world tiles")
            require((game.read("sCurrentMapMusic", 16), game.read("gMPlayInfo_BGM")) == original_music,
                    "World Map exit changed the field music")
            # New Bark's shoreline animates independently of the field menu.
            changed = sum(pixel != (0, 0, 0) for pixel in
                          ImageChops.difference(field, shot()).crop((0, 0, 154, 160)).getdata())
            require(changed < 400, f"Returning from World Map disturbed {changed} land and player pixels")
            add(checks, "four regional browsers, visited icons, shared Indigo cursor and clean field return",
                changed_field_pixels=changed, field_music=original_music[0])

            game.open_pokenav_map()
            capture(shot, out, "pokenav-johto")
            # SELECT must preserve a selection distinct from the player's pin,
            # including a zoom center that has scrolled after entering zoom.
            for zoomed in (False, True):
                pointer = game.read("sRegionMap")
                if bool(game.gba.read(pointer + 0x78, 1)[0]) != zoomed:
                    game.gba.press(A)
                    game.gba.step(100)
                for _ in range(2):
                    game.gba.press(LEFT, 6)
                    game.gba.step(12)
                require(game.regional_name() == atlas_text("ROUTE 29"),
                        "Moved PokéNav cursor did not select Route 29")
                # Include both full and zoom cursor positions, zoom scroll and
                # the player pin, which must remain centered on New Bark Town.
                offsets = ((0x54, 4), (0x5C, 4), (0x64, 4), (0x74, 5))
                selection = [game.gba.read(pointer + offset, size) for offset, size in offsets]
                before = shot()
                game.gba.press(MAP_SELECT)
                game.map_screen()
                game.assert_map_status(JOHTO)
                game.gba.press(B)
                game.wait(lambda: game.pokenav_menu_is("GetRegionMapCallback"),
                          "return from World Map to PokéNav Region Map", 300)
                game.gba.step(100)
                pointer = game.read("sRegionMap")
                require(game.regional_name() == atlas_text("ROUTE 29")
                        and selection == [game.gba.read(pointer + offset, size) for offset, size in offsets],
                        "World Map return lost the moved PokéNav selection, zoom center or player pin")
                pixels = before.tobytes()
                game.wait(lambda: shot().tobytes() == pixels,
                          "pixel-identical moved PokéNav return frame", 320)
                mode = "Zoom" if zoomed else "Full"
                panels[f"PokéNav {mode} · before World Map"] = before
                panels[f"PokéNav {mode} · after World Map"] = shot()
                add(checks, f"PokéNav {mode} World Map round trip restores Route 29 cursor, zoom center and full frame",
                    changed_pixels=0, cursor="ROUTE 29", zoomed=zoomed)
                game.close_pokenav_map()
                game.open_pokenav_map()
                require(game.regional_name() == atlas_text("NEW BARK TOWN"),
                        "Fresh PokéNav open retained a stale World Map return selection")
            # Leave the saved UI preference at Full for the regional art and
            # header comparisons below, which enter zoom with A.
            if game.gba.read(game.read("sRegionMap") + 0x78, 1)[0]:
                game.gba.press(A)
                game.gba.step(100)
            game.close_pokenav_map()
            add(checks, "fresh PokéNav opens center on the player after Full and Zoom World Map returns")

            option = game.blocks()[1] + OPTIONS_BUTTON_MODE_OFFSET
            original_mode = game.gba.read(option, 1)
            game.write(option, bytes([OPTIONS_BUTTON_MODE_L_EQUALS_A]))
            game.open_start_action(MENU_WORLD_MAP)
            game.map_screen()
            game.gba.press(MAP_R)
            game.assert_map_status(4)
            game.gba.press(MAP_L)
            game.assert_map_status(JOHTO)
            game.map_screen()
            game.gba.press(A)
            game.assert_regional_map(JOHTO, "NEW BARK TOWN", player=True)
            game.gba.press(MAP_L)
            game.assert_regional_map(SINNOH, "TWINLEAF TOWN")
            game.gba.press(MAP_R)
            game.assert_regional_map(JOHTO, "NEW BARK TOWN", player=True)
            game.gba.press(B)
            game.map_screen()
            game.gba.press(B)
            game.wait(game.field_control, "exit overview with L=A enabled", 300)
            game.write(game.blocks()[1] + OPTIONS_BUTTON_MODE_OFFSET, original_mode)
            add(checks, "L=A keeps physical L/R cycling on both World Map screens and physical A opens the regional chart")

            game.open_start_action(MENU_FLY)
            game.map_screen(False)
            require(game.regional_name() == atlas_text("NEW BARK TOWN"), "Fly did not begin at the local region")
            panels["Fly · within Johto"] = shot()
            capture(shot, out, "fly-johto")
            verify_regional_art(game, "johto", regional["johto"], checks, "Fly Map")
            verify_fly_marker_centers(game, "johto", regional["johto"], checks)
            game.gba.press(MAP_SELECT)
            game.map_screen()
            game.choose_landmark(SINNOH)
            panels["Fly peek · remote Sinnoh selection"] = shot()
            game.gba.press(A)
            game.assert_regional_map(SINNOH, "TWINLEAF TOWN")
            game.gba.press(A)
            game.gba.step(60)
            require(game.callback("CB2_FlyMap") and game.read("sM5Browsing", 8)
                    and game.map_is(boot_maps[JOHTO][0]), "A in remote map started a Fly warp")
            game.gba.press(B)
            game.map_screen()
            game.gba.press(B)
            game.map_screen(False)
            require(game.regional_name() == atlas_text("NEW BARK TOWN"), "Peek replaced the local Fly region")
            for _ in range(5):
                game.gba.press(LEFT, 6)
            require(game.regional_name() == atlas_text("CHERRYGROVE CITY"), "Could not choose the local Fly destination")
            game.gba.press(A)
            game.wait(lambda: game.field_control() and game.map_is("MAP_JOHTO_CHERRYGROVE_CITY"),
                      "real local Fly to Cherrygrove after world peek", 1200, A)
            add(checks, "Fly peek rejects a visited remote town and returns to a working local Fly")

            verify_route28_map_position(game, shot, out, checks)

            sublocations = (
                ("Olivine Harbor", "MAP_JOHTO_OLIVINE_HARBOR", (15, 9), JOHTO, "OLIVINE HARBOR", regional_pixel(regional["johto"]["points"]["OLIVINE_HARBOR"])),
                ("Vermilion Harbor Gate", "MAP_KANTO_VERMILION_CITY_HARBOR_GATE", (3, 9), KANTO, "VERMILION CITY", (124, 92)),
                ("Canalave Harbor", "MAP_SINNOH_CANALAVE_HARBOR", (10, 4), SINNOH, "CANALAVE CITY", regional_pixel(regional["sinnoh"]["points"]["CANALAVE_CITY"])),
                ("Lake Verity", "MAP_SINNOH_LAKE_VERITY", (38, 37), SINNOH, "LAKE VERITY", regional_pixel(regional["sinnoh"]["points"]["LAKE_VERITY"])),
                ("Mt. Silver", "MAP_JOHTO_MT_SILVER_SUMMIT", (10, 12), JOHTO, "MT. SILVER", regional_pixel(regional["johto"]["points"]["MT_SILVER"])),
                ("Iron Island", "MAP_SINNOH_IRON_ISLAND", (4, 22), SINNOH, "IRON ISLAND", regional_pixel(regional["sinnoh"]["points"]["IRON_ISLAND"])),
            )
            for label, location, tile, region, section, marker in sublocations:
                game.warp(location, *tile)
                game.open_start_action(MENU_WORLD_MAP)
                game.map_screen()
                game.assert_map_status(region)
                game.gba.press(A)
                game.assert_regional_map(region, section, player=True)
                player = game.map_sprites("SpriteCB_PlayerIconMapFull")
                require([sprite[:2] for sprite in player] == [marker],
                        f"{label} should place the marker at {section} {marker}, got {player}")
                game.wait(lambda: game.map_sprites("SpriteCB_PlayerIconMapFull") == [(*marker, False)],
                          f"visible marker at {section}", 40)
                panels[f"{label} · {section.title()}"] = shot()
                add(checks, f"World Map places {label} at {section}", player_marker=marker)
                game.gba.press(B)
                game.map_screen()
                game.gba.press(B)
                game.wait(game.field_control, f"return to {label}", 300)
            floors = sorted(name for name in ids if name.startswith("MAP_SINNOH_DISTORTION_WORLD_"))
            require(len(floors) == 9, f"Expected nine Distortion World maps, found {floors}")
            for location in floors:
                game.warp(location, 12, 20 if location.endswith("_B1F") else 12)
                game.open_start_action(MENU_WORLD_MAP)
                game.map_screen()
                game.assert_map_status(SINNOH)
                require(not game.map_sprites("SpriteCB_WorldPlayerIcon"),
                        f"{location}: overview exposed a blinking player icon")
                if location.endswith("_B1F"):
                    game.gba.press(MAP_L)
                    game.assert_map_status(HOENN)
                    game.gba.press(MAP_R)
                    game.assert_map_status(SINNOH)
                    capture(shot, out, "distortion-overview")
                add(checks, f"{location}: World Map overview has no player pin")
                game.gba.press(A)
                game.assert_regional_map(SINNOH, "DISTORTION WORLD", player=False)
                if location.endswith("_B1F"):
                    capture(shot, out, "distortion-regional")
                add(checks, f"{location}: regional chart has no player pin")
                game.gba.press(B)
                game.map_screen()
                game.assert_map_status(SINNOH)
                game.gba.press(B)
                game.wait(game.field_control, f"return to {location}", 300)
            # Discover the separate northern League Fly point before finalizing
            # this fixture's HZSV checksum. Discovery mutates a virtual flag.
            if "m161" in world:
                game.warp("MAP_SINNOH_POKEMON_LEAGUE", 16, 14)
            game.set_qualifications(7)
            pokenav_titles = set()
            pokenav_views = None
            for landmark, spot in enumerate(boot_maps):
                game.warp(*spot)
                before = game.snapshot()
                game.open_start_action(MENU_WORLD_MAP)
                game.map_screen()
                game.world_head(landmark)
                title, detail = game.assert_map_status(landmark)
                if landmark == 5:
                    panels["World Stadium · player marker on island"] = shot()
                    atlas_capture(game, shot(), out, "world-stadium-open")
                if landmark == KANTO:
                    game.choose_landmark(JOHTO)
                    game.gba.press(A)
                    game.assert_regional_map(JOHTO, "NEW BARK TOWN")
                    panels["Johto · viewed from Kanto"] = shot()
                    visit_chart_stops(game, shot, out, "johto", charts["johto"], checks)
                    game.gba.press(B)
                    game.map_screen()
                if landmark == 4:
                    game.gba.press(A)
                    game.assert_regional_map(JOHTO, "INDIGO PLATEAU", player=True)
                    game.gba.press(MAP_R)
                    game.assert_regional_map(KANTO, "INDIGO PLATEAU", player=True)
                    game.gba.press(B)
                    game.map_screen()
                game.gba.press(B)
                game.wait(game.field_control, "return to " + spot[0], 300)
                require(game.snapshot() == before, f"World Map changed live state on {spot[0]}")
                add(checks, f"World Map opens locally from {ATLAS_LANDMARKS[landmark]}",
                    player_marker=stadium.WORLD_MAP_LANDMARKS[ATLAS_LANDMARKS[landmark]], title=title, detail=detail)
                if landmark in (JOHTO, KANTO, HOENN, SINNOH):
                    region = ATLAS_LANDMARKS[landmark]
                    game.open_pokenav_map()
                    full = shot()
                    slug = region.lower()
                    verify_regional_art(game, slug, charts[slug], checks, "PokéNav FULL")
                    atlas_capture(game, full, out, f"pokenav-{slug}-full")
                    capture(shot, out, f"pokenav-{slug}-full")
                    if landmark == SINNOH:
                        capture(shot, out, "pokenav-sinnoh")
                    game.gba.press(A)
                    game.gba.step(100)
                    zoom = shot()
                    legend = game.map_sprites("SpriteCB_CityZoomText")
                    require(len(legend) == 3 and all(hidden == (landmark != HOENN) for _, _, hidden in legend),
                            f"PokéNav {region} zoom facility legend visibility: {legend}")
                    capture(shot, out, "pokenav-" + region.lower() + "-zoom")
                    add(checks, f"PokéNav {region} zoom facility legend matches the city inset")
                    atlas_capture(game, zoom, out, f"pokenav-{slug}-zoom")
                    verify_regional_art(game, slug, charts[slug], checks, "PokéNav ZOOM")
                    full_title, full_view = pokenav_header_parts(full)
                    zoom_title, zoom_view = pokenav_header_parts(zoom)
                    require(all(len(part.getcolors()) > 1 for part in (full_title, full_view, zoom_view)),
                            f"PokéNav {region} header is blank")
                    title = full_title.tobytes()
                    require(zoom_title.tobytes() == title and title not in pokenav_titles,
                            f"PokéNav {region} title changes on zoom or repeats another region")
                    pokenav_titles.add(title)
                    views = full_view.tobytes(), zoom_view.tobytes()
                    require(views[0] != views[1] and (pokenav_views is None or views == pokenav_views),
                            f"PokéNav {region} FULL and ZOOM lettering is incorrect")
                    pokenav_views = views
                    panels[f"PokéNav · {region.title()} full"] = full
                    panels[f"PokéNav · {region.title()} zoom"] = zoom
                    game.gba.press(A)
                    game.gba.step(100)
                    game.close_pokenav_map()
                    add(checks, f"PokéNav {region} keeps its region title in both FULL and ZOOM views")
                    game.open_start_action(MENU_FLY)
                    game.map_screen(False)
                    verify_regional_art(game, slug, charts[slug], checks, "Fly Map")
                    atlas_capture(game, shot(), out, "fly-" + slug)
                    if landmark in (JOHTO, SINNOH):
                        verify_fly_marker_centers(game, slug, regional[slug], checks,
                                                  north=landmark == SINNOH and "m161" in world)
                        capture(shot, out, "fly-" + slug)
                        marker = regional_pixel(regional[slug]["points"]["NEW_BARK_TOWN" if landmark == JOHTO else "TWINLEAF_TOWN"])
                        require([p[:2] for p in game.map_sprites("SpriteCB_PlayerIconMapFull")] == [marker],
                                f"{slug} Fly player head is off-center")
                        if landmark == SINNOH:
                            game.move_regional_cursor(charts[slug]["points"]["SANDGEM_TOWN"])
                            require(game.regional_name() == atlas_text("SANDGEM TOWN"), "Sinnoh Fly cursor missed Sandgem")
                            game.gba.press(A)
                            game.wait(lambda: game.field_control() and game.map_is("MAP_SINNOH_SANDGEM_TOWN"),
                                      "real Sinnoh Fly to Sandgem", 1200, A)
                            add(checks, "Sinnoh local Fly lands in Sandgem with centered city and player icons")
                        else:
                            game.gba.press(B)
                            game.wait(lambda: game.task("Task_ShowStartMenu") is not None, "Fly cancel restores Start menu", 300)
                            game.gba.step(30)
                            game.gba.press(B)
                            game.wait(game.field_control, "close Johto Fly Map", 300)
                        verify_wide_city_fly(game, slug, regional[slug], spot, checks, split_league="m161" in world)
                        verify_dex_regional_map(game, shot, slug, regional[slug], out, checks)
                    else:
                        game.gba.press(B)
                        game.wait(lambda: game.task("Task_ShowStartMenu") is not None, "Fly cancel restores Start menu", 300)
                        game.gba.step(30)
                        game.gba.press(B)
                        game.wait(game.field_control, f"close {region} Fly Map", 300)
            add(checks, "All captured map screens respect the OBJ palette budget",
                peak=max(map(len, game.chart_palettes.values())), screens=game.chart_palettes)
            saved = native_save(game)
        finally:
            game.gba.close()

        game, shot = open_game(private, ids, WorldMapGame)
        try:
            require(Game.continue_game(game) == saved and game.map_is(PLAZA), "Cold Continue lost the map player's save")
            game.wait(game.field_control, "Continue after closing World Map", 300)
            game.open_start_action(MENU_WORLD_MAP)
            game.map_screen()
            game.world_head(5)
            game.assert_map_status(5)
            record = game.record()
            epoch = struct.unpack_from("<H", record, 14)[0]
            require(len(record) == HZSV_BYTES and epoch == 1, "World Map save changed the HZSV layout")
            add(checks, "cold FLASH1M Continue after World Map preserves location and title status",
                hzsv_bytes=len(record), layout_epoch=epoch)
        finally:
            game.gba.close()
    comparison = {
        "Hoenn": panels["Hoenn · viewed from Johto"], "Kanto": panels["Kanto · viewed from Johto"],
        "Johto": panels["Johto · local player and visited Fly points"],
        "Sinnoh": panels["Sinnoh · viewed from Johto"],
        "PokeNav · Johto": panels["PokéNav · Johto full"],
        "World Map": panels["World overview · Johto"],
    }
    world_map_contact_sheet(out, comparison, "m55a4b_comparison_sheet.png")
    world_map_contact_sheet(out, panels)
    return checks


def verify_johto_hns(rom, ids, conversion, out):
    """Exercise M5.5g HnS Johto live in libmGBA: all 66 outdoor crossings, Ice Path, gyms, Mart UI, PC/TV."""
    from collections import deque

    checks = []
    data = rom.read_bytes()

    def rom_read(address, size):
        offset = address - 0x08000000
        require(0 <= offset <= len(data) - size, f"ROM pointer {address:#x} out of range")
        return data[offset:offset + size]

    def rom_u32(address):
        return struct.unpack("<I", rom_read(address, 4))[0]

    def rom_map_header(packed_id):
        group, number = divmod(packed_id, 256)
        return rom_u32(rom_u32(ids["gMapGroups"] + group * 4) + number * 4)

    def load_rom_grid(packed_id):
        header = rom_map_header(packed_id)
        layout = rom_u32(header)
        w, h, _, map_ptr, pri_ts, sec_ts = struct.unpack("<IIIIII", rom_read(layout, 24))
        is_frlg = bool(rom_read(layout + 24, 1)[0])
        cells = list(struct.unpack(f"<{w * h}H", rom_read(map_ptr, w * h * 2)))
        pri_attr_ptr = rom_u32(pri_ts + 16)
        sec_attr_ptr = rom_u32(sec_ts + 16)
        limit = 640 if is_frlg else 512
        stride = 4 if is_frlg else 2
        fmt = "<I" if is_frlg else "<H"
        pri_behs = [struct.unpack_from(fmt, rom_read(pri_attr_ptr + i * stride, stride))[0] & 0xFF for i in range(limit)]
        sec_behs = [struct.unpack_from(fmt, rom_read(sec_attr_ptr + i * stride, stride))[0] & 0xFF for i in range(1024 - limit)]
        events = rom_u32(header + 4)
        obj_count, warp_count = struct.unpack("<BB", rom_read(events, 2))
        obj_ptr, warp_ptr = struct.unpack("<II", rom_read(events + 4, 8))
        objs = set()
        if obj_count:
            raw_o = rom_read(obj_ptr, obj_count * 24)
            objs = {struct.unpack_from("<hh", raw_o, i * 24 + 4) for i in range(obj_count)}
        warps = []
        if warp_count:
            raw_w = rom_read(warp_ptr, warp_count * 8)
            warps = [(wx, wy, (wg << 8) | wn) for wx, wy, wn, wg in struct.iter_unpack("<hh2xBB", raw_w)]
        return w, h, cells, pri_behs, sec_behs, limit, objs, warps

    def cell_beh(grid, x, y):
        w, h, cells, pri, sec, limit, _, _ = grid
        mt = cells[y * w + x] & 0x3FF
        return pri[mt] if mt < limit else sec[mt - limit]

    def cell_coll(grid, x, y):
        w, _, cells, *_ = grid
        return (cells[y * w + x] >> 10) & 3

    def cell_elev(grid, x, y):
        w, _, cells, *_ = grid
        return (cells[y * w + x] >> 12) & 0xF

    def elev_ok(e1, e2):
        return e1 in (0, 15) or e2 in (0, 15) or e1 == e2

    SURF_BEHS = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x6C, 0x6D}
    MB_ICE = 0x20
    # Directional impassability in pokeemerald-expansion 1.17.2 (0x30..0x37)
    BLOCKED_OUT = {
        (1, 0): {0x30, 0x34, 0x36},    # MB_IMPASSABLE_EAST, NORTHEAST, SOUTHEAST
        (-1, 0): {0x31, 0x35, 0x37},   # MB_IMPASSABLE_WEST, NORTHWEST, SOUTHWEST
        (0, -1): {0x32, 0x34, 0x35},   # MB_IMPASSABLE_NORTH, NORTHEAST, NORTHWEST
        (0, 1): {0x33, 0x36, 0x37},    # MB_IMPASSABLE_SOUTH, SOUTHEAST, SOUTHWEST
    }
    BLOCKED_IN = {
        (1, 0): {0x31, 0x35, 0x37},
        (-1, 0): {0x30, 0x34, 0x36},
        (0, -1): {0x33, 0x36, 0x37},
        (0, 1): {0x32, 0x34, 0x35},
    }

    def dir_ok(grid, fx, fy, tx, ty, dx, dy):
        fb = cell_beh(grid, fx, fy)
        tb = cell_beh(grid, tx, ty)
        return fb not in BLOCKED_OUT[(dx, dy)] and tb not in BLOCKED_IN[(dx, dy)]

    def ice_bfs_path(grid, start, goal, *, allow_goal_warp=True):
        w, h, cells, pri, sec, limit, objs, warps = grid
        warp_pts = {(wx, wy) for wx, wy, _ in warps}
        blocked = set(objs) - {start, goal}
        avoid_warps = warp_pts - {start, goal} if allow_goal_warp else warp_pts
        q = deque([start])
        parent = {start: None}
        while q:
            x, y = q.popleft()
            if (x, y) == goal:
                moves = []
                cur = goal
                while parent[cur] is not None:
                    prev, ch = parent[cur]
                    moves.append(ch)
                    cur = prev
                return "".join(reversed(moves))
            for dx, dy, ch in ((0, -1, "U"), (0, 1, "D"), (-1, 0, "L"), (1, 0, "R")):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or (nx, ny) in blocked or (nx, ny) in avoid_warps:
                    continue
                if cell_coll(grid, nx, ny) != 0 and (nx, ny) != goal:
                    continue
                if not elev_ok(cell_elev(grid, x, y), cell_elev(grid, nx, ny)):
                    continue
                if not dir_ok(grid, x, y, nx, ny, dx, dy):
                    continue
                cx, cy = nx, ny
                while cell_beh(grid, cx, cy) == MB_ICE and (cx, cy) != goal and (cx, cy) not in warp_pts:
                    nnx, nny = cx + dx, cy + dy
                    if not (0 <= nnx < w and 0 <= nny < h) or (nnx, nny) in blocked:
                        break
                    if cell_coll(grid, nnx, nny) != 0 and (nnx, nny) != goal:
                        break
                    if not elev_ok(cell_elev(grid, cx, cy), cell_elev(grid, nnx, nny)):
                        break
                    if not dir_ok(grid, cx, cy, nnx, nny, dx, dy):
                        break
                    cx, cy = nnx, nny
                if (cx, cy) not in parent and (cx, cy) not in avoid_warps:
                    parent[(cx, cy)] = ((x, y), ch)
                    q.append((cx, cy))
        raise ValueError(f"No live sliding/walking path from {start} to {goal}")

    def face_dir(game, key):
        for _ in range(4):
            if game.field_state()["facing"] == DIRECTIONS[key]:
                return
            game.gba.step(2)
            game.gba.step(1, key)
            game.gba.step(12)
        require(game.field_state()["facing"] == DIRECTIONS[key],
                f"Could not face {key} at {game.tile()} (got {game.field_state()})")

    def step_path(game, path, *, expect_map=None, bridges=()):
        dir_keys = {"U": UP, "D": DOWN, "L": LEFT, "R": RIGHT}
        for idx, ch in enumerate(path):
            key = dir_keys[ch]
            before_tile = game.tile()
            before_map = game.map_id
            # M16.5 closes the bridges on load, after the ROM route is computed.
            x, y = before_tile
            if key == UP and y - 1 in bridges and game.map_entry((x, y - 1)) & 0xC00:
                face_dir(game, UP)
                game.gba.press(A)
                game.settle("lock gym bridge")
                require(not game.map_entry((x, y - 1)) & 0xC00, f"Bridge closed above {before_tile}")
            for _ in range(48):
                if game.tile() != before_tile or game.map_id != before_map:
                    break
                game.gba.step(keys=key)
            game.gba.step(2)
            game.wait(
                lambda: game.field_control() and game.field_state()["settled"],
                f"step {idx + 1}/{len(path)} ({ch}) from {before_tile}",
                300,
            )
            if expect_map is not None and game.map_id == ids[expect_map]:
                return

    # Collect all 66 Johto outdoor connections from the compiled ROM
    johto_group = 0x4B
    johto_maps_by_id = {v: k for k, v in ids.items() if isinstance(v, int) and (v >> 8) == johto_group and k.startswith("MAP_JOHTO_")}
    grid_cache = {}

    def get_grid(pid):
        if pid not in grid_cache:
            grid_cache[pid] = load_rom_grid(pid)
        return grid_cache[pid]

    crossings = []
    for pid, mname in sorted(johto_maps_by_id.items()):
        hdr = rom_map_header(pid)
        conn_ptr = rom_u32(hdr + 12)
        if not conn_ptr:
            continue
        count, arr_ptr = struct.unpack("<iI", rom_read(conn_ptr, 8))
        for ci in range(count):
            direction, offset, dg, dn = struct.unpack("<B3xiBB2x", rom_read(arr_ptr + ci * 12, 12))
            if direction not in (1, 2, 3, 4):
                continue
            crossings.append((pid, mname, direction, offset, (dg << 8) | dn))
    require(len(crossings) == 66, f"Expected 66 compiled Johto outdoor crossings, found {len(crossings)}")

    with tempfile.TemporaryDirectory(prefix="m55g3-johto-hns-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.init_career(JOHTO)
            from gba_m84_verify import clear_ordinary
            clear_ordinary(game)
            # Enable all story progress + Repel so wild encounters & story barriers do not interrupt traversal
            for bit in (196, 198, 199, 200, 201, 205, 206, 207, 208, 209, 210, 211, 212):
                game.campaign_flag(JOHTO, bit, True)
            game.campaign_flag(JOHTO, 218, False)  # Keep Cianwood switch unpressed for live switch check

            # 1. Live NewBarkTown_PlayersHouse_2F PC & TV (HorizonM2b_Room)
            room_grid = get_grid(ids["MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"])
            game.warp("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", 5, 6)
            step_path(game, ice_bfs_path(room_grid, (5, 6), (1, 2)))
            face_dir(game, UP)
            game.gba.press(A)
            game.wait(lambda: game.task("Task_HandleMultichoiceInput") is not None
                      or game.task("Task_PCMainMenu") is not None, "New Bark 2F PC menu", 1200, A)
            game.wait(game.field_control, "close New Bark 2F PC", 1200, B)
            step_path(game, ice_bfs_path(room_grid, (1, 2), (4, 3)))
            face_dir(game, UP)
            game.gba.press(A)
            game.wait(lambda: not game.field_control(), "New Bark 2F TV HorizonM2b_Room script", 600)
            game.settle("close New Bark 2F TV dialogue")
            add(checks, "M5.5g NewBarkTown_PlayersHouse_2F PC and TV (HorizonM2b_Room) live interaction")

            # 2. Live Johto Mart Buy UI on gTileset_HnsJohtoMart (CherrygroveCity_Mart)
            game.warp("MAP_JOHTO_CHERRYGROVE_CITY_MART", 4, 6)
            game.walk_to((4, 3))
            face_dir(game, LEFT)
            pal_before = game.gba.read(0x05000000 + 7 * 32, 6 * 32)  # secondary palettes 7..12
            game.gba.press(A)
            game.wait(lambda: game.task("Task_ShopMenu") is not None, "Johto Mart shop menu", 1800, A)
            game.gba.step(8)
            game.gba.press(A)
            game.wait(lambda: game.task("Task_BuyMenu") is not None, "Johto Mart Buy UI", 2400)
            game.gba.step(45)
            pal10 = game.gba.read(0x05000000 + 10 * 32, 32)
            require(any(pal10), "Johto Mart Buy UI palette slot 10 is blank")
            capture(shot, out, "m55g3-johto-mart-buy-ui")
            game.wait(lambda: game.task("Task_ShopMenu") is not None, "exit Johto Mart Buy UI", 2400, B)
            game.wait(game.field_control, "close Johto Mart", 1800, B)
            game.gba.step(20)
            pal_after = game.gba.read(0x05000000 + 7 * 32, 6 * 32)
            require(pal_after[:3 * 32] == pal_before[:3 * 32], "Johto Mart Buy UI corrupted secondary BG palettes 7..9")
            add(checks, "M5.5g CherrygroveCity_Mart Buy UI palette slot 10 clean with zero VRAM corruption")

            # 3. Live EcruteakCity_Gym fall-hole reset pad (10, 43)
            game.warp("MAP_JOHTO_ECRUTEAK_CITY_GYM", 10, 42)
            face_dir(game, LEFT)
            game.gba.step(24, LEFT)
            game.wait(lambda: game.field_control() and game.tile() == (10, 43),
                      "Ecruteak Gym fall hole -> retained reset pad (10, 43)", 1200)
            add(checks, "M5.5g EcruteakCity_Gym fall hole lands cleanly on retained reset pad (10, 43)")

            # 4. Live AzaleaTown_Gym walk across web bridges to Bugsy (11, 6)
            az_grid = get_grid(ids["MAP_JOHTO_AZALEA_TOWN_GYM"])
            az_path = ice_bfs_path(az_grid, (11, 43), (11, 7))
            game.warp("MAP_JOHTO_AZALEA_TOWN_GYM", 11, 43)
            step_path(game, az_path, bridges=(38, 22))
            require(game.tile() == (11, 7), f"Azalea Gym walk missed Bugsy approach: {game.tile()}")
            face_dir(game, UP)
            add(checks, "M5.5g AzaleaTown_Gym live walk across web bridges to Bugsy", steps=len(az_path))

            # 5. Live CianwoodCity_Gym switch (9, 3) + Chuck (10, 2, elev=4)
            cw_grid = get_grid(ids["MAP_JOHTO_CIANWOOD_CITY_GYM"])
            cw_path = ice_bfs_path(cw_grid, (10, 14), (9, 4))
            game.warp("MAP_JOHTO_CIANWOOD_CITY_GYM", 10, 14)
            step_path(game, cw_path)
            face_dir(game, UP)
            game.gba.press(A)
            game.settle("Cianwood Gym switch")
            require(game.flag(JOHTO, 218), "Cianwood Gym switch at (9, 3) did not set flag 218")
            step_path(game, "RU")
            require(game.tile() == (10, 3), f"Cianwood Gym did not reach Chuck approach (10, 3): {game.tile()}")
            face_dir(game, UP)
            chuck_obj = live_object(game, 1)
            require(chuck_obj is not None and (chuck_obj[11] & 0xF) == 4, "Chuck sprite missing or wrong elevation")
            add(checks, "M5.5g CianwoodCity_Gym live switch + Chuck elevation 4 interaction")

            # 6. Live BlackthornCity_Gym walk across elev=0 stone bridges to Clair (20, 5)
            bt_grid = get_grid(ids["MAP_JOHTO_BLACKTHORN_CITY_GYM"])
            bt_path = ice_bfs_path(bt_grid, (20, 57), (20, 6))
            game.warp("MAP_JOHTO_BLACKTHORN_CITY_GYM", 20, 57)
            step_path(game, bt_path, bridges=(47, 11))
            require(game.tile() == (20, 6), f"Blackthorn Gym walk missed Clair approach: {game.tile()}")
            face_dir(game, UP)
            add(checks, "M5.5g BlackthornCity_Gym live walk across elev=0 bridges to Clair", steps=len(bt_path))

            # 7. Live MahoganyTown_Gym ice-sliding to Pryce (12, 5) AND back to entrance (12, 28)
            mg_grid = get_grid(ids["MAP_JOHTO_MAHOGANY_TOWN_GYM"])
            mg_to = ice_bfs_path(mg_grid, (12, 27), (12, 5))
            mg_back = ice_bfs_path(mg_grid, (12, 5), (12, 27))
            game.warp("MAP_JOHTO_MAHOGANY_TOWN_GYM", 12, 27)
            step_path(game, mg_to)
            require(game.tile() == (12, 5), f"Mahogany Gym ice slide missed Pryce: {game.tile()}")
            face_dir(game, UP)
            step_path(game, mg_back)
            require(game.tile() == (12, 27), f"Mahogany Gym return ice slide missed entrance: {game.tile()}")
            add(checks, "M5.5g MahoganyTown_Gym live ice slide to Pryce and back", to_steps=len(mg_to), back_steps=len(mg_back))

            # 8. Live Ice Path 4-floor traversal (Route 44 -> 1F -> B1F -> B2F -> B3F -> B1F -> 1F -> Blackthorn)
            repel = struct.pack("<BHH", SETVAR, 0x4021, 32767)
            # M16.5 tests the four Strength drops individually. Walk the full
            # solved course here, including the stoppers installed on load.
            setup = repel
            if "m165" in conversion["m5_world"]:
                from ds_to_gba.dungeons_m165 import BOULDERS, STOPS
                flags = conversion["m5_world"]["m165"]["flags"]
                setup += b"".join(struct.pack("<BH", SETFLAG, flags[f"JOHTO_{key}{i}"])
                                  for key in ("Boulder", "Drop") for i in range(4))
                get_grid(ids["MAP_JOHTO_ICE_PATH_B1F"])[6].difference_update(BOULDERS)
            game.warp("MAP_JOHTO_ROUTE44", 68, 13, setup)
            face_dir(game, UP)
            game.gba.step(24, UP)
            game.wait(lambda: game.map_is("MAP_JOHTO_ICE_PATH_1F") and game.field_control(), "enter Ice Path 1F", 1200)
            for src_map, goal_pt, dst_map, extra_key in (
                ("MAP_JOHTO_ICE_PATH_1F", (50, 10), "MAP_JOHTO_ICE_PATH_B1F", None),
                ("MAP_JOHTO_ICE_PATH_B1F", (24, 6), "MAP_JOHTO_ICE_PATH_B2F", None),
                ("MAP_JOHTO_ICE_PATH_B2F", (16, 15), "MAP_JOHTO_ICE_PATH_B3F", None),
                ("MAP_JOHTO_ICE_PATH_B3F", (14, 21), "MAP_JOHTO_ICE_PATH_B1F", None),
                ("MAP_JOHTO_ICE_PATH_B1F", (10, 32), "MAP_JOHTO_ICE_PATH_1F", None),
                ("MAP_JOHTO_ICE_PATH_1F", (49, 32), "MAP_JOHTO_BLACKTHORN_CITY", DOWN),
            ):
                require(game.map_is(src_map), f"Ice Path expected {src_map}, got {game.map_id:#06x}")
                grid = get_grid(ids[src_map])
                if src_map == "MAP_JOHTO_ICE_PATH_B2F" and "m165" in conversion["m5_world"]:
                    for x, y in STOPS:
                        grid[2][y * grid[0] + x] = game.map_entry((x, y))
                p = ice_bfs_path(grid, game.tile(), goal_pt)
                step_path(game, p, expect_map=dst_map)
                if extra_key is not None and game.map_is(src_map):
                    face_dir(game, extra_key)
                    game.gba.step(24, extra_key)
                game.wait(lambda dm=dst_map: game.map_is(dm) and game.field_control(),
                          f"Ice Path transition {src_map} -> {dst_map}", 1200)
            add(checks, "M5.5g Ice Path live 4-floor ice-sliding traversal (Route 44 -> Blackthorn City)")

            # 9. Live Victory Road 3F fall-hole -> 2F -> ladder -> 3F -> Indigo Plateau
            game.warp("MAP_JOHTO_VICTORY_ROAD_3F", 23, 22, repel)
            face_dir(game, RIGHT)
            game.gba.step(24, RIGHT)
            game.wait(lambda: game.map_is("MAP_JOHTO_VICTORY_ROAD_2F") and game.field_control(),
                      "Victory Road 3F hole -> 2F landing", 1200)
            require(game.tile() == (33, 26), f"Victory Road 3F hole landed on unexpected tile {game.tile()}")
            vr2_path = ice_bfs_path(get_grid(ids["MAP_JOHTO_VICTORY_ROAD_2F"]), (33, 26), (30, 26))
            step_path(game, vr2_path, expect_map="MAP_JOHTO_VICTORY_ROAD_3F")
            game.wait(lambda: game.map_is("MAP_JOHTO_VICTORY_ROAD_3F") and game.field_control(),
                      "Victory Road 2F ladder -> 3F", 1200)
            if "intercepts" in conversion["m5_world"]:
                step_path(game, ice_bfs_path(get_grid(ids["MAP_JOHTO_VICTORY_ROAD_3F"]), game.tile(), (28, 8)))
                face_dir(game, UP)
                game.battle("Victory Road Silver", 2972, key=UP)
                require(game.tile() == (28, 7), "Silver did not intercept the final aisle")
            vr3_path = ice_bfs_path(get_grid(ids["MAP_JOHTO_VICTORY_ROAD_3F"]), game.tile(), (28, 2))
            step_path(game, vr3_path, expect_map="MAP_JOHTO_INDIGO_PLATEAU")
            game.wait(lambda: game.map_is("MAP_JOHTO_INDIGO_PLATEAU") and game.field_control(),
                      "Victory Road 3F -> Indigo Plateau", 1200)
            add(checks, "M5.5g Victory Road 3F fall-hole -> 2F -> 3F -> Indigo Plateau live traversal")

            # 10. All 66 Johto outdoor connections (50 passable live crossings + 16 gatehouse/cave visual seams)
            VISUAL_ONLY_SEAMS = {
                ("MAP_JOHTO_ROUTE29", 2, ids["MAP_JOHTO_ROUTE46"]),
                ("MAP_JOHTO_ROUTE46", 1, ids["MAP_JOHTO_ROUTE29"]),
                ("MAP_JOHTO_ROUTE31", 3, ids["MAP_JOHTO_VIOLET_CITY"]),
                ("MAP_JOHTO_VIOLET_CITY", 4, ids["MAP_JOHTO_ROUTE31"]),
                ("MAP_JOHTO_ROUTE32", 1, ids["MAP_JOHTO_ROUTE33"]),
                ("MAP_JOHTO_ROUTE33", 2, ids["MAP_JOHTO_ROUTE32"]),
                ("MAP_JOHTO_ROUTE34", 1, ids["MAP_JOHTO_ILEX_FOREST"]),
                ("MAP_JOHTO_ILEX_FOREST", 2, ids["MAP_JOHTO_ROUTE34"]),
                ("MAP_JOHTO_ROUTE35", 1, ids["MAP_JOHTO_GOLDENROD_CITY"]),
                ("MAP_JOHTO_GOLDENROD_CITY", 2, ids["MAP_JOHTO_ROUTE35"]),
                ("MAP_JOHTO_ROUTE37", 2, ids["MAP_JOHTO_ECRUTEAK_CITY"]),
                ("MAP_JOHTO_ECRUTEAK_CITY", 1, ids["MAP_JOHTO_ROUTE37"]),
                ("MAP_JOHTO_ROUTE43", 1, ids["MAP_JOHTO_MAHOGANY_TOWN"]),
                ("MAP_JOHTO_MAHOGANY_TOWN", 2, ids["MAP_JOHTO_ROUTE43"]),
                ("MAP_JOHTO_ROUTE44", 4, ids["MAP_JOHTO_BLACKTHORN_CITY"]),
                ("MAP_JOHTO_BLACKTHORN_CITY", 3, ids["MAP_JOHTO_ROUTE44"]),
            }
            dir_map = {1: (0, 1, DOWN), 2: (0, -1, UP), 3: (-1, 0, LEFT), 4: (1, 0, RIGHT)}
            verified_crossings = 0
            visual_seams = 0
            for src_pid, src_name, direction, offset, dst_pid in crossings:
                if (src_name, direction, dst_pid) in VISUAL_ONLY_SEAMS:
                    visual_seams += 1
                    continue
                sg = get_grid(src_pid)
                dg = get_grid(dst_pid)
                sw, sh = sg[0], sg[1]
                dw, dh = dg[0], dg[1]
                s_objs, s_warps = sg[6], {(wx, wy) for wx, wy, _ in sg[7]}
                d_objs, d_warps = dg[6], {(wx, wy) for wx, wy, _ in dg[7]}
                dx, dy, key = dir_map[direction]
                chosen = None
                for need_surf in (False, True):
                    if chosen is not None:
                        break
                    border_pts = (
                        [(x, sh - 1, x - offset, 0) for x in range(sw)] if direction == 1 else
                        [(x, 0, x - offset, dh - 1) for x in range(sw)] if direction == 2 else
                        [(0, y, dw - 1, y - offset) for y in range(sh)] if direction == 3 else
                        [(sw - 1, y, 0, y - offset) for y in range(sh)]
                    )
                    for sx, sy, tx, ty in border_pts:
                        if not (0 <= tx < dw and 0 <= ty < dh):
                            continue
                        if (sx, sy) in s_objs or (sx, sy) in s_warps or (tx, ty) in d_objs or (tx, ty) in d_warps:
                            continue
                        if cell_coll(sg, sx, sy) != 0 or cell_coll(dg, tx, ty) != 0:
                            continue
                        sb = cell_beh(sg, sx, sy)
                        db = cell_beh(dg, tx, ty)
                        if need_surf:
                            if sb in SURF_BEHS and db in SURF_BEHS:
                                chosen = (sx, sy, tx, ty, True)
                                break
                        else:
                            if (
                                sb not in SURF_BEHS
                                and db not in SURF_BEHS
                                and elev_ok(cell_elev(sg, sx, sy), cell_elev(dg, tx, ty))
                            ):
                                chosen = (sx, sy, tx, ty, False)
                                break
                require(chosen is not None, f"No passable border crossing for {src_name} dir={direction} -> {dst_pid:#06x}")
                sx, sy, tx, ty, use_surf = chosen
                if not use_surf and game.field_state()["mode"] != 1:
                    game.warp("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", 5, 6, repel)
                if sx >= 128 or sy >= 128:
                    # ScrCmd_warp takes s8 coords when warpId==0xFF; enter from the adjacent map's border first.
                    opp_key = {DOWN: UP, UP: DOWN, LEFT: RIGHT, RIGHT: LEFT}[key]
                    dst_name = johto_maps_by_id[dst_pid]
                    game.warp(dst_name, tx, ty, repel)
                    if use_surf and game.field_state()["mode"] != 8:
                        game.surf_checkpoint()
                    face_dir(game, opp_key)
                    for _ in range(40):
                        if game.map_id == src_pid:
                            break
                        game.gba.step(keys=opp_key)
                    game.gba.step(20)
                    game.wait(
                        lambda sp=src_pid: game.map_id == sp
                        and game.field_control()
                        and (st := game.field_state())["settled"]
                        and st["position"] == st["object_position"],
                        f"stage wide-map crossing {dst_name} ({tx},{ty}) -> {src_name} ({sx},{sy})",
                        300,
                    )
                else:
                    game.warp(src_name, sx, sy, repel)
                    if use_surf and game.field_state()["mode"] != 8:
                        game.surf_checkpoint()
                face_dir(game, key)
                for _ in range(40):
                    if game.map_id == dst_pid:
                        break
                    game.gba.step(keys=key)
                game.gba.step(20)
                game.wait(
                    lambda dp=dst_pid: game.map_id == dp
                    and game.field_control()
                    and (st := game.field_state())["settled"]
                    and st["position"] == st["object_position"],
                    f"outdoor crossing {src_name} ({sx},{sy}) dir={direction} -> {dst_pid:#06x}",
                    300,
                )
                verified_crossings += 1
            require(verified_crossings == 50 and visual_seams == 16,
                    f"Expected 50 live crossings + 16 visual seams, got {verified_crossings} + {visual_seams}")
            add(checks, "M5.5g all 66 Johto outdoor connections verified (50 live crossings + 16 gatehouse/cave seams)",
                crossings=verified_crossings, visual_seams=visual_seams)

            # 11. Cold-Continue legacy Johto safety relocation on solid/out-of-bounds tile (HZSV untouched)
            game.warp("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", 0, 1)
            saved_bad = native_save(game)
            game.gba.close()
            game = None
            game, shot = open_game(private, ids)
            state = Game.continue_game(game)
            require(game.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"),
                    f"Legacy Johto relocation changed map: {game.map_id:#06x}")
            require(game.tile() == (9, 2),
                    f"Legacy Johto relocation expected warp 0 (9, 2), got {game.tile()}")
            require(game.record() == bytes.fromhex(saved_bad["hzsv"])
                    and state["save_counter"] == saved_bad["save_counter"],
                    "Legacy Johto relocation mutated HZSV or save counter")
            step_path(game, "D")
            require(game.tile() == (9, 3), f"Player could not move after legacy Johto relocation: {game.tile()}")
            add(checks, "M5.5g cold-Continue legacy Johto safety relocation recovers solid tile with HZSV intact")

            # 12. M16.6 added two lakeside houses. A stranded save now uses
            # the first house's doorstep instead of the zero-warp fallback.
            houses = "m166" in conversion["m5_world"]
            landing = (15, 5) if houses else (30, 38)
            game.warp("MAP_JOHTO_LAKE_OF_RAGE", 0, 0)
            saved_lake = native_save(game)
            game.gba.close()
            game = None
            game, shot = open_game(private, ids)
            state = Game.continue_game(game)
            require(game.map_is("MAP_JOHTO_LAKE_OF_RAGE"),
                    f"Legacy LakeOfRage relocation changed map: {game.map_id:#06x}")
            require(game.tile() == landing,
                    f"Legacy LakeOfRage relocation expected {landing}, got {game.tile()}")
            require(game.record() == bytes.fromhex(saved_lake["hzsv"])
                    and state["save_counter"] == saved_lake["save_counter"],
                    "Legacy LakeOfRage relocation mutated HZSV or save counter")
            step_path(game, "L" if houses else "D")
            require(game.tile() == ((14, 5) if houses else (30, 39)),
                    f"Player could not move after LakeOfRage relocation: {game.tile()}")
            add(checks, "M5.5g cold-Continue legacy Johto LakeOfRage relocates cleanly to walkable shore")
        except ValueError:
            shot().save(out / "m55g3-johto-hns-stalled.png")
            raise
        finally:
            if game is not None:
                game.gba.close()
    return checks


def _render_sinnoh_showcase(panels, out_path):
    """Compose the 12-scene 4x3 live Sinnoh verification showcase contact sheet."""
    if Image is None:
        return
    cols, rows = 4, 3
    pw, ph, header_h, pad = 240, 160, 22, 8
    sheet = Image.new("RGB", (cols * pw + (cols + 1) * pad, rows * (ph + header_h) + (rows + 1) * pad), (18, 22, 30))
    draw = ImageDraw.Draw(sheet)
    for idx, (title, img) in enumerate(panels[: cols * rows]):
        c, r = idx % cols, idx // cols
        x0 = pad + c * (pw + pad)
        y0 = pad + r * (ph + header_h + pad)
        draw.rectangle([x0, y0, x0 + pw - 1, y0 + header_h - 1], fill=(32, 40, 56))
        draw.text((x0 + 6, y0 + 5), title, fill=(238, 242, 248))
        sheet.paste(img.resize((pw, ph), Image.Resampling.NEAREST), (x0, y0 + header_h))
    sheet.save(out_path)


def linked_world_totals(world):
    """Count only complete, declared append-only milestones against the release ABI."""
    expansion = world.get("johto_m92_expansion", world.get("johto_m92"))
    if "sinnoh_m94b" in world:
        require("sinnoh_m94a" in world, "M9.4b requires the M9.4a prefix")
    if "sinnoh_m94a" in world:
        require(expansion is not None and world.get("johto_m93", {}).get("map_count") == 19,
                "M9.4a requires the complete M9.2 and M9.3 suffixes")
    if expansion is None:
        # M8.1 added the second Horizon House 1F exit after v1.0.0.
        return 1229, 3481 if "title" in world or "kanto_living" in world else 3480
    from ds_to_gba.johto_m92_expansion import FIRST_MAP, MAPS, map_id
    expected = {map_id(name): FIRST_MAP + i for i, name in enumerate(MAPS)}
    require(expansion["map_count"] == 27 and expansion["maps"] == expected,
            "M9.2 expansion must declare the exact 27 append-only maps")
    legends = world.get("johto_m93", {})
    if not legends.get("map_count"):
        return 1256, 3581
    from ds_to_gba.johto_m93_legendaries import FIRST_MAP as first93, MAPS as maps93
    require(legends["map_count"] == 19 and legends["maps"] == {map_id(n): first93+i for i,n in enumerate(maps93)}
            and legends["warp_count"] == 84, "M9.3 expansion must declare the exact 19 append-only maps and 84 warps")
    if "sinnoh_m94a" not in world:
        return 1275, 3665
    from ds_to_gba import sinnoh_m94_expansion as m94
    sinnoh = world["sinnoh_m94a"]
    require(sinnoh["map_count"] == 16 and sinnoh["warp_count"] == 50 and
            sinnoh["maps"] == {m94.map_id(n): m94.FIRST_MAP+i for i, n in enumerate(m94.MAPS)},
            "M9.4a requires the complete 16-map, 50-warp Sinnoh expansion")
    if "sinnoh_m94b" not in world:
        return 1291, 3715
    from ds_to_gba import sinnoh_m94b_battlezone as zone
    battle = world["sinnoh_m94b"]
    require(battle["map_count"] == 40 and battle["warp_count"] == 92 and
            battle["maps"] == {zone.map_id(n): zone.FIRST_MAP+i for i, n in enumerate(zone.MAPS)},
            "M9.4b requires the complete 40-map, 92-warp Battle Zone suffix")
    if "m163" in world:
        from ds_to_gba.department_stores_m5 import NEW
        require(world["m163"]["maps"] == {map_id(n): 0x4E46+i for i, n in enumerate(NEW)}
                and world["m163"]["warp_count"] == 20, "Incomplete Goldenrod store suffix")
        if "m166" in world:
            from ds_to_gba.interiors_m166 import IDS
            require(world["m166"]["maps"] == IDS, "Incomplete M16.6 interiors")
            if "m186" in world:
                from ds_to_gba.mythicals_m186 import IDS as mythicals
                require(world["m186"]["maps"] == mythicals, "Incomplete M18.6 destinations")
                if "m23" in world:
                    from ds_to_gba.hgss_postgame_m23 import IDS as sinjoh
                    require(world["m23"]["maps"] == sinjoh and world["m23"]["warp_count"] == 2,
                            "Incomplete Sinjoh Ruins")
                    return 1360, 3878
                return 1358, 3876
            return 1354, 3876
        return 1338, 3827
    return 1331, 3807


def linked_roster_totals(ids, elf=None, world=None):
    """Validate complete map-constant suffixes, including historical ROMs without receipts."""
    from ds_to_gba import johto_m92_expansion as m92, johto_m93_legendaries as m93
    from gba_m56_playtest import _elf_symbols
    has_native_house = True if elf is None else any(name == "HorizonM5_PalletHomeTV" for name, *_ in _elf_symbols(elf))
    maps, warps = 1229, 3481 if has_native_house else 3480
    from ds_to_gba import sinnoh_m94_expansion as m94
    from ds_to_gba import sinnoh_m94b_battlezone as zone
    actual = {k: v for k, v in ids.items() if k.startswith("MAP_") and v >> 8 == 0x54}
    for content, count, delta, previous in ((m92, 27, 100, 1229), (m93, 19, 84, 1256),
                                             (m94, 16, 50, 1275), (zone, 40, 92, 1291)):
        expected = {content.map_id(n): content.FIRST_MAP+i for i,n in enumerate(content.MAPS)}
        present = expected.keys() & ids.keys()
        if present:
            require(len(present) == count and all(ids[n] == value for n,value in expected.items()),
                    "Incomplete or moved append-only map suffix")
            require(maps == previous, "Incomplete preceding map suffix")
            maps += count
            warps += delta
    from ds_to_gba.interiors_m166 import IDS
    interiors = {k: v for k, v in ids.items() if k.startswith("MAP_") and
                 (0x4E4D <= v < 0x4E5A or 0x5438 <= v < 0x543B)}
    if interiors:
        require(interiors == IDS, "Incomplete or moved M16.6 interiors")
    from ds_to_gba.mythicals_m186 import IDS as destinations
    mythicals = {k: v for k, v in ids.items() if k.startswith("MAP_") and
                 (0x4F05 <= v < 0x5000 or 0x543B <= v < 0x5500)}
    if mythicals:
        require(interiors and mythicals == destinations, "Incomplete or moved M18.6 destinations")
    require(len(actual) == max(0, maps - 1275) + (3 if interiors else 0) + (3 if mythicals else 0), "Unknown or moved Sinnoh expansion slot")
    from ds_to_gba.department_stores_m5 import NEW, map_id
    store = {map_id(n): 0x4E46+i for i, n in enumerate(NEW)}
    suffix = {k: v for k, v in ids.items() if k.startswith("MAP_") and 0x4E46 <= v < 0x4E4D}
    if suffix:
        require(suffix == store and maps == 1331, "Incomplete or moved Goldenrod store suffix")
        maps += 7
        warps += 20
    if interiors:
        require(maps == 1338, "Missing M16.3 prefix")
        maps += 16
        warps += 49
        maps += len(mythicals)
    from ds_to_gba.hgss_postgame_m23 import IDS as sinjoh
    epilogue = {k: v for k, v in ids.items() if k.startswith("MAP_") and 0x4E5A <= v < 0x4F00}
    if epilogue:
        require(mythicals and epilogue == sinjoh, "Incomplete or moved Sinjoh Ruins")
        maps += 2
        warps += 2
    if world is not None:
        require((maps, warps) == linked_world_totals(world), "Receipt and linked roster disagree")
    return maps, warps


def verify_gold_master_warp_collision(rom, elf, map_groups, world=None):
    from gba_m56_playtest import _elf_symbols, load_rom_grid, parse_all_elf_map_symbols, read_rom_map_header_meta

    data = rom.read_bytes()
    group_count = len({addr for name, addr, _, section in _elf_symbols(elf)
                       if section and name.startswith("gMapGroup_")})

    def u32(addr):
        return struct.unpack_from("<I", data, addr - 0x08000000)[0]

    maps = {}
    for name, packed in parse_all_elf_map_symbols(elf).items():
        group, index = divmod(packed, 256)
        if group < group_count and u32(u32(map_groups + 4 * group) + 4 * index):
            maps[packed] = name

    solid = []
    warp_count = 0
    for packed, name in maps.items():
        width, height, cells, primary, secondary, limit, *_ = load_rom_grid(data, map_groups, packed)
        header = read_rom_map_header_meta(data, map_groups, packed)["header_addr"]
        events = u32(header + 4)
        count = data[events + 1 - 0x08000000]
        warps = u32(events + 8)
        warp_count += count
        for index in range(count):
            x, y = struct.unpack_from("<hh", data, warps - 0x08000000 + 8 * index)
            if not (0 <= x < width and 0 <= y < height):
                continue  # Some dormant legacy warp records are outside their layouts.
            cell = cells[y * width + x]
            mt = cell & 0x3FF
            behavior = primary[mt] if mt < limit else secondary[mt - limit]
            if cell & 0xC00 and behavior == 0x60:  # MB_NON_ANIMATED_DOOR
                solid.append((name, index, x, y))

    # The native Horizon house has two doormat exits to the same Pallet door.
    if world is None:
        expected_maps, expected_warps = linked_roster_totals(parse_all_elf_map_symbols(elf), elf)
    else:
        expected_maps, expected_warps = linked_world_totals(world)
    require(len(maps) == expected_maps and warp_count == expected_warps,
            f"Expected {expected_maps:,} linked maps and {expected_warps:,} warp records, "
            f"got {len(maps)} and {warp_count}")
    require(not solid, f"Solid linked MB_NON_ANIMATED_DOOR warps: {solid}")
    checks = []
    add(checks, "M5.9 no solid non-animated door warps across all linked maps",
        maps=len(maps), warp_records=warp_count, solid_warps=len(solid))
    return checks


def verify_gold_master_traversal(rom, ids, out):
    checks = []
    panels = []
    route = "MAP_SINNOH_ROUTE_204_NORTH"
    cave = "MAP_SINNOH_RAVAGED_PATH"
    hq_1f = "MAP_SINNOH_GALACTIC_HQ_1F"
    hq_2f = "MAP_SINNOH_GALACTIC_HQ_2F"
    hq_b1f = "MAP_SINNOH_GALACTIC_HQ_B1F"
    veilstone = "MAP_SINNOH_VEILSTONE_CITY"

    with tempfile.TemporaryDirectory(prefix="m59-traversal-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)

        def settled():
            return (game.field_control() and game.field_state()["settled"]
                    and not game.read("gPaletteFade", 8, 15) & 0x80)

        def cross(label, source, start, direction, dest, arrival):
            game.wait(settled, f"{label} approach", 180)
            require(game.map_is(source) and game.tile() == start,
                    f"{label}: expected {source} {start}, got {game.field_state()}")
            game.face_for_step(direction)
            before = game.field_state()
            for _ in range(45):
                if game.map_is(dest):
                    break
                game.gba.step(keys=direction)
            game.wait(lambda: game.map_is(dest) and settled(), label, 600)
            after = game.field_state()
            require(after["position"] == after["object_position"] == arrival,
                    f"{label}: expected {dest} {arrival}, got {after}")
            add(checks, label, source=source, destination=dest, input={UP: "Up", DOWN: "Down"}[direction],
                before=before, after=after)

        def panel(title, *, wait_frames=0):
            game.wait(settled, title, 180)
            game.gba.step(wait_frames)
            frame = shot()
            require(frame.getbbox() is not None, f"{title}: empty video frame")
            panels.append((title, frame))

        try:
            game.new_game(JOHTO)
            game.at(PROFESSORS[JOHTO])
            game.starter_menu(JOHTO, 1)
            repel = struct.pack("<BHH", SETVAR, 0x4021, 32767)
            game.warp(cave, 28, 34, repel)
            panel("GM01  Ravaged Path (28,34)")
            cross("GM01 Ravaged Path exit to Route 204 North", cave, (28, 34), DOWN, route, (19, 25))
            panel("GM01  Route 204 North (19,25)", wait_frames=24)  # Let the map name finish sliding in.
            cross("GM01 Route 204 North re-enters Ravaged Path", route, (19, 25), UP, cave, (28, 35))
            panel("GM01  Returned to Ravaged Path (28,35)")

            game.grant_campaign_badges(SINNOH, 8)
            game.campaign_flag(SINNOH, 151, True)  # Storage Key receipt
            game.campaign_flag(SINNOH, 156, True)  # Galactic Key receipt
            game.warp(veilstone, 38, 15, repel)
            cross("GM02 Veilstone street entrance to Galactic HQ", veilstone, (38, 15), UP, hq_1f, (9, 22))
            morti_gym_walk(game, (21, 14))
            panel("GM02  Galactic HQ 1F (21,14)")
            cross("GM02 Galactic HQ main stair 1F to 2F", hq_1f, (21, 14), UP, hq_2f, (10, 11))
            panel("GM02  Galactic HQ 2F (10,11)")
            cross("GM02 Galactic HQ main stair 2F to 1F", hq_2f, (10, 11), UP, hq_1f, (21, 14))
            panel("GM02  Returned to Galactic HQ 1F (21,14)")

            game.warp(hq_1f, 48, 3)
            panel("GM03  Galactic HQ 1F (48,3)")
            cross("GM03 Galactic HQ 1F to B1F", hq_1f, (48, 3), UP, hq_b1f, (13, 3))
            panel("GM03  Galactic HQ B1F (13,3)")
            cross("GM03 Galactic HQ B1F to 1F", hq_b1f, (13, 3), UP, hq_1f, (48, 3))
            panel("GM03  Returned to Galactic HQ 1F (48,3)")
        finally:
            game.gba.close()

    width, height, gap, caption = 480, 320, 8, 26
    sheet = Image.new("RGB", (3 * width + 4 * gap, 3 * (height + caption) + 4 * gap), "#17212b")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=17)
    for index, (title, frame) in enumerate(panels):
        row, column = divmod(index, 3)
        x, y = gap + column * (width + gap), gap + row * (height + caption + gap)
        draw.text((x + 4, y + 2), title, fill="white", font=font)
        sheet.paste(frame.resize((width, height), Image.Resampling.NEAREST), (x, y + caption))
    sheet.save(out / "m59_gm01_gm03_fixes.png")
    return checks


def verify_sinnoh_morti(rom, ids, conversion, out):
    """Live libmGBA verification of the M5.5h Morti Sinnoh overhaul."""
    from collections import deque

    checks = []
    showcase_panels = []
    data = rom.read_bytes()
    rom_base = 0x08000000

    def rom_read(addr, size):
        off = addr - rom_base
        require(0 <= off <= len(data) - size, f"Sinnoh ROM read out of range: {addr:#010x}")
        return data[off:off + size]

    def rom_u32(addr):
        return struct.unpack("<I", rom_read(addr, 4))[0]

    def rom_map_header(packed_id):
        group, num = packed_id >> 8, packed_id & 0xFF
        group_ptr = rom_u32(ids["gMapGroups"] + group * 4)
        return rom_u32(group_ptr + num * 4)

    def load_rom_grid(packed_id):
        hdr = rom_map_header(packed_id)
        layout_ptr, events_ptr = struct.unpack("<II", rom_read(hdr, 8))
        w, h, _, blk_ptr, pri_ptr, sec_ptr = struct.unpack("<II4I", rom_read(layout_ptr, 24))
        cells = struct.unpack(f"<{w * h}H", rom_read(blk_ptr, w * h * 2))
        pri_attrs = struct.unpack("<512H", rom_read(rom_u32(pri_ptr + 16), 512 * 2))
        sec_attrs = struct.unpack("<512H", rom_read(rom_u32(sec_ptr + 16), 512 * 2))
        n_obj, n_warp = struct.unpack("<BB", rom_read(events_ptr, 2))
        obj_ptr, warp_ptr = struct.unpack("<II", rom_read(events_ptr + 4, 8))
        objs = {struct.unpack("<hh", rom_read(obj_ptr + i * 24 + 4, 4)) for i in range(n_obj)}
        warps = []
        for i in range(n_warp):
            wx, wy, _, _, dn, dg = struct.unpack("<hhBBBB", rom_read(warp_ptr + i * 8, 8))
            warps.append((wx, wy, (dg << 8) | dn))
        return (w, h, cells, pri_attrs, sec_attrs, objs, warps)

    SURF_BEHS = {0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x19, 0x50, 0x51, 0x52, 0x53}

    def cell_beh(grid, x, y):
        w, _, cells, pri_a, sec_a, _, _ = grid
        mt = cells[y * w + x] & 0x3FF
        return (pri_a[mt] if mt < 512 else sec_a[mt - 512]) & 0xFF

    def cell_coll(grid, x, y):
        return (grid[2][y * grid[0] + x] >> 10) & 3

    def cell_elev(grid, x, y):
        return (grid[2][y * grid[0] + x] >> 12) & 15

    def elev_ok(a, b):
        return a == b or a in (0, 15) or b in (0, 15)

    def face_dir(game, key):
        for _ in range(4):
            if game.field_state()["facing"] == DIRECTIONS[key]:
                return
            game.gba.step(2)
            game.gba.step(1, key)
            game.gba.step(12)
        require(game.field_state()["facing"] == DIRECTIONS[key],
                f"Could not face {key} at {game.tile()} (got {game.field_state()})")

    def step_path(game, path, *, expect_map=None):
        dir_keys = {"U": UP, "D": DOWN, "L": LEFT, "R": RIGHT}
        for idx, ch in enumerate(path):
            key = dir_keys[ch]
            before_tile = game.tile()
            before_map = game.map_id
            for _ in range(48):
                if game.tile() != before_tile or game.map_id != before_map:
                    break
                game.gba.step(keys=key)
            game.gba.step(2)
            game.wait(
                lambda: game.field_control() and game.field_state()["settled"],
                f"step {idx + 1}/{len(path)} ({ch}) from {before_tile}",
                300,
            )
            if expect_map is not None and game.map_id == ids[expect_map]:
                return

    # Collect all 102 compiled Sinnoh outdoor connections across groups 0x4D..0x52
    sinnoh_maps_by_id = {
        v: k for k, v in ids.items()
        if isinstance(v, int) and 0x4D <= (v >> 8) <= 0x52 and k.startswith("MAP_SINNOH_")
    }
    grid_cache = {}

    def get_grid(pid):
        if pid not in grid_cache:
            grid_cache[pid] = load_rom_grid(pid)
        return grid_cache[pid]

    crossings = []
    conns_by_map = {}
    for pid, mname in sorted(sinnoh_maps_by_id.items()):
        hdr = rom_map_header(pid)
        conn_ptr = rom_u32(hdr + 12)
        if not conn_ptr:
            continue
        count, arr_ptr = struct.unpack("<iI", rom_read(conn_ptr, 8))
        mlist = []
        for ci in range(count):
            direction, offset, dg, dn = struct.unpack("<B3xiBB2x", rom_read(arr_ptr + ci * 12, 12))
            if direction not in (1, 2, 3, 4):
                continue
            dpid = (dg << 8) | dn
            mlist.append((direction, offset, dpid))
            crossings.append((pid, mname, ci, direction, offset, dpid))
        conns_by_map[pid] = mlist
    require(len(crossings) == 102, f"Expected 102 compiled Sinnoh outdoor crossings, found {len(crossings)}")

    m4s = conversion["m4_sinnoh_runtime"]
    gym_actors = {k: morti_sinnoh_actor(v, conversion) for k, v in m4s["gym_registry"]["actors"].items()}

    with tempfile.TemporaryDirectory(prefix="m55h3-sinnoh-morti-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.init_career(KANTO)
            game.prepare_campaign_party()
            # Ensure Gym Leaders and Sinnoh story barriers (Distortion World rift, Sunyshore, etc.) are open.
            for bit in (128, 129, 130, 131, 132, 134, 135, 136, 137, 143, 151, 156, 157, 159, 175, 198, 199):
                game.campaign_flag(SINNOH, bit, True)
            repel = struct.pack("<BHH", SETVAR, 0x4021, 32767)

            # 1. TwinleafTown_GuestHouse_2F -> 1F <-> TwinleafTown (TV + Barry + host + door warps)
            game.warp("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F", 6, 7)
            game.watch_report(from_left=False)
            game.walk_to((7, 2))
            face_dir(game, UP)
            game.gba.step(24, UP)
            game.wait(lambda: game.map_is("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F") and game.field_control(),
                      "Twinleaf 2F stairs -> 1F", 1200)
            require(game.tile() == (8, 3), f"Twinleaf 2F stairs landed on {game.tile()}")
            game.walk_to((2, 4))
            face_dir(game, UP)
            game.gba.press(A)
            game.yes("Twinleaf 1F host return offer", accept=False, advance=True)
            game.settle("Twinleaf 1F host talk")
            require(game.map_is("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F"),
                    "Twinleaf 1F host left the guest house after declining return")
            game.walk_to((2, 7))
            step_path(game, "D")
            face_dir(game, DOWN)
            game.gba.step(24, DOWN)
            game.wait(lambda: game.map_is("MAP_SINNOH_TWINLEAF_TOWN") and game.field_control(),
                      "Twinleaf 1F door -> TwinleafTown", 1200)
            require(game.tile() in ((16, 18), (16, 19)), f"Twinleaf 1F door landed on {game.tile()}")
            if game.tile() == (16, 19):
                face_dir(game, UP)
                game.gba.step(24, UP)
            else:
                face_dir(game, UP)
                game.gba.step(24, UP)
            game.wait(lambda: game.map_is("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F") and game.field_control(),
                      "TwinleafTown door -> 1F", 1200)
            add(checks, "M5.5h TwinleafTown_GuestHouse_2F -> 1F <-> TwinleafTown TV/Barry/host/door live")

            # 2. All 8 Sinnoh Gyms live + Hearthome Blocker #1 forward warps + Eterna animated flowers
            # 2a. Oreburgh Gym
            game.warp("MAP_SINNOH_OREBURGH_CITY_GYM", 6, 13)
            if "sinnoh_parity" in conversion["m5_world"]:
                # This walk targets Roark. The career run fights both terrace trainers.
                from gba_m85_verify import clear_sinnoh
                clear_sinnoh(game, opponents=(1970, 1971, *range(2028, 2371)))
            morti_gym_walk(game, (6, 6))
            face_dir(game, UP)
            require(game.object_tile(3) == (6, 5), f"Oreburgh Gym Roark missing: {game.object_tile(3)}")
            showcase_panels.append(("1. OreburghCity_Gym (Roark)", shot()))
            add(checks, "M5.5h OreburghCity_Gym live walk to Roark")

            # 2b. Eterna Gym: VRAM 512 flower animation (3 frames) + 3 clock trainers + Gardenia
            game.warp("MAP_SINNOH_ETERNA_CITY_GYM", 6, 17)
            require(game.read("sSecondaryTilesetAnimCallback") != 0, "Eterna Gym animation callback not active")
            flower_frames = set()
            for _ in range(36):
                chunk = game.gba.read(0x06000000 + 512 * 32, 128)
                if any(chunk):
                    flower_frames.add(chunk)
                game.gba.step(4)
            require(len(flower_frames) == 3,
                    f"Eterna Gym VRAM 512 flowers expected 3 distinct frames, observed {len(flower_frames)}")
            for i in range(3):
                actor = gym_actors[f"ClockTrainer{i}"]
                key = approach_gym_trainer(game, actor, 1967+i)
                game.battle(f"Eterna ClockTrainer{i}", 1967 + i, key=key)
            morti_gym_walk(game, (6, 5))
            face_dir(game, UP)
            require(game.object_tile(4) == (6, 4), f"Eterna Gym Gardenia missing: {game.object_tile(4)}")
            showcase_panels.append(("2. EternaCity_Gym (Flowers+Gardenia)", shot()))
            add(checks, "M5.5h EternaCity_Gym VRAM 512 flowers (3 frames) + clock puzzle + Gardenia",
                flower_frames=len(flower_frames))

            # 2c. Hearthome Gym (Blocker #1 regression): y=2 forward warps stay warp-triggering -> Fantina
            h_rooms = (
                "MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
                "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
                "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_2",
                "MAP_SINNOH_HEARTHOME_CITY_GYM_LEADER_ROOM",
            )
            game.warp(h_rooms[0], 5, 6)
            for i, dest in enumerate(h_rooms[1:]):
                for wx in (3, 5, 7):
                    beh = game.attribute((wx, 2)) & 0xFF
                    require(beh == 0x67, f"Hearthome room {i} ({wx},2) expected MB_AQUA_HIDEOUT_WARP (0x67), got {beh:#04x}")
                morti_gym_interact(game, (5, 6))
                for wx in (3, 5, 7):
                    beh = game.attribute((wx, 2)) & 0xFF
                    require(beh == 0x67, f"Hearthome room {i} lit ({wx},2) expected MB_AQUA_HIDEOUT_WARP (0x67), got {beh:#04x}")
                x = 3 if i == 1 else 5
                morti_gym_walk(game, (x, 3))
                game.probe_step(checks, f"M5.5h Hearthome forward warp {i + 1}", UP, dest, (5, 7), 0, facing=DOWN, settle=180)
            morti_gym_interact(game, (5, 6))
            morti_gym_walk(game, (5, 4))
            face_dir(game, UP)
            require(game.object_tile(1) == (5, 3), f"Hearthome Gym Fantina missing: {game.object_tile(1)}")
            showcase_panels.append(("3. HearthomeCity_Gym (Fantina)", shot()))
            add(checks, "M5.5h HearthomeCity_Gym y=2 forward warp pads (MB_AQUA_HIDEOUT_WARP) + lamps -> Fantina")

            # 2d. Veilstone Gym: punching bags -> Maylene
            game.warp("MAP_SINNOH_VEILSTONE_CITY_GYM", 5, 26)
            for x in (8, 11):
                for y in (17, 15, 13):
                    morti_gym_interact(game, (x, y))
            morti_gym_walk(game, (4, 4))
            face_dir(game, UP)
            require(game.object_tile(3) == (4, 3), f"Veilstone Gym Maylene missing: {game.object_tile(3)}")
            showcase_panels.append(("4. VeilstoneCity_Gym (Maylene)", shot()))
            add(checks, "M5.5h VeilstoneCity_Gym punching bags + Maylene")

            # 2e. Pastoria Gym: 3 water switches -> Wake
            game.warp("MAP_SINNOH_PASTORIA_CITY_GYM", 8, 17)
            for point, facing, x in (((3, 17), UP, 3), ((8, 11), RIGHT, 8), ((13, 9), RIGHT, 13)):
                morti_gym_interact(game, point, facing)
                if game.tile() != (x, 9):
                    morti_gym_walk(game, (x, 9))
            morti_gym_walk(game, (8, 6))
            face_dir(game, UP)
            require(game.object_tile(1) == (8, 5), f"Pastoria Gym Wake missing: {game.object_tile(1)}")
            showcase_panels.append(("5. PastoriaCity_Gym (Wake)", shot()))
            add(checks, "M5.5h PastoriaCity_Gym 3 water switches + Wake")

            # 2f. Canalave Gym: ride the platforms to Byron.
            enter_canalave_gym(game, conversion)
            morti_gym_walk(game, (2, 3))
            face_dir(game, UP)
            require(game.object_tile(1) == (2, 2), f"Canalave Gym Byron missing: {game.object_tile(1)}")
            showcase_panels.append(("6. CanalaveCity_Gym (Byron)", shot()))
            add(checks, "M5.5h CanalaveCity_Gym live traversal to Byron")

            # 2g. Snowpoint Gym: 2 MB_ICE lanes -> snowballs -> Candice
            game.warp("MAP_SINNOH_SNOWPOINT_CITY_GYM", 8, 24)
            for i, x in enumerate((6, 10)):
                morti_gym_walk(game, (x, 20))
                game.probe_step(checks, f"M5.5h Snowpoint snowball {i + 1}", UP,
                                "MAP_SINNOH_SNOWPOINT_CITY_GYM", (x, 8), 3, settle=240)
                if i == 0:
                    game.probe_step(checks, "M5.5h Snowpoint return slide", DOWN,
                                    "MAP_SINNOH_SNOWPOINT_CITY_GYM", (x, 20), 3, settle=240)
            morti_gym_walk(game, (8, 3))
            face_dir(game, UP)
            require(game.object_tile(1) == (8, 2), f"Snowpoint Gym Candice missing: {game.object_tile(1)}")
            showcase_panels.append(("7. SnowpointCity_Gym (Candice)", shot()))
            add(checks, "M5.5h SnowpointCity_Gym MB_ICE snowball lanes + Candice")

            # 2h. Sunyshore Gym: rotating gear switches across 3 rooms -> Volkner
            s_rooms = [f"MAP_SINNOH_SUNYSHORE_CITY_GYM_ROOM_{i}" for i in (1, 2, 3)]
            game.warp(s_rooms[0], 4, 19)
            for i, x in enumerate((4, 7, 1)):
                for _ in range(i + 1):
                    morti_gym_interact(game, (5, 17))
                morti_gym_walk(game, (x, 8))
                game.probe_step(checks, f"M5.5h Sunyshore gear bridge {i + 1}", UP, s_rooms[i], (x, 7), 3)
                if i < 2:
                    morti_gym_walk(game, (4, 3))
                    face_dir(game, UP)
                    game.gba.press(UP, 8)
                    game.wait(lambda nxt=s_rooms[i + 1]: game.map_is(nxt) and game.field_control(),
                              "Sunyshore next gear room", 1800)
            morti_gym_walk(game, (5, 3))
            face_dir(game, UP)
            require(game.object_tile(1) == (5, 2), f"Sunyshore Gym Volkner missing: {game.object_tile(1)}")
            showcase_panels.append(("8. SunyshoreCity_Gym (Volkner)", shot()))
            add(checks, "M5.5h SunyshoreCity_Gym rotating gears across 3 rooms + Volkner")

            # 3. Valley Windworks 8-phase animated rotors (VRAM 1020) + clean deactivation on Route 205 South
            game.warp("MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE", 11, 75, repel)
            ww_cb = game.read("sSecondaryTilesetAnimCallback")
            require(ww_cb != 0, "Valley Windworks rotor animation callback not active")
            rotor_frames = set()
            for _ in range(48):
                chunk = game.gba.read(0x06000000 + 1020 * 32, 128)
                if any(chunk):
                    rotor_frames.add(chunk)
                game.gba.step(4)
            require(len(rotor_frames) == 8,
                    f"Valley Windworks VRAM 1020 rotors expected 8 distinct phases, observed {len(rotor_frames)}")
            showcase_panels.append(("9. ValleyWindworks (Rotors)", shot()))
            game.warp("MAP_SINNOH_ROUTE_205_SOUTH", 14, 13, repel)
            r205_vram = set()
            for _ in range(20):
                r205_vram.add(game.gba.read(0x06000000 + 1020 * 32, 128))
                game.gba.step(4)
            require(len(r205_vram) == 1,
                    f"Route 205 South VRAM 1020 mutated ({len(r205_vram)} frames) after leaving Valley Windworks")
            add(checks, "M5.5h ValleyWindworks 8-phase rotors (VRAM 1020) + clean deactivation on Route 205 South",
                rotor_frames=len(rotor_frames))

            # 4. Retained Platinum Specials live: CanalaveHarbor, SpearPillar_Distorted -> DistortionWorld_1F, OldChateau TV
            game.warp("MAP_SINNOH_SPEAR_PILLAR_DISTORTED", 14, 18, repel)
            showcase_panels.append(("10. SpearPillar_Distorted", shot()))
            game.walk_to((14, 16))
            face_dir(game, UP)
            game.gba.step(24, UP)
            game.wait(lambda: game.map_is("MAP_SINNOH_DISTORTION_WORLD_1F") and game.field_control(),
                      "SpearPillar_Distorted rift -> DistortionWorld_1F", 1800)
            showcase_panels.append(("12. DistortionWorld_1F (Retained)", shot()))
            add(checks, "M5.5h SpearPillar_Distorted -> retained DistortionWorld_1F live rift")

            game.campaign_portal("MAP_SINNOH_CANALAVE_CITY", "MAP_SINNOH_CANALAVE_HARBOR")
            require(game.map_is("MAP_SINNOH_CANALAVE_HARBOR"), "Canalave City did not warp into Canalave Harbor")
            game.walk_to((10, 10))
            face_dir(game, LEFT)
            require(game.object_tile(1) == (10, 9) and game.object_tile(2) == (9, 10),
                    f"Canalave Harbor Sailor/Envoy missing: {(game.object_tile(1), game.object_tile(2))}")
            # Insert CanalaveHarbor as panel 11 (before DistortionWorld_1F panel 12)
            showcase_panels.insert(10, ("11. CanalaveHarbor (Envoy+Ferry)", shot()))
            game.campaign_portal("MAP_SINNOH_CANALAVE_HARBOR", "MAP_SINNOH_CANALAVE_CITY")
            require(game.map_is("MAP_SINNOH_CANALAVE_CITY"), "Canalave Harbor did not return to Canalave City")
            add(checks, "M5.5h CanalaveCity <-> retained CanalaveHarbor (Sailor + World Envoy) live")

            game.warp("MAP_SINNOH_OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM", 4, 2)
            require(game.rom_map_entry((4, 1)) & 0xC00, "Old Chateau Rotom TV tile at (4, 1) missing")
            game.campaign_portal("MAP_SINNOH_OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM", "MAP_SINNOH_OLD_CHATEAU_CORRIDOR")
            require(game.map_is("MAP_SINNOH_OLD_CHATEAU_CORRIDOR"), "Old Chateau TV room exit failed")
            add(checks, "M5.5h OldChateau_BackMiddleWestRoom Rotom TV + corridor warp live")

            # Render the 12-scene live showcase contact sheet
            _render_sinnoh_showcase(showcase_panels, out / "m55h3_sinnoh_verify_showcase.png")

            # 5. All 102 Sinnoh outdoor connections (78 live crossings + 24 gatehouse/cliff visual seams)
            # Route 201 requires Barry's battle. The roads beyond Sandgem also require Rowan's debrief.
            game.campaign_flag(SINNOH, 235, True)
            game.campaign_flag(SINNOH, 228, True)
            VISUAL_ONLY_SEAMS = {
                ("MAP_SINNOH_CANALAVE_CITY", 4, ids["MAP_SINNOH_ROUTE_218"]),
                ("MAP_SINNOH_ETERNA_CITY", 1, ids["MAP_SINNOH_ROUTE_206"]),
                ("MAP_SINNOH_ETERNA_FOREST_OUTSIDE", 1, ids["MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE"]),
                ("MAP_SINNOH_FLOAROMA_MEADOW", 2, ids["MAP_SINNOH_FUEGO_IRONWORKS_OUTSIDE"]),
                ("MAP_SINNOH_FUEGO_IRONWORKS_OUTSIDE", 1, ids["MAP_SINNOH_FLOAROMA_MEADOW"]),
                ("MAP_SINNOH_HEARTHOME_CITY", 3, ids["MAP_SINNOH_ROUTE_208"]),
                ("MAP_SINNOH_HEARTHOME_CITY", 4, ids["MAP_SINNOH_ROUTE_209"]),
                ("MAP_SINNOH_HEARTHOME_CITY", 1, ids["MAP_SINNOH_ROUTE_212_NORTH"]),
                ("MAP_SINNOH_JUBILIFE_CITY", 3, ids["MAP_SINNOH_ROUTE_218"]),
                ("MAP_SINNOH_MT_CORONET_OUTSIDE_NORTH", 1, ids["MAP_SINNOH_MT_CORONET_OUTSIDE_SOUTH"]),
                ("MAP_SINNOH_MT_CORONET_OUTSIDE_SOUTH", 2, ids["MAP_SINNOH_MT_CORONET_OUTSIDE_NORTH"]),
                ("MAP_SINNOH_ROUTE_206", 2, ids["MAP_SINNOH_ETERNA_CITY"]),
                ("MAP_SINNOH_ROUTE_208", 4, ids["MAP_SINNOH_HEARTHOME_CITY"]),
                ("MAP_SINNOH_ROUTE_209", 3, ids["MAP_SINNOH_HEARTHOME_CITY"]),
                ("MAP_SINNOH_ROUTE_212_NORTH", 2, ids["MAP_SINNOH_HEARTHOME_CITY"]),
                ("MAP_SINNOH_ROUTE_214", 2, ids["MAP_SINNOH_VEILSTONE_CITY"]),
                ("MAP_SINNOH_ROUTE_215", 4, ids["MAP_SINNOH_VEILSTONE_CITY"]),
                ("MAP_SINNOH_ROUTE_218", 4, ids["MAP_SINNOH_JUBILIFE_CITY"]),
                ("MAP_SINNOH_ROUTE_218", 3, ids["MAP_SINNOH_CANALAVE_CITY"]),
                ("MAP_SINNOH_ROUTE_220", 2, ids["MAP_SINNOH_TWINLEAF_TOWN"]),
                ("MAP_SINNOH_TWINLEAF_TOWN", 1, ids["MAP_SINNOH_ROUTE_220"]),
                ("MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE", 2, ids["MAP_SINNOH_ETERNA_FOREST_OUTSIDE"]),
                ("MAP_SINNOH_VEILSTONE_CITY", 3, ids["MAP_SINNOH_ROUTE_215"]),
                ("MAP_SINNOH_VEILSTONE_CITY", 1, ids["MAP_SINNOH_ROUTE_214"]),
            }
            dir_map = {1: (0, 1, DOWN), 2: (0, -1, UP), 3: (-1, 0, LEFT), 4: (1, 0, RIGHT)}
            verified_crossings = 0
            visual_seams = 0
            for src_pid, src_name, ci, direction, offset, dst_pid in crossings:
                if (src_name, direction, dst_pid) in VISUAL_ONLY_SEAMS:
                    visual_seams += 1
                    continue
                sg = get_grid(src_pid)
                dg = get_grid(dst_pid)
                sw, sh = sg[0], sg[1]
                dw, dh = dg[0], dg[1]
                s_objs, s_warps = sg[5], {(wx, wy) for wx, wy, _ in sg[6]}
                d_objs, d_warps = dg[5], {(wx, wy) for wx, wy, _ in dg[6]}
                earlier_same_dir = [
                    (eoff, get_grid(edpid)[0] if direction in (1, 2) else get_grid(edpid)[1])
                    for eidx, (edir, eoff, edpid) in enumerate(conns_by_map.get(src_pid, ()))
                    if eidx < ci and edir == direction
                ]
                _, _, key = dir_map[direction]
                chosen = None
                for need_surf in (False, True):
                    if chosen is not None:
                        break
                    border_pts = (
                        [(x, sh - 1, x - offset, 0) for x in range(sw)] if direction == 1 else
                        [(x, 0, x - offset, dh - 1) for x in range(sw)] if direction == 2 else
                        [(0, y, dw - 1, y - offset) for y in range(sh)] if direction == 3 else
                        [(sw - 1, y, 0, y - offset) for y in range(sh)]
                    )
                    for sx, sy, tx, ty in border_pts:
                        if not (0 <= tx < dw and 0 <= ty < dh):
                            continue
                        coord = sx if direction in (1, 2) else sy
                        if any(0 <= coord - eoff <= edim for eoff, edim in earlier_same_dir):
                            continue
                        if (sx, sy) in s_objs or (sx, sy) in s_warps or (tx, ty) in d_objs or (tx, ty) in d_warps:
                            continue
                        if cell_coll(sg, sx, sy) != 0 or cell_coll(dg, tx, ty) != 0:
                            continue
                        sb, db = cell_beh(sg, sx, sy), cell_beh(dg, tx, ty)
                        if need_surf:
                            if sb in SURF_BEHS and db in SURF_BEHS:
                                chosen = (sx, sy, tx, ty, True)
                                break
                        else:
                            if sb not in SURF_BEHS and db not in SURF_BEHS and elev_ok(cell_elev(sg, sx, sy), cell_elev(dg, tx, ty)):
                                chosen = (sx, sy, tx, ty, False)
                                break
                require(chosen is not None, f"No passable Sinnoh crossing for {src_name} dir={direction} -> {dst_pid:#06x}")
                sx, sy, tx, ty, use_surf = chosen
                if not use_surf and game.field_state()["mode"] != 1:
                    game.warp("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F", 6, 7, repel)
                if sx >= 128 or sy >= 128:
                    opp_key = {DOWN: UP, UP: DOWN, LEFT: RIGHT, RIGHT: LEFT}[key]
                    dst_name = sinnoh_maps_by_id[dst_pid]
                    game.warp(dst_name, tx, ty, repel)
                    if use_surf and game.field_state()["mode"] != 8:
                        game.surf_checkpoint()
                    face_dir(game, opp_key)
                    for _ in range(40):
                        if game.map_id == src_pid:
                            break
                        game.gba.step(keys=opp_key)
                    game.gba.step(20)
                    game.wait(
                        lambda sp=src_pid: game.map_id == sp
                        and game.field_control()
                        and (st := game.field_state())["settled"]
                        and st["position"] == st["object_position"],
                        f"stage wide Sinnoh crossing {dst_name} ({tx},{ty}) -> {src_name} ({sx},{sy})",
                        300,
                    )
                else:
                    game.warp(src_name, sx, sy, repel)
                    if use_surf and game.field_state()["mode"] != 8:
                        game.surf_checkpoint()
                face_dir(game, key)
                for _ in range(40):
                    if game.map_id == dst_pid:
                        break
                    game.gba.step(keys=key)
                game.gba.step(20)
                game.wait(
                    lambda dp=dst_pid: game.map_id == dp
                    and game.field_control()
                    and (st := game.field_state())["settled"]
                    and st["position"] == st["object_position"],
                    f"Sinnoh outdoor crossing {src_name} ({sx},{sy}) dir={direction} -> {dst_pid:#06x}",
                    300,
                )
                verified_crossings += 1
            require(verified_crossings == 78 and visual_seams == 24,
                    f"Expected 78 Sinnoh live crossings + 24 visual seams, got {verified_crossings} + {visual_seams}")
            add(checks, "M5.5h all 102 Sinnoh outdoor connections verified (78 live crossings + 24 gatehouse/cliff seams)",
                crossings=verified_crossings, visual_seams=visual_seams)

            # 6. Cold-Continue legacy Sinnoh safety relocation + healthy M5 surfing save preservation
            def cold_relocation_case(
                map_name, bad_xy, expected_xy, move_dir, move_expected, label, *, surf=False, land_save_as_xy=None
            ):
                nonlocal game, shot
                if not surf and game.field_state()["mode"] != 1:
                    game.warp("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F", 6, 7)
                game.warp(map_name, *bad_xy)
                if surf:
                    game.surf_checkpoint()
                    require(game.field_state()["mode"] == 8, f"{label}: failed to enter Surf before Save")
                if land_save_as_xy is not None:
                    # Simulate a legacy M4 on-foot land save whose (x,y) now falls on Morti water:
                    # keep player's ON_FOOT graphicsId in gObjectEvents while shifting saved coords.
                    require(game.field_state()["mode"] == 1, f"{label}: expected ON_FOOT before coordinate patch")
                    nx, ny = land_save_as_xy
                    game.write(game.blocks()[0], struct.pack("<hh", nx, ny))
                    objs = game.gba.read(ids["gObjectEvents"], 16 * 36)
                    for oi in range(16):
                        o = objs[oi * 36 : (oi + 1) * 36]
                        if (o[0] & 1) and o[8] == 0xFF:
                            base = ids["gObjectEvents"] + oi * 36
                            coords = struct.pack("<hh", nx + 7, ny + 7)
                            game.write(base + 0x0C, coords)
                            game.write(base + 0x10, coords)
                            game.write(base + 0x14, coords)
                            break
                saved = native_save(game)
                game.gba.close()
                game = None
                game, shot = open_game(private, ids)
                state = Game.continue_game(game)
                require(game.map_is(map_name), f"{label}: Continue changed map to {game.map_id:#06x}")
                require(game.tile() == expected_xy,
                        f"{label}: expected {expected_xy}, got {game.tile()}")
                if surf:
                    require(game.field_state()["mode"] == 8 and game.field_state()["elevation"] == 1,
                            f"{label}: lost Surf state on cold Continue: {game.field_state()}")
                require(game.record() == bytes.fromhex(saved["hzsv"])
                        and state["save_counter"] == saved["save_counter"],
                        f"{label}: mutated HZSV or save counter")
                if move_dir is not None:
                    step_path(game, move_dir)
                    require(game.tile() == move_expected,
                            f"{label}: player could not walk freely after relocation: {game.tile()}")
                add(checks, label)

            cold_relocation_case(
                "MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F", (0, 0), (7, 2), "D", (7, 3),
                "M5.5h cold-Continue warped Sinnoh solid tile relocates cleanly beside warp 0 with HZSV intact",
            )
            cold_relocation_case(
                "MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM", (0, 0), (5, 6), "L", (4, 6),
                "M5.5h cold-Continue Sinnoh Gym solid tile relocates to exit warp (5,7)/(5,6) not forward warp 0",
            )
            cold_relocation_case(
                "MAP_SINNOH_ROUTE219", (14, 13), (14, 13), "U", (14, 12),
                "M5.5h cold-Continue zero-warp Route219 non-surfing water relocates to walkable beach (14,13)",
                land_save_as_xy=(16, 10),
            )
            cold_relocation_case(
                "MAP_SINNOH_ROUTE219", (1, 10), (14, 13), "L", (13, 13),
                "M5.5h cold-Continue zero-warp Route219 isolated pocket (1,10) relocates to beach (14,13)",
            )
            cold_relocation_case(
                "MAP_SINNOH_ROUTE_220", (10, 15), (10, 15), "L", (9, 15),
                "M5.5h cold-Continue healthy M5 surfing save on Route220 stays surfing with zero false relocation",
                surf=True,
            )
        except ValueError:
            shot().save(out / "m55h3-sinnoh-morti-stalled.png")
            raise
        finally:
            if game is not None:
                game.gba.close()
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--compare", type=Path, help="second clean M5 bundle for reproducibility")
    parser.add_argument("--pinned", type=Path, nargs=4, metavar=("M2A", "M2B", "M3", "M4"),
                        help="frozen releases for hash, historical battery and M4 Envoy upgrade checks")
    parser.add_argument("--retired-canalave", type=Path,
                        help="M4.4a bundle with the former Iron Island attendant for two cold Continue checks")
    parser.add_argument("--legacy-dir", type=Path, action="append", default=[],
                        help="recursively include archived *-legacy.sav batteries")
    parser.add_argument("--legacy", type=Path, action="append", default=[], help="one historical FLASH1M battery")
    parser.add_argument("--archives-only", action="store_true")
    parser.add_argument("--out", "--captures", dest="captures", type=Path, default=Path(tempfile.gettempdir()) / "m5-captures")
    args = parser.parse_args()
    if Image is None:
        parser.error("M5 runtime verification requires Pillow")
    rom, receipt = release(args.bundle, "m5")
    measured = receipt["measured"]
    require(measured["rom_used_bytes"] < 30 * 1024**2
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["hzsv_v3_bytes"] == 1024, "M5 exceeded a cartridge or save budget")
    out = args.captures.resolve()
    out.mkdir(parents=True, exist_ok=True)
    world = receipt["conversion"]["m5_world"]
    envoys = world["envoys"]
    elf = rom.with_suffix(".elf").read_bytes()
    portraits = {symbol for slug in world.get("m24", {}).get("portraits", ())
                 for symbol in ("TRAINER_PIC_HORIZON_" + slug.upper(), "gTrainerFrontPic_Horizon" + slug.title(),
                                "gTrainerPalette_Horizon" + slug.title())}
    ids = symbols(rom) | elf_symbols(elf, EXTRA | portraits) | world["maps"]
    ids["story_actors"] = ids["story_actors"] | world["johto_polish"]["story_actors"]
    ids["cynthia_battle_pixels_sha256"] = world["cynthia"]["battle"]["pixels_sha256"]
    sinnoh = receipt["conversion"]["m4_sinnoh_runtime"]
    ids.update({key: row["packed_id"] for key, row in sinnoh["maps"].items()})
    checks = []
    archives = sorted({*args.legacy, *(f for directory in args.legacy_dir for f in directory.rglob("*-legacy.sav"))})
    if args.archives_only:
        require(archives or args.pinned, "Select historical batteries with --legacy, --legacy-dir or --pinned")
    if args.compare:
        _, second = release(args.compare, "m5")
        for extension in (".gba", ".elf"):
            name = rom.with_suffix(extension).name
            require(receipt["sha256"][name] == second["sha256"][name], f"Clean M5 {name} differs")
        add(checks, "two clean M5 ROM and ELF hashes match")
    if args.pinned:
        for (profile, expected), bundle in zip(PINNED_ROMS.items(), args.pinned, strict=True):
            _, baseline = release(bundle, profile)
            require(baseline["sha256"][ROM_NAME] == expected, f"{profile} ROM hash changed")
            add(checks, f"{profile} frozen ROM pin", sha256=expected)
    try:
        if not args.archives_only:
            checks.extend(verify_gold_master_warp_collision(rom, elf, ids["gMapGroups"], world))
            checks.extend(fresh_process(verify_gold_master_traversal, rom, ids, out))
            atlas_ids = elf_symbols(elf, ATLAS_SYMBOLS)
            checks.extend(fresh_process(verify_world_map, rom, ids | atlas_ids, out))
            checks.extend(verify_summit_continue(rom, ids, out))
            checks.extend(verify_cynthia(rom, ids, world["cynthia"]))
            checks.extend(verify_regional_portraits(rom, ids, world))
            checks.extend(fresh_process(verify_overworld, rom, ids, receipt["conversion"], out))
            ids.update(elf_symbols(elf, CAREER_SYMBOLS))
            checks.extend(fresh_process(verify_field_hints_and_petalburg, rom, ids | atlas_ids, out))
            checks.extend(fresh_process(verify_johto_hns, rom, ids, receipt["conversion"], out))
            checks.extend(fresh_process(verify_sinnoh_morti, rom, ids, receipt["conversion"], out))
            trainer_data = json.loads((Path(__file__).resolve().parents[1] / "content/rules/hoenn_trainers.json").read_text())
            if args.pinned:
                old_rom, old_receipt = release(args.pinned[-1], "m4")
                old_maps = old_receipt["conversion"]["m4_sinnoh_runtime"]["maps"]
                old_ids = symbols(old_rom) | elf_symbols(old_rom.with_suffix(".elf").read_bytes(), {
                    "sStartMenuCursorPos", "MAP_JOHTO_MT_SILVER_SUMMIT",
                })
                old_ids.update({key: row["packed_id"] for key, row in old_maps.items()})
                checks.extend(upgrade_envoys(old_rom, old_ids, rom, ids, envoys, out))
                checks.extend(upgrade_spear_pillar(old_rom, old_ids, rom, ids, world, out))
                checks.extend(verify_summit_continue(rom, ids, out, old_rom=old_rom, old_ids=old_ids))
            if args.retired_canalave:
                old_rom, _ = release(args.retired_canalave, "m4")
                old_ids = symbols(old_rom) | elf_symbols(
                    old_rom.with_suffix(".elf").read_bytes(), {"sStartMenuCursorPos", "MAP_SINNOH_CANALAVE_HARBOR"})
                checks.extend(upgrade_envoys(old_rom, old_ids, rom, ids, envoys, out, retired_attendant=True))
            checks.extend(fresh_process(verify_portrait_battles, rom, ids, receipt["conversion"], out))
            checks.extend(fresh_process(verify_villain_intros, rom, ids, world, out))
            checks.extend(verify_spear_companion_battles(rom, ids, receipt["conversion"], out))
            pyramid_ids = elf_symbols(elf, {
                PYRAMID_FLOOR, "OBJ_EVENT_GFX_ITEM_BALL", "BattlePyramid_TrainerBattle", "BattlePyramid_FindItemBall",
                "gPartiesCount", "gSelectedOrderFromParty", "SPECIAL_CallBattlePyramidFunction", "SPECIAL_CallFrontierUtilFunc",
                "gText_BattlePyramidConfirmRest", "SaveConfirmInputCallback", "SaveOverwriteInputCallback",
                "SaveSuccessCallback",
            })
            checks.extend(verify_battle_pyramid_continue(rom, ids | pyramid_ids))
            checks.extend(fresh_process(verify_champion_intros, rom, ids, receipt["conversion"], out))
            portrait_contact_sheet(out)
            checks.extend(verify_career(rom, ids, receipt["conversion"], trainer_data, out))
            with tempfile.TemporaryDirectory(prefix="m5-stadium-") as directory:
                private = Path(directory) / ROM_NAME
                shutil.copyfile(rom, private)
                results, before, save, pid = fresh_process(first_stage, private, ids, envoys, out)
                checks.extend(results)
                for stage in (lobby_stage, semifinal_stage, crown_stage, defense_stage):
                    args_for_stage = (envoys, out) if stage is defense_stage else (out,)
                    results, before, next_save, next_pid = fresh_process(stage, private, ids, before, *args_for_stage)
                    require(pid != next_pid, "Cold Continue reused the saving process")
                    checks.extend(results)
                    add(checks, "FLASH1M " + Path(save["battery_file"]).stem, save=save, write_pid=pid, read_pid=next_pid)
                    save, pid = next_save, next_pid
                results, next_pid = fresh_process(
                    continue_checkpoint, private, ids, before, out,
                    "post-charter-harbor-cold", "cold regional harbor after charter")
                require(pid != next_pid, "Cold harbor Continue reused the saving process")
                checks.extend(results)
                add(checks, "FLASH1M post-charter harbor", save=save, write_pid=pid, read_pid=next_pid)
            contact_sheet(out, envoys)
            checks.extend(fresh_process(verify_shared_world, rom, ids, out))
            polish_contact_sheet(out)
            checks.extend(fresh_process(travel_orders, rom, ids, envoys))
            checks.extend(fresh_process(undiscovered_departure, rom, ids, envoys[4]))
        if args.pinned:
            archives.extend(fresh_process(build_early_batteries, args.pinned, out))
        if archives:
            checks.extend(fresh_process(historical_continue, rom, ids, archives))
    finally:
        (out / "verification.json").write_text(json.dumps(dict(rom_sha256=receipt["sha256"][ROM_NAME],
                                                              checks=checks), indent=2) + "\n")
    failures = sum(check["result"] == "fail" for check in checks)
    print(f"{len(checks) - failures} M5 release checks passed, {failures} failed", flush=True)
    require(not failures, "M5 historical FLASH1M verification failed")


if __name__ == "__main__":
    main()
