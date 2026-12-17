"""M4 Johto travel and badge-policy contracts using the portable GBA rules."""

import os
import re
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine/gba"
sys.path.insert(0, str(ROOT / "tools"))
from ds_to_gba.johto import map_id
from ds_to_gba.johto_m4 import MAPS, packed_id


CONTRACT = r"""
#include <assert.h>
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m3.h"
#include "horizon_gba_m4.h"
#include "horizon_gba_trainer_ids.h"
#include "horizon_johto_maps.h"

enum { JOHTO, KANTO, HOENN, SINNOH };

static void CheckOpponentSlots(void)
{
    HorizonSave_InitNewGame(JOHTO);
    assert(HorizonM4_SetOpponentDefeated(JOHTO, 865, 1));
    assert(HorizonM4_SetOpponentDefeated(HOENN, 1, 1));
    for (u16 id = TRAINER_HORIZON_KANTO_FIRST; id <= TRAINER_HORIZON_KANTO_LAST; id++)
    {
        const u16 slot = id - TRAINER_HORIZON_KANTO_FIRST + 1;
        assert(!HorizonM4_GetOpponentDefeated(KANTO, id));
        assert(!HorizonM4_SetOpponentDefeated(JOHTO, id, 1));
        assert(!HorizonM4_SetOpponentDefeated(HOENN, id, 1));
        assert(HorizonM4_SetOpponentDefeated(KANTO, id, 1));
        assert(HorizonSave_GetTrainerDefeated(KANTO, slot));
        assert(!HorizonM4_GetOpponentDefeated(JOHTO, id));
        assert(!HorizonM4_GetOpponentDefeated(HOENN, id));
    }
    assert(HorizonM4_SetOpponentDefeated(KANTO, 1023, 0));
    assert(!HorizonSave_GetTrainerDefeated(KANTO, 143));
    assert(HorizonM4_GetOpponentDefeated(KANTO, 1024));
    assert(HorizonSave_GetTrainerDefeated(KANTO, 144));
    assert(HorizonSave_GetTrainerDefeated(KANTO, 1023));
    assert(!HorizonM4_SetOpponentDefeated(KANTO, TRAINER_HORIZON_KANTO_LAST + 1, 1));
    assert(!HorizonM4_SetOpponentDefeated(KANTO, 0, 1));
    assert(!HorizonSave_GetTrainerDefeated(KANTO, 0));
    for (u16 slot = 0; slot < HORIZON_SAVE_TRAINER_SLOTS_PER_REGION; slot++)
    {
        assert(HorizonSave_GetTrainerDefeated(JOHTO, slot) == (slot == 865));
        assert(HorizonSave_GetTrainerDefeated(HOENN, slot) == (slot == 1));
        assert(!HorizonSave_GetTrainerDefeated(SINNOH, slot));
    }
}

int main(void)
{
    const u16 olivine = HORIZON_MAP_JOHTO_OLIVINE_HARBOR;
    const u16 slateport = HORIZON_MAP_HOENN_SLATEPORT_HARBOR;
    const u16 home = HORIZON_MAP_JOHTO_NEW_BARK_ROOM;
    const u16 guest = HORIZON_MAP_HOENN_TRUCK;
    const u16 pallet = HORIZON_MAP_KANTO_PALLET;
    const u16 palletHouse = HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE;

    CheckOpponentSlots();
    HorizonSave_InitNewGame(JOHTO);
    assert(HorizonEntry_InitFresh());
    assert(HorizonEntry_Arrive(home));
    assert(!HorizonEntry_DiscoverPier(HORIZON_MAP_JOHTO_NEW_BARK));
    assert(!HorizonEntry_DiscoverPier(HORIZON_MAP_HOENN_ROUTE104));

    for (u8 badge = 0; badge < 4; badge++)
        assert(HorizonSave_GrantBadge(JOHTO, badge));
    assert(HorizonM3_GrantPass(JOHTO));
    assert(HorizonEntry_Arrive(palletHouse));
    assert(HorizonEntry_Arrive(guest));
    assert(HorizonEntry_CheckReturn(guest, home) == HORIZON_ENTRY_OK);
    assert(HorizonEntry_CheckReturn(guest, palletHouse) == HORIZON_ENTRY_INVALID);
    assert(HorizonEntry_CheckReturn(home, guest) == HORIZON_ENTRY_INVALID);
    assert(HorizonEntry_Check(guest, home) == HORIZON_ENTRY_INVALID);

    assert(HorizonEntry_DiscoverPier(olivine));
    assert(HorizonEntry_DiscoverPier(pallet));
    assert(HorizonEntry_CheckReturn(guest, olivine) == HORIZON_ENTRY_OK);
    assert(HorizonEntry_CheckReturn(guest, pallet) == HORIZON_ENTRY_INVALID);
    assert(HorizonEntry_Check(olivine, guest) == HORIZON_ENTRY_OK);
    assert(HorizonEntry_Check(olivine, slateport) == HORIZON_ENTRY_UNREACHED);
    assert(!HorizonEntry_DiscoverPier(slateport));
    assert(HorizonSave_SetFlag(HOENN, HORIZON_ENTRY_PROLOGUE, 1));

    /* A pre-D023 save can already have the old transfer marker. */
    const u32 oldDock = HorizonWorld_GetStableIdForMap(0, HORIZON_MAP_HOENN_ROUTE104);
    assert(HorizonSave_AddReachedTransfer(HOENN, oldDock));
    assert(HorizonEntry_RegionalDestination(HOENN) == guest);
    assert(HorizonEntry_DiscoverPier(slateport));
    assert(HorizonEntry_RegionalDestination(HOENN) == slateport);
    assert(HorizonEntry_CheckReturn(guest, olivine) == HORIZON_ENTRY_INVALID);
    assert(HorizonEntry_Check(olivine, guest) == HORIZON_ENTRY_UNREACHED);
    assert(HorizonEntry_Check(olivine, slateport) == HORIZON_ENTRY_OK);
    assert(HorizonEntry_Check(slateport, olivine) == HORIZON_ENTRY_OK);

    for (u8 badge = 0; badge < 8; badge++)
        assert(HorizonSave_GrantBadge(HOENN, badge));
    assert(!HorizonM4_HasIndigoLeagueBadges());
    for (u8 badge = 0; badge < 4; badge++)
        assert(HorizonSave_GrantBadge(KANTO, badge));
    assert(!HorizonM4_HasIndigoLeagueBadges());
    for (u8 badge = 4; badge < 8; badge++)
        assert(HorizonSave_GrantBadge(KANTO, badge));
    assert(HorizonM4_HasIndigoLeagueBadges());
    for (u8 badge = 0; badge < 8; badge++)
        assert(HorizonSave_ClearBadge(KANTO, badge));
    for (u8 badge = 4; badge < 8; badge++)
        assert(HorizonSave_GrantBadge(JOHTO, badge));
    assert(HorizonM4_HasIndigoLeagueBadges());

    const u16 border[] = {MAP_JOHTO_ROUTE26, MAP_JOHTO_ROUTE27, MAP_JOHTO_TOHJO_FALLS,
                          MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_JOHTO_VICTORY_ROAD_1F,
                          MAP_JOHTO_VICTORY_ROAD_2F, MAP_JOHTO_VICTORY_ROAD_3F,
                          MAP_JOHTO_INDIGO_PLATEAU};
    HorizonSave_GrantFieldAction(HORIZON_ACTION_SURF);
    assert(HorizonSave_ClearBadge(JOHTO, 3));
    for (unsigned i = 0; i < sizeof(border) / sizeof(border[0]); i++)
        assert(!HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, border[i] >> 8, border[i]));
    assert(HorizonSave_GrantBadge(KANTO, 4));
    for (unsigned i = 0; i < sizeof(border) / sizeof(border[0]); i++)
        assert(HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, border[i] >> 8, border[i]));
    assert(!HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, olivine >> 8, olivine));
    assert(HorizonSave_ClearBadge(KANTO, 4));
    assert(HorizonSave_GrantBadge(JOHTO, 3));
    for (unsigned i = 0; i < sizeof(border) / sizeof(border[0]); i++)
        assert(HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, border[i] >> 8, border[i]));
    HorizonSave_InitNewGame(JOHTO);
    for (u8 i = 0; i < 4; i++) HorizonSave_GrantBadge(JOHTO, i);
    for (u8 i = 0; i < 3; i++) HorizonSave_GrantBadge(HOENN, i);
    assert(!HorizonM4_RadioTowerOpen());
    assert(HorizonM4_BlocksJohtoTransition(MAP_JOHTO_GOLDENROD_CITY, MAP_JOHTO_RADIO_TOWER_1F));
    for (u8 i = 4; i < 7; i++) HorizonSave_GrantBadge(JOHTO, i);
    assert(HorizonM4_RadioTowerOpen());
    assert(!HorizonM4_BlocksJohtoTransition(MAP_JOHTO_GOLDENROD_CITY, MAP_JOHTO_RADIO_TOWER_1F));
    assert(!HorizonM4_RecordIndigoVictory());
    const u16 lockedMaps[] = {MAP_JOHTO_AZALEA_TOWN_GYM, MAP_JOHTO_ECRUTEAK_CITY_GYM,
        MAP_JOHTO_OLIVINE_CITY_GYM, MAP_JOHTO_MAHOGANY_TOWN_GYM,
        MAP_JOHTO_ROUTE44, MAP_JOHTO_DRAGONS_DEN_SHRINE, MAP_JOHTO_ROUTE37, MAP_JOHTO_ROCKET_HQ_B1F};
    const u8 keys[] = {HORIZON_M4_FLAG_PROTON, HORIZON_M4_FLAG_BEASTS, HORIZON_M4_FLAG_JASMINE,
        HORIZON_M4_FLAG_SIGNAL, HORIZON_M4_FLAG_ROCKET_CLIMAX, HORIZON_M4_FLAG_CLAIR,
        HORIZON_M4_FLAG_SUDOWOODO, HORIZON_M4_FLAG_RAGE};
    for (u8 i = 0; i < sizeof(keys); i++)
    {
        HorizonSave_SetFlag(HOENN, keys[i], 1);
        assert(HorizonM4_BlocksJohtoTransition(home, lockedMaps[i]));
        HorizonSave_SetFlag(JOHTO, keys[i], 1);
        assert(!HorizonM4_BlocksJohtoTransition(home, lockedMaps[i]));
    }
    HorizonSave_GrantBadge(JOHTO, 7);
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN);
    for (u16 trainer = 876; trainer <= 880; trainer++)
    {
        assert(!HorizonM4_RecordIndigoVictory());
        assert(HorizonSave_SetTrainerDefeated(JOHTO, trainer, 1));
    }
    assert(HorizonM4_RecordIndigoVictory());
    assert(HorizonM4_RecordIndigoVictory());
    assert(HorizonM4_HasIndigoVictory());
    assert(HorizonSave_GetQualificationMask() == 2);
    assert(HorizonSave_GetBadges(HOENN) == 7);
    assert(HorizonSave_GetBadges(JOHTO) == 255);
    return 0;
}
"""


class JohtoStoryContracts(unittest.TestCase):
    def test_campaign_flags_do_not_overlap_entry_or_alpha_receipts(self):
        header = (ENGINE / "include/horizon_gba_m4.h").read_text()
        flags = dict((name, int(value)) for name, value in
                     re.findall(r"#define HORIZON_M4_FLAG_(\w+) (\d+)", header))
        tm_base = flags.pop("TM_BASE")
        allocated = [*flags.values(), *range(tm_base, tm_base + 8)]
        self.assertEqual(len(allocated), len(set(allocated)))
        self.assertTrue(all(176 <= bit < 224 for bit in allocated))
        self.assertTrue(set(allocated).isdisjoint(range(184, 196)))

    def test_campaign_trainer_budget_and_authored_roles(self):
        from ds_to_gba.johto_story import TRAINERS, GYMS, BOSSES, ELITE
        authored = {t["name"]: t for t in json.loads((ROOT / "content/rules/trainers.json").read_text())["trainers"]}
        self.assertEqual(len(TRAINERS), 16)
        # M3 Barry owns slot 864. System flags must never serve as an extension.
        self.assertTrue(set(range(865, 865 + len(TRAINERS))).isdisjoint({864}))
        self.assertLess(865 + len(TRAINERS), 1024)
        for name in [g[0] for g in GYMS] + list(BOSSES) + list(ELITE) + ["Silver"]:
            roster = authored[name]
            self.assertEqual(len(roster["teams"]), 5)
            self.assertEqual(roster["region"], 0)
            role = "gym" if name in [g[0] for g in GYMS] else "champion" if name == "Lance" else "elite" if name in ELITE else "boss"
            self.assertEqual(roster["role"], role)

    def test_travel_and_badge_policy(self):
        with tempfile.TemporaryDirectory() as workspace:
            stage = Path(workspace)
            (stage / "horizon_m3_maps.h").write_text(
                "#define HORIZON_M3_KANTO_MAP_LIST(X)\n#define HORIZON_M3_SINNOH_MAP_LIST(X)\n"
            )
            maps = [(map_id(name), packed_id(index), 0x01000100 + index)
                    for index, (name, _, _) in enumerate(MAPS) if index > 1]
            (stage / "horizon_johto_maps.h").write_text(
                "#ifndef HORIZON_JOHTO_MAP_LIST\n"
                + "".join(f"#define {name} {packed:#06x}\n" for name, packed, _ in maps)
                + "#define HORIZON_JOHTO_MAP_LIST(X) "
                + " ".join(f"X({name}, {stable:#010x}u)" for name, _, stable in maps)
                + "\n#endif\n"
            )
            binary = stage / "johto"
            subprocess.run([
                os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                "-DHORIZON_HOST_TEST", "-DHORIZON_M3_HUB", "-DHORIZON_JOHTO_MAPS",
                "-DHORIZON_M4_HOENN", "-DHORIZON_M4_JOHTO_MAPS",
                "-I", ENGINE / "include", "-I", stage,
                *(ENGINE / f"horizon_gba_{name}.c" for name in
                  ("entry", "save", "world", "m3", "m4", "field_actions")),
                "-x", "c", "-", "-o", binary,
            ], input=CONTRACT, text=True, check=True)
            subprocess.run([binary], check=True)


class DonorActorManifestContracts(unittest.TestCase):
    def test_pinned_bank_identity_and_append_only_rooms(self):
        from ds_to_gba.johto_actors import MANIFEST, ACTORS
        self.assertEqual(MANIFEST['donor_commit'], '708163e10169173d2bbab252538231721d983155')
        self.assertEqual(packed_id(next(i for i, m in enumerate(MAPS) if m[0] == 'RadioTower_ObservationDeck')), 0x4e16)
        self.assertEqual(packed_id(next(i for i, m in enumerate(MAPS) if m[0] == 'GoldenrodCity_FlowerShop')), 0x4e17)
        self.assertEqual((ACTORS['Sudowoodo']['x'], ACTORS['Sudowoodo']['y']), (63, 22))
        self.assertEqual(ACTORS['Petrel']['map'], 'RocketHQ_B3F')
        self.assertEqual(ACTORS['Ariana']['map'], 'RocketHQ_B2F')
        self.assertEqual(len([n for n in ACTORS if n.startswith('Electrode')]), 6)
        self.assertTrue(ACTORS['Ferryman']['adaptation'])
        self.assertTrue(ACTORS['Tutor']['adaptation'])

    def test_invalid_required_scene_fails_instead_of_relocating_actor(self):
        from ds_to_gba.johto_actors import validate_actor
        m = dict(name='Test', width=5, height=5, blocks=[0x3407]*25,
                 warps=[dict(x=1, y=3)], connection_anchors=[])
        for x, y in ((1, 3), (1, 2), (3, 1), (3, 2)):
            m['blocks'][y * 5 + x] = 0x3000
        for x, y, reason in ((5, 1, 'out of bounds'), (1, 3, 'collides with warp'),
                             (2, 2, 'solid terrain'), (3, 1, 'no reachable interaction')):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                validate_actor(m, dict(actor='Required', x=x, y=y), [dict(x=x, y=y)])
