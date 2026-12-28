#!/usr/bin/env python3
"""Exercise the M8 openings with real controller input from power-on."""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.opening_m8_m5 import ELM_TABLE, JOHTO_THEFT, NEW_BARK_SIGNS, OAK_TABLE
from ds_to_gba.title_m8_m5 import STAR_LIGHT, START_INK, SUN_GLINT, WATER_GLINT, pack_layer, title_layers
from gba_m3_verify import A, ARRIVALS, B, DOWN, HOENN, JOHTO, KANTO, LEFT, PROFESSORS, REGIONS, RIGHT, SINNOH, START, UP
from gba_m4_sinnoh_battery import native_save
from gba_m4_kanto_verify import DIRECTIONS, fresh_process, symbols
from gba_m5_verify import (
    BIRCH_LAB, EXTRA, FOLLOWER, GUEST_HOUSES, MAP_R, ROM_NAME, ROWAN_LAB, WorldGame, add, assert_dialogue_width, dialogue_bytes,
    live_object, open_game, release, require, train,
)
from gba_m56_playtest import (
    _discover_port, _walk_steps, _walk_to_target, bfs_grid_path, grid_cell_walkable, load_rom_grid,
)
from gba_save_restart_test import FLASH_BYTES, HZSV_OFFSET, SAVE_STATUS_EMPTY, Game, elf_symbols, flash_hzsv
from gba_m2b_verify import SILVER, unpack_mon

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".local/artifacts/m8_1"
OUT_M82 = ROOT / ".local/artifacts/m8_2"
LEGACY_SHA = "61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509"
KANTO_1F = "MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F"
JOHTO_1F = "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F"
CASES = (
    ("2f-out-of-bounds", ARRIVALS[KANTO], (6, 10), (7, 3)),
    ("2f-solid", ARRIVALS[KANTO], (6, 4), (7, 3)),
    ("2f-walkable", ARRIVALS[KANTO], (6, 7), (6, 7)),
    ("1f-out-of-bounds", KANTO_1F, (12, 10), (5, 7)),
    ("1f-solid", KANTO_1F, (7, 4), (5, 7)),
    ("1f-walkable", KANTO_1F, (8, 3), (8, 3)),
)
INTROS = (
    "welcome", "pikachu", "partners", "familiar-road", "four-regions",
    "badges", "world-championship", "meet-the-trainer",
)
TRUCK_TASKS = ("Task_HandleTruckSequence", "Task_Truck1", "Task_Truck2", "Task_Truck3")
SYMBOLS = {
    "Task_TitleScreenPhase3", "sFirstTextPrinter", "gFontNormalLatinGlyphWidths",
    "Task_NewGameBirchSpeechSub_WaitForLotad",
    "Task_NewGameBirchSpeech_ChooseGender", "Task_NewGameBirchSpeech_WaitPressBeforeNameChoice",
    "CB2_NamingScreen", "CB2_NewGame", "Task_NewGameBirchSpeech_ProcessNameYesNoMenu", "gBackupMapLayout",
    "Task_HandleMultichoiceInput", "PlayerPCProcessMenuInput", "Task_DrawFieldMessage", "HorizonM5_Text_PalletHomeConsole",
    "HorizonM5_Text_PalletHomeWallSign", "HorizonM3_Text_Rest",
    "gSpriteCoordOffsetX", "gSpriteCoordOffsetY", "gTotalCameraPixelOffsetX",
    "gTotalCameraPixelOffsetY", "gBattlerControllerFuncs", *TRUCK_TASKS,
}
TOWNS = {KANTO: "MAP_PALLET_TOWN", JOHTO: "MAP_JOHTO_NEW_BARK_TOWN"}
HOUSES = {KANTO: KANTO_1F, JOHTO: JOHTO_1F}
TWINLEAF = "MAP_SINNOH_TWINLEAF_TOWN"
ROUTE_201 = "MAP_SINNOH_ROUTE201"
VERITY_LAKEFRONT = "MAP_SINNOH_VERITY_LAKEFRONT"
LAKE_VERITY = "MAP_SINNOH_LAKE_VERITY"
SANDGEM = "MAP_SINNOH_SANDGEM_TOWN"
LITTLEROOT = "MAP_LITTLEROOT_TOWN"
ROUTE_101 = "MAP_ROUTE101"
LABS = {home: PROFESSORS[home][0] for home in (KANTO, JOHTO)}
LAB_DOORS = {KANTO: (16, 13), JOHTO: (10, 9)}
HOUSE_DOORS = {KANTO: (6, 14), JOHTO: (20, 11)}
BALLS = {
    KANTO: [(name, x, lid, dex) for (name, x), lid, dex in zip(OAK_TABLE, (5, 7, 6), (1, 4, 7), strict=True)],
    JOHTO: [(name, x, lid, dex) for (name, x), lid, dex in zip(ELM_TABLE, (3, 4, 5), (152, 155, 158), strict=True)],
}
M82_TEXT = {
    *(f"HorizonM8_Text_{name}" for table in BALLS.values() for name, *_ in table),
    *("HorizonM8_Text_" + name for name in (
        "KantoMomOpening", "JohtoMomOpening", "KantoMomRest", "JohtoMomRest", "KantoGuest", "KantoHarbor",
        "MomChampion", "MomWorldChampion", "OakRemaining", "ElmRemaining", "LakeConfirm", "Stored", "Shoes",
        "GuideShoes", "MomShoes", "OakSupplies", "OakFull", "OakReminder", "ElmReminder", "PotionsReminder",
        "Rest", "BirchPending", "AideShoes", "AideEgg", "AideViolet",
        "OakWelcome", "OakPartners", "ElmWelcome", "ElmPartners", "OakWelcomeGuest", "ElmWelcomeGuest",
        "PalletGuard", "SilverChallenge", "JohtoGuest", "TwinleafTV", "BarryRetry", "RowanRedirect",
        "BirchMay", "BirchBrendan", "BirchRoad", "HoennHostLab", "HoennHostRoad",
        "MeetMay", "MeetBrendan", "NormanVeteran", "NormanChampion",
        "OakHomeHandoff", "OakGuestHandoff", "ElmGuestHandoff", "PalletGardener", "PalletWalker",
        "OakLabSign", "BlueHouseSign", "AidePack", "TwinleafHost", "HoennHost", "HoennHostAfterRescue",
        *(entry[2] for entry in NEW_BARK_SIGNS),
    )),
    *("HorizonM3_Text_" + name for name in (
        "OakChoose", "OakReceived", "NoStarterSpace", "GuestRest", "ReturnOffer", "HoennWelcome",
        "Report", "BarryVisit", "BarryNeedsTV", "LakeChoose", "LakeReceived", "BarryChallenge",
        "BarryDefeat", "BarryAfterBattle", "BarryWaiting", "RowanWaiting", "RowanDone",
    )),
    *("HorizonM2b_Text_" + name for name in (
        "Choose", "ReceivedStarter", "Errand", "ReturnedEgg", "ElmViolet", "Aide",
        "NewBarkAdvice", "ElmFamily", "Neighbor",
    )),
    "HorizonKanto_Text_OakSilver", "HorizonKanto_Text_OakAfterSilver", "HorizonKanto_Text_OakRevisit",
    "HorizonM5_Text_GuestChampion", "HorizonM5_Text_GuestWorldChampion",
    "Route101_Text_YouSavedMe", "LittlerootTown_ProfessorBirchsLab_Text_LikeYouToHavePokemon",
}
M82_SYMBOLS = M82_TEXT | {
    "Task_PokemonPicWindow", "OBJ_EVENT_GFX_ITEM_BALL", "OBJ_EVENT_GFX_HORIZON_SILVER", "OBJ_EVENT_GFX_HORIZON_BARRY",
    "OBJ_EVENT_GFX_CAMPER", "OBJ_EVENT_GFX_WOMAN_3", "OBJ_EVENT_GFX_OLD_MAN",
    TWINLEAF, ROUTE_201, VERITY_LAKEFRONT, LAKE_VERITY, SANDGEM, LITTLEROOT, ROUTE_101,
    BIRCH_LAB[0], ROWAN_LAB[0], "gStringVar1", "gActionSelectionCursor",
    "HorizonKanto_Text_OakBrock", "HorizonKanto_Text_OakBadges", "HorizonM3_Text_ReceivedPass",
    "gSprites", "gPartiesCount", "gPokemonStoragePtr", "ITEM_POKE_BALL", "ITEM_POTION",
    "POCKET_POKE_BALLS", "POCKET_ITEMS",
}


def picture(shot, out, name):
    frame = shot()
    require(frame.getbbox(), f"{name}: black video frame")
    frame.resize((720, 480), resample=0).save(out / f"{name}.png")
    return frame


class OpeningGame(WorldGame):
    def flee_wild_battle(self):
        require(not self.read("gBattleTypeFlags") & (1 << 3), "Unexpected trainer during opening traversal")
        self.wait(lambda: self.read("gActionSelectionCursor", 8) == 1,
                  "wild battle action menu", 1200, RIGHT | B)
        action_menu = self.read("gBattlerControllerFuncs")
        for _ in range(8):
            cursor = self.read("gActionSelectionCursor", 8)
            if not cursor & 1:
                self.gba.press(RIGHT)
            if not cursor & 2:
                self.gba.press(DOWN)
            require(self.read("gActionSelectionCursor", 8) == 3, "Could not select Run")
            self.gba.press(A)
            self.wait(lambda: self.read("gBattlerControllerFuncs") != action_menu,
                      "native Run attempt to start", 1200)
            # A failed Run returns to the action menu after the battle message.
            self.wait(lambda: self.field_control() or self.read("gBattlerControllerFuncs") == action_menu,
                      "native Run attempt to finish", 1200, B)
            if self.field_control():
                require(self.read("gBattleOutcome", 8) == 4, "Wild encounter did not end by fleeing")
                return
        raise ValueError("Could not flee the wild encounter after eight attempts")


def no_fade(game):
    return not game.read("gPaletteFade", 8, 15) & 0x80


def show_title(game, shot, out, checks):
    game.wait(lambda: game.task("Task_TitleScreenPhase3") is not None and no_fade(game),
              "animated Horizon title", 3600, START)
    coast, logo = title_layers(lang=getattr(game, "lang", "en"))
    logo_tiles, logo_map = pack_layer(logo, 1)
    coast_tiles, coast_map = pack_layer(coast, 0)
    expected_vram = ((0x06000000, logo_tiles), (0x06004000, coast_tiles),
                     (0x0600F000, logo_map), (0x0600F800, coast_map))
    probes = {}
    for name, layer, ink in (("press_start", logo, START_INK), ("water", coast, WATER_GLINT),
                             ("reflection", coast, SUN_GLINT), ("stars", coast, STAR_LIGHT)):
        probes[name] = next(
            (x, y) for y in range(160) for x in range(240)
            if layer.getpixel((x, y)) == ink and (layer is logo or not logo.getpixel((x, y)))
        )
    colors = {name: [] for name in probes}
    for index, delay in enumerate((0, 32, 24), 1):
        if delay:
            game.gba.step(delay)
        require(game.gba.read(0x04000000, 2) == b"\x00\x03", "Title enabled unexpected video layers")
        for address, expected in expected_vram:
            require(game.gba.read(address, len(expected)) == expected,
                    f"Title VRAM differs from authored art at {address:#x}")
        frame = picture(shot, out, f"title-{index:02}")
        for name, point in probes.items():
            colors[name].append(frame.getpixel(point))
    for name, samples in colors.items():
        require(len(set(samples)) == 3, f"Title {name} has fewer than three visible animation colors: {samples}")
    bright, dim, _ = colors["press_start"]
    require(sum(bright) - sum(dim) > 250, f"PRESS START did not visibly pulse: {colors['press_start']}")
    add(checks, "Frame-0 title with exact 4bpp VRAM and visible prompt, water and star animation", rgb=colors)


def next_page(game, previous):
    def page():
        printer = game.read("sFirstTextPrinter")
        if not printer:
            return None
        current = int.from_bytes(game.gba.read(printer, 4), "little")
        base = game.symbols["gStringVar4"]
        if not base < current < base + 1000 or game.gba.read(current - 1, 1) != b"\xfb":
            return None
        text = game.gba.read(base, 1000).split(b"\xff", 1)[0]
        ready = text, current - base
        return ready if ready != previous else None

    game.wait(page, "Oak text to finish the current page", 900)
    return page()


def opening(game, shot, out, home, checks, *, short=False):
    label = REGIONS[home].lower()
    show_intro = home == KANTO

    if show_intro:
        show_title(game, shot, out, checks)
    game.main_menu(SAVE_STATUS_EMPTY)
    game.gba.press(A)

    previous = None
    german = getattr(game, "lang", "en") == "de"
    pages = (*INTROS[:2], "short", INTROS[-1]) if short else INTROS
    for index, name in enumerate(pages, 1):
        previous = next_page(game, previous)
        assert_dialogue_width(game, previous[0].replace(b"\xfc\x08\x60", b""))
        if name == "short":
            expected = "Vier Regionen warten auf dich." if german else "Four regions await you."
            require(previous[0].startswith(dialogue_bytes(expected)), "Oak did not shorten his speech")
        if name == "pikachu":
            welcome = "Komm heraus, PIKACHU!" if german else "Come on out, PIKACHU!"
            require(previous[0].startswith(dialogue_bytes(welcome)), "Wrong Oak showcase dialogue")
            def showcase_settled():
                task = game.task("Task_NewGameBirchSpeechSub_WaitForLotad")
                # The shared release task leaves state 0 once the front sprite
                # animation and its palette flashes have finished.
                return task is not None and game.read("gTasks", 16, task + 8) == 1

            game.wait(showcase_settled, "Pikachu to finish its release animation", 600)
        if show_intro:
            picture(shot, out, f"intro-{index:02}-{name}")
        if name == "pikachu" and short:
            game.gba.step(8, MAP_R)
            game.gba.step(2, MAP_R | A)
            game.gba.step(12, MAP_R)
            game.gba.step(2)
        else:
            game.gba.press(A)

    game.wait(lambda: game.task("Task_NewGameBirchSpeech_ChooseGender") is not None,
              "appearance selection", 900)
    game.gba.step(16)
    if show_intro:
        picture(shot, out, "intro-09-appearance")
    game.gba.press(A)
    game.wait(lambda: game.task("Task_NewGameBirchSpeech_WaitPressBeforeNameChoice") is not None,
              "name prompt", 900)
    if show_intro:
        picture(shot, out, "intro-10-name-prompt")
    game.gba.press(A)
    game.wait(lambda: game.callback("CB2_NamingScreen"), "naming keyboard", 900)
    game.gba.step(100)  # Let the keyboard fade in and enable input before typing.
    if show_intro:
        picture(shot, out, "intro-11-name-keyboard")
    game.gba.press(A, 20)
    game.gba.press(START, 10)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_NewGameBirchSpeech_ProcessNameYesNoMenu") is not None,
              "name confirmation", 900)
    game.gba.step(10)
    _, block2 = game.blocks()
    require(game.gba.read(block2, 2) == b"\xbb\xff", "Naming screen did not accept the entered A")
    if show_intro:
        picture(shot, out, "intro-12-confirm-name")
    game.gba.press(A)
    # Earlier M5 builds go straight to the selector.
    prompt = dialogue_bytes("In Johto" if german else "In Johto, choose")
    game.wait(lambda: game.task("Task_HorizonChooseStartRegion") is not None
              or game.gba.read(game.symbols["gStringVar4"], len(prompt)) == prompt, "home prompt", 900)
    if game.task("Task_HorizonChooseStartRegion") is None:
        for region in ("johto", "kanto"):
            previous = next_page(game, previous)
            assert_dialogue_width(game, previous[0])
            if show_intro:
                picture(shot, out, "intro-starters-" + region)
            game.gba.press(A)
    game.wait(lambda: game.task("Task_HorizonChooseStartRegion") is not None, "region selector", 900)
    game.gba.step(10)
    if home == KANTO:
        game.gba.press(DOWN)
        game.gba.step(10)
    picture(shot, out, f"intro-13-region-{label}")
    game.gba.press(A)

    for index, name in enumerate(("good-to-meet-you", "first-step"), 14):
        previous = next_page(game, previous)
        assert_dialogue_width(game, previous[0])
        if show_intro:
            picture(shot, out, f"intro-{index:02}-{name}")
        game.gba.press(A)

    game.wait(lambda: game.callback("CB2_NewGame"), f"{label} reaches CB2_NewGame", 900)
    add(checks, f"Frame-0 {label} New Game through Oak, naming and region selection")


def grid_for(game, rom_bytes, name):
    return load_rom_grid(rom_bytes, game.symbols["gMapGroups"], game.symbols[name])


def live_grid_words(game, coordinates):
    width, _, ptr = struct.unpack("<III", game.gba.read(game.symbols["gBackupMapLayout"], 12))
    return tuple(int.from_bytes(game.gba.read(ptr + 2 * ((y + 7) * width + x + 7), 2), "little")
                 for x, y in coordinates)


def verify_bedroom(game, rom_bytes, shot, out, home, checks):
    label = REGIONS[home].lower()
    bedroom = ARRIVALS[home]
    width, _, cells, *_ = grid_for(game, rom_bytes, bedroom)
    points = tuple((4, y) for y in (1, 2, 3))
    expected = tuple(cells[y * width + x] for x, y in points)
    pos = (7, 3) if home == KANTO else (5, 6)
    camera_ready = False
    loaded_frames = fade_frames = 0
    mid_fade = mid_coefficient = None

    def assert_no_truck():
        require(not any(game.task(task) is not None for task in TRUCK_TASKS),
                f"{label}: truck sequence ran in the bedroom")

    def sample_bedroom(visible):
        nonlocal camera_ready
        travel = tuple(game.read(f"gTotalCameraPixelOffset{axis}", 16) for axis in "XY")
        sprite = tuple(game.read(f"gSpriteCoordOffset{axis}", 16) for axis in "XY")
        # ResetSpriteData zeroes the sprite offsets. The stationary field
        # camera initializes them to (0, -40) before the first visible frame.
        neutral = (0, 0xFFD8)
        if visible or camera_ready or sprite != (0, 0):
            require(sprite == neutral, f"{label}: unexpected bedroom sprite camera offset {sprite}")
            camera_ready = True
        require(travel == (0, 0) and game.map_is(bedroom) and game.tile() == pos,
                f"{label}: bedroom moved away from its spawn {pos}, camera travel={travel}")
        require(live_grid_words(game, points) == expected, f"{label}: truck exit-light metatiles changed")

    def sample_transition():
        nonlocal loaded_frames, fade_frames, mid_fade, mid_coefficient
        assert_no_truck()
        if not game.map_is(bedroom) or not game.read("gBackupMapLayout", offset=8):
            return False
        # PaletteFadeControl packs the active flag at bit 31 and the
        # black blend coefficient y at bits 15–19 in its first bitfield word.
        fade = game.read("gPaletteFade", offset=12)
        active = bool(fade >> 31)
        coefficient = (fade >> 15) & 31
        visible_fade = active and 0 < coefficient < 16
        loaded_frames += 1
        sample_bedroom(visible_fade or game.field_control())
        if visible_fade:
            fade_frames += 1
            if mid_fade is None and 6 <= coefficient <= 9:
                mid_fade = picture(shot, out, f"{label}-2f-fade-in")
                mid_coefficient = coefficient
        return game.field_control() and not active

    game.wait(sample_transition, f"{label} bedroom to load and fade in", 900)
    require(game.record()[12] == home, f"{label} New Game selected the wrong home")
    require(mid_fade is not None and fade_frames > 1, f"{label} did not show a visible fade-in")
    for _ in range(120):
        game.gba.step()
        assert_no_truck()
        require(game.field_control() and no_fade(game), f"{label}: bedroom left settled control")
        sample_bedroom(visible=True)
    settled = picture(shot, out, f"{label}-2f-settled")
    require(sum(mid_fade.tobytes()) < sum(settled.tobytes()), f"{label}: mid-fade image was not darker")
    add(checks, f"{label} camera and metatiles hold from map load through the fade and 120 settled frames",
        position=pos, tiles=expected, loaded_frames=loaded_frames, visible_fade_frames=fade_frames,
        capture_blend=mid_coefficient)


def walk_to(game, rom_bytes, name, goal, *, warp=False, encounters=False):
    require(game.map_is(name), f"Expected to walk from {name}, got {game.map_id:#06x}")
    if name in LABS.values() and "HorizonM8_Text_ElmReminder" in game.symbols:
        # The generic route planner excludes coordinate triggers, including
        # the new reminders across every lab doorway. Walk through them.
        game.walk_to(goal)
    elif encounters:
        grid = grid_for(game, rom_bytes, name)
        path = bfs_grid_path(grid, game.tile(), goal, allow_goal_warp=warp)
        require(path is not None, f"{name}: no path from {game.tile()} to {goal}")
        for move in path:
            game.field_step(move, None)
    else:
        _walk_to_target(game, rom_bytes, game.symbols["gMapGroups"], game.symbols[name], goal, allow_goal_warp=warp)
    require((game.map_is(name) and game.tile() == goal) or (warp and not game.map_is(name)),
            f"{name}: could not reach {goal}")
    game.wait(lambda: game.field_control() and game.field_state()["settled"], f"settle at {goal}", 900)


def cross_into(game, rom_bytes, source, target):
    """Walk over a linked outdoor boundary using the ROM's two edge grids."""
    require(game.map_is(source), f"Expected to cross from {source}, got {game.map_id:#06x}")
    source_grid = grid_for(game, rom_bytes, source)
    target_grid = grid_for(game, rom_bytes, target)
    width, height = source_grid[:2]
    next_width, next_height = target_grid[:2]
    target_group, target_number = divmod(game.symbols[target], 256)
    connections = int.from_bytes(game.gba.read(game.symbols["gMapHeader"] + 12, 4), "little")
    require(connections, f"{source} has no map connections")
    count, entries = struct.unpack("<iI", game.gba.read(connections, 8))
    direction, offset = next(
        (direction, offset)
        for direction, offset, group, number in struct.iter_unpack("<B3xiBB2x", game.gba.read(entries, 12 * count))
        if (group, number) == (target_group, target_number)
    )
    if direction == 1:
        letter = "D"
        edges = (((x, height - 1), (x - offset, 0)) for x in range(width))
    elif direction == 2:
        letter = "U"
        edges = (((x, 0), (x - offset, next_height - 1)) for x in range(width))
    elif direction == 3:
        letter = "L"
        edges = (((0, y), (next_width - 1, y - offset)) for y in range(height))
    elif direction == 4:
        letter = "R"
        edges = (((width - 1, y), (0, y - offset)) for y in range(height))
    else:
        raise ValueError(f"{source} has an unexpected connection to {target}")
    safe_edges = [start for start, entry in edges if grid_cell_walkable(target_grid, *entry)]
    for _ in range(8):
        # A resident can move between any two steps. Keep the ROM collision
        # grid, and replan from live actor positions after a stalled step.
        raw = game.gba.read(game.symbols["gObjectEvents"], 16 * 36)
        actors = {object_tile(obj) for i in range(0, len(raw), 36) if (obj := raw[i:i + 36])[0] & 1 and obj[8] < FOLLOWER}
        grid = (*source_grid[:6], source_grid[6] | actors, *source_grid[7:])
        paths = [route for start in safe_edges
                 if (route := bfs_grid_path(grid, game.tile(), start, allow_goal_warp=False)) is not None]
        if not paths:
            game.gba.step(30)
            continue
        try:
            for move in min(paths, key=len) + letter:
                game.field_step(move, None)
        except ValueError as error:
            if not str(error).startswith("Walk stalled heading") or not game.map_is(source):
                raise
            continue
        game.wait(lambda: game.map_is(target) and game.field_control() and no_fade(game), f"walk to {target}", 900)
        return
    raise ValueError(f"No safe boundary path from {source} to {target}")


def starter_and_city(game, rom_bytes, shot, out, home, checks):
    label = REGIONS[home].lower()
    town, lab_entry, route, city = (
        ("MAP_PALLET_TOWN", (16, 13), "MAP_ROUTE1", "MAP_VIRIDIAN_CITY")
        if home == KANTO else
        ("MAP_JOHTO_NEW_BARK_TOWN", (10, 9), "MAP_JOHTO_ROUTE29", "MAP_JOHTO_CHERRYGROVE_CITY")
    )
    lab, x, y, facing = PROFESSORS[home] if home == KANTO else (
        "MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 4, UP)
    _walk_to_target(game, rom_bytes, game.symbols["gMapGroups"], game.symbols[town], lab_entry)
    game.wait(lambda: game.map_is(lab) and game.field_control() and no_fade(game), "professor's lab", 900)
    picture(shot, out, f"{label}-lab")
    walk_to(game, rom_bytes, lab, (x, y))
    game.gba.press(facing)
    professor = "Oak" if home == KANTO else "Elm"
    if f"HorizonM8_Text_{professor}Welcome" in game.symbols:
        game.gba.press(A)
        ceremony(game, shot, out, home, "professor")
        game.settle("professor points to the table")
        require(not game.flag(home, 227), "Professor committed a choice")
        walk_to(game, rom_bytes, lab, (BALLS[home][1][1], 5))
        game.face_for_step(UP)
        game.gba.press(A)
        game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "table selection", 900)
        game.gba.step(20)
        picture(shot, out, f"{label}-starter-selection")
        game.yes("confirm starter")
        game.settle("professor handoff", 4800)
        require(game.flag(home, 227), "Professor did not deliver the starter")
    else:
        game.starter_menu(home, 1, opened=lambda: picture(shot, out, f"{label}-starter-selection"))
    picture(shot, out, f"{label}-starter-received")

    # The bottommost warp is the front door on each lab's native layout.
    warps = grid_for(game, rom_bytes, lab)[7]
    lab_exit = max(warps, key=lambda point: (point[1], -abs(point[0] - x)))
    if home == JOHTO and "HorizonM8_Text_ElmReminder" in game.symbols:
        walk_to(game, rom_bytes, lab, (6, 10))
        game.gba.step(18, DOWN)
        capture_field_dialogue(game, shot, out, "elm-supply-reminder", "HorizonM8_Text_ElmReminder", key=0)
    walk_to(game, rom_bytes, lab, lab_exit, warp=True)
    if game.map_is(lab):
        game.gba.press(DOWN)
    game.wait(lambda: game.map_is(town) and game.field_control() and no_fade(game), "return from lab", 900)
    cross_into(game, rom_bytes, town, route)
    picture(shot, out, f"{label}-first-route")
    cross_into(game, rom_bytes, route, city)
    picture(shot, out, f"{label}-first-city")
    add(checks, f"{label} controller-driven walk through starter selection to first city")


def capture_pages(game, shot, out, name, label, *, key=0):
    base = game.symbols["gStringVar4"]
    prefix = game.gba.read(game.symbols[label], 16).split(b"\xfd", 1)[0].split(b"\xff", 1)[0]
    game.wait(lambda: game.task("Task_DrawFieldMessage") is not None
              and game.gba.read(base, len(prefix)) == prefix, name, 1800, key)
    text = game.gba.read(base, 1000).split(b"\xff", 1)[0]
    widths = assert_dialogue_width(game, text)
    stops = [i + 1 for i, char in enumerate(text) if char in (0xFA, 0xFB)]
    for page, offset in enumerate(stops, 1):
        def page_ready():
            printer = game.read("sFirstTextPrinter")
            return printer and game.gba.read32(game.gba.core, printer) == base + offset

        game.wait(page_ready, f"{name} page {page}", 900)
        game.gba.step(2)
        picture(shot, out, f"{name}-p{page}")
        game.gba.press(A)
    game.wait(lambda: game.task("Task_DrawFieldMessage") is None, f"{name} text to finish printing", 900)
    game.gba.step(3)  # Let the script install its next input handler.
    require(not game.field_control(), f"{name}: dialogue closed before capture")
    picture(shot, out, name)
    return widths


def capture_field_dialogue(game, shot, out, name, text, *, key=A):
    widths = capture_pages(game, shot, out, name, text, key=key)
    game.wait(game.field_control, f"{name} to close", 600, A)
    return widths


def inspect_pallet_bedroom(game, rom_bytes, shot, out, checks):
    room = ARRIVALS[KANTO]
    walk_to(game, rom_bytes, room, (1, 2))
    game.gba.press(UP)
    game.gba.press(A)
    game.wait(lambda: game.task("PlayerPCProcessMenuInput") is not None, "bedroom PC item menu", 900, A)
    game.gba.step(12)
    picture(shot, out, "kanto-bedroom-pc")
    game.gba.press(B)
    game.wait(game.field_control, "bedroom PC closes", 600)

    walk_to(game, rom_bytes, room, (6, 6))
    game.gba.press(UP)
    widths = capture_field_dialogue(game, shot, out, "kanto-bedroom-console", "HorizonM5_Text_PalletHomeConsole")
    add(checks, "Pallet bedroom PC and Super NES activate from their native fixtures", console_line_px=widths)

    # FireRed's signpost behavior opens the event when the player walks into it.
    walk_to(game, rom_bytes, room, (11, 3))
    widths = capture_field_dialogue(game, shot, out, "kanto-bedroom-wall-sign",
                                    "HorizonM5_Text_PalletHomeWallSign", key=UP)
    require(game.tile() == (11, 2), "The wall sign opened from an unexpected tile")
    add(checks, "Pallet bedroom wall sign at (11, 1) prints the full travel memo", line_px=widths)


def walk_opening(rom, ids, out, home):
    checks = []
    data = rom.read_bytes()
    with tempfile.TemporaryDirectory(prefix="opening-", dir=out) as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids, driver=OpeningGame)
        try:
            opening(game, shot, out, home, checks)
            verify_bedroom(game, data, shot, out, home, checks)
            label = REGIONS[home].lower()
            if home == KANTO:
                inspect_pallet_bedroom(game, data, shot, out, checks)
            lower = HOUSES[home]
            descend(game, data, home)
            picture(shot, out, f"{label}-1f")
            add(checks, f"{label} controller-driven bedroom stairs reach 1F")

            if home == KANTO:
                _, x, y, facing = GUEST_HOUSES[KANTO]
                walk_to(game, data, lower, (x, y))
                game.gba.press(facing)
                mom = "HorizonM8_Text_KantoMomOpening" if "HorizonM8_Text_KantoMomOpening" in ids else "HorizonM3_Text_Rest"
                widths = capture_field_dialogue(game, shot, out, "kanto-mom", mom)
                add(checks, "Pallet Mom greets the player at her native chair", line_px=widths)

            town, door = ("MAP_PALLET_TOWN", (4, 8)) if home == KANTO else ("MAP_JOHTO_NEW_BARK_TOWN", (9, 8))
            walk_to(game, data, lower, door, warp=True)
            if game.map_is(lower):
                game.gba.press(DOWN)
            game.wait(lambda: game.map_is(town) and game.field_control() and no_fade(game),
                      "walk out the front door", 900)
            picture(shot, out, f"{label}-town")
            if home == KANTO:
                add(checks, "FireRed interior doormat exits through the Horizon front door")
                game.walk_opening("U")
                require(game.map_is(lower), "Could not reenter the Horizon house from Pallet")
                game.walk_opening("UD")
                game.gba.press(DOWN)
                game.wait(lambda: game.map_is(town) and game.field_control() and no_fade(game),
                          "exit after reentering through the Pallet front door", 900)
            starter_and_city(game, data, shot, out, home, checks)
        finally:
            game.gba.close()
    return checks


def write_legacy_saves(rom, ids, directory):
    snapshots = {}
    data = rom.read_bytes()
    for case, room, old_position, _ in CASES:
        private = directory / f"{case}.gba"
        shutil.copyfile(rom, private)
        game, _shot = open_game(private, ids)
        try:
            game.new_game(KANTO)
            if room == KANTO_1F:
                game.walk_opening("UUURRRRURR")
            walk_to(game, data, room, old_position)
            require(game.map_is(room) and game.tile() == old_position,
                    f"{case}: v1.0.0 fixture expected {room} {old_position}, got {game.map_id:#x} {game.tile()}")
            saved = game.save_snapshot()
        finally:
            game.gba.close()
        battery = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        require(flash_hzsv(battery, saved["save_counter"]).hex() == saved["hzsv"], "Legacy flash differs from HZSV")
        snapshots[case] = battery, saved
    return os.getpid(), snapshots


def read_legacy_saves(rom, ids, out, directory, write_pid, snapshots):
    require(os.getpid() != write_pid, "Legacy Continue must use a separate emulator process")
    checks = []
    for case, room, old_position, new_position in CASES:
        private = directory / f"continue-{case}.gba"
        shutil.copyfile(rom, private)
        battery, saved = snapshots[case]
        private.with_suffix(".sav").write_bytes(battery)
        game, shot = open_game(private, ids)
        try:
            continued = Game.continue_game(game)
            game.wait(lambda: game.field_control() and no_fade(game), "visible cold Continue", 900)
            require(game.map_is(room) and game.tile() == new_position, f"{case}: unsafe Continue {game.tile()}")
            require(all(continued[key] == saved[key] for key in ("hzsv", "player_name", "save_counter")),
                    f"{case}: cold Continue changed the battery's identity or HZSV")
            if room == KANTO_1F:
                host = live_object(game, 1)
                require(host and struct.unpack_from("<hh", host, 0x10) == (15, 11),
                        f"{case}: Mom/Host did not reload at her native position")
            picture(shot, out, f"legacy-{case}")
            add(checks, f"v1.0.0 Pallet {case} cold Continue", old_position=old_position,
                new_position=new_position, write_pid=write_pid, read_pid=os.getpid())
        finally:
            game.gba.close()
    return checks


def enter(game, data, source, door, target, *, direction=None, encounters=False):
    walk_to(game, data, source, door, warp=True, encounters=encounters)
    if direction is not None and game.map_is(source):
        game.gba.press(direction)
    game.wait(lambda: game.map_is(target) and game.field_control() and no_fade(game), f"enter {target}", 900)
    game.gba.step(20)


def descend(game, data, home, *, legacy=False):
    if legacy and home == KANTO:
        game.walk_opening("UUURRRRURR")
    else:
        upstairs = ARRIVALS[home]
        walk_to(game, data, upstairs, (10, 2) if home == KANTO else (9, 2), warp=True)
        # Both 2F landings have a left-facing flight. Old builds can
        # already have changed maps when stepping onto the landing.
        if game.map_is(upstairs):
            game.gba.step(22, LEFT)
    game.wait(lambda: game.map_is(HOUSES[home]) and game.field_control() and no_fade(game),
              "reach the ground floor", 900)


def leave_house(game, data, home, *, legacy=False):
    door = (9, 8) if home == JOHTO else (6, 12) if legacy else (4, 8)
    if legacy and home == KANTO:
        door = max(grid_for(game, data, HOUSES[home])[7], key=lambda point: point[1])
    enter(game, data, HOUSES[home], door, TOWNS[home], direction=DOWN)


def object_tile(obj, *, previous=False):
    return tuple(value - 7 for value in struct.unpack_from("<hh", obj, 0x14 if previous else 0x10))


def object_gfx(obj):
    return struct.unpack_from("<H", obj, 4)[0]


def face_target(game, data, room, target, *, encounters=False):
    x, y = target
    grid = grid_for(game, data, room)
    last_error = None
    for spot, key in (((x, y + 1), UP), ((x, y - 1), DOWN), ((x - 1, y), RIGHT), ((x + 1, y), LEFT)):
        if bfs_grid_path(grid, game.tile(), spot, allow_goal_warp=False) is None:
            continue
        try:
            walk_to(game, data, room, spot, encounters=encounters)
            game.face_for_step(key)
            require(game.tile() == spot, f"Could not face {target} from {spot}")
            return
        except ValueError as error:
            if not game.map_is(room) or not game.field_control():
                raise
            last_error = error
    raise ValueError(f"{room}: no path to interact with {target}") from last_error


def face_resident(game, data, room, local_id, anchor):
    # Walk close enough to spawn the actor, then approach its current tile.
    if not live_object(game, local_id):
        face_target(game, data, room, anchor)
    for _ in range(6):
        actor = live_object(game, local_id)
        require(actor, f"Resident {local_id} missing from {room}")
        tile = object_tile(actor)
        face_target(game, data, room, tile)
        if object_tile(live_object(game, local_id)) == tile:
            return actor
    raise ValueError(f"{room}: could not approach resident {local_id}")


def assert_table(game, home, removed=()):
    actual = []
    for name, x, lid, _ in BALLS[home]:
        obj = live_object(game, lid)
        if obj:
            require(object_tile(obj) == (x, 4) and object_gfx(obj) == game.symbols["OBJ_EVENT_GFX_ITEM_BALL"],
                    f"{name}'s visible object is wrong")
            actual.append(name)
    expected = [name for name, *_ in BALLS[home] if name not in removed]
    require(actual == expected, f"{REGIONS[home]} table has {actual}, expected {expected}")
    return actual


def ceremony(game, shot, out, home, via, *, short=False, cancel=False):
    if "HorizonM8_Text_ShortIntro" in game.symbols:
        capture_pages(game, shot, out, f"{REGIONS[home].lower()}-short-prompt", "HorizonM8_Text_ShortIntro")
        game.wait(lambda: game.task("Task_HandleMultichoiceInput") is not None, "short introduction", 300)
        game.gba.step(20)
        picture(shot, out, f"{REGIONS[home].lower()}-intro-choice")
        if short:
            game.gba.press(UP, 10)
        game.gba.press(B if cancel else A)
        require(not game.flag(home, 227), "Intro prompt delivered a starter")
        if short:
            return
    professor = "Oak" if home == KANTO else "Elm"
    for part in ("Welcome", "Partners"):
        capture_pages(game, shot, out, f"{REGIONS[home].lower()}-{via}-{part.lower()}",
                      f"HorizonM8_Text_{professor}{part}")
        game.gba.press(A)
    require(not game.flag(home, 227), "The ceremony committed a choice before confirmation")


def inspect_starters(game, data, shot, out, home, chosen, *, short=False, cancel=False):
    label = REGIONS[home].lower()
    initial = assert_table(game, home)
    picture(shot, out, f"{label}-table-three-balls")
    # Every ball offers its own type and choice. Decline the other two first.
    order = [ball for ball in BALLS[home] if ball[0] != chosen]
    order += [ball for ball in BALLS[home] if ball[0] == chosen]
    for name, x, _, dex in order:
        walk_to(game, data, LABS[home], (x, 5))
        game.face_for_step(UP)
        game.gba.press(A)
        if name == order[0][0]:
            ceremony(game, shot, out, home, "ball", short=short, cancel=cancel)
        capture_pages(game, shot, out, f"{label}-inspect-{name.lower()}", f"HorizonM8_Text_{name}")
        if name == chosen:
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "ball confirmation menu", 600)
            game.gba.step(20)
            require(game.task("Task_PokemonPicWindow") is not None, "Missing starter preview")
            picture(shot, out, f"{label}-ball-preview")
        game.yes(f"choose {name}", accept=name == chosen)
        if name != chosen:
            game.settle(f"decline {name}")
            require(game.task("Task_PokemonPicWindow") is None, "Picture survived cancellation")
            require(assert_table(game, home) == initial and not game.flag(home, 227),
                    f"Declining {name} removed a ball or delivered a starter")
    return dex


def silver_scene(game, shot, out, chosen):
    ids = game.symbols
    index = next(i for i, ball in enumerate(BALLS[KANTO]) if ball[0] == chosen)
    stolen, x, _, _ = BALLS[KANTO][(index + 1) % 3]
    path = []
    def observe():
        silver = live_object(game, 8)
        if silver:
            tile = object_tile(silver)
            require(tile != game.tile() and tile != (6, 3) and not (8 <= tile[0] <= 10 and tile[1] == 4),
                    f"Silver crossed an occupied tile at {tile}")
            require(object_gfx(silver) == ids["OBJ_EVENT_GFX_HORIZON_SILVER"], "Wrong Silver overworld sprite")
            if not path or path[-1] != tile:
                path.append(tile)
        return silver

    game.gba.press(A)  # Dismiss Oak's handoff and watch Silver walk up.
    game.wait(lambda: observe() and path[-1] == (7, 7), "Silver entering the aisle", 900)
    game.gba.step(3)
    picture(shot, out, "kanto-silver-walking-in")
    game.wait(lambda: observe() and game.task("Task_DrawFieldMessage") is not None,
              "Silver reaches the counter-starter", 900)
    require(path[-1] == (x, 5) and live_object(game, 8)[24] & 15 == 2, "Silver did not face the ball")
    dialogue = game.gba.read(ids["gStringVar4"], 160)
    display_name = stolen
    if getattr(game, "lang", "en") == "de":
        species = json.loads((ROOT / "l10n/de/species.json").read_text(encoding="utf-8"))["entries"]
        display_name = species[f"species:SPECIES_{stolen.upper()}:speciesName"]["tr"]
    require(any(dialogue_bytes(name) in dialogue for name in (display_name, display_name.upper())),
            "Silver did not name his counter-starter")
    capture_pages(game, shot, out, "kanto-silver-theft-dialogue", "HorizonKanto_Text_OakSilver")
    game.gba.press(A)
    capture_pages(game, shot, out, "kanto-silver-challenge", "HorizonM8_Text_SilverChallenge")
    player_dir = RIGHT if game.tile()[0] < x else LEFT
    require(game.field_state()["facing"] == DIRECTIONS[player_dir]
            and observe()[24] & 15 == DIRECTIONS[LEFT if player_dir == RIGHT else RIGHT],
            "Silver and the player did not turn toward each other")
    game.gba.press(A)
    game.wait(lambda: observe() and path[-1] == (7, 8), "Silver leaving after the theft", 900)
    assert_table(game, KANTO, (chosen, stolen))
    picture(shot, out, "kanto-silver-walking-out")
    game.wait(lambda: not observe(), "Silver exits the lab", 900)
    require(path[-1] == (7, 12) and game.flag(KANTO, 208), "Silver's exit or saved theft is missing")
    capture_field_dialogue(game, shot, out, "kanto-oak-after-theft", "HorizonKanto_Text_OakAfterSilver", key=0)
    return stolen, path


def opening_town(game, data, shot, out, home, checks):
    if home == KANTO:
        face_resident(game, data, TOWNS[KANTO], 1, (8, 15))
        capture_field_dialogue(game, shot, out, "kanto-pallet-townfolk", "HorizonM8_Text_PalletGardener")
        face_target(game, data, TOWNS[KANTO], (16, 16))
        capture_field_dialogue(game, shot, out, "kanto-oak-lab-sign", "HorizonM8_Text_OakLabSign")
        add(checks, "Pallet townsperson and Oak's Lab sign render local dialogue")
        return

    town = TOWNS[JOHTO]
    actor = face_resident(game, data, town, 1, (9, 16))
    require(object_gfx(actor) == game.symbols["OBJ_EVENT_GFX_CAMPER"], "Wrong New Bark townsperson sprite")
    capture_field_dialogue(game, shot, out, "johto-new-bark-townfolk", "HorizonM2b_Text_NewBarkAdvice")
    for x, y, sign in NEW_BARK_SIGNS:
        face_target(game, data, town, (x, y))
        capture_field_dialogue(game, shot, out, f"johto-{sign.lower()}", f"HorizonM8_Text_{sign}")
    add(checks, "New Bark resident and four native signs render local dialogue")

    for location, door, anchor, gfx, message in (
        ("ELMS_HOUSE", (15, 21), (2, 5), "WOMAN_3", "ElmFamily"),
        ("NEIGHBORS_HOUSE", (4, 21), (8, 4), "OLD_MAN", "Neighbor"),
    ):
        room = f"MAP_JOHTO_NEW_BARK_TOWN_{location}"
        enter(game, data, town, door, room)
        actor = face_resident(game, data, room, 1, anchor)
        require(object_gfx(actor) == game.symbols[f"OBJ_EVENT_GFX_{gfx}"], f"{location} did not load its distinct sprite")
        capture_field_dialogue(game, shot, out, f"johto-{location.lower()}", f"HorizonM2b_Text_{message}")
        enter(game, data, room, (4, 8), town, direction=DOWN)
        add(checks, f"{location} resident has distinct art, dialogue and an open exit")


def check_elm_continue(private, ids, out):
    """Cold boot a save made before speaking to the aide and walk onto the trigger."""
    game, shot = open_game(private, ids, driver=OpeningGame)
    try:
        Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), "visible Elm lab Continue", 900)
        require(game.map_is(LABS[JOHTO]) and game.save_variable(0x400F) == 1, "Elm reminder not restored")
        game.walk_to((6, 10))
        game.gba.step(18, DOWN)
        capture_field_dialogue(game, shot, out, "elm-continue-reminder", "HorizonM8_Text_ElmReminder", key=0)
        require(game.save_variable(0x400F) == 0, "Elm reminder still blocks the door")
    finally:
        game.gba.close()


def walk_ceremony(rom, ids, out, home):
    checks = []
    data = rom.read_bytes()
    label = REGIONS[home].lower()
    with tempfile.TemporaryDirectory(prefix=f"ceremony-{label}-", dir=out) as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids, driver=OpeningGame)
        try:
            opening(game, shot, out, home, checks)
            verify_bedroom(game, data, shot, out, home, checks)
            descend(game, data, home)
            _, x, y, facing = GUEST_HOUSES[home]
            walk_to(game, data, HOUSES[home], (x, y))
            game.face_for_step(facing)
            capture_field_dialogue(game, shot, out, f"{label}-mom-before", f"HorizonM8_Text_{label.title()}MomOpening")
            leave_house(game, data, home)
            opening_town(game, data, shot, out, home, checks)
            enter(game, data, TOWNS[home], LAB_DOORS[home], LABS[home])
            # Settle the camera beside the table so all three balls fit in frame.
            walk_to(game, data, LABS[home], (9, 6))
            chosen = "Bulbasaur" if home == KANTO else "Totodile"
            dex = inspect_starters(game, data, shot, out, home, chosen)
            removed = [chosen]
            receipt = "HorizonM3_Text_OakReceived" if home == KANTO else "HorizonM2b_Text_ReceivedStarter"
            capture_pages(game, shot, out, f"{label}-starter-ball-taken", receipt)
            assert_table(game, home, removed)
            require(game.read("gPartiesCount", 8) == 1 and unpack_mon(game.party())[5] == dex and game.flag(home, 227),
                    "The confirmed ball did not give its species")
            add(checks, f"{label} inspected all three balls and the chosen one vanished immediately", species=chosen)
            if home == KANTO:
                game.gba.press(A)
                capture_pages(game, shot, out, "kanto-oak-handoff", "HorizonM8_Text_OakHomeHandoff")
                stolen, path = silver_scene(game, shot, out, chosen)
                require(game.item_count(ids["POCKET_POKE_BALLS"], ids["ITEM_POKE_BALL"]) == 5,
                        "Oak did not give five Poké Balls after Silver left")
                removed.append(stolen)
                add(checks, "Kanto Silver approaches, names and takes the counter-starter, then exits", stolen=stolen, path=path)
            else:
                game.gba.press(A)
                capture_field_dialogue(game, shot, out, "johto-elm-egg-errand", "HorizonM2b_Text_Errand", key=0)
            visible = assert_table(game, home, removed)
            _, x, _, _ = next(ball for ball in BALLS[home] if ball[0] == visible[0])
            walk_to(game, data, LABS[home], (x, 5))
            game.face_for_step(UP)
            professor = "Oak" if home == KANTO else "Elm"
            capture_field_dialogue(game, shot, out, f"{label}-remaining-ball", f"HorizonM8_Text_{professor}Remaining")
            add(checks, f"{label} remaining ball gives lab dialogue", visible=visible)
            if home == JOHTO:
                native_save(game)
                with tempfile.TemporaryDirectory(dir=out) as replay:
                    copy = Path(replay) / ROM_NAME
                    shutil.copyfile(private, copy)
                    shutil.copyfile(private.with_suffix(".sav"), copy.with_suffix(".sav"))
                    fresh_process(check_elm_continue, copy, ids, out)
                add(checks, "Elm's supply reminder survives Continue and clears after one step")
                face_target(game, data, LABS[home], (3, 10))
                supplies = ((ids["POCKET_POKE_BALLS"], ids["ITEM_POKE_BALL"], 5),
                            (ids["POCKET_ITEMS"], ids["ITEM_POTION"], 3))
                before = [game.item_count(pocket, item) for pocket, item, _ in supplies]
                game.gba.press(A)
                capture_pages(game, shot, out, "johto-aide-supplies", "HorizonM8_Text_AidePack")
                game.gba.press(A)
                capture_pages(game, shot, out, "johto-aide-shoes", "HorizonM8_Text_AideShoes", key=A)
                game.gba.press(A)
                capture_field_dialogue(game, shot, out, "johto-aide-directions", "HorizonM2b_Text_Aide", key=0)
                require(game.flag(JOHTO, 184) and game.flag(JOHTO, 185), "Aide did not deliver both supply gifts")
                require(all(game.item_count(pocket, item) == previous + count
                            for (pocket, item, count), previous in zip(supplies, before, strict=True)),
                        "Aide delivered the wrong number of supplies")
                add(checks, "Elm's aide hands off five Poké Balls and three Potions and gives directions")
            enter(game, data, LABS[home], (6, 12), TOWNS[home], direction=DOWN)
            enter(game, data, TOWNS[home], LAB_DOORS[home], LABS[home])
            walk_to(game, data, LABS[home], (9, 6))
            assert_table(game, home, removed)
            picture(shot, out, f"{label}-table-revisit")
            add(checks, f"{label} table remains correct after leaving and returning")
            enter(game, data, LABS[home], (6, 12), TOWNS[home], direction=DOWN)
            enter(game, data, TOWNS[home], HOUSE_DOORS[home], HOUSES[home])
            _, x, y, facing = GUEST_HOUSES[home]
            walk_to(game, data, HOUSES[home], (x, y))
            game.face_for_step(facing)
            game.write(ids["gParties"] + 86, b"\x01\x00")
            if home == KANTO:
                capture_pages(game, shot, out, "mom-shoes", "HorizonM8_Text_Shoes", key=A)
                game.gba.press(A)
            capture_field_dialogue(game, shot, out, f"{label}-mom-after", f"HorizonM8_Text_{label.title()}MomRest")
            require(struct.unpack_from("<H", game.party(), 86)[0] > 1, "Mom did not heal the starter")
            add(checks, f"{label} Mom has distinct pre-starter and healing dialogue")
            leave_house(game, data, home)
            route, city = (("MAP_ROUTE1", "MAP_VIRIDIAN_CITY") if home == KANTO
                           else ("MAP_JOHTO_ROUTE29", "MAP_JOHTO_CHERRYGROVE_CITY"))
            cross_into(game, data, TOWNS[home], route)
            picture(shot, out, f"{label}-first-route")
            cross_into(game, data, route, city)
            picture(shot, out, f"{label}-first-city")
            if home == JOHTO:
                face_target(game, data, city, (57, 8))
                capture_field_dialogue(game, shot, out, "cherrygrove-shoes", "HorizonM8_Text_Shoes")
            add(checks, f"{label} reached the first route and city with controller input")
        finally:
            game.gba.close()
    return checks


def prepare_guest(game, data, home):
    game.new_game(home)
    descend(game, data, home)
    leave_house(game, data, home)
    enter(game, data, TOWNS[home], LAB_DOORS[home], LABS[home])
    walk_to(game, data, LABS[home], (6, 4))
    game.face_for_step(UP)
    game.starter_menu(home, 1)
    walk_to(game, data, LABS[home], (6, 4))
    game.qualify(home)
    if home == JOHTO:
        game.qualify_johto_checkpoint()
    game.face_for_step(UP)
    game.grant_pass(home)


def sail_to_guest(game, home, guest):
    # This checkpoint represents the intervening journey to the home harbor.
    # The crossing and guest map entry use the production ferry.
    game.at(game.piers[home])
    game.sail(home, guest, first=True)


def full_pc_retry(game, data, shot, out):
    # Keep a reversible copy of the visiting team while testing native
    # party/PC exhaustion at the real starter-ball interaction.
    ids = game.symbols
    party, storage = ids["gParties"], game.read("gPokemonStoragePtr") + 4
    old_party = game.gba.read(party, 600)
    old_pc = game.gba.read(storage, 80 * 420)
    count = game.read("gPartiesCount", 8)
    mon = game.party()
    game.write(party, mon * 6)
    game.write(ids["gPartiesCount"], b"\x06")
    game.write(storage, mon[:80] * 420)
    try:
        walk_to(game, data, LABS[KANTO], (8, 5))
        game.face_for_step(UP)
        game.gba.press(A)
        game.yes("starter selection with full party and PC", advance=True)
        capture_field_dialogue(game, shot, out, "kanto-guest-full-pc", "HorizonM3_Text_NoStarterSpace")
        assert_table(game, KANTO)
        require(not game.flag(KANTO, 227) and not game.flag(KANTO, 208), "Full PC committed a starter or theft")
    finally:
        game.write(party, old_party)
        game.write(ids["gPartiesCount"], bytes([count]))
        game.write(storage, old_pc)


def verify_guest_titles(game, shot, out, guest, checks, hospitality=None):
    """Seed each career title and check the same live host still offers local help."""
    record_address = game.blocks()[0] + HZSV_OFFSET
    saved = game.record()
    label = REGIONS[guest].lower()
    try:
        for tier, world, title in (("champion", False, "Champion"), ("world-champion", True, "WorldChampion")):
            game.set_qualifications(7 if world else 1)
            game.campaign_flag(HOENN, 200, world)
            game.campaign_flag(HOENN, 208, world)
            game.gba.press(A)
            capture_pages(game, shot, out, f"{label}-guest-host-{tier}", f"HorizonM5_Text_Guest{title}")
            game.gba.press(A)
            if hospitality is not None:
                game.wait(lambda: game.message_is(hospitality), f"{label} keeps its local hospitality", 900)
            game.yes(f"decline {label} return as {tier}", accept=False, advance=True)
            game.settle(f"{label} host goodbye as {tier}")
            add(checks, f"{REGIONS[guest]} guest host recognizes {tier.replace('-', ' ')} and offers a return trip")
    finally:
        game.write(record_address, saved)


def visit_indigo_guest(game, data, shot, out, guest, checks):
    label = REGIONS[guest].lower()
    descend(game, data, guest)
    room, x, y, facing = GUEST_HOUSES[guest]
    walk_to(game, data, room, (x, y))
    game.face_for_step(facing)
    game.gba.press(A)
    greeting = "HorizonM8_Text_KantoGuest" if guest == KANTO else "HorizonM8_Text_JohtoGuest"
    capture_pages(game, shot, out, f"{label}-guest-host", greeting)
    game.gba.press(A)
    capture_pages(game, shot, out, f"{label}-guest-return-offer", "HorizonM3_Text_ReturnOffer")
    game.yes("decline early guest return", accept=False)
    game.settle("guest host goodbye")
    verify_guest_titles(game, shot, out, guest, checks, greeting)
    leave_house(game, data, guest)
    enter(game, data, TOWNS[guest], LAB_DOORS[guest], LABS[guest])
    walk_to(game, data, LABS[guest], (9, 6))
    assert_table(game, guest)
    if guest == KANTO:
        full_pc_retry(game, data, shot, out)
        add(checks, "Full party and PC leave all three Oak balls available for retry")
    walk_to(game, data, LABS[guest], (6, 4))
    game.face_for_step(UP)
    game.starter_menu(guest, 1, opened=lambda: picture(shot, out, f"{label}-guest-ball-preview"))
    assert_table(game, guest, (BALLS[guest][1][0],))
    theft_bit = 208 if guest == KANTO else JOHTO_THEFT
    require(not game.flag(guest, theft_bit) and (guest != KANTO or not live_object(game, 8)),
            "The guest lab replayed the theft")
    picture(shot, out, f"{label}-guest-table-after")
    add(checks, f"{label} guest table gives a local starter and leaves both other balls in place")
    if guest == KANTO:
        enter(game, data, LABS[guest], (6, 12), TOWNS[guest], direction=DOWN)
        enter(game, data, TOWNS[guest], HOUSE_DOORS[guest], room)
        walk_to(game, data, room, (x, y))
        game.face_for_step(facing)
        _discover_port(game, KANTO)
        game.gba.press(A)
        capture_field_dialogue(game, shot, out, "kanto-guest-harbor-directions", "HorizonM8_Text_KantoHarbor")
        add(checks, "Pallet guest host switches from early return to Vermilion Harbor directions")


def visit_sinnoh_opening(game, data, shot, out, checks):
    room = ARRIVALS[SINNOH]
    walk_to(game, data, room, (4, 2))
    game.face_for_step(UP)
    require(game.guest_barry_tile() is None, "Barry was in the bedroom before the TV report")
    game.gba.press(A)
    capture_pages(game, shot, out, "sinnoh-jubilife-tv", "HorizonM3_Text_Report")

    aisle = [(7, 1), (7, 2), (6, 2), (5, 2)]
    path = []

    def observe_barry():
        barry = live_object(game, 1)
        if barry is None:
            return False
        tile = object_tile(barry)
        if not path and tile == aisle[1]:
            # The first movement can update currentCoords on the spawn frame.
            path.append(object_tile(barry, previous=True))
        if not path or path[-1] != tile:
            require(tile in aisle, f"Barry left the stairs or the open aisle at {tile}")
            follower = live_object(game, FOLLOWER)
            require(follower is None or follower[1] & 0x20 or object_tile(follower) != tile,
                    f"Barry stepped onto the visible follower at {tile}")
            path.append(tile)
        return True

    game.gba.press(A)
    game.wait(lambda: observe_barry() and path[-1] == (6, 2), "Barry enters from the stairs", 900)
    game.gba.step(3)
    picture(shot, out, "sinnoh-barry-enters")
    game.wait(lambda: observe_barry() and game.task("Task_DrawFieldMessage") is not None,
              "Barry faces the TV viewer", 900)
    player = game.field_state()
    require(path == aisle and player["position"] == (4, 2) and player["facing"] == DIRECTIONS[RIGHT]
            and live_object(game, 1)[24] & 15 == DIRECTIONS[LEFT],
            f"Barry and the TV viewer did not face each other after the entrance: {path}, {player}")
    capture_pages(game, shot, out, "sinnoh-barry-guest-visit", "HorizonM3_Text_BarryVisit")
    game.gba.press(A)
    game.wait(lambda: not observe_barry(), "Barry returns to the stairs and leaves", 900)
    require(path == aisle + aisle[-2::-1], f"Barry did not retrace the aisle to the stairs: {path}")
    game.settle("Barry's guest-room visit ends")
    require(game.flag(SINNOH, 234) and game.guest_barry_tile() is None, "Barry's guest-room visit did not end")

    lower, x, y, facing = GUEST_HOUSES[SINNOH]
    enter(game, data, room, (7, 1), lower)
    walk_to(game, data, lower, (x, y))
    game.face_for_step(facing)
    game.gba.press(A)
    capture_pages(game, shot, out, "sinnoh-twinleaf-host", "HorizonM8_Text_TwinleafHost")
    game.gba.press(A)
    game.yes("decline Twinleaf return", accept=False, advance=True)
    game.settle("depart Twinleaf host")
    verify_guest_titles(game, shot, out, SINNOH, checks, "HorizonM8_Text_TwinleafHost")
    enter(game, data, lower, (2, 8), TWINLEAF, direction=DOWN)
    picture(shot, out, "sinnoh-twinleaf")
    add(checks, "Ferry arrival, Jubilife TV, Barry's stair-to-aisle visit and Twinleaf guest hospitality", barry_path=path)

    train(game)  # Keep a fast lead for fleeing grass encounters and the opening duel.
    cross_into(game, data, TWINLEAF, ROUTE_201)
    picture(shot, out, "sinnoh-route-201-outbound")
    cross_into(game, data, ROUTE_201, VERITY_LAKEFRONT)
    picture(shot, out, "sinnoh-verity-lakefront")
    enter(game, data, VERITY_LAKEFRONT, (3, 4), LAKE_VERITY, direction=UP, encounters=True)
    walk_to(game, data, LAKE_VERITY, (38, 37), encounters=True)
    game.face_for_step(UP)
    game.choose(2, "Lake Verity starter menu", opened=lambda: picture(shot, out, "sinnoh-lake-verity-briefcase"))
    game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "Lake Verity confirmation", 900)
    game.gba.step(20)
    picture(shot, out, "sinnoh-starter-preview")
    game.yes("confirm Piplup")
    capture_pages(game, shot, out, "sinnoh-lake-starter-handoff", "HorizonM3_Text_LakeReceived")
    require(game.flag(SINNOH, 227) and not game.flag(SINNOH, 235), "Invalid briefcase handoff state")
    game.gba.press(A)
    capture_pages(game, shot, out, "sinnoh-barry-duel", "HorizonM3_Text_BarryChallenge")
    game.wait(lambda: game.callback("CB2_InitBattle"), "Barry's opening duel", 1800, A)
    game.wait(game.field_control, "Barry duel finishes", 7000, A)
    require(game.flag(SINNOH, 235), "Barry's duel did not finish")
    enter(game, data, LAKE_VERITY, (39, 43), VERITY_LAKEFRONT, direction=DOWN, encounters=True)
    cross_into(game, data, VERITY_LAKEFRONT, ROUTE_201)
    picture(shot, out, "sinnoh-route-201-return")
    cross_into(game, data, ROUTE_201, SANDGEM)
    picture(shot, out, "sinnoh-sandgem")
    lab, x, y, facing = ROWAN_LAB
    enter(game, data, SANDGEM, (9, 8), lab, direction=UP)
    walk_to(game, data, lab, (x, y))
    game.face_for_step(facing)
    capture_field_dialogue(game, shot, out, "sinnoh-rowan-debrief", "HorizonM3_Text_RowanDone")
    require(game.flag(SINNOH, 228), "Rowan did not finish the Sinnoh prologue")
    add(checks, "Controller walk from Twinleaf through Lake Verity, Barry duel and Sandgem to Rowan's debrief")


def visit_hoenn_opening(game, data, shot, out, checks):
    game.gba.step(75, RIGHT)
    capture_pages(game, shot, out, "hoenn-truck-arrival", "HorizonM3_Text_HoennWelcome")
    house = "MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F"
    game.wait(lambda: game.map_is(house) and game.field_control(), "host escorts guest inside", 1800, A)
    game.gba.step(45)
    face_target(game, data, house, (2, 6))
    game.gba.press(A)
    capture_pages(game, shot, out, "hoenn-littleroot-host", "HorizonM8_Text_HoennHost")
    game.gba.press(A)
    game.yes("decline Littleroot return", accept=False, advance=True)
    game.settle("Littleroot host goodbye")
    enter(game, data, house, (9, 8), LITTLEROOT, direction=DOWN)
    picture(shot, out, "hoenn-littleroot")
    game.walk_opening("RRRUUUUUUURRR")
    game.gba.step(16, UP)
    game.gba.step(45)
    game.wait(game.field_control, "Littleroot twin reports Birch is in trouble", 1200, A)
    game.walk_opening("U")
    game.gba.step(45, UP)
    game.wait(game.field_control, "Birch rescue call", 2400, A)
    require(game.map_is(ROUTE_101), "Route 101 connection did not open")
    picture(shot, out, "hoenn-route-101")
    walk_to(game, data, ROUTE_101, (7, 15), encounters=True)
    game.face_for_step(UP)
    picture(shot, out, "hoenn-birch-bag")
    game.gba.press(A)
    game.wait(lambda: game.task("Task_HandleStarterChooseInput") is not None, "Birch's native starter choice", 1800, A)
    game.gba.step(40)
    picture(shot, out, "hoenn-birch-starter-choice")
    game.gba.press(A)
    capture_pages(game, shot, out, "hoenn-birch-return", "Route101_Text_YouSavedMe", key=A)
    require(game.map_is(ROUTE_101), "Birch skipped the rescue transition")
    game.gba.press(A)
    capture_pages(game, shot, out, "hoenn-birch-lab-handoff",
                  "LittlerootTown_ProfessorBirchsLab_Text_LikeYouToHavePokemon", key=A)
    game.yes("skip Hoenn starter nickname", accept=False, advance=True)
    capture_pages(game, shot, out, "hoenn-birch-survey", "HorizonM8_Text_BirchMay", key=A)
    def survey_done():
        require(game.task("Task_HandleYesNoInput") is None, "Birch still forces a survey choice")
        return game.flag(HOENN, 228) and game.field_control()

    game.wait(survey_done, "Birch completes the prologue", 3600, A)
    require(game.flag(HOENN, 227) and game.flag(HOENN, 234), "Birch's starter or rescue receipt is missing")
    require(game.map_is(BIRCH_LAB[0]), "Birch's rescue did not bring the player to his lab")
    add(checks, "Controller walk from the Littleroot truck to Route 101 rescue and Birch's native lab handoff")

    enter(game, data, BIRCH_LAB[0], (7, 12), LITTLEROOT, direction=DOWN)
    enter(game, data, LITTLEROOT, (5, 8), house, direction=UP)
    face_target(game, data, house, (2, 6))
    game.gba.press(A)
    greeting = "HorizonM8_Text_HoennHostAfterRescue"
    capture_pages(game, shot, out, "hoenn-littleroot-host-post-rescue", greeting)
    game.gba.press(A)
    game.yes("decline Littleroot return after the rescue", accept=False, advance=True)
    game.settle("post-rescue Littleroot host goodbye")
    add(checks, "Controller walk back to Littleroot host gives Route 103 survey advice after the starter handoff")
    verify_guest_titles(game, shot, out, HOENN, checks, greeting)


def walk_guests(rom, ids, out):
    checks = []
    data = rom.read_bytes()
    for home in (KANTO, JOHTO):
        guest = JOHTO if home == KANTO else KANTO
        with tempfile.TemporaryDirectory(prefix="guest-", dir=out) as directory:
            private = Path(directory) / ROM_NAME
            shutil.copyfile(rom, private)
            game, shot = open_game(private, ids, driver=OpeningGame)
            try:
                prepare_guest(game, data, home)
                sail_to_guest(game, home, guest)
                visit_indigo_guest(game, data, shot, out, guest, checks)
                if home == KANTO:
                    sail_to_guest(game, home, SINNOH)
                    visit_sinnoh_opening(game, data, shot, out, checks)
                    sail_to_guest(game, home, HOENN)
                    visit_hoenn_opening(game, data, shot, out, checks)
            finally:
                game.gba.close()
    return checks


def write_legacy_table_saves(rom, ids, directory):
    snapshots = {}
    data = rom.read_bytes()
    for home, johto_duel in ((KANTO, False), (JOHTO, False), (JOHTO, True)):
        private = directory / f"{REGIONS[home]}-lab-{johto_duel}.gba"
        shutil.copyfile(rom, private)
        game, _ = open_game(private, ids)
        try:
            game.new_game(home)
            descend(game, data, home, legacy=True)
            leave_house(game, data, home, legacy=True)
            enter(game, data, TOWNS[home], LAB_DOORS[home], LABS[home])
            walk_to(game, data, LABS[home], (6, 4))
            game.face_for_step(UP)
            game.starter_menu(home, 1)
            require(game.flag(home, 227) and (home != KANTO or game.flag(KANTO, 208)),
                    "v1.0.0 did not record its starter or Kanto theft")
            if johto_duel:
                # The older version used its Cherrygrove trainer result as
                # the durable evidence of Elm's missing starter.
                game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], SILVER))
            saved = game.save_snapshot()
        finally:
            game.gba.close()
        battery = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        require(flash_hzsv(battery, saved["save_counter"]).hex() == saved["hzsv"], "Legacy flash differs from HZSV")
        snapshots[home, johto_duel] = battery, saved
    return os.getpid(), snapshots


def read_legacy_table_saves(rom, ids, out, directory, write_pid, snapshots):
    require(os.getpid() != write_pid, "Legacy lab Continue must use a separate emulator process")
    checks = []
    for (home, johto_duel), (battery, saved) in snapshots.items():
        label = REGIONS[home].lower()
        suffix = "-after-duel" if johto_duel else ""
        private = directory / f"continue-{label}{suffix}.gba"
        shutil.copyfile(rom, private)
        private.with_suffix(".sav").write_bytes(battery)
        game, shot = open_game(private, ids)
        try:
            continued = Game.continue_game(game)
            game.wait(lambda: game.field_control() and no_fade(game), "visible cold Continue inside lab", 900)
            require(game.map_is(LABS[home])
                    and all(continued[key] == saved[key] for key in ("position", "hzsv", "player_name", "save_counter")),
                    f"Cold Continue changed the {label} lab save")
            removed = ("Charmander", "Squirtle") if home == KANTO else ("Cyndaquil",)
            if johto_duel:
                removed += ("Totodile",)
            visible = assert_table(game, home, removed)
            picture(shot, out, f"legacy-{label}-table{suffix}")
            if home == JOHTO and not johto_duel:
                # Exercise the recorded-theft branch on a new lab transition.
                game.campaign_flag(JOHTO, JOHTO_THEFT, True)
                data = rom.read_bytes()
                enter(game, data, LABS[home], (6, 12), TOWNS[home], direction=DOWN)
                enter(game, data, TOWNS[home], LAB_DOORS[home], LABS[home])
                walk_to(game, data, LABS[home], (9, 6))
                assert_table(game, home, ("Cyndaquil", "Totodile"))
                picture(shot, out, "johto-table-recorded-theft")
                add(checks, "Elm's table also hides the counter-starter once Johto theft is recorded")
            add(checks, f"v1.0.0 {label} lab cold Continue{suffix.replace('-', ' ')} keeps the saved table and HZSV",
                visible=visible, write_pid=write_pid, read_pid=os.getpid())
        finally:
            game.gba.close()
    return checks


def audit_opening_text(rom, ids):
    data = rom.read_bytes()
    widths_offset = ids["gFontNormalLatinGlyphWidths"] - 0x08000000
    widths = data[widths_offset:widths_offset + 256]
    maximum = 0
    for label in sorted(M82_TEXT):
        offset = ids[label] - 0x08000000
        text, eos, _ = data[offset:offset + 1024].partition(b"\xff")
        require(text and eos, f"Missing or unterminated text at {label}")
        text = text.replace(b"\xfd\x01", dialogue_bytes("MMMMMMM"))
        species = ("BULBASAUR", "CHARMANDER", "SQUIRTLE", "CHIKORITA", "CYNDAQUIL", "TOTODILE",
                   "TREECKO", "TORCHIC", "MUDKIP")
        longest = max(map(dialogue_bytes, species), key=lambda word: sum(widths[c] for c in word))
        for control in (2, 3, 4):
            text = text.replace(bytes([0xFD, control]), longest)
        lines = text.replace(b"\xfb", b"\xfe").replace(b"\xfa", b"\xfe").split(b"\xfe")
        pixels = max(sum(widths[char] for char in line) for line in lines)
        require(b"\xfd" not in text and pixels <= 208, f"{label} has an unresolved placeholder or a {pixels}px line")
        maximum = max(maximum, pixels)
    return maximum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--m81", action="store_true", help="run only M8.1")
    suite.add_argument("--m82", action="store_true", help="run only M8.2 (default: both suites)")
    parser.add_argument("--bundle", type=Path, help="published M5 bundle (default: latest local build)")
    parser.add_argument("--legacy-bundle", type=Path, required=True, help="published v1.0.0 M5 bundle")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    out = (args.out or (OUT if args.m81 else OUT_M82)).resolve()
    bundle = args.bundle
    if bundle is None:
        artifacts = ROOT / ".local/artifacts/gba"
        bundle = artifacts / json.loads((artifacts / "latest.json").read_text())["path"]
    rom, receipt = release(bundle, "m5")
    OpeningGame.lang = receipt.get("lang", "en")
    legacy, old_receipt = release(args.legacy_bundle, "m5")
    require(old_receipt["sha256"][ROM_NAME] == LEGACY_SHA, "Expected the published v1.0.0 SHA-256")
    elf = rom.with_suffix(".elf").read_bytes()
    ids = symbols(rom) | elf_symbols(elf, SYMBOLS)
    if not args.m81 or b"HorizonM8_Text_ElmReminder" in elf:
        ids |= elf_symbols(elf, EXTRA | M82_SYMBOLS)
    else:
        try:
            ids |= elf_symbols(elf, {"HorizonM8_Text_KantoMomOpening"})
        except ValueError as error:
            if str(error) != "Missing symbols: HorizonM8_Text_KantoMomOpening":
                raise
    if b"HorizonM8_Text_ShortIntro" in elf:
        ids |= elf_symbols(elf, {"HorizonM8_Text_ShortIntro"})
    legacy_ids = symbols(legacy)
    if not args.m81:
        legacy_ids |= elf_symbols(legacy.with_suffix(".elf").read_bytes(), {"SCR_OP_SETTRAINERFLAG"})

    def run(name, walk, write, read):
        destination = out if args.m81 or args.m82 else out / name
        destination.mkdir(parents=True, exist_ok=True)
        checks = []
        try:
            if name == "m82":
                add(checks, "All linked opening dialogue fits the native font",
                    lines_max_px=audit_opening_text(rom, ids), strings=len(M82_TEXT))
            for home in (KANTO, JOHTO):
                checks.extend(walk(rom, ids, destination, home))
            if name == "m82":
                checks.extend(walk_guests(rom, ids, destination))
            with tempfile.TemporaryDirectory(prefix="legacy-", dir=destination) as directory:
                directory = Path(directory)
                pid, saved = fresh_process(write, legacy, legacy_ids, directory)
                checks.extend(fresh_process(read, rom, ids, destination, directory, pid, saved))
        finally:
            (destination / f"{name}-verification.json").write_text(json.dumps(
                dict(rom_sha256=receipt["sha256"][ROM_NAME], checks=checks,
                     screenshots=[path.name for path in sorted(destination.glob("*.png"))]), indent=2) + "\n")
        print(f"{len(checks)} {name.upper()} checks passed", flush=True)

    if not args.m82:
        run("m81", walk_opening, write_legacy_saves, read_legacy_saves)
    if not args.m81:
        run("m82", walk_ceremony, write_legacy_table_saves, read_legacy_table_saves)


if __name__ == "__main__":
    main()
