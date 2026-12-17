#!/usr/bin/env python3
"""Check M5 dialogue from linked object scripts and play representative conversations in mGBA."""

import argparse
from hashlib import sha256
from collections import Counter
import json
from pathlib import Path
import re
import struct

from gba_m5_verify import dialogue_lines
from gba_m9_verify import ROM_START, latest_bundle, linked_header_names, load_bundle, read, require

OAK = "MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB"
OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m10_4/m104"
BIRCH = "MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB"
MINE = "MAP_SINNOH_OREBURGH_MINE_B2F"
SANDGEM = "MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F"
VIOLET = "MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F"
SAFARI = "MAP_SAFARI_ZONE_SOUTH"
CORNER = "MAP_MAUVILLE_CITY_GAME_CORNER"
AIDES = {1: (1, 3, 11), 2: (3, 11, 10), 3: (2, 2, 10)}
# Kiyo (2981) is a scripted, retryable gift, not a trainerbattle_single.
TRAINERS = {
    "Kanto": set(range(979, 1201)),
    "Johto": {*range(858, 864), *range(2982, 3152)},
    "Sinnoh": {*range(1967, 1972), *range(2028, 2371)},
}
# Byte layout of trainerbattle in asm/macros/event.inc, including both opponents.
BATTLE = struct.Struct("<BBBHIIIBHIIIIIB")


class Scripts:
    """Resolve the linked script, including calls, conditional overrides and both arms of a fork."""

    def __init__(self, data, ids):
        self.data = data
        self.ops = {n: key[7:] for key, n in ids.items() if key.startswith("SCR_OP_")}
        self.sizes = {name: size for size, names in (
            (1, "LOCK LOCKALL FACEPLAYER RELEASE RELEASEALL WAITSTATE"),
            (2, "CALL_STD"),
            (3, "SPECIAL SETFLAG CHECKFLAG REMOVEOBJECT PLAYFANFARE"),
            (4, "BUFFERSPECIESNAME"),
            (5, "CHECKITEMSPACE SETVAR SPECIALVAR COPYVAR SETORCOPYVAR COMPARE_VAR_TO_VALUE COMPARE_VAR_TO_VAR"),
        ) for name in names.split()}

    def messages(self, address):
        """Return the first displayed literal on every path. Never scan data for plausible pointers."""
        found = []
        active = set()

        def walk(pc, stack):
            state = pc, stack
            require(state not in active and len(active) < 128, f"Script cycle at {pc:#x}")
            active.add(state)
            op = self.ops.get(read(self.data, "<B", pc)[0])
            if op in ("GOTO", "CALL", "GOTO_IF", "CALL_IF"):
                conditional = op.endswith("_IF")
                dest, = read(self.data, "<I", pc + 1 + conditional)
                resume = pc + 5 + conditional
                walk(dest, (*stack, resume) if op.startswith("CALL") else stack)
                if conditional:
                    walk(resume, stack)
            elif op == "RETURN" and stack:
                walk(stack[-1], stack[:-1])
            elif op == "LOAD_WORD":
                slot, text, cmd = read(self.data, "<BIB", pc + 1)
                require(slot == 0 and self.ops.get(cmd) == "CALL_STD", f"Not a msgbox at {pc:#x}")
                found.append(text)
            elif op == "MESSAGE":
                found.append(read(self.data, "<I", pc + 1)[0])
            elif op in self.sizes:
                walk(pc + self.sizes[op], stack)
            elif op != "END":
                raise ValueError(f"Unknown dialogue path {op} at {pc:#x} from {address:#x}")
            active.remove(state)

        walk(address, ())
        require(found, f"No message at {address:#x}")
        return found

    def battle(self, pc, *, callback=0):
        """Read a native single or double battle and its continuation script."""
        fields = read(self.data, BATTLE.format, pc)
        require(self.ops.get(fields[0]) == "TRAINERBATTLE" and fields[1] in (0x24, 0x25)
                and fields[6] == callback and not any(fields[7:-2]) and not fields[-1] and bool(fields[-2]) == (fields[1] == 0x25),
                f"Unexpected trainer battle layout at {pc:#x}")
        opponent, intro, defeat = fields[3:6]
        revisit, = self.messages(pc + BATTLE.size)
        return opponent, (intro, defeat, revisit) + ((fields[-2],) if fields[-2] else ())


def register(seen, text, owner):
    # Compare content rather than symbol/address identity. Line and page
    # changes, capitalization and whitespace cannot disguise a duplicate.
    key = " ".join(text.casefold().split())
    require(key and key not in seen, f"Duplicate dialogue {owner} and {seen.get(key)}: {text}")
    seen[key] = owner


def measure(data, font, where):
    require(not {0xFC, 0xFD}.intersection(data), f"{where}: unmeasured control code")
    widths = [sum(font[c] for c in line) for line in dialogue_lines(data)]
    require(0 < min(widths) <= max(widths) <= 208, f"{where}: widths {widths}")
    return widths


def check_desk(text, index):
    words = text.casefold()
    roles = (("trade club",), ("battle colosseum",), ("record", "wireless"))
    require(any(role in words for role in roles[index]) and not re.search(r"\b(trail|main road)\b", words),
            f"Wrong Johto desk {index + 1}: {text}")


def check_service(text):
    require("the link facilities are closed" not in text.casefold()
            and re.search(r"link|trade|record|wireless|battle", text, re.I),
            f"Missing Sinnoh desk role: {text}")


def audit(rom, receipt, ids, maps):
    from gba_m56_playtest import parse_all_elf_map_symbols
    from gba_m83_verify import GLYPHS
    from gba_m86_verify import flatten_text, script_text
    from gba_m102_verify import audit as audit_world, target

    world = audit_world(rom, receipt, ids, maps)
    data = maps.rom
    scripts = Scripts(data, ids)
    start = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    font = data[start:start + 256]
    measured, seen, trainers = {}, {}, {}
    counts = Counter()

    projections = receipt["conversion"]["m5_world"]
    donors = {(r["map"], r["local_id"]): r for key in ("kanto_parity", "johto_parity", "sinnoh_parity")
              for r in projections[key]["actors"]}
    authenticated = set()

    def record(owner, ptr, *, changed=True, provenance=None):
        raw = script_text(data, ptr)
        if provenance:
            require(sha256(raw).hexdigest() == provenance, f"{owner}: donor literal changed")
            raw = raw.replace(b"\xfd\x01", bytes([max(range(256), key=font.__getitem__)]) * 7)
            measured[owner] = measure(raw, font, owner)
        elif changed:
            require(all(c in GLYPHS or c in (0xFA, 0xFB, 0xFE) for c in raw), f"{owner}: unknown glyph")
            measured[owner] = measure(raw, font, owner)
        text = flatten_text(raw)
        key = " ".join(text.casefold().split())
        if not provenance or key not in authenticated:
            register(seen, text, owner)
        if provenance:
            authenticated.add(key)
        return text

    def actor(room, lid, xy=None):
        row = maps.rows(room)[0][lid - 1]
        require(row[0] == lid and (xy is None or row[2:4] == xy), f"Moved {room} #{lid}")
        return row[-2]

    def single(room, lid, xy=None):
        choices = scripts.messages(actor(room, lid, xy))
        donor = donors.get((room, lid))
        if donor and donor["dialogue"]:
            hashes = donor["dialogue"]
            expected = {ids[donor["script"] + "_" + phase]: h for phase, h in hashes.items()}
            if donor["policy"] == "choice":
                # messages() stops at the initial question. M14 plays both answers.
                require(choices == [ids[donor["script"] + "_Text"]], f"Wrong question {room} #{lid}")
                choices = list(expected)
            require(set(choices) == set(expected), f"Wrong resident branches {room} #{lid}")
            return [record(f"{room} #{lid} {ptr}", ptr, provenance=expected[ptr]) for ptr in choices][0]
        ptr, = choices
        return record(f"{room} #{lid}", ptr)

    names = {packed: name for name, packed in parse_all_elf_map_symbols(maps.elf).items()}
    fallback = scripts.messages(ids["HorizonM3_PalletNPC"])[0]
    for packed, header in linked_header_names(maps).items():
        room = names[packed]
        rows = maps.rows(room)[0]
        if header.startswith("Johto_") and header.endswith("_PokemonCenter_2F"):
            for i, x in enumerate((4, 8, 12)):
                check_desk(single(room, i + 1, (x, 6)), i)
                counts["Johto reception"] += 1
        if room.startswith("MAP_SINNOH_") and room.endswith(("_POKECENTER_2F", "_POKEMON_CENTER_2F")):
            desks = (2, 6, 10) if room == SANDGEM else (2,)
            require(len(rows) == len(desks), f"{room} template count changed")
            for lid, x in enumerate(desks, 1):
                require(rows[lid - 1][1] == ids["OBJ_EVENT_GFX_LINK_RECEPTIONIST"], f"{room} wrong desk")
                check_service(single(room, lid, (x, 2)))
                counts["Sinnoh reception"] += 1
        for lid, _, x, y, *_, script, flag in rows:
            if not script:
                continue
            pc = target(data, ids, script)
            require(pc not in (ids.get("HorizonSinnoh_Offline"), ids.get("HorizonM2b_LinkClosed")),
                    f"{room} #{lid} still uses the shared reception script")
            if "PALLET_TOWN" in room:
                require(pc != ids["HorizonM3_PalletNPC"], f"{room} #{lid} points to PalletNPC")
                # Only the three starter balls and Daisy's wall map are props.
                if (room == OAK and lid in (5, 6, 7)) or (room.endswith("_RIVALS_HOUSE") and lid == 2):
                    continue
                choices = scripts.messages(script)
                require(fallback not in choices, f"{room} #{lid} displays the Pallet fallback")
                if room == OAK and lid <= 3:
                    number = next(i for i, row in AIDES.items() if row == (lid, x, y))
                    states = ("Guest", "Before", "Theft", "Partner")
                    expected = [ids[f"HorizonM104_Aide{number}{state}_Text"] for state in states]
                    require(choices == expected, f"Aide {number} has incorrect progression")
                    for state, ptr in zip(states, choices, strict=True):
                        text = record(f"Aide {number} {state}", ptr)
                        require(("missing" in text.lower()) == (number == 3 and state == "Theft"),
                                f"Incorrect theft disclosure on {state}")
                else:
                    for idx, ptr in enumerate(dict.fromkeys(choices)):
                        record(f"{room} #{lid} branch {idx}", ptr, changed=False)
                counts["Pallet NPCs"] += 1
            if read(data, "<B", pc)[0] != ids["SCR_OP_TRAINERBATTLE"]:
                continue
            tid, = read(data, "<H", pc + 3)
            region = next((name for name, roster in TRAINERS.items() if tid in roster), None)
            if region:
                require(header.startswith(region + "_") if region != "Kanto" else header.endswith("_Frlg"),
                        f"Trainer {tid} has the wrong region on {room}")
                donor = donors.get((room, lid))
                require(donor and donor["id"] == tid, f"Unverified trainer {tid} on {room}")
                callback = ids[donor["script"] + "_Win"] if 1967 <= tid <= 1969 else 0
                _, pointers = scripts.battle(pc, callback=callback)
                require(len(pointers) == 3 + donor["double"], f"Wrong battle kind on {room}")
                phases = ("Intro", "Defeat", "After", "Refusal")[:len(pointers)]
                trainers.setdefault(tid, []).append([
                    record(f"{room} #{lid} {phase}", ptr, provenance=donor["dialogue"][phase])
                    for phase, ptr in zip(phases, pointers, strict=True)])
                counts[region] += 1

    missing = set.union(*TRAINERS.values()) - trainers.keys()
    require(not missing, f"Missing ordinary trainer bindings {sorted(missing)}")
    for row in receipt["conversion"]["m5_world"]["kanto_living"]["actors"]:
        if re.search(r"CONDOMINIUMS|SSANNE|SAFARI_ZONE|POKEMON_CENTER|MART$|MT_MOON", row["map"]):
            single(row["map"], row["local_id"], (row["x"], row["y"]))
            counts["Kanto residents"] += 1
    for row in projections["johto_parity"]["actors"]:
        if "id" not in row:
            single(row["map"], row["local_id"], (row["x"], row["y"]))
            counts["Johto residents"] += 1
    for row in projections["sinnoh_parity"]["actors"]:
        if "id" not in row and row["policy"] != "mart":
            single(row["map"], row["local_id"], (row["x"], row["y"]))
            counts["Sinnoh residents"] += 1
    for lid in (4, 5, 6):
        require("Machop" in single(MINE, lid), f"Missing Machop #{lid}")
        counts["Machop"] += 1
    for lid in (5, 6):
        single(SAFARI, lid)
        counts["Hoenn actors"] += 1
    for lid, role, menu in ((4, "doll", "Doll"), (9, "TM", "TM")):
        require(role in single(CORNER, lid), f"Mauville #{lid} wrong prize greeting")
        # Native lock, faceplayer and msgbox occupy ten bytes. Check that the
        # Coin Case test still leads to the correct menu after each greeting.
        pc = target(data, ids, actor(CORNER, lid))
        gate = read(data, "<BHHBHHBBI", pc + 10)
        require(gate == (ids["SCR_OP_CHECKITEM"], ids["ITEM_COIN_CASE"], 1,
                         ids["SCR_OP_COMPARE_VAR_TO_VALUE"], 0x800D, 1, ids["SCR_OP_GOTO_IF"], 1,
                         ids[f"MauvilleCity_GameCorner_EventScript_Choose{menu}PrizeMessage"]),
                f"Mauville #{lid} lost its native prize menu")
        counts["Hoenn actors"] += 1
    birch = scripts.messages(actor(BIRCH, 1))
    require(len(birch) == 3, "Birch aide lost a native state")
    for i, ptr in enumerate(birch):
        text = record(f"Birch aide {i}", ptr, changed=i != 0)
        require(("Route 101" in text) == (i != 0), "Incorrect Birch location hint")
    counts["Hoenn actors"] += 1
    require(Counter(len(trainers[k]) for k in TRAINERS["Kanto"]) == {1: 215, 2: 7}, "Invalid double pairs")
    require(Counter(len(trainers[k]) for k in TRAINERS["Johto"]) == {1: 173, 2: 3}, "Invalid Johto doubles")
    require(Counter(len(trainers[k]) for k in TRAINERS["Sinnoh"]) == {1: 337, 2: 11}, "Invalid Sinnoh doubles")
    require(counts == {"Kanto": 229, "Johto": 179, "Sinnoh": 359, "Sinnoh residents": 282, "Pallet NPCs": 10, "Kanto residents": 119,
                       "Johto residents": 128, "Johto reception": 30, "Sinnoh reception": 20, "Machop": 3, "Hoenn actors": 5},
            f"Unexpected dialogue coverage {counts}")
    result = dict(world=world, counts=counts, distinct_blocks=len(seen), trainers=trainers,
                  labels=len(measured), lines=sum(map(len, measured.values())),
                  peak_px=max(map(max, measured.values())), widths=measured)
    print(f"PASS {counts}, {len(measured)} measured texts, {result['lines']} lines, peak {result['peak_px']}px")
    return result


def live(rom, ids, maps, world, out):
    """Stage map/party checkpoints. Press A to speak, win the battle, then speak again."""
    from gba_m5_verify import A, JOHTO, KANTO, PROFESSORS, RIGHT, UP, train
    from gba_m8_verify import OpeningGame, capture_pages, face_resident
    from gba_m83_verify import position_for
    from gba_m86_verify import cartridge
    from gba_m102_verify import target

    checks = []
    scripts = Scripts(maps.rom, ids)

    def capture(slug, label, *, challenge=False):
        widths = capture_pages(game, shot, out, slug, label, key=A)
        require(game.literal_message_is(label), f"{slug} did not display the full linked text")
        checks.append(dict(case=slug, text=label, map=game.map_id, tile=game.tile(), widths=widths))
        print("PASS", slug, flush=True)
        if not challenge:
            game.settle(slug + " close")

    def talk(slug, room, lid, label, *, across=False, left=False):
        row = maps.rows(room)[0][lid - 1]
        x, y = row[2:4]
        if across:
            game.at((room, x, y + 2, UP))
            require(game.attribute((x, y + 1)) & 0xFF == 0x80, f"{slug} is not a service counter")
        elif left:
            game.at((room, x - 1, y, RIGHT))
        else:
            game.warp(room, x, y + 1)
            face_resident(game, maps.rom, room, lid, (x, y))
        require(not game.map_entry(game.tile()) & 0xC00, f"{slug} has a solid approach")
        capture(slug, label)

    def lab(state):
        for number, (lid, _, _) in AIDES.items():
            talk(f"kanto-aide{number}-{state.lower()}", OAK, lid, f"HorizonM104_Aide{number}{state}_Text")

    def battle(region, entry):
        name, tid = entry.get("name") or entry["identity"], entry["id"]
        slug = f"{region}-{tid}-{name.lower()}"
        position_for(game, entry)
        require(not game.map_entry(game.tile()) & 0xC00, f"{slug} has a solid approach")
        game.prepare_campaign_party()
        game.set_fixture_moves((406, 0, 0, 0))  # Dragon Pulse, no Gen IV immunity.
        capture(slug + "-intro", entry["script"] + "_Intro", challenge=True)
        game.wait(lambda: game.callback("CB2_InitBattle"), slug + " battle", 2400, A)
        require(game.read("gTrainerBattleParameter", 16, 2) == tid, f"{slug} wrong opponent")
        game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, slug + " send out", 4800, A)
        game.settle(slug + " victory", 18000)
        require(game.read("gBattleOutcome", 8) == 1, f"{slug} did not win")
        capture(slug + "-revisit", entry["script"] + "_After")

    def routes(region, *opponents):
        trainers = {entry["id"]: entry for entry in world[region + "_parity"]["actors"] if "id" in entry}
        for tid in opponents:
            battle(region, trainers[tid])

    with cartridge(rom, ids, out, "kanto", OpeningGame) as (game, shot, _):
        game.new_game(KANTO)
        lab("Before")
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 0)
        require(game.flag(KANTO, 208), "Oak's scene did not commit the theft")
        lab("Theft")
        # A pre-existing starter without the Kanto receipt must not imply a theft.
        game.campaign_flag(KANTO, 208, False)
        lab("Partner")
        game.campaign_flag(KANTO, 208, True)
        train(game)
        routes("kanto", 1139, 1145)
        for lid in range(1, 4):
            talk(f"sinnoh-sandgem-{lid}", SANDGEM, lid,
                 f"HorizonM104_SandgemTown_PokemonCenter_2F_Desk{lid}_Text", across=True)
        for lid in range(4, 7):
            talk(f"sinnoh-machop-{lid - 3}", MINE, lid, f"HorizonM85_OREBURGH_MINE_B2F_Resident{lid}_Text",
                 left=lid == 5)
        routes("sinnoh", 2075, 2076)
        for suffix in ("BirchAwayOnFieldwork", "BirchIsntOneForDeskWork"):
            talk("hoenn-" + suffix, BIRCH, 1, "LittlerootTown_ProfessorBirchsLab_Text_" + suffix)
        for n in (1, 2):
            talk(f"hoenn-worker-{n}", SAFARI, 4 + n, f"SafariZone_South_Text_AreaOffLimits{n}", left=True)
        talk("hoenn-dolls", CORNER, 4, "MauvilleCity_GameCorner_Text_ExchangeCoinsForPrizes", across=True)
        talk("hoenn-tms", CORNER, 9, "HorizonM104_TMText", across=True)

    with cartridge(rom, ids, out, "johto", OpeningGame) as (game, shot, _):
        game.new_game(JOHTO)
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 0)
        lab("Guest")
        for lid in range(1, 4):
            talk(f"johto-violet-{lid}", VIOLET, lid, f"HorizonM84_{VIOLET[4:]}_Desk{lid}_Text", across=True)
        train(game)
        from gba_m84_verify import clear_ordinary
        clear_ordinary(game, (*range(858, 864), 3051, 3052))
        routes("johto", 3051, 3052)
        for tid, room, lid, key in (
            (863, "ROUTE30", 1, "YOUNGSTER_JOEY"),
            (858, "SPROUT_TOWER_1F", 1, "SAGE_CHOW"),
            (859, "SPROUT_TOWER_2F", 1, "SAGE_NICO"),
            (860, "SPROUT_TOWER_3F", 3, "SAGE_JIN"),
            (861, "VIOLET_CITY_GYM", 2, "BIRD_ABE"),
            (862, "VIOLET_CITY_GYM", 3, "BIRD_ROD"),
        ):
            name = "MAP_JOHTO_" + room
            row = maps.rows(name)[0][lid - 1]
            require(scripts.battle(target(maps.rom, ids, row[-2]))[0] == tid, f"Wrong Johto actor for {key}")
            routes("johto", tid)
    return checks


def main():
    from gba_m4_kanto_verify import symbols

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
        checks = live(rom, ids, maps, receipt["conversion"]["m5_world"], args.out)
        (args.out / "live.json").write_text(json.dumps(checks, indent=2) + "\n")
        print(f"PASS {len(checks)} live interactions, {len(list(args.out.glob('*.png')))} 3x captures")


if __name__ == "__main__":
    main()
