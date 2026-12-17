"""Asset-free M17.3 quest policy and tracked-file regressions."""

import ctypes
import itertools
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import gba_check

ROOT = Path(__file__).resolve().parents[1]
ITEMS = "ROOT_FOSSIL CLAW_FOSSIL HELIX_FOSSIL DOME_FOSSIL OLD_AMBER SKULL_FOSSIL ARMOR_FOSSIL ODD_KEYSTONE".split()


class QuestPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Compile the actual M5 predicates against small in-memory stores. Native
        # and cartridge tests separately exercise encryption and real slot counts.
        source = (ROOT / "engine/gba/horizon_gba_m5.c").read_text()
        start = source.index("bool8 HorizonM5_IsQuestItem(")
        end = source.index("u16 HorizonM5_CanReceiveJohtoShare(", start)
        fixture = """
typedef unsigned char u8, bool8;
typedef unsigned short u16;
enum { FALSE, TRUE };
enum { ITEM_NONE, """ + ", ".join("ITEM_"+name for name in ITEMS) + """ };
enum { SPECIES_NONE, SPECIES_LILEEP, SPECIES_ANORITH };
enum { FLAG_CHOSE_ROOT_FOSSIL, FLAG_CHOSE_CLAW_FOSSIL, FLAG_HIDE_DESERT_UNDERPASS_FOSSIL };
enum { VAR_FOSSIL_RESURRECTION_STATE, VAR_WHICH_FOSSIL_REVIVED };
enum { B_TRAINER_PLAYER, TOTAL_BOXES_COUNT=14, IN_BOX_COUNT=30, DAYCARE_MON_COUNT=2, PARTY_SIZE=6 };
#define min(a,b) ((a)<(b) ? (a) : (b))
enum { MON_DATA_SPECIES, MON_DATA_SANITY_HAS_SPECIES, MON_DATA_HELD_ITEM };
struct BoxPokemon { u16 species, item; };
struct Save { struct { struct { struct BoxPokemon mon; } mons[2]; } daycare; } save, *gSaveBlock1Ptr=&save;
struct BoxPokemon boxes[14][30], gParties[1][PARTY_SIZE];
u8 gPartiesCount[]={PARTY_SIZE};
u16 flags[3], vars[2], caught[3], bag, pc, gSpecialVar_0x8004, gSpecialVar_0x8005;
#define FlagGet(i) flags[i]
#define VarGet(i) vars[i]
#define CheckBagHasItem(id,n) (bag==(id))
#define CheckPCHasItem(id,n) (pc==(id))
#define GetSetPokedexFlag(id,mode) caught[id]
#define SpeciesToNationalPokedexNum(id) (id)
#define GetMonData(m,f) ((f)==MON_DATA_HELD_ITEM ? (m)->item : (m)->species)
#define GetBoxMonData(m,f) GetMonData(m,f)
#define GetBoxMonDataAt(b,s,f) GetMonData(&boxes[b][s],f)
"""
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name) / "policy.so"
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                        "-x", "c", "-", "-o", lib], input=fixture + source[start:end], text=True, check=True)
        cls.lib = ctypes.CDLL(str(lib))
        cls.lib.HorizonM5_IsQuestItem.restype = ctypes.c_uint8
        cls.lib.HorizonM5_NeedsQuestItem.restype = ctypes.c_uint16
        cls.lib.HorizonM5_MissingHoennFossil.restype = ctypes.c_uint16

    def words(self, name, size):
        return (ctypes.c_uint16 * size).in_dll(self.lib, name)

    def test_earned_pending_and_caught(self):
        for root, claw, hide, lileep, anorith in itertools.product(range(2), repeat=5):
            self.words("flags", 3)[:] = root, claw, hide
            self.words("caught", 3)[:] = 0, lileep, anorith
            for state, which in itertools.product(range(3), repeat=2):
                self.words("vars", 2)[:] = state, which
                earned = {i for i in (1, 2) if (root, claw)[i-1]}
                if earned and hide:
                    earned = {1, 2}
                if state:
                    earned.discard(which)
                expected = sorted(i for i in earned if not (lileep, anorith)[i-1])
                self.assertEqual(self.lib.HorizonM5_MissingHoennFossil(), expected[0] if expected else 0,
                                 (root, claw, hide, lileep, anorith, state, which))

    def test_party_count_bounds(self):
        count = ctypes.c_uint8.in_dll(self.lib, "gPartiesCount")
        party = self.words("gParties", 12)
        self.words("gSpecialVar_0x8004", 1)[0] = 1
        self.words("gSpecialVar_0x8005", 1)[0] = 0
        party[-2:] = [1, 1]
        try:
            for size in (0, 5, 6, 7, 255):
                count.value = size
                self.assertEqual(self.lib.HorizonM5_NeedsQuestItem(), size < 6, size)
        finally:
            count.value = 6
            party[-2:] = [0, 0]

    def test_protection_and_all_stores(self):
        self.words("gSpecialVar_0x8005", 1)[0] = 0
        self.assertFalse(self.lib.HorizonM5_IsQuestItem(0))
        self.assertFalse(self.lib.HorizonM5_IsQuestItem(9))
        for item, name in enumerate(ITEMS, 1):
            self.assertTrue(self.lib.HorizonM5_IsQuestItem(item), name)
            self.words("gSpecialVar_0x8004", 1)[0] = item
            for store, size in (("bag", 1), ("pc", 1), ("gParties", 12), ("boxes", 840), ("save", 4)):
                with self.subTest(item=name, store=store):
                    slots = self.words(store, size)
                    slots[-1] = item
                    if store in ("boxes", "save"):
                        self.assertTrue(self.lib.HorizonM5_NeedsQuestItem(), "empty slot")
                    if size > 1:
                        slots[-2] = 1
                    self.assertFalse(self.lib.HorizonM5_NeedsQuestItem())
                    slots[:] = [0]*size
                    self.assertTrue(self.lib.HorizonM5_NeedsQuestItem())

    def test_menu_hooks(self):
        diff = (ROOT / "patches/gba/11_world_championship_m5.patch").read_text()
        self.assertIn("if (HorizonM5_IsQuestItem(gSpecialVar_ItemId) || GetItemPrice(", diff)
        self.assertIn("if (!GetItemImportance(item) && !HorizonM5_IsQuestItem(item))", diff)
        self.assertIn("gBagMenu->contextMenuItemsPtr = sContextMenuItems_Give;", diff)


class TrackedHygiene(unittest.TestCase):
    def test_forbidden_elf(self):
        self.assertIn(".elf", gba_check.FORBIDDEN_SUFFIXES)
        for path in ("game.elf", "build/DEBUG.ELF"):
            with patch.object(subprocess, "check_output", return_value=b"source.c\0"+path.encode()+b"\0"):
                with self.assertRaisesRegex(SystemExit, "Forbidden private/binary") as failure:
                    gba_check.check_tracked_hygiene()
                self.assertIn(path, str(failure.exception))
