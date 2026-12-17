#!/usr/bin/env python3
"""Check M13.1 on a linked M5 bundle and exercise the real interactions in libmGBA."""

import argparse
from pathlib import Path
import struct
import tempfile

from gba_m3_verify import A, B, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import ROWAN_LAB
from gba_m9_verify import event_flag, latest_bundle, load_bundle, read, require
from gba_m85_verify import palette_count
from gba_m85b_verify import linked_actor
from gba_m86_verify import cartridge, flatten_text, script_text, text_width
from gba_m97_verify import audit_rematches
from gba_m102_verify import audit as audit_world
from gba_m103_verify import GATEHOUSE, J, K
from gba_m122_verify import Game


# Local ID, stand and direction on the final maps, independent of generator receipts.
FACE = {"UP": 0x07, "DOWN": 0x08, "LEFT": 0x09, "RIGHT": 0x0A}  # Emerald movement ABI
COUNTERS = [
    *((city + "_MART", 3 if city == "PEWTER_CITY" else 1, 2, 3, "RIGHT") for city in
      ("PEWTER_CITY", "CERULEAN_CITY", "VERMILION_CITY", "LAVENDER_TOWN", "FUCHSIA_CITY",
       "CINNABAR_ISLAND", "VIRIDIAN_CITY", "SAFFRON_CITY")),
    ("CELADON_CITY_DEPARTMENT_STORE_2F", 2, 1, 8, "DOWN"),
    ("CELADON_CITY_DEPARTMENT_STORE_2F", 3, 1, 6, "RIGHT"),
    ("CELADON_CITY_DEPARTMENT_STORE_3F", 1, 10, 9, "UP"),
    ("CELADON_CITY_DEPARTMENT_STORE_4F", 3, 3, 13, "UP"),
    ("CELADON_CITY_DEPARTMENT_STORE_5F", 3, 1, 7, "DOWN"),
    ("CELADON_CITY_DEPARTMENT_STORE_5F", 4, 1, 6, "RIGHT"),
    ("SSANNE_CAPTAINS_OFFICE", 1, 5, 4, "UP"),
    ("ROUTE5_SOUTH_ENTRANCE", 1, 1, 5, "RIGHT"),
    ("ROUTE6_NORTH_ENTRANCE", 1, 7, 5, "LEFT"),
    ("ROUTE11_EAST_ENTRANCE_1F", 2, 4, 10, "UP"),
    ("ROUTE12_NORTH_ENTRANCE_1F", 1, 1, 5, "RIGHT"),
    ("SILPH_CO_1F", 1, 3, 7, "DOWN"),
    ("PEWTER_CITY_MUSEUM_1F", 1, 16, 5, "LEFT"),
    ("CELADON_CITY_DEPARTMENT_STORE_1F", 1, 6, 10, "DOWN"),
    ("CELADON_CITY_RESTAURANT", 1, 12, 7, "DOWN"),
    ("CELADON_CITY_HOTEL", 1, 5, 4, "DOWN"),
    ("FUCHSIA_CITY_SAFARI_ZONE_ENTRANCE", 1, 7, 3, "LEFT"),
    ("FUCHSIA_CITY_SAFARI_ZONE_ENTRANCE", 2, 1, 6, "RIGHT"),
    ("CERULEAN_CITY_BIKE_SHOP", 1, 9, 3, "LEFT"),
    ("CELADON_CITY_GAME_CORNER", 1, 4, 2, "DOWN"),
    ("CELADON_CITY_GAME_CORNER", 2, 6, 2, "DOWN"),
    ("JOHTO_CIANWOOD_CITY_MART", 2, 8, 7, "DOWN"),
    ("JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL", 6, 6, 20, "LEFT"),
    ("JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL", 7, 6, 24, "LEFT"),
    ("SINNOH_SANDGEM_TOWN_MART", 1, 1, 3, "RIGHT"),
    ("SINNOH_MINING_MUSEUM", 5, 16, 5, "LEFT"),
    ("SINNOH_IRON_ISLAND", 1, 3, 22, "RIGHT"),
    ("SINNOH_FULLMOON_ISLAND", 1, 8, 21, "LEFT"),
    ("SINNOH_CANALAVE_HARBOR", 2, 9, 10, "RIGHT"),
]
MARTS = ("CHERRYGROVE_CITY", "VIOLET_CITY", "AZALEA_TOWN", "ECRUTEAK_CITY", "OLIVINE_CITY",
         "BLACKTHORN_CITY", "MAHOGANY_TOWN", "GOLDENROD_CITY", "CIANWOOD_CITY")


STORE = "MAP_SINNOH_VEILSTONE_STORE_"
SELLERS = (
    ("1F", 5, 1, 5, "RIGHT", 2, 5, LEFT),
    ("1F", 6, 0, 5, "DOWN", 0, 6, UP),
    ("2F", 5, 1, 5, "RIGHT", 3, 5, LEFT),
    ("2F", 6, 1, 6, "RIGHT", 3, 6, LEFT),
    ("3F", 4, 1, 5, "DOWN", 1, 6, UP),
    ("3F", 5, 1, 13, "UP", 1, 12, DOWN),
)


def audit_stores(maps, ids):
    from gba_m123_verify import terrain, TravelGraph
    mart = ids["HorizonSinnoh_Mart"]
    require(read(maps.rom, "<BI", mart) == (ids["SCR_OP_GOTO"], ids["HorizonM5_Mart"]), "Sinnoh Mart dispatch")
    require(all(row[-2] != mart for row in maps.rows(STORE+"B1F")[0]), "B1F inherited 1F sellers")
    for floor, lid, x, y, face, ax, ay, _ in SELLERS:
        room = STORE + floor
        objects = maps.rows(room)[0]
        row = objects[lid-1]
        # Morti encodes a one-tile Y range on 2F. FACE_RIGHT has no walk action.
        radius = 0x10 if floor == "2F" else 0
        require(row[:4] == (lid, ids["OBJ_EVENT_GFX_MART_EMPLOYEE"], x, y)
                and row[5:] == (FACE[face], radius, 0, 0, mart, 0), f"{room} #{lid} clerk")
        grid = terrain(maps, room)
        if floor == "2F":
            require(grid.tiles[2, y][1] == 0x80, f"{room} #{lid} counter")
        graph = TravelGraph(grid, {o[2:4] for o in objects}, False)
        require(grid.warp_points and all((ax, ay) in graph.reached(p) for p in grid.warp_points),
                f"{room} #{lid} unreachable clerk")
    print("PASS six Veilstone sellers from every entrance, two 2F counters and independent B1F")


def stores(g, conversion):
    from ds_to_gba.services_m163 import SHOPS
    from gba_m9_verify import setup_career
    from gba_m8_verify import picture
    setup_career(g)
    for seller, target in zip(SELLERS, ("Supplies", "Balls", "Battle", "Vitamins", "Machines", "Stones"), strict=True):
        floor, lid, _, _, _, x, y, facing = seller
        name = f"Veilstone {floor} clerk {lid} tier {target}"
        g.at((STORE + floor, x, y, facing))
        g.gba.press(A)
        g.wait(lambda: g.task("Task_ShopMenu") is not None, name, 1500)
        stock = [g.symbols["ITEM_" + item] for item in SHOPS[target].split()]
        address = g.read("sMartInfo", offset=8)
        require(address == g.symbols[f"HorizonM163_Stock{target}"] and
                read(g.maps.rom, f"<{len(stock)+1}H", address) == (*stock, 0), name)
        g.gba.press(A)
        g.wait(lambda: g.task("Task_BuyMenu") is not None, name, 2100)
        g.gba.step(45)
        picture(g.shot, g.out, f"veilstone-{floor}-{lid}")
        g.wait(lambda: g.task("Task_ShopMenu") is not None, name, 2400, B)
        g.wait(g.field_control, name, 1800, B)
        g.gba.step(30)
        require(g.object_tile(lid) == seller[2:4], name+" moved")
        g.record_case(name)


def audit(rom, receipt, ids, maps):
    # Reuse the full linked topology, native variable-cast and palette census.
    world = audit_world(rom, receipt, ids, maps)
    require(world["peak_obj"] <= 14, "OBJ palette budget")
    for room, local, x, y, direction in COUNTERS:
        row = maps.rows("MAP_" + room)[0][local - 1]
        require(row[0] == local and row[2:4] == (x, y)
                and row[5:7] == (FACE[direction], 0), f"{room} #{local}: {row}")
    for city in MARTS:
        actors = maps.rows("MAP_JOHTO_" + city + "_MART")[0]
        clerk, = (o for o in actors if o[-2] == ids["HorizonM2b_Clerk"])
        direction = "DOWN" if city in ("GOLDENROD_CITY", "CIANWOOD_CITY") else "RIGHT"
        require(clerk[1] == ids["OBJ_EVENT_GFX_MART_EMPLOYEE"]
                and clerk[5:7] == (FACE[direction], 0)
                and palette_count(maps.rom, ids, actors) <= 14, f"{city} clerk: {clerk}")
    print(f"PASS {len(COUNTERS) + len(MARTS)} fixed actors including nine Johto Mart employees")
    audit_stores(maps, ids)
    audit_rematches(maps.rom, ids)
    print("PASS eight unclaimed Hoenn TM paths precede the rematch question")
    for region, harbor in (("Johto", "Vermilion Harbor"), ("Kanto", "Olivine Harbor")):
        text = flatten_text(script_text(maps.rom, ids[K + region + "Entry"]))
        require(harbor in text and "ferry" in text and "pier" not in text, region + " ferry directions")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    story = receipt["conversion"]["m5_world"]
    labels = set(story["kanto_story"]["text_labels"]) | set(story["johto_story"]["text_labels"])
    labels.update(k for k in ids if k.startswith(("HorizonM92_BikeClerk_", "HorizonM97_")) and
                  (k.endswith("Text") or k.startswith("HorizonM92_BikeClerk_")))
    labels.update(("HorizonM8_Text_HostCoin", "HorizonM8_Text_AideRetry", "HorizonM5_HoennCandy",
                   "HorizonM5_RetryHM", "HorizonM5_RetryTM"))
    labels.update(k for k in ids if k.startswith(("HorizonSinnoh_Valor", "HorizonSinnoh_Gate",
                                                  "HorizonSinnoh_Library", "HorizonSinnoh_EternaBike",
                                                  "HorizonSinnoh_Rowan")) and k.endswith("Text"))
    sizes = {k: text_width(maps.rom, widths, ids, k) for k in labels}
    require(max(sizes.values()) <= 208, "Wide text: " + max(sizes, key=sizes.get))
    print(f"PASS {len(labels)} linked dialogue labels, peak {max(sizes.values())} px")


class Playtest(Game):
    def first(self, label):
        self.gba.press(A)
        self.wait(lambda: self.task("Task_DrawFieldMessage") is not None, label, 600)
        require(self.literal_message_is(label), "Wrong first message for " + label)

    def offer(self, label, pocket, item, bit, *, region=JOHTO, amount=1):
        def count():
            return self.item_count(self.symbols["POCKET_" + pocket], self.symbols["ITEM_" + item])

        def received():
            return event_flag(self, bit) if region is None else self.flag(region, bit)

        before = count()
        require(not received(), "Fixture already claimed " + label)
        self.first(label)
        require(count() == before and not received(), label + " arrived after delivery")
        self.wait(lambda: count() == before + amount, item + " delivery", 2400, A)
        require(not received(), label + " receipt preceded the item message")
        self.wait(received, label + " receipt", 2400, A)
        if region is None:
            self.yes("host offers return", accept=False, advance=True)
        self.settle(label, 2400)
        require(count() == before + amount and received(), item + " quantity or receipt")
        self.record_case(label)

    def defeated(self, trainer):
        self.run_fixture(struct.pack("<BH", self.symbols["SCR_OP_SETTRAINERFLAG"], trainer))

    def full_disc_case(self):
        ids = self.symbols
        pocket = ids["gBagPockets"] + 8 * ids["POCKET_TM_HM"]
        slots, packed = struct.unpack("<IH", self.gba.read(pocket, 6))
        capacity = packed & 0x3FF
        original = self.gba.read(slots, capacity * 4)
        key = self.gba.read16(self.gba.core, self.blocks()[1] + 0x44)
        # Fill every slot with a distinct TM, leaving Roost unowned.
        discs = [i for i in range(ids["ITEM_TM01"], ids["ITEM_TM01"] + capacity + 1)
                 if i != ids["ITEM_TM_ROOST"]]
        self.write(slots, b"".join(struct.pack("<HH", disc, key ^ 1) for disc in discs[:capacity]))
        return slots, original


def kanto(g, conversion):
    g.begin(KANTO)
    g.campaign_actor(conversion["m4_kanto"]["campaign"]["actors"]["RockSmash"])
    g.offer(K + "RockSmash", "TM_HM", "HM06", 189, region=KANTO)
    require(g.record()[404] & 32, "HM06 did not teach Rock Smash")
    g.campaign_flag(KANTO, 189, False)
    slots, original = g.campaign_bag_full()
    g.first(K + "BagFull")
    g.settle("full Items pocket")
    require(not g.flag(KANTO, 189), "Full bag consumed Hiker gift")
    g.record_case("Hiker full bag")
    g.write(slots, original)
    g.offer("HorizonM97_RockSmashCandyText", "ITEMS", "RARE_CANDY", 189, region=KANTO)
    g.talk(K + "RockSmashDone", forbidden="HorizonM97_RockSmashCandyText")
    g.campaign_flag(JOHTO, 225, False)
    g.stop("Vermilion ferry", GATEHOUSE, (11, 14), DOWN, 1, RIGHT, K + "JohtoEntry")


def johto(g, conversion):
    g.begin(JOHTO)
    actors = conversion["m5_world"]["johto_story"]["actors"]
    g.campaign_flag(JOHTO, 184, True)
    g.campaign_actor(dict(map="MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", x=3, y=10))
    g.offer("HorizonM8_Text_AideRetry", "ITEMS", "POTION", 185, amount=3)
    g.campaign_actor(actors["Cut"])
    g.offer("HorizonM4_Text_CutGift", "TM_HM", "HM01", 197)
    g.campaign_actor(dict(map="MAP_JOHTO_ROUTE30_BERRY_HOUSE", x=4, y=4))
    g.offer(J + "BerryOffer", "BERRIES", "ORAN_BERRY", 186)
    g.campaign_flag(JOHTO, 187, True)
    g.campaign_actor(actors["ElderLi"])
    g.defeated(857)
    g.offer(J + "FlashOffer", "TM_HM", "HM05", 195)
    g.campaign_flag(JOHTO, 195, False)
    g.offer(J + "FlashCandy", "ITEMS", "RARE_CANDY", 195)
    g.campaign_actor(actors["Falkner"])
    g.defeated(856)
    slots, original = g.full_disc_case()
    g.first("HorizonM2b_Text_ZephyrBadge")
    g.wait(lambda: g.literal_message_is(J + "FalknerTMOffer"), "TM offer after badge", 1800, A)
    g.wait(lambda: g.literal_message_is("HorizonM2b_Text_BagFull"), "full TM Case", 1800, A)
    g.settle("full TM Case")
    require(g.badges()[JOHTO] == 1 and not g.flag(JOHTO, 189), "Badge and TM must persist separately")
    g.record_case("Falkner full TM Case")
    g.write(slots, original)
    g.offer(J + "FalknerTMOffer", "TM_HM", "TM_ROOST", 189)
    g.campaign_flag(KANTO, 225, False)
    g.stop("Olivine ferry", GATEHOUSE, (20, 8), DOWN, 224, RIGHT, K + "KantoEntry")
    for count, signal, label in ((1, False, "RadioDoor"), (7, False, "PryceDoor"), (7, True, "IceDoor")):
        g.grant_campaign_badges(JOHTO, count)
        g.campaign_flag(JOHTO, 209, signal)
        g.stop("Mahogany " + label, "MAP_JOHTO_MAHOGANY_TOWN", (30, 12), RIGHT, 5, DOWN, J + label)


def hoenn(g, conversion):
    g.begin(KANTO)
    # PokéNav, already registered, Stone and Balance Badges.
    g.place("MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F", 2, 7, UP, flags=(0x862, 0xD8, 0x867, 0x86B))
    g.offer("HorizonM8_Text_HostCoin", "ITEMS", "AMULET_COIN", 0x85, region=None)
    g.place("MAP_RUSTBORO_CITY_GYM", 5, 3, UP, flags=(0xA5,))
    g.defeated(265)
    require(g.read("gPartiesCount", 8) == 1, "Expected one starter")
    g.first("HorizonM5_RematchPrompt")
    g.yes("accept rematch", advance=True)
    g.wait(lambda: g.literal_message_is("RustboroCity_Gym_Text_RoxanneRematchNeedTwoMons"),
           "Roxanne refuses one Pokémon", 900)
    g.settle("Roxanne refusal")
    g.record_case("one-mon rematch rejection")


def sinnoh(g, conversion):
    g.begin(KANTO)
    g.campaign_flag(SINNOH, 228, True)
    for bit, label in ((147, "ValorCavern"), (149, "ValorAcuity"), (150, "GateDepot"), (197, "GateSpring"), (198, "GateRowan")):
        g.campaign_flag(SINNOH, bit, True)
        g.stop("Valor " + label, "MAP_SINNOH_VALOR_LAKEFRONT", (52, 39), RIGHT, 224, LEFT,
               "HorizonSinnoh_" + label + "Text")
        if bit in (149, 150):
            actor = "LibraryAssistant" if bit == 149 else "LibraryBarry"
            entry = conversion["m4_sinnoh_runtime"]["campaign_registry"]["actors"][actor]
            g.campaign_actor(linked_actor(entry, conversion, g.maps, g.symbols))
            g.first("HorizonSinnoh_" + actor + "ProgressText")
            g.settle(actor)
            g.record_case(actor + " mid-crisis")
        if bit == 197:
            g.at(ROWAN_LAB)
            g.talk("HorizonSinnoh_RowanRevisitText", forbidden="HorizonM3_Text_RowanDone")
            g.record_case("Rowan before Sendoff Spring")
    g.at(ROWAN_LAB)
    g.first("HorizonSinnoh_RowanDebriefIntroText")
    # Both Orb deliveries and their fanfares follow the debrief.
    g.settle("Rowan debrief and Orbs", 7200)
    require(g.flag(SINNOH, 199), "Debrief did not open Sunyshore")
    g.talk("HorizonSinnoh_RowanDebriefDoneText", forbidden="HorizonM3_Text_RowanDone")
    g.record_case("Rowan debrief and revisit")


def bikes(g, conversion):
    g.begin(JOHTO)
    g.campaign_actor(dict(map="MAP_JOHTO_GOLDENROD_CITY_BIKE_SHOP", x=6, y=4))
    ids = g.symbols
    mach, acro = ids["ITEM_MACH_BIKE"], ids["ITEM_ACRO_BIKE"]

    def owned():
        return tuple(g.item_count(ids["POCKET_KEY_ITEMS"], item) for item in (mach, acro))

    prefix = "HorizonM92_BikeClerk_"
    for intro, bike, expected in (("First", "Mach", (1, 0)), ("Text", "Acro", (0, 1)), ("Text", "Mach", (1, 0))):
        g.first(prefix + intro)
        g.yes("bike offer", advance=True)
        g.wait(lambda: g.literal_message_is(prefix + bike), "bike confirmation", 900)
        g.settle("bike delivery")
        require(owned() == expected, "Wrong bike after " + intro)
        g.record_case(intro + " to " + bike)
    g.run_fixture(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], acro, 1))
    g.first(prefix + "Both")
    g.settle("both bikes")
    require(owned() == (1, 1), "Legacy dual ownership changed")
    g.record_case("both bikes retained")


CASES = (kanto, johto, hoenn, sinnoh, bikes, stores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--case", choices=["audit", *(case.__name__ for case in CASES)])
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    if args.case in (None, "audit"):
        audit(rom, receipt, ids, maps)
    ids = symbols(rom) | ids
    results = []
    with tempfile.TemporaryDirectory(prefix="m131-") as work:
        out = args.out or Path(work)
        out.mkdir(exist_ok=True, parents=True)
        for case in CASES:
            if args.case in (None, case.__name__):
                with cartridge(rom, ids, out, case.__name__, Playtest) as (game, shot, _):
                    game.results, game.widths = results, {}
                    game.maps, game.out, game.shot = maps, out, shot
                    case(game, receipt["conversion"])
    print(f"M13.1: {len(results)} live checks passed")


if __name__ == "__main__":
    main()
