"""Preserve native Hoenn encounter choreography with M5 battle and reward rules."""

from dataclasses import dataclass

from .kanto_living_m5 import Dialogue
from .pilot import append


@dataclass(frozen=True)
class Encounter:
    room: str
    native: str
    species: tuple
    tier: tuple
    caught: str
    hide: str
    local_id: int
    withdrawal: str
    start: str = "BattleSetup_StartLegendaryBattle"
    lock: str = "all"
    weather: bool = False

    @property
    def label(self):
        return "HorizonM95_" + self.native

    @property
    def script(self):
        return f"{self.room}_EventScript_{self.native}"

    @property
    def prepare(self):
        return "HorizonM5_PrepareSouthernIslandBattle" if self.native == "Lati" else "HorizonM5_PrepareLegendaryBattle"


BOX_TIER = (70, 6, 85)
REGI_TIER = (40, 3, 82)
ENCOUNTERS = (
    Encounter("SkyPillar_Top", "Rayquaza", ("RAYQUAZA",), BOX_TIER, "FLAG_DEFEATED_RAYQUAZA",
              "FLAG_HIDE_SKY_PILLAR_TOP_RAYQUAZA_STILL", 2, "RAYQUAZA rises out of sight."),
    Encounter("MarineCave_End", "Kyogre", ("KYOGRE",), BOX_TIER, "FLAG_DEFEATED_KYOGRE",
              "FLAG_HIDE_MARINE_CAVE_KYOGRE", 1, "KYOGRE slips beneath the waves.", weather=True),
    Encounter("TerraCave_End", "Groudon", ("GROUDON",), BOX_TIER, "FLAG_DEFEATED_GROUDON",
              "FLAG_HIDE_TERRA_CAVE_GROUDON", 1, "GROUDON recedes into the magma.", weather=True),
    Encounter("DesertRuins", "Regirock", ("REGIROCK",), REGI_TIER, "FLAG_DEFEATED_REGIROCK",
              "FLAG_HIDE_REGIROCK", 1, "REGIROCK blends into the stone.", start="StartRegiBattle", lock=""),
    Encounter("IslandCave", "Regice", ("REGICE",), REGI_TIER, "FLAG_DEFEATED_REGICE",
              "FLAG_HIDE_REGICE", 1, "REGICE vanishes into the frost.", start="StartRegiBattle", lock=""),
    Encounter("AncientTomb", "Registeel", ("REGISTEEL",), REGI_TIER, "FLAG_DEFEATED_REGISTEEL",
              "FLAG_HIDE_REGISTEEL", 1, "REGISTEEL fades into the gloom.", start="StartRegiBattle", lock=""),
    Encounter("SouthernIsland_Interior", "Lati", ("LATIOS", "LATIAS"), (50, 3, 82), "FLAG_CAUGHT_LATIAS_OR_LATIOS",
              "FLAG_HIDE_SOUTHERN_ISLAND_UNCHOSEN_EON_DUO_MON", 2, "The Pokémon wings away.",
              start="BattleSetup_StartLatiBattle"),
)
GIRATINA_TIER = (47, 6, 85)
HARBOR = "LilycoveCity_Harbor"
EON_TICKET_TEXT = "CAPT. STERN left an EON TICKET\nhere for the HOENN CHAMPION."


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"M5 Hoenn overlay anchor changed: {old!r}")
    return source.replace(old, new)


def install_roamer(tree):
    path = tree / "src/roamer.c"
    source = path.read_text()
    include = '#include "roamer.h"\n'
    source = replace_once(source, include, include + """#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m4.h"
#endif
""")
    init = """    if (gSpecialVar_0x8004 == 0) // Red
        TryAddRoamer(SPECIES_LATIAS, 40);
    else
        TryAddRoamer(SPECIES_LATIOS, 40);
"""
    source = replace_once(source, init, """#ifdef HORIZON_M5_WORLD
    TryAddRoamer(gSpecialVar_0x8004 == 0 ? SPECIES_LATIAS : SPECIES_LATIOS, HorizonM5_HoennRoamerLevel());
#else
""" + init + "#endif\n")
    instance = """    SetMonData(mon, MON_DATA_STATUS, &status);
    SetMonData(mon, MON_DATA_HP, &ROAMER(roamerIndex)->hp);
"""
    source = replace_once(source, instance, """#ifdef HORIZON_M5_WORLD
    struct Roamer *roamer = ROAMER(roamerIndex);
    if (roamer->species == SPECIES_LATIAS || roamer->species == SPECIES_LATIOS)
    {
        u8 level = HorizonM5_HoennRoamerLevel();
        if (level > roamer->level)
        {
            u32 oldMaxHP = GetMonData(mon, MON_DATA_MAX_HP);
            CreateMonWithIVsPersonality(mon, roamer->species, level, roamer->ivs, roamer->personality);
            u32 newMaxHP = GetMonData(mon, MON_DATA_MAX_HP);
            u32 hp = min((u32)roamer->hp, oldMaxHP) * newMaxHP / oldMaxHP;
            roamer->level = level;
            roamer->hp = max(1, hp);
        }
    }
#endif
""" + instance)
    deactivate = "void SetRoamerInactive(u32 roamerIndex)"
    path.write_text(replace_once(source, deactivate, """#ifdef HORIZON_M5_WORLD
void HorizonM5_RestoreKnockedOutRoamer(u32 roamerIndex, struct Pokemon *mon)
{
    struct Roamer *roamer = ROAMER(roamerIndex);
    roamer->active = TRUE;
    roamer->hp = GetMonData(mon, MON_DATA_MAX_HP);
    roamer->statusA = 0;
    roamer->statusB = 0;
}
#endif

""" + deactivate))
    path = tree / "include/roamer.h"
    path.write_text(replace_once(path.read_text(), deactivate, """#ifdef HORIZON_M5_WORLD
void HorizonM5_RestoreKnockedOutRoamer(u32 roamerIndex, struct Pokemon *mon);
#endif
""" + deactivate))
    path = tree / "src/battle_main.c"
    source = path.read_text()
    start = source.index("        UpdateRoamerHPStatus(")
    end = source.index("            SetRoamerInactive(gEncounteredRoamerIndex);\n", start)
    original = source[start:end] + "            SetRoamerInactive(gEncounteredRoamerIndex);\n"
    path.write_text(replace_once(source, original, """#ifdef HORIZON_M5_WORLD
        struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][0];
        UpdateRoamerHPStatus(mon);
        if (gBattleOutcome == B_OUTCOME_CAUGHT)
            SetRoamerInactive(gEncounteredRoamerIndex);
        else if (gBattleOutcome == B_OUTCOME_WON || gBattleOutcome == B_OUTCOME_DREW)
            HorizonM5_RestoreKnockedOutRoamer(gEncounteredRoamerIndex, mon);
        ZeroEnemyPartyMons();
#else
""" + original + "#endif\n"))


def install_harbor(tree, dialogue):
    path = tree / "data/maps" / HARBOR / "scripts.inc"
    anchor = (f"\tgoto_if_unset FLAG_SYS_GAME_CLEAR, {HARBOR}_EventScript_FerryUnavailable\n"
              f"\tcall {HARBOR}_EventScript_GetEonTicketState\n")
    clear_gate, ticket_state = anchor.splitlines(keepends=True)
    path.write_text(replace_once(path.read_text(), anchor, clear_gate + """\t.ifdef HorizonM5Enabled
\tcall_if_unset FLAG_LATIOS_OR_LATIAS_ROAMING, HorizonM4_OfferRoamerChoice
\tcall_if_unset FLAG_ENABLE_SHIP_SOUTHERN_ISLAND, HorizonM95_OfferEonTicket
\t.endif
""" + ticket_state))
    dialogue.text("HorizonM95_EonTicketText", EON_TICKET_TEXT)
    return """HorizonM95_OfferEonTicket::
\tcheckitem ITEM_EON_TICKET
\tgoto_if_eq VAR_RESULT, TRUE, HorizonM95_EnableEonFerry
\tmsgbox HorizonM95_EonTicketText, MSGBOX_DEFAULT
\tgiveitem ITEM_EON_TICKET
\tgoto_if_eq VAR_RESULT, FALSE, Common_EventScript_ShowBagIsFull
HorizonM95_EnableEonFerry::
\tsetflag FLAG_ENABLE_SHIP_SOUTHERN_ISLAND
\treturn
"""


def preparation(species_operand, tier, special, failure):
    floor, offset, cap = tier
    return (f"\t{species_operand}\n"
            f"\tsetvar VAR_0x8005, {floor}\n"
            f"\tsetvar VAR_0x8006, {offset}\n"
            f"\tsetvar VAR_0x8007, {cap}\n"
            f"\tspecialvar VAR_RESULT, {special}\n"
            f"\tgoto_if_eq VAR_RESULT, 0, {failure}\n")


def battle(enc):
    label = enc.label
    lati = len(enc.species) == 2
    species = "copyvar VAR_0x8004, VAR_TEMP_4" if lati else f"setvar VAR_0x8004, SPECIES_{enc.species[0]}"
    body = label + "::\n" + preparation(species, enc.tier, enc.prepare, label + "_End")
    body += (f"\tsetflag FLAG_SYS_CTRL_OBJ_DELETE\n\tspecial {enc.start}\n"
             "\tclearflag FLAG_SYS_CTRL_OBJ_DELETE\n")
    if enc.weather:
        body += "\tsetvar VAR_TEMP_1, 0\n"
    body += ("\tspecialvar VAR_RESULT, GetBattleOutcome\n"
             f"\tgoto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, {label}_Caught\n"
             f"\tgoto_if_eq VAR_RESULT, B_OUTCOME_WON, {label}_Withdraw\n"
             f"\tgoto_if_eq VAR_RESULT, B_OUTCOME_RAN, {label}_Withdraw\n"
             f"\tgoto_if_eq VAR_RESULT, B_OUTCOME_PLAYER_TELEPORTED, {label}_Withdraw\n"
             f"\tgoto_if_eq VAR_RESULT, B_OUTCOME_MON_TELEPORTED, {label}_Withdraw\n"
             f"{label}_End::\n\trelease{enc.lock}\n\tend\n"
             f"{label}_Caught::\n\tsetflag {enc.caught}\n")
    if enc.weather:
        body += "\tsetvar VAR_SHOULD_END_ABNORMAL_WEATHER, 1\n"
    return body + (f"\tgoto {label}_End\n"
                   f"{label}_Withdraw::\n\tremoveobject VAR_LAST_TALKED\n"
                   f"\tmsgbox {label}_Text, MSGBOX_DEFAULT\n\tgoto {label}_End\n")


def overlay(enc, source):
    """Dispatch after the native cutscene, before the fixed-level battle."""
    lati = enc.native == "Lati"
    anchor = (f"\tcall_if_eq VAR_ROAMER_POKEMON, 0, {enc.room}_EventScript_SetLatiosBattleVars\n"
              if lati else f"\tsetwildbattle SPECIES_{enc.species[0]}, {enc.tier[0]}\n")
    if source.count(anchor) != 1:
        raise ValueError(f"{enc.room}: native battle anchor changed")
    start = source.index(anchor)
    end = source.index("\n\n", start)
    # The native battle return stays reachable only in the frozen profiles.
    source = (source[:start] + f"\t.ifdef HorizonM5Enabled\n\tgoto {enc.label}\n\t.else\n"
              + source[start:end] + "\n\t.endif" + source[end:])
    if lati:
        # Legacy Southern Island already records capture independently of KO.
        # A player who previously knocked it out can retry on this upgrade.
        defeat = f"\tgoto_if_set FLAG_DEFEATED_LATIAS_OR_LATIOS, {enc.room}_EventScript_Sign\n"
        if source.count(defeat) != 1:
            raise ValueError(f"{enc.room}: legacy defeat gate changed")
        source = source.replace(defeat, "\t.ifndef HorizonM5Enabled\n" + defeat + "\t.endif\n")
    return source


def install(tree):
    dialogue = Dialogue(tree)
    install_roamer(tree)
    scripts = [install_harbor(tree, dialogue)]
    for enc in ENCOUNTERS:
        path = tree / "data/maps" / enc.room / "scripts.inc"
        path.write_text(overlay(enc, path.read_text()))
        scripts.append(battle(enc))
        dialogue.text(enc.label + "_Text", enc.withdrawal + "\nLeave and return to try again.")
    path = tree / "data/scripts/horizon_m95_hoenn.inc"
    path.write_text("\t.ifdef HorizonM5Enabled\n" + "\n".join(scripts + dialogue.scripts) + "\n\t.endif\n")
    append(tree / "data/event_scripts.s", '\t.include "data/scripts/horizon_m95_hoenn.inc"')
    append(tree / "data/specials.inc", "\t.ifdef HorizonM5Enabled\n"
           "\tdef_special HorizonM5_PrepareSouthernIslandBattle\n\t.endif")
    return dict(text_labels=sorted(dialogue.texts), max_line_px=dialogue.max_width)
