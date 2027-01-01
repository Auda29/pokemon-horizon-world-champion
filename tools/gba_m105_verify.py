#!/usr/bin/env python3
"""Verify M5 character presentation in the linked ROM and capture live mGBA dialogue."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from gba_m3_verify import A, DOWN, JOHTO, KANTO, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import dialogue_bytes, select_tag_party, trainer_table_count
from gba_m8_verify import capture_pages, picture
from gba_m85b_verify import SinnohStoryGame, registries
from gba_m86_verify import cartridge, flatten_text, script_text
from gba_m9_verify import ROM_START, latest_bundle, load_bundle, read, require
from gba_m102_verify import audit as audit_world
from gba_m104_verify import measure

OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m10_5/m105"
CAVE = "MeteorFalls_StevensCave_Text_ShouldKnowHowGoodIAmExpectWorst"
WALLACE = "EverGrandeCity_ChampionsRoom_Text_"
STATUES = {
    "PewterStatue": ("Brock", "Boulder"), "CeruleanStatue": ("Misty", "Cascade"),
    "VermilionStatue": ("Lt. Surge", "Thunder"), "CeladonStatue": ("Erika", "Rainbow"),
    "FuchsiaStatue": ("Janine", "Soul"), "SaffronStatue": ("Sabrina", "Marsh"),
    "SeafoamGym": ("Blaine", "Volcano"), "ViridianStatue": ("Blue", "Earth"),
}
# Include the alternate career branches, even when the live fixture takes the first visit.
DIALOGUE = {
    "HorizonKanto_Text_Blue": ("Indigo Champion", "Viridian Gym", "eighth Leader"),
    "HorizonKanto_Text_BlueTM": ("Indigo League", "16", "Red", "Mt. Silver", "qualification"),
    "HorizonKanto_Text_RedWind": ("summit", "Mt. Silver", "Red", "legend"),
    "HorizonKanto_Text_RedVictory": ("Indigo qualification", "World Championship"),
    "HorizonM4_Text_Lance": ("reigning Indigo Champion",),
    "HorizonM4_Text_LanceRegionalChampion": ("Regional Champion", "Indigo Champion"),
    "HorizonM4_Text_LanceWorldChampion": ("World Champion", "Indigo title"),
    "HorizonM4_Text_IndigoHall": ("16", "Red", "summit", "Mt. Silver", "qualify"),
    "HorizonWorld_PlazaJohtoText": ("Lance", "Indigo Champion"),
    "HorizonWorld_PlazaKantoText": ("Blue", "Indigo title", "Viridian", "Red", "Mt. Silver", "qualify"),
    "HorizonWorld_PlazaHoennText": ("Wallace", "Hoenn", "Steven", "before"),
    "HorizonWorld_REDRespect": ("Red nods",),
    "HorizonM84b_Text_EusineAwakening": ("Eusine", "tracking Suicune", "Morty"),
    "HorizonM84b_Text_BeastsWait": ("tracking Suicune", "first floor"),
    "HorizonM93_Eusine_BeforeText": ("Eusine", "Suicune"),
    "HorizonM4_Text_RageLance": ("Lance", "Indigo Champion", "radio signal", "red Gyarados"),
    "HorizonSinnoh_GiftCutFirstText": ("Sinnoh's Champion", "myths", "Cut", "Forest Badge"),
    "HorizonSinnoh_GiftCutCandyText": ("Sinnoh's Champion", "myths", "Rare Candy"),
    "HorizonSinnoh_MuralIntroText": ("Cynthia", "mural", "Sinnoh Champion", "Old Charm"),
    "HorizonSinnoh_VeilstoneLookerText": ("Looker", "International Police", "investigating Team Galactic"),
    "HorizonM94_BuckText": ("I'm Buck", "Stark Mountain", "Magma Stone"),
    CAVE: ("former Hoenn Champion", "Wallace holds the League title"),
    WALLACE + "IntroSpeech": ("reigning Hoenn League Champion",),
    WALLACE + "RegionalChampion": ("Regional Champion", "Hoenn League Champion"),
    WALLACE + "WorldChampion": ("World Champion", "defend my Hoenn League title"),
}
SILENCE = {
    "HorizonKanto_Text_Red": "RED: ...", "HorizonKanto_Text_RedDefeat": "...",
    "HorizonWorld_REDIntro": "RED: ...", "HorizonWorld_REDDefenseIntro": "RED: ... ...",
    "HorizonWorld_REDDefeat": "... ...",
}
TRAINERS = {
    335: ("CHAMPION", "CHAMPION_WALLACE"), 804: ("CHAMPION", "STEVEN"),
    880: ("CHAMPION", "ELITE_FOUR_LANCE_FRLG"), 888: ("LEADER", "CHAMPION_RIVAL_FRLG"),
    893: ("CHAMPION", "RED"), 2927: ("CHAMPION", "STEVEN"),
}
ACTORS = {
    "EUSINE": (("MAP_JOHTO_BURNED_TOWER_B1F", "HorizonM84b_Eusine"),
               ("MAP_JOHTO_CIANWOOD_CITY", "HorizonM93_Eusine")),
    "BUCK": (("MAP_SINNOH_STARK_MOUNTAIN_ROOM1", "HorizonM94_Buck"),
             ("MAP_SINNOH_STARK_MOUNTAIN_ROOM3", "HorizonM94_Stone"),
             ("MAP_SINNOH_SURVIVAL_AREA_BATTLEGROUND", "HorizonM94_ClubBuck")),
}


def audit_dialogue(data, ids):
    start = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    font = data[start:start + 256]
    widths = {}
    texts = {}

    def record(label):
        raw = script_text(data, ids[label])
        widths[label] = measure(raw, font, label)
        texts[label] = flatten_text(raw)
        return texts[label]

    for label, phrases in DIALOGUE.items():
        if label == "HorizonM94_BuckText" and "HorizonM24_Stark" in ids:
            phrases = ("I'm Buck", "Team Galactic", "Magma Stone", "far north")
        text = record(label)
        require(all(p.casefold() in text.casefold() for p in phrases), f"{label}: missing role or clue in {text}")
    for label, expected in SILENCE.items():
        require(record(label) == expected, f"{label}: Red's silence changed")
    for key, (leader, badge) in STATUES.items():
        text = record(f"HorizonM102_{key}_Text")
        require(text.endswith(f"Leader {leader} - {badge} Badge"), f"{key}: {text}")
    return dict(widths=widths, texts=texts, labels=len(texts), lines=sum(map(len, widths.values())),
                peak_px=max(map(max, widths.values())))


def audit(rom, receipt, ids, maps):
    result = audit_dialogue(maps.rom, ids)
    result["world"] = audit_world(rom, receipt, ids, maps)
    world = receipt["conversion"]["m5_world"]
    count = trainer_table_count(world)
    # Pinned Trainer ABI. Skip unpopulated difficulty rows, including the sentinel.
    trainers = {}
    for tid, (role, portrait) in TRAINERS.items():
        banks = []
        for bank in range(3):
            address = ids["gTrainers"] + 52 * (bank * count + tid)
            party, cls, pic = read(maps.rom, "<8xI16xB3xB", address)
            if party:
                require((cls, pic) == (ids["TRAINER_CLASS_" + role], ids["TRAINER_PIC_" + portrait]),
                        f"Trainer {tid} bank {bank}: wrong class or portrait ({cls}, {pic})")
                banks.append(bank)
        require(banks, f"Missing trainer {tid}")
        trainers[tid] = dict(role=role, portrait=portrait, banks=banks)
    result["trainers"] = trainers

    actors = {}
    for name, bindings in ACTORS.items():
        gfx = ids["OBJ_EVENT_GFX_HORIZON_" + name]
        require(gfx not in (ids["OBJ_EVENT_GFX_JUAN"], ids["OBJ_EVENT_GFX_CAMPER"]), f"{name} placeholder")
        for room, script in bindings:
            row, = (r for r in maps.rows(room)[0] if r[-2] == ids[script])
            require(row[1] == gfx, f"{room} #{row[0]} has the wrong sprite")
            actors[script] = dict(map=room, script=script, local_id=row[0], gfx=gfx, x=row[2], y=row[3])
    result["actors"] = actors
    print(f"PASS {len(actors)} sprite bindings, {len(trainers)} trainers, {result['labels']} texts, "
          f"{result['lines']} lines, peak {result['peak_px']}px")
    return result


def live(rom, ids, maps, conversion, actors, out):
    """Stage progress and position. Use native interactions, battles and text printers."""
    world = conversion["m5_world"]
    cast = {row["script"]: row for row in world["overworld_actors"]}
    checks = []
    frames_written = []

    def capture(slug, label, *, speaker=None, key=A, frames=2400):
        game.wait(lambda: game.task("Task_DrawFieldMessage") is not None and game.literal_message_is(label),
                  slug, frames, key)
        if speaker:
            game.speaker(speaker)
        widths = capture_pages(game, shot, out, slug, label)
        require(game.literal_message_is(label), f"{slug}: displayed buffer changed")
        raw = script_text(maps.rom, ids[label])
        stops = raw.count(b"\xfa") + raw.count(b"\xfb")
        frames_written.extend(f"{slug}-p{i}.png" for i in range(1, stops + 1))
        frames_written.append(f"{slug}.png")
        checks.append(dict(case=slug, text=label, map=game.map_id, tile=game.tile(), widths=widths))
        print("PASS", slug, flush=True)

    def visit(slug, script, label):
        actor = actors[script]
        game.campaign_actor(actor)
        capture(slug, label, speaker=actor)
        game.settle(slug, 3600)

    def battle(slug, tid, title=None):
        game.wait(lambda: game.callback("CB2_InitBattle"), slug, 2400, A)
        actual = game.read("gTrainerBattleParameter", 16, 2)
        require(actual == tid, f"{slug}: expected trainer {tid}, got {actual}")
        if title:
            # Native battle messages separate the class and name with CHAR_NBSP.
            expected = dialogue_bytes(title)
            game.wait(lambda: expected in game.gba.read(ids["gDisplayedStringBattle"], 160)
                      .split(b"\xff", 1)[0].replace(b"\x39", b"\x00"), title, 4800)
            game.gba.step(100)
            picture(shot, out, slug)
            frames_written.append(f"{slug}.png")
        checks.append(dict(case=slug, trainer=tid, title=title))
        print("PASS", slug, tid, flush=True)

    with cartridge(rom, ids, out, "kanto", SinnohStoryGame) as (game, shot, _):
        game.begin(KANTO)
        game.grant_campaign_badges(KANTO, 7)
        game.at(("MAP_VIRIDIAN_CITY_GYM", 15, 21, UP))
        capture("kanto-statue", "HorizonM102_ViridianStatue_Text")
        game.settle("Viridian statue")
        game.prepare()
        game.campaign_actor(cast["HorizonKanto_Blue"])
        capture("k13-blue", "HorizonKanto_Text_Blue")
        battle("k13-viridian", 888)
        capture("k13-blue-summit", "HorizonKanto_Text_BlueTM", frames=18000)
        game.battle_win("Blue")
        require(game.badges()[KANTO] == 255, "Blue did not award the eighth badge")
        game.qualified_red_checkpoint()
        game.campaign_actor(cast["HorizonKanto_Red"])
        capture("k13-summit", "HorizonKanto_Text_RedWind")
        capture("k13-red", "HorizonKanto_Text_Red")
        battle("k13-summit-battle", 893)
        capture("k13-qualification", "HorizonKanto_Text_RedVictory", frames=18000)
        game.battle_win("Red")
        require(game.record()[13] == 7, "The summit victory did not complete qualification")
        for region, x, y, facing in (("Johto", 9, 16, DOWN), ("Kanto", 19, 16, DOWN), ("Hoenn", 8, 15, UP)):
            game.at(("MAP_HORIZON_WORLD_STADIUM_PLAZA", x, y, facing))
            capture("stadium-" + region.lower(), f"HorizonWorld_Plaza{region}Text")
            game.settle(region + " spectator")

    with cartridge(rom, ids, out, "johto", SinnohStoryGame) as (game, shot, _):
        game.begin(KANTO)
        game.campaign_flag(JOHTO, 199, True)  # Sudowoodo
        game.campaign_flag(JOHTO, 200, True)  # Burned Tower rival
        eusine = actors["HorizonM84b_Eusine"]
        game.campaign_actor(eusine)
        capture("j10-burned-tower", "HorizonM84b_Text_EusineAwakening", speaker=eusine)
        game.settle("Eusine's directions", 3600)
        require(game.flag(JOHTO, 201), "The beasts did not awaken")
        visit("j10-cianwood", "HorizonM93_Eusine", "HorizonM93_Eusine_BeforeText")
        game.campaign_actor(cast["HorizonM4_RageLance"])
        capture("j10-lake", "HorizonM4_Text_RageLance")
        game.settle("Lake of Rage")
        game.grant_campaign_badges(JOHTO, 8)
        game.campaign_actor(cast["HorizonM4_Lance"])
        capture("k13-indigo", "HorizonM4_Text_Lance")
        battle("k13-indigo-battle", 880)

    campaign, _, gifts = registries(conversion, maps, ids)
    with cartridge(rom, ids, out, "sinnoh", SinnohStoryGame) as (game, shot, _):
        game.begin(KANTO)
        game.campaign_actor(gifts["Cut"])
        capture("s09-eterna", "HorizonSinnoh_GiftCutFirstText", speaker=gifts["Cut"])
        game.settle("Cynthia's field guide")
        game.grant_campaign_badges(SINNOH, 4)
        game.campaign_flag(SINNOH, 137, True)
        game.campaign_actor(campaign["VeilstoneTag"])
        game.prepare()
        capture("s09-looker", "HorizonSinnoh_VeilstoneLookerText", frames=26000)
        game.staged(0, "HORIZON_LOOKER")
        game.settle("Looker")
        require(game.flag(SINNOH, 138), "The Veilstone rescue did not finish")
        game.campaign_flag(SINNOH, 143, True)
        game.campaign_flag(SINNOH, 144, True)
        game.give("HORIZON_SINNOH_OLD_CHARM")
        game.campaign_actor(campaign["Mural"])
        capture("s09-celestic", "HorizonSinnoh_MuralIntroText", speaker=campaign["Mural"])
        game.settle("Celestic mural")
        require(game.flag(SINNOH, 146), "The elder did not accept the Old Charm")
        game.grant_campaign_badges(SINNOH, 8)
        game.campaign_flag(SINNOH, 203, True)
        visit("s09-stark", "HorizonM94_Buck", "HorizonM94_BuckText")
        if "m24" in world:
            # Buck now gives the original stone speech only after winning the tag battle.
            actor = actors["HorizonM94_Stone"]
            game.campaign_actor(actor)
            game.prepare()
            game.set_fixture_moves((323, 0, 0, 0))  # Water Spout hits both opponents.
            game.write(ids["gParties"], game.party() * 3)
            game.write(ids["gPartiesCount"], bytes([3]))
            game.gba.press(A)
            game.yes("Buck's invitation", advance=True)
            select_tag_party(game)
            battle("s09-stark-tag", 3159)
            capture("s09-magma-stone", "HorizonM94_StoneText", speaker=actor, frames=30000)
            game.settle("Magma Stone")
        else:
            visit("s09-magma-stone", "HorizonM94_Stone", "HorizonM94_StoneText")
        visit("s09-battleground", "HorizonM94_ClubBuck", "HorizonM94_ReturnStoneText")

    with cartridge(rom, ids, out, "hoenn", SinnohStoryGame) as (game, shot, _):
        game.init_career(KANTO)
        game.prepare()
        game.at(("MAP_METEOR_FALLS_STEVENS_CAVE", 19, 4, UP))
        capture("h10-meteor-falls", CAVE)
        battle("h10-steven", 804, "CHAMPION STEVEN")
        game.battle_win("Steven")
        game.prepare()
        game.start_wallace()
        capture("h10-ever-grande", WALLACE + "IntroSpeech", key=0)
        battle("h10-wallace", 335, "CHAMPION WALLACE")
    # Ignore stale captures and diagnostic frames from previous runs in this directory.
    captures = {name: sha256((out / name).read_bytes()).hexdigest() for name in frames_written}
    require(len(captures) == len(frames_written), "Duplicate M10.5 capture name")
    return checks, captures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    ids = symbols(rom) | ids
    results = audit(rom, receipt, ids, maps)
    (args.out / "audit.json").write_text(json.dumps(results, indent=2) + "\n")
    if not args.audit_only:
        checks, captures = live(rom, ids, maps, receipt["conversion"], results["actors"], args.out)
        report = dict(build=rom.parent.name, checks=checks, captures=captures)
        (args.out / "live.json").write_text(json.dumps(report, indent=2) + "\n")
        print(f"PASS {len(checks)} live checks, {len(captures)} 3x captures")


if __name__ == "__main__":
    main()
