#!/usr/bin/env python3
"""Exercise the M5 career options via controller input on the linked cartridge.

Only map, trainer command, gift, badge, qualification and party fixtures are staged.
All preferences are changed through native UI and persisted through FLASH1M.
"""

import argparse
from collections import Counter
from pathlib import Path
import struct

from ds_to_gba import world_championship_m5 as stadium
from gba_m3_verify import A, B, DOWN, KANTO, LEFT, RIGHT, SAVE_STATUS_EMPTY, START, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import EXP_SHARE, EXP_SHARE_OFFSET, FOLLOWER, KEY_ITEMS, LOBBY, MAP_R, MAP_SELECT, MENU_WORLD_MAP
from gba_m8_verify import picture
from gba_m9_verify import load_bundle, require
from gba_m86_verify import cartridge
from gba_m121_verify import Game
from gba_m161_verify import run_label, save
from gba_m162_verify import checkpoint, trainer_fixture
from gba_save_restart_test import Game as Restart, flash_hzsv

OPTIONS, HIDDEN = 406, 4
CALVIN = 318  # A single regular opponent with only CHECK_BAD_MOVE on Normal.
MODES = ((1, "story", 18), (0, "normal", 21), (2, "hard", 25), (3, "expert", 29))


def check_contrast(frame, label, box, ink):
    """Measure actual glyph pixels against the fill, excluding the offset text shadow."""
    def linear(channel):
        x = channel / 255
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4

    def luminance(rgb):
        return sum(weight * linear(c) for weight, c in zip((.2126, .7152, .0722), rgb))

    pixels = Counter(frame.crop(box).getdata())
    background = pixels.most_common(1)[0][0]
    require(pixels[ink] >= 100, (label, "missing foreground pixels", pixels[ink]))
    dark, light = sorted(map(luminance, (background, ink)))
    ratio = (light + .05) / (dark + .05)
    require(ratio >= 4.5, (label, "low contrast", ratio))
    print("PASS", label, f"contrast {ratio:.2f}:1", flush=True)


def intro(g, shot, out):
    """Reproduce the short-name New Game transition using controller input alone."""
    def suffix(frame):
        # Window 0 is 27 tiles wide. The old six-pixel character advance
        # left 54 pixels uncleared on the right, including the end of "regions."
        _, left, top, width, height = struct.unpack("<5B", g.gba.read(g.symbols["gWindows"], 5))
        require((width, height) == (27, 4), "Unexpected Oak message window")
        x, y = left*8, top*8
        pixels = frame.crop((x+width*6, y, x+width*8, y+16))
        return sum(color != frame.getpixel((x, y)) for color in pixels.getdata())

    g.main_menu(SAVE_STATUS_EMPTY)
    g.gba.press(A)
    g.wait(lambda: g.message_is("gHorizonM3Text_OakWelcome"), "Professor Oak", 1200)
    g.wait(lambda: g.callback("CB2_LoadNamingScreen"), "naming", 3600, A)
    g.gba.step(100)
    g.gba.press(A, 60)
    g.gba.press(START, 10)
    g.gba.press(A)
    g.wait(lambda: g.task("Task_HorizonChooseStartRegion") is not None, "region choice", 1200, A)
    g.gba.step(14)
    before = suffix(picture(shot, out, "intro-region"))
    g.gba.press(A)
    g.wait(lambda: g.message_is("sHorizonText_OakPlayer"), "Oak greeting", 1200)
    g.gba.step(380)
    after = suffix(picture(shot, out, "intro-oak-player"))
    require(before > 0 and after == 0, ("Oak region text residue", before, after))
    g.wait(g.field_control, "Johto opening", 3000, A)
    print("PASS New Game greeting, right margin ink pixels", before, "->", after, flush=True)


def options(g, shot=None, out=None):
    g.open_start_action(6)
    task = "Task_OptionMenuProcessInput"
    g.wait(lambda: g.task(task) is not None, "native Options", 900)
    if shot:
        system = picture(shot, out, "options-system")
        check_contrast(system, "System Career prompt", (126, 10, 206, 25), (41, 57, 107))
        check_contrast(system, "System inactive label", (21, 58, 100, 72), (31, 42, 80))
    g.gba.press(MAP_SELECT, 10)
    require(g.read("gTasks", 16, g.task(task) + 8 + 7*2) == 1, "SELECT did not open Career")


def close(g):
    g.gba.press(B)
    g.wait(g.field_control, "return to field", 1200, B)
    g.gba.step(30)


def bag(g):
    g.open_start_action(2)
    g.wait(lambda: g.task("Task_BagMenu_HandleInput") is not None, "Bag", 1200)
    for _ in range(5):
        if g.read("gBagPosition", 8, 5) == KEY_ITEMS:
            break
        g.gba.press(RIGHT, 40)
    require(g.read("gBagPosition", 8, 5) == KEY_ITEMS, "Key Items pocket")
    pocket = g.symbols["gBagPockets"] + 8*KEY_ITEMS
    slots, packed = struct.unpack("<IH", g.gba.read(pocket, 6))
    items = [item for item, _ in struct.iter_unpack("<HH", g.gba.read(slots, (packed & 1023)*4))]
    cursor = sum(g.read("gBagPosition", 16, 8 + (KEY_ITEMS+i)*2) for i in (0, 5))
    diff = items.index(EXP_SHARE) - cursor
    for _ in range(abs(diff)):
        g.gba.press(DOWN if diff > 0 else UP)
    g.gba.press(A, 30)
    g.gba.press(A)
    g.wait(lambda: not g.record()[EXP_SHARE_OFFSET], "Bag switches shared preference off", 900)
    close(g)


def card_and_map(g, shot, out, *, locked=False):
    g.open_start_action(4)
    g.wait(lambda: g.callback("CB2_TrainerCard"), "Trainer Card", 900)
    g.gba.step(75)
    g.gba.press(A)
    task = "Task_DoCardFlipTask"
    g.wait(lambda: g.task(task) is not None, "flip", 120)
    g.wait(lambda: g.task(task) is None, "back", 300)
    g.gba.step(25)
    if locked:
        picture(shot, out, "trainer-card-locked")
        close(g)
        return
    for name in ("trainer-card", "world-map"):
        if name == "world-map":
            g.open_start_action(MENU_WORLD_MAP)
            g.wait(lambda: g.callback("CB2_WorldMap"), name, 900)
            g.gba.step(60)
            # The Hall save resumes in the Stadium lobby. From Pallet, cycle
            # Kanto -> Hoenn -> Sinnoh -> World Stadium for the gallery.
            if not g.map_is(LOBBY):
                for _ in range(3):
                    g.gba.press(MAP_R, 12)
            require(g.read("sWorldMapLandmark", 8) == 5, "World Stadium selection")
        key = MAP_SELECT if name == "trainer-card" else START
        normal = picture(shot, out, name)
        if name == "trainer-card":
            check_contrast(normal, "Trainer Card header", (25, 17, 110, 30), (24, 41, 74))
        g.gba.press(key, 15)
        help_page = picture(shot, out, name+"-help")
        require(help_page.tobytes() != normal.tobytes(), name+" did not show help")
        g.gba.press(key, 15)
        require(shot().tobytes() == normal.tobytes(), name+" did not restore")
        if name == "world-map":
            names = ("JOHTO", "KANTO", "HOENN", "SINNOH", "INDIGO", "STADIUM")
            visited = set()
            lang = getattr(g, "lang", "en")
            for _ in names:
                active = names[g.read("sWorldMapLandmark", 8)]
                frame = picture(shot, out, "map-" + active.lower())
                for label in names:
                    text = stadium._CHART_LABELS_DE.get(label, label) if lang == "de" else label
                    ink = stadium._chart_ink(text, *stadium._CHART_LABELS[label])
                    colors = {frame.getpixel(p) for p in ink}
                    expected = (247, 198, 107) if label == active else (255, 255, 255)
                    require(colors == {expected}, ("World Map selection", active, label, colors))
                visited.add(active)
                g.gba.press(MAP_R, 12)
            require(visited == set(names), "Incomplete World Map selection cycle")
            print("PASS all six cursor positions, only the active label is gold", flush=True)
        close(g)


def check_battles(g, shot, out):
    train(g)
    reset = checkpoint(g)
    for mode, name, expected in MODES:
        reset()
        options(g)
        for key in {1: [LEFT], 0: [], 2: [RIGHT], 3: [RIGHT, RIGHT]}[mode]:
            g.gba.press(key, 5)
        require(g.record()[OPTIONS] == mode, name)
        frame = picture(shot, out, "options-"+name)
        check_contrast(frame, "Career hint "+name, (21, 119, 215, 132), (56, 55, 55))
        close(g)
        restore_mode = checkpoint(g, slot=2)
        party = trainer_fixture(g, g.maps, lambda: None)(CALVIN, 4)
        require(party[-1][1] == expected, (name, party))
        g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in g.symbols["battle_action_handlers"],
               "battle command menu", 3600, A)
        # GBA APCS AiThinkingStruct.aiFlags starts after 4 bytes + four s32 scores.
        flags, = struct.unpack("<Q", g.gba.read(g.read("gAiThinkingStruct") + 20 + 8, 8))
        require(flags & 7 == (7 if mode == 3 else 1), (name, hex(flags)))
        print("PASS", name, "trainer level", expected, "AI", hex(flags), flush=True)
        # Restore the native menu choice with the final Sinnoh badge unearned.
        fight = trainer_fixture(g, g.maps, restore_mode)
        levels = [fight(1911, b, qualifications=2)[-1][1] for b in range(19, 25)]
        delta = expected-21
        require(levels == [min(60+max(delta, 0), 62+delta)] + [t+delta for t in (63, 65, 66, 67, 68)],
                (name, "Volkner first clears", levels))
        print("PASS", name, "Volkner 19–24 badges, two seals", levels, flush=True)
    reset()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("/tmp/hz183/screens"))
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    with cartridge(rom, ids, out, "intro", Game) as (g, shot, _):
        intro(g, shot, out)
    with cartridge(rom, ids, out, "options", Game) as (g, shot, private):
        g.maps = maps
        g.begin(KANTO)
        g.place("MAP_PALLET_TOWN", 8, 16, RIGHT)
        require(not g.record()[OPTIONS] and not g.item_count(KEY_ITEMS, EXP_SHARE), "initial options")
        options(g, shot, out)
        for mode in (2, 3, 1, 0):
            g.gba.press(RIGHT, 6)
            require(g.record()[OPTIONS] == mode, "difficulty cycle")
        g.gba.press(DOWN, 6)
        picture(shot, out, "options-locked")
        for key in (RIGHT, LEFT):
            g.gba.press(key, 6)
            require(not g.record()[EXP_SHARE_OFFSET], "locked share changed")
        g.gba.press(MAP_SELECT, 12)
        close(g)
        options(g)
        g.gba.press(RIGHT, 6)
        g.gba.press(UP, 6)
        picture(shot, out, "options-done")
        g.gba.press(A)
        g.wait(lambda: g.task("Task_OptionMenuProcessInput") is None, "DONE exits Career", 120)
        close(g)  # Dismiss the reopened field menu.
        require(g.record()[OPTIONS] == 2, "DONE discarded the Hard selection")
        options(g)
        g.gba.press(LEFT, 6)
        close(g)
        require(g.record()[OPTIONS] == 0, "B discarded the Normal selection")
        print("PASS difficulty cycle, locked Share and immediate changes via DONE and B", flush=True)
        card_and_map(g, shot, out, locked=True)
        check_battles(g, shot, out)
        gifts = receipt["conversion"]["m5_world"]["m161"]["gifts"]
        run_label(g, next(row["script"] for row in gifts if row["item"] == "EXP_SHARE"))
        require(g.item_count(KEY_ITEMS, EXP_SHARE) == 1, "gift")
        options(g)
        g.gba.press(DOWN, 6)
        for state in (1, 0, 1):
            g.gba.press(RIGHT, 6)
            require(g.record()[EXP_SHARE_OFFSET] == state, "Options Share")
        picture(shot, out, "options-share")
        close(g)
        bag(g)
        options(g)
        g.gba.press(DOWN, 6)
        g.gba.press(LEFT, 6)
        require(g.record()[EXP_SHARE_OFFSET] == 1, "Options did not follow Bag")
        close(g)
        print("PASS gift and two-way Bag sync", flush=True)
        g.walk_to((9, 16))
        g.visible_actor(FOLLOWER, (8, 16))
        options(g)
        for key in (RIGHT, RIGHT, DOWN, DOWN, LEFT):
            g.gba.press(key, 6)
        picture(shot, out, "options-follower-off")
        close(g)
        require(g.record()[OPTIONS] == HIDDEN | 3 and not g.follower(), "hidden after Options")
        g.place("MAP_PALLET_TOWN", 8, 16, RIGHT)
        require(not g.follower(), "hidden after warp")
        trainer_fixture(g, maps, lambda: None)(CALVIN, 4)
        g.settle("Expert battle", 12000)
        require(g.read("gBattleOutcome", 8) == 1 and not g.follower(), "hidden after battle")
        flash = save(g, private)
        require(flash_hzsv(flash, 1)[OPTIONS] == HIDDEN | 3, "options missing from Flash")
        print("PASS hidden after Options, warp, battle and native Save", flush=True)
    with cartridge(rom, ids, out, "continue", Game, flash=flash) as (g, shot, _):
        Restart.continue_game(g)
        g.gba.step(60)
        require(g.record()[OPTIONS] == HIDDEN | 3 and g.record()[EXP_SHARE_OFFSET] == 1
                and not g.follower(), "cold Continue options")
        # Match the gallery's completed badge case, with the Stadium open.
        for region in range(4):
            g.grant_campaign_badges(region, 8)
        g.set_qualifications(7)
        card_and_map(g, shot, out)
        options(g)
        for key in (DOWN, DOWN, RIGHT):
            g.gba.press(key, 6)
        close(g)
        require(g.record()[OPTIONS] == 3 and g.follower(), "missing restored follower")
        g.walk_to((9, 16))
        g.visible_actor(FOLLOWER, (8, 16))
        picture(shot, out, "follower-on")
        print("PASS cold Continue, card, map and one visible restored follower", flush=True)


if __name__ == "__main__":
    main()
