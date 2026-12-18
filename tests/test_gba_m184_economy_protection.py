"""Asset-free checks for the M5 shop data and the actual PC release predicate."""

import ctypes
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from tools.ds_to_gba.pokedex_m164 import TRADES
from tools.ds_to_gba.regional_services_m5 import MART_TIERS
from tools.ds_to_gba.services_m163 import PRICE_TIERS, SHOPS, shop_prices
from tools.ds_to_gba.world_championship_m5 import MART_ITEMS

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "engine/gba/horizon_gba_m5.c").read_text()
FAMILIES = [line.split() for line in """
Bulbasaur Ivysaur Venusaur
Charmander Charmeleon Charizard
Squirtle Wartortle Blastoise
Chikorita Bayleef Meganium
Cyndaquil Quilava Typhlosion
Totodile Croconaw Feraligatr
Treecko Grovyle Sceptile
Torchic Combusken Blaziken
Mudkip Marshtomp Swampert
Turtwig Grotle Torterra
Chimchar Monferno Infernape
Piplup Prinplup Empoleon
Omanyte Omastar
Kabuto Kabutops
Aerodactyl
Lileep Cradily
Anorith Armaldo
Cranidos Rampardos
Shieldon Bastiodon
Porygon Porygon2 Porygon_Z
Manaphy Phione
Riolu Lucario
Togepi Togetic Togekiss
Tyrogue Hitmonlee Hitmonchan Hitmontop
""".upper().strip().splitlines()]


class Economy(unittest.TestCase):
    def test_native_audit_includes_every_stock_item(self):
        stock = set(" ".join(SHOPS.values()).split()).union(MART_ITEMS, *MART_TIERS.values())
        native = (ROOT / "tests/gba_native/test_horizon_m5_world.c").read_text()
        table = native.split('TEST("Horizon M18.4:', 1)[1].split("};", 1)[0]
        self.assertEqual(set(re.findall(r"ITEM_(\w+)", table)), stock)
        shop_tms = SOURCE.split("bool8 HorizonM5_IsShopTM", 1)[1].split("default:", 1)[0]
        self.assertEqual(set(re.findall(r"ITEM_(TM\d+)", shop_tms)), set(SHOPS["Machines"].split()))
        self.assertEqual(len([s for s in stock if s.endswith("_INCENSE")]), 9)
        self.assertTrue(all("LINKING_CORD" not in tier for level, tier in MART_TIERS.items() if level < 21))
        self.assertIn("LINKING_CORD", MART_TIERS[21])

    def test_guarded_generation_preserves_vanilla_price_branches(self):
        with tempfile.TemporaryDirectory() as folder:
            tree = Path(folder)
            path = tree / "src/data/items.h"
            path.parent.mkdir(parents=True)
            plain = "        .price = 100,"
            multi = "    #if I_PRICE >= GEN_7\n        .price = 200,\n    #else\n" + plain + "\n    #endif"
            items = {i: cost for cost, group in PRICE_TIERS.items() for i in group.split()}
            self.assertEqual(len(items), 36)
            self.assertEqual(items["LINKING_CORD"], 6000)
            path.write_text("".join(f"    [ITEM_{i}] =\n    {{\n{multi if i == 'KINGS_ROCK' else plain}\n    }},\n"
                                    for i in items))
            shop_prices(tree)
            generated = path.read_text()
            for defined in (False, True):
                text = subprocess.check_output(["cc", "-P", "-E", "-x", "c", "-DI_PRICE=4", "-DGEN_7=7",
                                                *(["-DHORIZON_M5_WORLD"] if defined else []), path], text=True)
                actual = dict(re.findall(r"\[ITEM_(\w+)\].*?\.price = (\d+)", text, re.S))
                self.assertEqual({name: int(n) for name, n in actual.items()},
                                 items if defined else dict.fromkeys(items, 100))
            self.assertIn(multi, generated)


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = [name for row in FAMILIES for name in row]
        cls.ids = {name: n for n, name in enumerate(names, 1)}
        enums = ", ".join("SPECIES_"+name for name in names)
        source = SOURCE[SOURCE.index("static const u16 sUniqueFamilies"):SOURCE.index("bool8 HorizonM5_IsQuestItem")]
        harness = """
typedef unsigned char u8, bool8;
typedef unsigned short u16;
typedef unsigned int u32;
enum { FALSE, TRUE, PARTY_SIZE=6, IN_BOX_COUNT=30, TOTAL_BOXES_COUNT=14, DAYCARE_MON_COUNT=2, B_TRAINER_PLAYER=0 };
enum { SPECIES_NONE, """ + enums + """ };
struct BoxPokemon { u16 species; };
struct Mon { struct BoxPokemon box; } gParties[1][6];
struct Save { struct { struct { struct BoxPokemon mon; } mons[2]; } daycare; } save, *gSaveBlock1Ptr=&save;
struct BoxPokemon boxes[14][30];
u8 caught[256];
#define ARRAY_COUNT(a) (sizeof(a)/sizeof((a)[0]))
#define GetBoxedMonPtr(b,p) (&boxes[b][p])
#define GetBoxMonData(m,field) ((m)->species)
#define SpeciesToNationalPokedexNum(i) (i)
#define GetSetPokedexFlag(i,op) caught[i]
"""
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name) / "policy.so"
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared", "-x", "c",
                        "-", "-o", lib], input=harness+source, text=True, check=True)
        cls.lib = ctypes.CDLL(str(lib))
        cls.lib.HorizonM5_IsLastUniqueFamilyMon.restype = ctypes.c_uint8

    def test_every_missing_dex_entry_and_alternate(self):
        party = (ctypes.c_uint16 * 6).in_dll(self.lib, "gParties")
        boxes = (ctypes.c_uint16 * 420).in_dll(self.lib, "boxes")
        daycare = (ctypes.c_uint16 * 2).in_dll(self.lib, "save")
        caught = (ctypes.c_uint8 * 256).in_dll(self.lib, "caught")

        def blocked():
            return self.lib.HorizonM5_IsLastUniqueFamilyMon(party, True, 0, 0, 0)

        self.assertFalse(blocked())
        party[0] = 200
        self.assertFalse(blocked())
        for family in FAMILIES:
            caught[:] = [1]*256
            for name in family:
                party[0] = self.ids[name]
                self.assertFalse(blocked(), name)
                for other in family:
                    caught[self.ids[other]] = 0
                    self.assertTrue(blocked(), (name, other))
                    for store, slot in ((party, 5), (boxes, 0), (boxes, 419), (daycare, 0), (daycare, 1)):
                        store[slot] = self.ids[other]
                        self.assertEqual(blocked(), other == "PHIONE", (name, other, slot))
                        store[slot] = 0
                    caught[self.ids[other]] = 1

    def test_trade_requests_exclude_unique_families(self):
        requests = {mon.upper() for _, _, mon, _, _ in TRADES.values()}
        self.assertEqual(len(requests), 6)
        self.assertTrue(requests.isdisjoint(self.ids))
