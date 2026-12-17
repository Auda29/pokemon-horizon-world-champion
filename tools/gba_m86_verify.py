#!/usr/bin/env python3
"""Verify M5 cohesion, controller-only first hours and v1.0.0 FLASH upgrades."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import traceback
from unittest.mock import patch

from ds_to_gba import world_championship_m5 as stadium
import gba_m56_playtest as playtest
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, B, DOWN, HOENN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m5_verify import (
    CONTENDERS, FOLLOWER, LOBBY, MENU_POKENAV, OBJECT_TEMPLATES_OFFSET, OBJECT_TEMPLATE_SIZE, ROM_NAME,
    WorldGame, add, dialogue_bytes, dialogue_lines, live_object, open_game, release, require, services, linked_world_totals,
    linked_roster_totals,
)
from gba_m56_playtest import _elf_symbols, parse_all_elf_map_symbols
from gba_m83_verify import GLYPHS, ROM_START, unpack
from gba_m84_verify import set_flags
from gba_m85_verify import LinkedMaps, palette_count
from gba_m8_verify import (
    GUEST_HOUSES, HOUSES, LABS, LAB_DOORS, LEGACY_SHA, TOWNS,
    OpeningGame, capture_field_dialogue, capture_pages, cross_into, descend,
    face_target, grid_for, inspect_starters, leave_house, no_fade, object_tile, opening, picture,
    prepare_guest, sail_to_guest, show_title, silver_scene, verify_bedroom, visit_hoenn_opening,
    visit_sinnoh_opening, walk_to as opening_walk_to,
)
from gba_save_restart_test import FLASH_BYTES, Game, flash_hzsv

OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_6"
RETIRED_TEXT = (
    "Welcome to KANTO!", "Welcome to JOHTO!", "Welcome to SINNOH!",
    "KANTO services are open.", "JOHTO services are open.",
)
RETIRED_SCRIPTS = ("HorizonKanto_Neutral", "HorizonSinnoh_Neutral")
HOENN_FAMILY_LEAK = re.compile(
    r"\b(?:(?:your|own) (?:father|dad|old man)|dad of yours|our new home|"
    r"come home to rest|your mom|your move was today|moved in next door|moving in next door)\b"
    r"|\b(?:dad|mom):|\b(?:you(?: are|'re)|as) (?:my|our) (?:son|daughter)\b",
    re.IGNORECASE,
)
NATIVE_HOENN_TEXT = re.compile(
    r"^(?:LittlerootTown|PlayersHouse|RivalsHouse|PetalburgCity|MauvilleCity|SlateportCity|"
    r"EverGrandeCity|LilycoveCity_PokemonTrainerFanClub|Route104|Route119|LavaridgeTown|"
    r"Route110_TrickHousePuzzle5|MatchCall)_\w*Text_"
)
NORMAN_TEXT = "PetalburgCity_Gym_Text_NormanYoureHereWithYourPokemon"
NORMAN_GYM = "MAP_PETALBURG_CITY_GYM"
HOENN_HOUSE = "MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F"
FLAG_ENABLE_MOM_MATCH_CALL = 0xD8
FLAG_ADDED_MATCH_CALL_TO_POKENAV = 0x130
FLAG_SYS_POKENAV_GET = 0x862
CHERRY = "MAP_JOHTO_CHERRYGROVE_CITY"
ROUTE30 = "MAP_JOHTO_ROUTE30"
ROUTE31 = "MAP_JOHTO_ROUTE31"
MB_ROCK_STAIRS = 0x4F
VIOLET = "MAP_JOHTO_VIOLET_CITY"
TOWER = "MAP_JOHTO_SPROUT_TOWER_"
VIRIDIAN = "MAP_VIRIDIAN_CITY"
PEWTER = "MAP_PEWTER_CITY"
FOREST = "MAP_VIRIDIAN_FOREST"


def linked_ids(elf):
    # Local script labels are needed too. Retain the first copy of duplicated
    # local C functions and collect the player battle handlers independently.
    ids = {}
    action_handlers = set()
    for name, address, _, section in _elf_symbols(elf):
        if name == "HandleInputChooseAction" and section:
            action_handlers.add(address & ~1)
        if section:
            name = name.split(".lto_priv.", 1)[0]
            if name.startswith(("Task_", "CB1_", "CB2_", "SpriteCallbackDummy")):
                address &= ~1
            ids.setdefault(name, address)
    ids["battle_action_handlers"] = action_handlers
    return ids


def script_text(rom, address):
    start = address - ROM_START
    require(0 <= start < len(rom), f"Invalid linked text address {address:#x}")
    value, end, _ = rom[start:start + 1024].partition(b"\xff")
    require(end and value, f"No terminated dialogue at {address:#x}")
    return value


def audit_placeholders(rom, elf, addresses, checks, world=None):
    for text in RETIRED_TEXT:
        require(dialogue_bytes(text) not in rom and text.encode() not in rom, f"ROM retains {text!r}")
    for label in RETIRED_SCRIPTS:
        require(label.encode() not in elf and label.encode() not in rom, f"ELF/ROM retains {label}")

    group_table = addresses["gMapGroups"]
    groups = sorted(address for name, address in addresses.items() if name.startswith("gMapGroup_"))
    actual = [unpack(rom, "<I", group_table + 4 * i)[0] for i in range(len(groups))]
    require(actual == groups and len(set(groups)) == len(groups), "Linked map group table is incomplete")
    parsed = defaultdict(set)
    for packed in parse_all_elf_map_symbols(elf).values():
        group, number = divmod(packed, 256)
        if group < len(groups):
            parsed[group].add(number)
    headers = set()
    scripts = warp_records = 0
    for group, (start, end) in enumerate(zip(groups, groups[1:] + [group_table], strict=True)):
        numbers = range((end - start) // 4)
        require(not (end - start) % 4 and set(numbers) == parsed[group],
                f"Group {group:#x}: linked header count disagrees with ELF IDs")
        for number in numbers:
            header, = unpack(rom, "<I", start + number * 4)
            if not header:  # Reserved, unlinked entry.
                continue
            require(header not in headers, f"Duplicate linked map header {header:#x}")
            headers.add(header)
            events, map_scripts = unpack(rom, "<II", header + 4)
            no, nw, nc, nb, op, wp, cp, bp = unpack(rom, "<BBBBIIII", events)
            warp_records += nw
            require(not nw or ROM_START <= wp <= ROM_START + len(rom) - nw*8,
                    f"Map {group:#x}/{number:#x}: invalid warp table {wp:#x}")
            pointers = [unpack(rom, "<I", op + i * 24 + 16)[0] for i in range(no)]
            pointers += [unpack(rom, "<I", cp + i * 16 + 12)[0] for i in range(nc)]
            pointers += [unpack(rom, "<I", bp + i * 12 + 8)[0] for i in range(nb)
                         if unpack(rom, "<B", bp + i * 12 + 5)[0] < 5]
            if map_scripts:
                pointers.append(map_scripts)
            for ptr in pointers:
                require(ptr == 0 or ROM_START <= ptr < ROM_START + len(rom),
                        f"Map {group:#x}/{number:#x}: invalid script pointer {ptr:#x}")
            scripts += sum(bool(ptr) for ptr in pointers)
    expected_maps, expected_warps = linked_world_totals(world or {})
    require((expected_maps, expected_warps) == linked_roster_totals(parse_all_elf_map_symbols(elf), elf),
            "Receipt totals disagree with linked regional map groups")
    require(len(headers) == expected_maps and warp_records == expected_warps,
            f"Expected {expected_maps:,} linked maps and {expected_warps:,} warp records, "
            f"counted {len(headers)} and {warp_records}")
    add(checks, f"All {expected_maps:,} linked maps and whole ROM are free of retired placeholder text and bindings",
        maps=len(headers), warp_records=warp_records, script_bindings=scripts, retired_text_hits=0, retired_script_hits=0)


def flatten_text(data):
    data = re.sub(rb"\xfd.", b" ", data, flags=re.DOTALL)
    decoded = " ".join("".join(GLYPHS.get(glyph, " ") for glyph in row) for row in dialogue_lines(data))
    return " ".join(decoded.split())


def text_width(rom, widths, ids, label):
    raw = script_text(rom, ids[label])
    name_glyph = max(range(0xBB, 0xEF), key=widths.__getitem__)
    substitutes = {
        1: bytes([name_glyph]) * 7,
        2: dialogue_bytes("missing"),
        3: dialogue_bytes("missing"),
        4: dialogue_bytes("missing"),
        5: dialogue_bytes("KUN"),  # Longest native name suffix.
    }
    if label.endswith(("BoardText", "ChampionBoardText")):
        substitutes[4] = max(map(dialogue_bytes, stadium.ENVOY_GREETINGS),
                             key=lambda text: sum(widths[glyph] for glyph in text))
    elif label in ("HorizonWorld_QualificationNumbersText", "HorizonWorld_DefenseText",
                   "HorizonWorld_PlazaChampionInscription"):
        substitutes[2] = bytes([0xA9]) * (2 if label.endswith("NumbersText") else 5)
        substitutes[3] = bytes([0xA9]) * 2
    elif label == "LittlerootTown_ProfessorBirchsLab_Text_LikeYouToHavePokemon":
        substitutes[2] = max(map(dialogue_bytes, ("TREECKO", "TORCHIC", "MUDKIP")),
                             key=lambda text: sum(widths[glyph] for glyph in text))
    raw = re.sub(rb"\xfd(.)", lambda match: substitutes[match[1][0]], raw, flags=re.DOTALL)
    require(not any(glyph in raw for glyph in (0xFC, 0xFD)), f"{label} has an unmeasured control code")
    return max(sum(widths[glyph] for glyph in row) for row in dialogue_lines(raw))


def audit_cohesion(rom, elf, ids, world, checks):
    widths_at = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    widths = rom[widths_at:widths_at + 256]
    family = sorted(name for name, address in ids.items()
                    if NATIVE_HOENN_TEXT.match(name) and ROM_START <= address < ROM_START + len(rom))
    for label in family:
        text = flatten_text(script_text(rom, ids[label]))
        require(not HOENN_FAMILY_LEAK.search(text), f"{label}: player-directed family leak {text!r}")
    add(checks, "Linked Hoenn family dialogue preserves Norman's Gym role and Littleroot guest status",
        labels=len(family), leaks=0)

    stadium_labels = set(stadium.STADIUM_COHESION_TEXT) | {
        name for name in ids if name.startswith("HorizonWorld_")
        and name.endswith(("Text", "Intro", "Respect", "Defeat"))
        and name not in ("HorizonWorld_TutorText", "HorizonWorld_DefeatText")
    } | {name for name in ids if name.startswith("HorizonWorldStadium_") and name.endswith("CompletedText")}
    hoenn_labels = {label for dialogue in (*stadium.HOENN_COHESION_TEXT.values(),
                                           *stadium.HOENN_SHARED_TEXT.values()) for label in dialogue}
    hoenn_labels.update(stadium.HOENN_BADGE_CLAUSES)
    hoenn_labels.update(("HorizonM8_Text_HoennHost", "HorizonM8_Text_HoennHostAfterRescue"))
    hoenn_widths = {label: text_width(rom, widths, ids, label) for label in hoenn_labels}
    hoenn_widest = max(sorted(hoenn_widths), key=hoenn_widths.get)
    require(hoenn_widths[hoenn_widest] <= 208, f"{hoenn_widest}: {hoenn_widths[hoenn_widest]}px exceeds 208px")
    call_width = max(hoenn_widths[label] for label in stadium.HOENN_SHARED_TEXT["data/text/match_call.inc"])
    require(call_width <= 192, f"Host Match Call needs {call_width}px in a 192px text area")
    badge_widths = {label: hoenn_widths[label] for label in stadium.HOENN_BADGE_CLAUSES}
    require(len(badge_widths) == 8, "Expected eight Hoenn badge speeches")
    add(checks, "All rewritten Hoenn host, Match Call, gift and badge speeches fit the native dialogue font",
        hoenn_text_labels=len(hoenn_labels), max_dialogue_px=hoenn_widths[hoenn_widest],
        widest=hoenn_widest, badge_dialogue_px=badge_widths, max_badge_dialogue_px=max(badge_widths.values()),
        max_match_call_dialogue_px=call_width)
    required = {f"HorizonWorld_{name.upper()}{kind}" for name in CONTENDERS
                for kind in ("Intro", "DefenseIntro", "Defeat", "Respect")}
    require(required <= stadium_labels, "Incomplete World Stadium contender dialogue")
    for label in stadium_labels:
        text = flatten_text(script_text(rom, ids[label])).strip()
        require(len(text) >= 3 and text != "You earned the win!", f"{label}: missing or retired dialogue")
    sizes = {label: text_width(rom, widths, ids, label) for label in stadium_labels}
    widest = max(sorted(sizes), key=sizes.get)
    require(sizes[widest] <= 208, f"{widest}: {sizes[widest]}px exceeds 208px")
    require("HorizonWorld_DefeatText" not in ids and "HorizonWorld_TutorText" not in ids,
            "Obsolete Stadium stub labels were linked")

    maps = LinkedMaps(rom, elf, ids)
    width, _, cells, *_ = maps.grid(ids[stadium.MAP_IDS[6]])
    reachable = stadium.validate_plaza([cells[i:i + width] for i in range(0, len(cells), width)])
    for index, name in enumerate(stadium.MAP_IDS):
        actors, warps, _, signs, _ = maps.rows(name)
        require(palette_count(rom, ids, actors) == world["stadium_obj_palettes"][name] <= 14,
                f"{name}: linked and staged palette counts disagree")
        if index == 0:
            scripts = [f"HorizonWorld_{label}" for _, _, _, label in stadium.LOBBY_ACTORS]
            require(signs[0][-1] == ids["HorizonWorld_StadiumSign"], "Lobby sign is unbound")
        elif index == 5:
            scripts = ["HorizonWorld_Ceremony"]
            if "HorizonWorld_OakTribute" in ids:
                scripts.extend("HorizonWorld_" + prof for prof, *_ in stadium.PROFESSORS)
        elif index == 6:
            scripts = [f"HorizonWorld_{label}" for _, _, _, label in stadium.PLAZA_ACTORS]
            require(signs[0][-1] == ids["HorizonWorld_PlazaMonument"], "Plaza plaque is unbound")
            require(tuple(warps[0][:2]) == stadium.PLAZA_DOOR, "Plaza door moved")
        else:
            scripts = [f"HorizonWorldStadium_{stadium.ROOMS[index]}_Opponent"]
        require([row[-2] for row in actors if row[-2]] == [ids[label] for label in scripts],
                f"{name}: Stadium actors are unbound")
    for entry in world["envoys"]:
        objects = maps.rows(entry["header"])[0]
        linked = objects[entry["local_id"] - 1]
        require(linked[-2] == ids["HorizonWorld_Envoy"] and linked[2:4] == tuple(entry["position"]),
                f"{entry['header']}: wrong Envoy binding")
    require(len(world["envoys"]) == 5, "Expected five regional Envoys")
    regional = (world["kanto_polish_obj_palette_budget"], world["johto_living"]["obj_palettes"],
                world["sinnoh_polish_obj_palette_budget"], world["stadium_obj_palettes"])
    if "sinnoh_m94a" in world:
        regional += (world["sinnoh_m94a"]["obj_palettes"],)
    if "sinnoh_m94b" in world:
        regional += (world["sinnoh_m94b"]["obj_palettes"],)
    peak = max(max(region.values()) for region in regional)
    require(peak <= 14, "OBJ palettes exceed 14 simultaneous slots")
    add(checks, "All Stadium maps, five Envoys and six contenders pass liaison, font and palette checks",
        stadium_text_labels=len(stadium_labels), max_dialogue_px=sizes[widest], widest=widest,
        peak_obj=peak, stadium_peak_obj=max(world["stadium_obj_palettes"].values()), plaza_reachable=reachable)


@contextmanager
def cartridge(rom, ids, out, slug, driver=WorldGame, flash=None):
    with tempfile.TemporaryDirectory(prefix=slug + "-", dir=out) as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        if flash is not None:
            private.with_suffix(".sav").write_bytes(flash)
        game, shot = open_game(private, ids, driver)
        try:
            yield game, shot, private
        except ValueError as exc:
            picture(shot, out, slug + "-stalled")
            if game.field_control():
                raise ValueError(f"{exc} at {game.map_id:#06x} {game.tile()}") from exc
            raise
        finally:
            game.gba.close()


class FirstHourGame(OpeningGame):
    """First-hour state is read-only except for emulated GBA controller input."""

    train_to = 0
    wild_wins = 0
    wild_escapes = 0

    def hp(self):
        return struct.unpack_from("<HH", self.party(), 86)

    def first_hour_seconds(self):
        hours, minutes, seconds = struct.unpack("<HBB", self.gba.read(self.blocks()[1] + 0xE, 4))
        require(hours == 0, f"Opening took longer than an in-game hour ({hours}:{minutes:02}:{seconds:02})")
        return minutes * 60 + seconds

    def write(self, address, data):
        raise AssertionError("The controller playthrough cannot write emulator memory")

    def start_fixture(self, script):
        raise AssertionError("The controller playthrough cannot inject a script")

    def warp(self, *args, **kwargs):
        raise AssertionError("The controller playthrough cannot warp")

    def field_step(self, direction, message):
        if message is not None:
            return super().field_step(direction, message)
        button = {"U": UP, "D": DOWN, "L": LEFT, "R": RIGHT}[direction]
        before = self.map_id, self.tile()
        for _ in range(3):
            for _ in range(35):
                self.gba.step(keys=button)
                if not self.field_control() or (self.map_id, self.tile()) != before:
                    break
            else:
                raise ValueError(f"Walk stalled heading {direction} at {before}")
            # Allow the 16-frame walk to finish, then move again as
            # soon as the field is ready, including after a sight battle.
            self.gba.step(18)
            # A Trainer who spots the player can open a message before the
            # battle callback starts. Advance it with the same button as a
            # player would, while keeping scripted story captures explicit.
            self.wait(lambda: self.field_control() or self.callback("CB2_InitBattle"),
                      f"field step from {before}", 1500, A)
            if self.callback("CB2_InitBattle"):
                self.flee_wild_battle()
            if (self.map_id, self.tile()) != before:
                return
        raise ValueError(f"Walk repeatedly interrupted heading {direction} at {before}")

    def choose_battle_slot(self, cursor_name, slot):
        cursor = self.read(cursor_name, 8)
        if cursor & 1 != slot & 1:
            self.gba.press(RIGHT if slot & 1 else LEFT)
        if cursor & 2 != slot & 2:
            self.gba.press(DOWN if slot & 2 else UP)
        require(self.read(cursor_name, 8) == slot, f"Could not select battle slot {slot}")
        self.gba.press(A)

    def use_battle_potion(self):
        potion, pocket = self.symbols["ITEM_POTION"], self.symbols["POCKET_ITEMS"]
        count = self.item_count(pocket, potion)
        require(count, "The Aide's Potions were missing")
        self.choose_battle_slot("gActionSelectionCursor", 1)
        self.wait(lambda: self.task("Task_BagMenu_HandleInput") is not None, "opening battle bag", 1800)
        self.gba.step(20)
        require(self.read("gBagPosition", 8, 5) == pocket, "Wrong battle bag pocket")
        slots, packed = struct.unpack("<IH", self.gba.read(self.symbols["gBagPockets"] + 8 * pocket, 6))
        items = [item for item, _ in struct.iter_unpack("<HH", self.gba.read(slots, (packed & 0x3FF) * 4)) if item]
        target = items.index(potion)
        cursor = self.read("gBagPosition", 16, 8 + pocket * 2)
        cursor += self.read("gBagPosition", 16, 8 + (5 + pocket) * 2)
        for _ in range(abs(target - cursor)):
            self.gba.press(DOWN if target > cursor else UP)
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleChooseMonInput") is not None, "choose Potion recipient", 1800, A)
        self.wait(lambda: self.item_count(pocket, potion) == count - 1, "apply Potion to starter", 1800, A)

    def starter_moves(self):
        _, _, mon, _, attacks, _, moves = unpack_mon(self.party())
        return {move: (slot, mon[attacks + 8 + slot] & 0x7F)
                for slot, move in enumerate(moves) if move}

    def can_train(self):
        # A long run of low-damage encounters can exhaust Tackle before HP
        # requires a Center visit. Keep a few attacks for the next encounter.
        hp, maximum = self.hp()
        pp = sum(count for move, (_, count) in self.starter_moves().items() if move in (52, 33))
        return self.party()[84] < self.train_to and hp >= max(12, 2 * maximum // 3) and pp >= 6

    def battle_actions(self, label, priority=(52, 33, 10, 22), *, wild=False, heal=False, setup_move=None):
        move_handler = self.symbols["HandleInputChooseMove"] & ~1
        for _ in range(2600):
            if self.field_control():
                break
            active = self.read("gBattlerControllerFuncs") & ~1
            if active in self.symbols["battle_action_handlers"]:
                hp, maximum = self.hp()
                if wild and hp <= max(7, maximum // 3):
                    super().flee_wild_battle()
                    return False
                if heal and hp <= 16 and self.item_count(self.symbols["POCKET_ITEMS"], self.symbols["ITEM_POTION"]):
                    self.use_battle_potion()
                else:
                    self.choose_battle_slot("gActionSelectionCursor", 0)
            elif active == move_handler:
                usable = {move: slot for move, (slot, pp) in self.starter_moves().items() if pp}
                # Select a damaging move in the native battle menu. Ember takes
                # precedence once Cyndaquil learns it through regular experience.
                slot = next((usable[move] for move in (setup_move, *priority) if move in usable), 0)
                self.choose_battle_slot("gMoveSelectionCursor", slot)
                setup_move = None
            else:
                self.gba.press(A, 10)
        require(self.field_control() and self.read("gBattleOutcome", 8) == 1,
                f"{label}: party did not win (outcome {self.read('gBattleOutcome', 8)})")
        return True

    def flee_wild_battle(self):
        trainer = self.read("gBattleTypeFlags") & (1 << 3)
        if trainer:
            self.battle_actions("route trainer", heal=True)
        elif self.train_to and self.can_train():
            if self.battle_actions("route battle", wild=True):
                self.wild_wins += 1
            else:
                self.wild_escapes += 1
        else:
            super().flee_wild_battle()
            self.wild_escapes += 1


def walk_to(game, data, room, goal, *, warp=False, encounters=False):
    if not encounters:
        opening_walk_to(game, data, room, goal, warp=warp)
        return
    require(game.map_is(room), f"Expected to walk from {room}, got {game.map_id:#06x}")
    layout = grid_for(game, data, room)
    for _ in range(12):
        if game.tile() == goal or not game.map_is(room):
            break
        raw = game.gba.read(game.symbols["gObjectEvents"], 16 * 36)
        actors = {object_tile(actor) for i in range(0, len(raw), 36)
                  if (actor := raw[i:i + 36])[0] & 1 and actor[8] < FOLLOWER}
        layout_with_actors = (*layout[:6], layout[6] | actors, *layout[7:])
        path = playtest.bfs_grid_path(layout_with_actors, game.tile(), goal, allow_goal_warp=warp)
        if path is None:
            game.gba.step(30)
            continue
        try:
            for move in path:
                game.field_step(move, None)
                if not game.map_is(room):
                    break
        except ValueError as error:
            if not str(error).startswith("Walk stalled heading") or not game.map_is(room):
                raise
            # Replan around the resident's new position with the real controls.
    require((game.map_is(room) and game.tile() == goal) or (warp and not game.map_is(room)),
            f"{room}: no path to {goal} from {game.tile()}")
    game.wait(lambda: game.field_control() and game.field_state()["settled"], f"settle at {goal}", 900)


def enter(game, data, source, door, target, *, direction=None, encounters=False):
    walk_to(game, data, source, door, warp=True, encounters=encounters)
    if direction is not None and game.map_is(source):
        game.gba.press(direction)
    game.wait(lambda: game.map_is(target) and game.field_control() and no_fade(game), f"enter {target}", 900)
    game.gba.step(20)


def first_starter(game, data, shot, out, home, checks):
    label = "kanto" if home == KANTO else "johto"
    if home == JOHTO:
        show_title(game, shot, out, checks)
    opening(game, shot, out, home, checks)
    verify_bedroom(game, data, shot, out, home, checks)
    descend(game, data, home)
    _, x, y, facing = GUEST_HOUSES[home]
    walk_to(game, data, HOUSES[home], (x, y))
    game.face_for_step(facing)
    capture_field_dialogue(game, shot, out, f"{label}-mom", f"HorizonM8_Text_{label.title()}MomOpening")
    leave_house(game, data, home)
    picture(shot, out, f"{label}-hometown")
    lab = LABS[home]
    enter(game, data, TOWNS[home], LAB_DOORS[home], lab)
    walk_to(game, data, lab, (9, 6))
    picture(shot, out, f"{label}-starter-table")
    chosen = "Bulbasaur" if home == KANTO else "Cyndaquil"
    dex = inspect_starters(game, data, shot, out, home, chosen)
    receipt = "HorizonM3_Text_OakReceived" if home == KANTO else "HorizonM2b_Text_ReceivedStarter"
    capture_pages(game, shot, out, f"{label}-starter", receipt)
    require(unpack_mon(game.party())[5] == dex and game.flag(home, 227), "Starter was not received")
    game.gba.press(A)
    if home == KANTO:
        capture_pages(game, shot, out, "kanto-oak-handoff", "HorizonM8_Text_OakHomeHandoff")
        stolen, _ = silver_scene(game, shot, out, chosen)
        add(checks, "Pallet Mom, Oak's starter table and Silver's single visible theft", stolen=stolen)
    else:
        capture_field_dialogue(game, shot, out, "johto-elm-errand", "HorizonM2b_Text_Errand", key=0)
        face_target(game, data, lab, (3, 10))
        capture_pages(game, shot, out, "johto-aide-supplies", "HorizonM8_Text_AidePack", key=A)
        game.settle("Elm's aide finishes the supply handoff")
        add(checks, "New Bark Mom, Elm's starter table and the Aide's supply handoff")
    enter(game, data, lab, (6, 12), TOWNS[home], direction=DOWN)


def doors(game, data, path):
    for source, tile, target, direction in path:
        enter(game, data, source, tile, target, direction=direction, encounters=True)


def visit_center(game, data, shot, out, town, entrance, label=None):
    center = town + "_POKEMON_CENTER_1F"
    enter(game, data, town, entrance, center, direction=UP)
    # Talk north across the counter to the nurse at (7, 2).
    walk_to(game, data, center, (7, 4))
    game.face_for_step(UP)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "native nurse's offer", 1200, A)
    if label:
        picture(shot, out, label)
    game.yes("heal the party")
    game.settle("native Pokémon Center heal", 3600)
    require(game.hp()[0] == game.hp()[1], f"{center}: party did not heal")
    enter(game, data, center, (7, 8), town, direction=DOWN)


def train_near_cherrygrove(game, data, shot, out, route29):
    # Use the player's native Fast text and Battle Scene Off settings
    # for the extra trainer battles on the route to Falkner.
    game.open_start_action(6)  # MENU_ACTION_OPTION
    game.wait(lambda: game.task("Task_OptionMenuProcessInput") is not None, "Options", 900)
    for button in (RIGHT, DOWN, RIGHT, B):
        game.gba.press(button)
    game.wait(lambda: game.field_control() and no_fade(game), "close Options", 1200, B)
    options, = struct.unpack("<H", game.gba.read(game.blocks()[1] + 0x14, 2))
    require(options & 0x407 == 0x402, "Fast text or Battle Scene Off did not persist")
    game.train_to = 11
    for _ in range(16):
        if game.party()[84] >= game.train_to:
            break
        visit_center(game, data, shot, out, CHERRY, (47, 7), "johto-cherrygrove-heal")
        cross_into(game, data, CHERRY, route29)
        # The grass south of the west road is connected to Cherrygrove in
        # both directions, so training can repeat without a ledge shortcut.
        walk_to(game, data, route29, (4, 18), encounters=True)
        for step in range(180):
            if not game.can_train():
                break
            game.field_step("R" if step % 2 == 0 else "L", None)
        cross_into(game, data, route29, CHERRY)
    require(game.party()[84] >= game.train_to, f"Cyndaquil did not reach level {game.train_to} naturally")
    game.train_to = 0
    visit_center(game, data, shot, out, CHERRY, (47, 7))


def gym_challenge(game, shot, out, slug, label, trainer):
    capture_pages(game, shot, out, slug + "-challenge", label, key=A)
    game.wait(lambda: game.callback("CB2_InitBattle"), slug + " natural battle handoff", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == trainer, f"{slug}: wrong opponent")
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, slug + " battle menu", 4800, A)
    picture(shot, out, slug + "-battle")


def first_kanto(rom, ids, data, out, checks, trainer):
    with cartridge(rom, ids, out, "first-kanto", FirstHourGame) as (game, shot, _):
        first_starter(game, data, shot, out, KANTO, checks)
        cross_into(game, data, TOWNS[KANTO], "MAP_ROUTE1")
        picture(shot, out, "kanto-route-1")
        cross_into(game, data, "MAP_ROUTE1", VIRIDIAN)
        picture(shot, out, "kanto-viridian")
        visit_center(game, data, shot, out, VIRIDIAN, (26, 26), "kanto-viridian-heal")
        cross_into(game, data, VIRIDIAN, "MAP_ROUTE2")
        picture(shot, out, "kanto-route-2")
        south = "MAP_ROUTE2_VIRIDIAN_FOREST_SOUTH_ENTRANCE"
        north = "MAP_ROUTE2_VIRIDIAN_FOREST_NORTH_ENTRANCE"
        doors(game, data, [("MAP_ROUTE2", (5, 51), south, UP), (south, (7, 1), FOREST, UP)])
        picture(shot, out, "kanto-viridian-forest")
        doors(game, data, [(FOREST, (5, 9), north, UP), (north, (7, 1), "MAP_ROUTE2", UP)])
        cross_into(game, data, "MAP_ROUTE2", PEWTER)
        picture(shot, out, "kanto-pewter")
        room = "MAP_PEWTER_CITY_GYM"
        enter(game, data, PEWTER, (15, 16), room, direction=UP)
        # Follow the east aisle past the optional Gym trainer.
        walk_to(game, data, room, (10, 10), encounters=True)
        walk_to(game, data, room, (10, 6), encounters=True)
        walk_to(game, data, room, (6, 6), encounters=True)
        game.face_for_step(UP)
        gym_challenge(game, shot, out, "kanto-brock", "HorizonKanto_Text_Brock", trainer)
        add(checks, "Frame-0 Kanto walks Route 1, Viridian, Route 2 and the forest to Brock's native battle",
            playtime_seconds=game.first_hour_seconds(), wild_escapes=game.wild_escapes)


def first_johto(rom, ids, data, out, checks):
    # The blind-walk helper avoids stairs. Route 30 and the Route 31
    # boundary have ordinary north/south rock stairs at elevation three.
    hazards = playtest.HAZARD_BEHAVIORS - {MB_ROCK_STAIRS}
    with (patch.object(playtest, "HAZARD_BEHAVIORS", hazards),
          cartridge(rom, ids, out, "first-johto", FirstHourGame) as (game, shot, _)):
        first_starter(game, data, shot, out, JOHTO, checks)
        route29 = "MAP_JOHTO_ROUTE29"
        cross_into(game, data, TOWNS[JOHTO], route29)
        picture(shot, out, "johto-route-29")
        cross_into(game, data, route29, CHERRY)
        picture(shot, out, "johto-cherrygrove")
        train_near_cherrygrove(game, data, shot, out, route29)
        add(checks, "Route 29 controller battles and Cherrygrove healing earn a level 11 starter",
            wild_wins=game.wild_wins, playtime_seconds=game.first_hour_seconds())
        johto_errand(game, data, shot, out, checks, route29)
        johto_first_gym(game, data, shot, out, checks, route29)


def johto_errand(game, data, shot, out, checks, route29):
    cross_into(game, data, CHERRY, ROUTE30)
    picture(shot, out, "johto-route-30")
    house = "MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE"
    enter(game, data, ROUTE30, (35, 4), house, direction=UP, encounters=True)
    face_target(game, data, house, (5, 4))
    capture_pages(game, shot, out, "johto-mr-pokemon", "HorizonM2b_Text_MysteryEgg", key=A)
    capture_field_dialogue(game, shot, out, "johto-oak", "HorizonM2b_Text_Pokedex")
    require(game.flag(JOHTO, 188), "Mr. Pokémon did not give the Mystery Egg")
    enter(game, data, house, (5, 8), ROUTE30, direction=DOWN)
    cross_into(game, data, ROUTE30, CHERRY)
    walk_to(game, data, CHERRY, (62, 9), encounters=True)
    game.face_for_step(RIGHT)
    capture_pages(game, shot, out, "johto-silver", "HorizonM2b_Text_SilverChallenge", key=RIGHT)
    silver = next(lid for lid in range(1, 16) if game.object_tile(lid) == (61, 9))
    require(game.tile() == (64, 9) and game.visible_actor(silver, (61, 9)),
            "Silver did not visibly approach")
    game.wait(lambda: game.callback("CB2_InitBattle"), "Cherrygrove Silver battle", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == 855, "Wrong Cherrygrove opponent")
    game.battle_actions("Silver", priority=(33, 52), heal=True, setup_move=108)
    require(game.flag(JOHTO, 219) and not game.flag(KANTO, 208), "Theft was not Johto-only")
    visit_center(game, data, shot, out, CHERRY, (47, 7))
    cross_into(game, data, CHERRY, route29)
    cross_into(game, data, route29, TOWNS[JOHTO])
    lab = LABS[JOHTO]
    enter(game, data, TOWNS[JOHTO], LAB_DOORS[JOHTO], lab, direction=UP)
    face_target(game, data, lab, (6, 3))
    capture_field_dialogue(game, shot, out, "johto-elm-return", "HorizonM2b_Text_ReturnedEgg")
    require(game.flag(JOHTO, 228), "Elm did not finish the local prologue")
    add(checks, "Route 29 and Route 30 reach Mr. Pokémon, Oak, Silver's duel and the Elm return by controller")


def johto_first_gym(game, data, shot, out, checks, route29):
    lab = LABS[JOHTO]
    enter(game, data, lab, (6, 12), TOWNS[JOHTO], direction=DOWN)
    cross_into(game, data, TOWNS[JOHTO], route29)
    cross_into(game, data, route29, CHERRY)
    # Recover after the Silver duel before taking on Route 30 trainers.
    visit_center(game, data, shot, out, CHERRY, (47, 7))
    cross_into(game, data, CHERRY, ROUTE30)
    cross_into(game, data, ROUTE30, ROUTE31)
    picture(shot, out, "johto-route-31")
    # A west press follows the native diagonal stairs in two of these
    # three moves. Finish on the lower trail before planning to the gate.
    walk_to(game, data, ROUTE31, (27, 11), encounters=True)
    for _ in range(3):
        game.field_step("L", None)
    require(game.tile() == (24, 13), f"Route 31 stairs ended at {game.tile()}")
    gate = "MAP_JOHTO_ROUTE31_GATEHOUSE"
    doors(game, data, [(ROUTE31, (4, 10), gate, LEFT), (gate, (1, 5), VIOLET, LEFT)])
    picture(shot, out, "johto-violet")
    visit_center(game, data, shot, out, VIOLET, (39, 45), "johto-violet-heal")
    t1, t2, t3 = (TOWER + f"{floor}F" for floor in range(1, 4))
    doors(game, data, [(VIOLET, (30, 13), t1, UP),
                       (t1, (6, 5), t2, UP), (t2, (19, 4), t1, DOWN),
                       (t1, (2, 7), t2, UP), (t2, (10, 16), t3, UP)])
    # Sight battles move the sages into the aisle. Replan around their
    # live coordinates after each approach.
    walk_to(game, data, t3, (11, 4), encounters=True)
    game.face_for_step(UP)
    capture_pages(game, shot, out, "johto-elder-li", "HorizonM84b_Text_ElderLiIntro", key=A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "Elder Li battle", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == 857, "Wrong Elder Li opponent")
    game.battle_actions("Elder Li", heal=True)
    require(game.flag(JOHTO, 195), "Elder Li did not give Flash")
    doors(game, data, [(t3, (11, 16), t2, DOWN),
                       (t2, (1, 6), t1, DOWN), (t1, (19, 4), t2, UP),
                       (t2, (6, 4), t1, DOWN), (t1, (10, 16), VIOLET, DOWN)])
    gym = "MAP_JOHTO_VIOLET_CITY_GYM"
    enter(game, data, VIOLET, (23, 36), gym, direction=UP)
    walk_to(game, data, gym, (9, 5), encounters=True)
    game.face_for_step(UP)
    gym_challenge(game, shot, out, "johto-falkner", "HorizonM2b_Text_FalknerChallenge", 856)
    add(checks, "Frame-0 Johto reaches Violet, defeats Elder Li and starts Falkner's native battle",
        playtime_seconds=game.first_hour_seconds(), wild_wins=game.wild_wins,
        wild_escapes=game.wild_escapes, level=game.party()[84])


def live_guests(rom, ids, data, out, checks):
    with cartridge(rom, ids, out, "guest-tour", OpeningGame) as (game, shot, _):
        # The guest spot-check starts at the established inter-region ferry
        # checkpoint. The two home journeys above start with a blank battery.
        prepare_guest(game, data, KANTO)
        sail_to_guest(game, KANTO, SINNOH)
        visit_sinnoh_opening(game, data, shot, out, checks)
        sail_to_guest(game, KANTO, HOENN)
        visit_hoenn_opening(game, data, shot, out, checks)
        live_host_match_call(game, data, shot, out, checks)
        game.warp("MAP_PETALBURG_CITY", 16, 10)
        gym_door = next((warp["x"], warp["y"]) for warp, dest in
                        game.compiled_warps("MAP_PETALBURG_CITY") if dest == ids[NORMAN_GYM])
        enter(game, data, "MAP_PETALBURG_CITY", gym_door, NORMAN_GYM, direction=UP)
        face_target(game, data, NORMAN_GYM, (4, 107))
        capture_pages(game, shot, out, "hoenn-norman", NORMAN_TEXT, key=A)
        add(checks, "Petalburg's native Norman introduction identifies the player as a challenger")


def live_host_match_call(game, data, shot, out, checks):
    # Seed the state after the Devon PokéNav tutorial, then drive the host
    # interaction and the outgoing call with controller input.
    require(not playtest._read_flag(game, FLAG_ENABLE_MOM_MATCH_CALL), "Host contact was already registered")
    set_flags(game, (FLAG_SYS_POKENAV_GET, FLAG_ADDED_MATCH_CALL_TO_POKENAV), True)
    face_target(game, data, HOENN_HOUSE, (2, 6))
    game.gba.press(A)
    capture_pages(game, shot, out, "hoenn-host-match-call-offer", "PlayersHouse_1F_Text_IsThatAPokenav")
    game.gba.press(A)
    capture_pages(game, shot, out, "hoenn-host-match-call-registration", "PlayersHouse_1F_Text_RegisteredMom")
    game.yes("decline the host's return ferry after registration", accept=False, advance=True)
    game.settle("Littleroot host Match Call registration")
    require(playtest._read_flag(game, FLAG_ENABLE_MOM_MATCH_CALL), "Talking to the host did not register the contact")
    add(checks, "Littleroot guest host registers Match Call on the received PokéNav")

    def pokenav_menu_is(callback):
        resources = game.read("gPokenavResources")
        return resources and game.gba.read32(game.gba.core, resources) == game.symbols[callback]

    def rendered_contact():
        # PokenavResources.substructPtrs[POKENAV_SUBSTRUCT_LIST], then
        # PokenavList.itemTextBuffer, which is passed to the row text printer.
        resources = game.read("gPokenavResources")
        menu_list = game.gba.read32(game.gba.core, resources + 16 + 17 * 4)
        return menu_list and dialogue_bytes("HOST") in game.gba.read(menu_list + 72, 64)

    enter(game, data, HOENN_HOUSE, (9, 8), "MAP_LITTLEROOT_TOWN", direction=DOWN)
    game.open_start_action(MENU_POKENAV)
    game.wait(lambda: pokenav_menu_is("GetMenuHandlerCallback"), "PokéNav main menu", 600)
    game.gba.step(100)
    game.gba.press(DOWN, release=20)
    game.gba.press(DOWN, release=20)
    game.gba.press(A)
    game.wait(lambda: pokenav_menu_is("GetMatchCallCallback") and rendered_contact(),
              "HOST entry in the live Match Call list", 600)
    game.gba.step(30)
    game.gba.press(DOWN, release=20)  # Mr. Stone is always the first contact.
    picture(shot, out, "hoenn-host-match-call-contact")
    add(checks, "PokéNav Match Call prints the registered contact as HOST")

    game.gba.press(A, release=45)
    game.gba.press(A)
    line = script_text(data, game.symbols["MatchCall_Text_Mom1"])
    require(line.startswith(dialogue_bytes("HOST: Hello from LITTLEROOT!")), "Host call greeting is missing")
    base = game.symbols["gStringVar4"]
    first_page = line.index(b"\xfb") + 1

    def call_page_ready():
        printer = game.read("sFirstTextPrinter")
        return (printer and game.gba.read32(game.gba.core, printer) == base + first_page
                and game.gba.read(base, len(line) + 1) == line + b"\xff")

    # Advance the native connection prompt, then stop on the first guest page.
    game.wait(call_page_ready, "rewritten Littleroot host call", 900, A)
    game.gba.step(2)
    picture(shot, out, "hoenn-host-match-call-dialogue")
    game.gba.press(A)
    game.wait(lambda: not game.read("sFirstTextPrinter"), "host call finishes printing", 900)
    game.gba.press(A, release=45)
    game.gba.press(B, release=100)
    game.gba.press(B, release=100)
    game.wait(lambda: game.task("Task_ShowStartMenu") is not None, "PokéNav closes to Start menu", 300)
    game.gba.press(B)
    game.settle("return to field from PokéNav")
    add(checks, "Outgoing PokéNav call plays the rewritten Littleroot guest dialogue")


class StadiumGame(WorldGame):
    def round(self, name, room, shot, out):
        self.round_capture = name, shot, out
        try:
            super().round(name, room, shot, out)
        finally:
            self.round_capture = None

    def settle(self, name, frames=1200):
        active = getattr(self, "round_capture", None)
        if active and name == f"{active[0]} battle result":
            opponent, shot, out = active
            defeat = dialogue_bytes(stadium.CONTENDER_DEFEATS[opponent.upper()])
            def defeated_line_is_printing():
                displayed = self.gba.read(self.symbols["gDisplayedStringBattle"], 160)
                return defeat in b"\x00".join(dialogue_lines(displayed)).replace(b"\x39", b"\x00")

            self.wait(defeated_line_is_printing, f"{opponent} native defeat dialogue", frames, A)
            self.gba.step(100)
            picture(shot, out, f"stadium-{opponent.lower()}-defeat")
            kind = "DefenseRespect" if self.titles() and "HorizonWorld_OakTribute" in self.symbols else "Respect"
            capture_pages(self, shot, out, f"stadium-{opponent.lower()}-{kind.lower()}",
                          f"HorizonWorld_{opponent.upper()}{kind}", key=A)
        super().settle(name, frames)

    def stadium_intro(self, name, shot, out):
        title = "DefenseIntro" if self.titles() else "Intro"
        capture_pages(self, shot, out, f"stadium-{name.lower()}-{title.lower()}",
                      f"HorizonWorld_{name.upper()}{title}", key=A)


def live_stadium(rom, ids, out, world, checks):
    with cartridge(rom, ids, out, "stadium", StadiumGame) as (game, shot, _):
        game.init_career(JOHTO)
        envoys = world["envoys"]
        for index, row in enumerate(envoys):
            game.set_qualifications(0)
            game.envoy(row)
            capture_pages(game, shot, out, f"stadium-envoy-{index}-qualification",
                          "HorizonWorld_QualificationNumbersText")
            game.refusal(0)
            game.set_qualifications(7)
            game.envoy(row, walk=False)
            capture_pages(game, shot, out, f"stadium-envoy-{index}-boarding", "HorizonWorld_BoardText")
            live = game.gba.read(ids["gStringVar4"], 256).split(b"\xff", 1)[0]
            require(dialogue_bytes(stadium.ENVOY_GREETINGS[index]) in live, "Wrong regional boarding line")
            game.yes("Envoy charter", accept=index == len(envoys) - 1)
            game.settle("Envoy response")
        game.check_boarding(envoys[-1])
        px, py = stadium.PLAZA_PIER
        game.walk_to((px + 2, py))
        game.face_for_step(UP)
        pier = picture(shot, out, "stadium-plaza-pier")
        game.gba.step(16)
        require(pier.crop((0, 120, 40, 154)).tobytes() != shot().crop((0, 120, 40, 154)).tobytes(),
                "Plaza ocean is not animating")
        game.face_actor(*stadium.PLAZA_PLAQUE)
        capture_field_dialogue(game, shot, out, "stadium-plaza-monument", "HorizonWorld_PlazaInscription")
        for index, (x, y, _, label) in enumerate(stadium.PLAZA_ACTORS[1:], 1):
            game.face_actor(x, y, (x, y - 1) if index <= 2 else (x, y + 1))
            capture_field_dialogue(game, shot, out, f"stadium-spectator-{label.lower()}",
                                   f"HorizonWorld_{label}Text")
        game.enter_lobby()
        picture(shot, out, "stadium-lobby")
        # Give the established services fixture a budget for both lessons.
        block1, block2 = game.blocks()
        money_key = game.gba.read32(game.gba.core, block2 + 0x44)
        game.write(block1 + 0x490, struct.pack("<I", money_key ^ 300000))
        services(game, shot, out, checks)
        add(checks, "Five Envoys show local boarding lines and the pier, monument, spectators and Lobby load")

        for run, fighters in enumerate((("Steven", "Lance", "Cynthia", "Red"),
                                        ("Blue", "Wallace", "Cynthia", "Red")), 1):
            game.register(None if run == 1 else 1)
            for name, room in zip(fighters, stadium.MAP_IDS[1:5], strict=True):
                game.round(name, room, shot, out)
                add(checks, f"World Championship bracket {run}: {name} battles and opens the north door")
            game.face_actor(7, 5)
            game.gba.press(A)
            if run == 2:
                capture_pages(game, shot, out, "stadium-hall-defense", "HorizonWorld_DefenseCeremonyText", key=A)
            else:
                capture_pages(game, shot, out, "stadium-hall-ceremony", "HorizonWorld_CeremonyText")
            # The ceremony helper asserts the native title caption, rewards,
            # FLASH generation, winning team, and return to the Lobby.
            game.ceremony(shot, out, run)
            picture(shot, out, f"stadium-lobby-after-title-{run}")
            add(checks, f"World Hall records title {run}, saves the party and returns to the Lobby")


def continuity(game, local_id):
    actor = live_object(game, local_id)
    require(actor and object_tile(actor) != game.tile(), "Saved player overlaps a key map actor")
    follower = live_object(game, FOLLOWER)
    require(follower and object_tile(follower) != object_tile(actor), "Follower overlaps a key map actor")
    return (object_tile(actor), actor[4:6].hex(), object_tile(follower))


def upgrade_cases(world):
    envoys = world["envoys"]
    return [(name, row["header"], tuple(row["approach"]), row["local_id"])
            for name, row in zip(("johto", "kanto", "hoenn", "sinnoh"), envoys[:4], strict=True)] + [
                ("stadium", LOBBY, (8, 4), 3),
            ]


def legacy_saves(rom, ids, out, cases):
    saved = {}
    for slug, room, tile, lid in cases:
        with cartridge(rom, ids, out, "legacy-" + slug) as (game, shot, private):
            game.init_career(JOHTO if slug == "johto" else KANTO)
            for region, count in zip(range(4), (2, 4, 6, 8), strict=True):
                game.grant_campaign_badges(region, count)
            game.campaign_flag(HOENN, 234, True)
            game.campaign_flag(SINNOH, 234, True)
            game.set_qualifications(7 if room == LOBBY else 1)
            game.warp(room, *tile)
            original = continuity(game, lid)
            snapshot = native_save(game)
            party = game.gba.read(ids["gParties"], 600)
            badges = game.badges()
            flash = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        require(flash_hzsv(flash, snapshot["save_counter"]).hex() == snapshot["hzsv"],
                f"{slug}: invalid v1.0.0 FLASH HZSV")
        saved[slug] = flash, snapshot, party, badges, original
    return os.getpid(), saved


def upgrade_saves(rom, ids, out, cases, writer, saved):
    require(os.getpid() != writer, "Save and Continue ran in the same process")
    results = []
    for slug, room, tile, lid in cases:
        flash, snapshot, party, badges, original = saved[slug]
        with cartridge(rom, ids, out, "upgrade-" + slug, flash=flash) as (game, shot, _):
            reloaded = Game.continue_game(game)
            game.wait(lambda: game.field_control() and no_fade(game), "visible cold Continue", 900)
            require(reloaded == snapshot and game.badges() == badges and game.map_is(room) and game.tile() == tile,
                    f"{slug}: Continue changed HZSV flags, badges, location or save identity")
            require(game.gba.read(ids["gParties"], 600) == party, f"{slug}: Continue changed the party")
            actor = continuity(game, lid)
            require(actor[:2] == original[:2], f"{slug}: key object position or graphics changed on Continue")
            picture(shot, out, "upgrade-" + slug)
            script = {}
            if room == "MAP_SINNOH_CANALAVE_HARBOR":
                template = game.blocks()[0] + OBJECT_TEMPLATES_OFFSET + (lid - 1) * OBJECT_TEMPLATE_SIZE
                restored = game.gba.read32(game.gba.core, template + 16)
                require(lid == 2 and game.gba.read8(game.gba.core, template) == lid
                        and restored == ids["HorizonWorld_Envoy"],
                        f"Canalave Envoy script {restored:#010x} did not restore to HorizonWorld_Envoy")
                script = dict(actor_script="HorizonWorld_Envoy", actor_script_pointer=f"{restored:#010x}")
            add(results, f"v1.0.0 to v1.1.0 cold Continue at {slug}",
                write_pid=writer, read_pid=os.getpid(), badges=badges, save_counter=snapshot["save_counter"],
                actor=actor[:2], follower_tile=actor[2], **script)
    return results


def emulator_ids(rom, addresses, world):
    # The existing openers use symbol aliases from the previous release checks.
    ids = addresses | symbols(rom) | world["maps"]
    ids["story_actors"] |= world["johto_polish"]["story_actors"]
    ids["cynthia_battle_pixels_sha256"] = world["cynthia"]["battle"]["pixels_sha256"]
    return ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--legacy-bundle", type=Path)
    parser.add_argument("--audit-only", action="store_true", help="run all linked/static ROM audits")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt = release(args.bundle, "m5")
    world = receipt["conversion"]["m5_world"]
    data, elf = rom.read_bytes(), rom.with_suffix(".elf").read_bytes()
    addresses = linked_ids(elf)
    ids = emulator_ids(rom, addresses, world)
    if not args.audit_only:
        require(args.legacy_bundle is not None, "Live checks require --legacy-bundle")
        legacy, old = release(args.legacy_bundle, "m5")
        require(old["sha256"][ROM_NAME] == LEGACY_SHA, "Expected the published v1.0.0 ROM")
        old_world = old["conversion"]["m5_world"]
        old_ids = emulator_ids(legacy, linked_ids(legacy.with_suffix(".elf").read_bytes()), old_world)
    brock = receipt["conversion"]["m4_kanto"]["campaign"]["trainer_slots"]["TRAINER_HORIZON_KANTO_BROCK"]["global_id"]
    checks = []

    for name, run in (
        ("global placeholders", lambda: audit_placeholders(data, elf, addresses, checks, world)),
        ("Hoenn and Stadium audit", lambda: audit_cohesion(data, elf, addresses, world, checks)),
        ("Kanto first hour", lambda: first_kanto(rom, ids, data, args.out, checks, brock)),
        ("Johto first hour", lambda: first_johto(rom, ids, data, args.out, checks)),
        ("Hoenn and Sinnoh guest visits", lambda: live_guests(rom, ids, data, args.out, checks)),
        ("World Stadium brackets", lambda: live_stadium(rom, ids, args.out, world, checks)),
        ("v1.0.0 FLASH upgrade", lambda: checks.extend(
            fresh_process(upgrade_saves, rom, ids, args.out, upgrade_cases(world),
                          *fresh_process(legacy_saves, legacy, old_ids, args.out, upgrade_cases(world))))),
    ):
        if args.audit_only and name not in ("global placeholders", "Hoenn and Stadium audit"):
            continue
        try:
            run()
        except (ValueError, KeyError, AssertionError, StopIteration) as error:
            checks.append(dict(case=name, result="fail", error=str(error)))
            print("FAIL", error, flush=True)
            traceback.print_exc()
    measured = receipt["measured"]
    require(measured["rom_used_bytes"] < 30 * 1024**2
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["hzsv_v3_bytes"] == 1024, "ROM or SaveBlock1 budget changed")
    add(checks, "Linked ROM and HZSV v3 hardware budgets", **measured)

    (args.out / "report.json").write_text(json.dumps(checks, indent=2) + "\n")
    failed = sum(check["result"] == "fail" for check in checks)
    print(f"{len(checks) - failed} M8.6 checks passed, {failed} failed, 0 skipped", flush=True)
    return bool(failed)


if __name__ == "__main__":
    raise SystemExit(main())
