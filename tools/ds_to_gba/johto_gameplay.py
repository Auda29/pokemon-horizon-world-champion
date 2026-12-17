"""Original Johto alpha scripts and their bindings to the converted terrain."""

from pathlib import Path

from .johto import CENTER_NURSE, CENTER_PC, constant

# New IDs fit the existing native trainer-flag range and are never renumbered.
TRAINERS = (
    ('SILVER', 'Silver', 'Rival', 'Brendan', ('Chikorita',)),
    ('FALKNER', 'Falkner', 'Leader', 'Bird Keeper', ('Pidgey', 'Pidgeotto')),
    ('HORIZON_ELDER_LI', 'Li', 'Gentleman', 'Gentleman', ('Bellsprout', 'Hoothoot', 'Bellsprout')),
    ('HORIZON_SAGE_CHOW', 'Chow', 'Gentleman', 'Gentleman', ('Bellsprout', 'Bellsprout')),
    ('HORIZON_SAGE_NICO', 'Nico', 'Gentleman', 'Gentleman', ('Bellsprout',)),
    ('HORIZON_SAGE_JIN', 'Jin', 'Gentleman', 'Gentleman', ('Bellsprout', 'Hoothoot')),
    ('HORIZON_BIRD_ABE', 'Abe', 'Bird Keeper', 'Bird Keeper', ('Spearow',)),
    ('HORIZON_BIRD_ROD', 'Rod', 'Bird Keeper', 'Bird Keeper', ('Pidgey', 'Pidgey')),
    ('HORIZON_YOUNGSTER_JOEY', 'Joey', 'Youngster', 'Youngster', ('Rattata',)),
)

# Local coordinates use the converted maps' origins. These are the authored
# placements, with IDs assigned in list order by mapjson.
OBJECTS = {
    'NewBarkTown': [(26, 16, 'SAILOR', 'Pier'), (11, 15, 'WOMAN_1', 'NewBarkAdvice')],
    'NewBarkTown_PlayersHouse_1F': [(6, 7, 'MOM', 'Mom')],
    'NewBarkTown_ElmsLab': [(6, 5, 'SCIENTIST_1', 'Elm'), (9, 12, 'SCIENTIST_2', 'Aide')],
    'NewBarkTown_ElmsHouse': [(7, 5, 'WOMAN_1', 'ElmFamily')],
    'NewBarkTown_NeighborsHouse': [(5, 5, 'WOMAN_1', 'Neighbor')],
    'Route29': [(24, 11, 'MAN_1', 'CatchingGuide')],
    'CherrygroveCity': [(54, 12, 'OLD_MAN', 'GuideGent')],
    'CherrygroveCity_House1': [(5, 5, 'MAN_1', 'CenterAdvice')],
    'CherrygroveCity_House2': [(5, 5, 'BOY_1', 'MartAdvice')],
    'Route30': [(8, 37, 'BOY_1', 'HORIZON_YOUNGSTER_JOEY')],
    'Route30_MrPokemonsHouse': [(9, 7, 'GENTLEMAN', 'MrPokemon'), (8, 7, 'SCIENTIST_1', 'Oak')],
    'Route30_BerryHouse': [(5, 5, 'MAN_1', 'BerryHouse')],
    'Route31': [(16, 12, 'BOY_1', 'VioletAdvice')],
    'Route31_Gatehouse': [(6, 6, 'MAN_2', 'VioletAdvice')],
    'VioletCity': [(31, 39, 'OLD_WOMAN', 'VioletAdvice')],
    'VioletCity_School': [(4, 4, 'MAN_2', 'School')],
    'VioletCity_House1': [(8, 6, 'MAN_1', 'Trade')],
    'VioletCity_Gym': [(15, 4, 'MAN_2', 'Falkner'), (12, 15, 'MAN_1', 'HORIZON_BIRD_ABE'),
                       (18, 11, 'MAN_1', 'HORIZON_BIRD_ROD')],
    'SproutTower_1F': [(5, 10, 'OLD_MAN', 'HORIZON_SAGE_CHOW'), (17, 24, 'OLD_WOMAN', 'TowerAdvice')],
    'SproutTower_2F': [(20, 13, 'OLD_MAN', 'HORIZON_SAGE_NICO')],
    'SproutTower_3F': [(12, 9, 'OLD_MAN', 'ElderLi'), (12, 12, 'BOY_1', 'TowerSilver'),
                      (18, 25, 'OLD_MAN', 'HORIZON_SAGE_JIN')],
}
for town in ('CherrygroveCity', 'VioletCity'):
    OBJECTS[town + '_PokemonCenter_1F'] = [(*CENTER_NURSE, 'NURSE', 'Nurse')]
    OBJECTS[town + '_PokemonCenter_2F'] = [(x, 6, 'NURSE', 'LinkClosed') for x in (4, 8, 12)]
    OBJECTS[town + '_Mart'] = [(3, 8, 'MAN_1', 'Clerk')]
OBJECTS['VioletCity_Mart'].append((6, 8, 'SCIENTIST_2', 'Assistant'))

SIGNPOSTS = {
    'NewBarkTown_PlayersHouse_2F': [(3, 8, 'Room')],
    'CherrygroveCity_PokemonCenter_1F': [(*CENTER_PC, 'Storage')],
    'VioletCity_PokemonCenter_1F': [(*CENTER_PC, 'Storage')],
}
TIPS = {
    'Room': ('Your journey begins in New Bark.',),
    'NewBarkAdvice': ('Elm works in the lab to the north.', 'Route 29 starts to the west.'),
    'ElmFamily': ('Elm sometimes works through lunch.', 'Have you been out to the routes?'),
    'Neighbor': ('If your team is tired, your Mom', 'will let you rest at home.'),
    'CatchingGuide': ('Weaken a wild Pokémon before', 'throwing a Poké Ball.'),
    'GuideGent': ('The Center and Mart are up ahead.', 'The north exit leads to Route 30.'),
    'CenterAdvice': ('A Center nurse restores HP and PP.', 'You can store Pokémon there, too.'),
    'MartAdvice': ('I stock up on Antidotes before', 'walking through tall grass.'),
    'VioletAdvice': ('Visit Sprout Tower before you', 'challenge the Violet Gym.'),
    'School': ('Pay attention to type matchups.', 'Switch partners when you need to.'),
    'TowerAdvice': ('Follow the stairs to the Elder.', 'His room is on the top floor.'),
}


def install_gameplay(tree: Path) -> None:
    scripts = (Path(__file__).with_name('johto_alpha.inc')).read_text(encoding='utf-8')
    for label, lines in TIPS.items():
        scripts += (f'\nHorizonM2b_{label}::\n'
                    f'\tmsgbox HorizonM2b_Text_{label}, MSGBOX_NPC\n\tend\n'
                    f'HorizonM2b_Text_{label}:\n\t.string "' + r'\n'.join(lines) + '$"\n')
    opponents = tree / 'include/constants/opponents.h'
    definitions, parties = [], []
    for index, (key, name, trainer_class, pic, species) in enumerate(TRAINERS, start=855):
        definitions.append(f'#define TRAINER_{key} {index}')
        party = f'\n\n=== TRAINER_{key} ===\nName: {name}\nClass: {trainer_class}\n' \
                f'Pic: {pic}\nGender: Male\nAI: Basic Trainer\n'
        for mon in species:
            party += f'\n{mon}\nLevel: 5\nIVs: 8 HP / 8 Atk / 8 Def / 8 SpA / 8 SpD / 8 Spe\n'
        parties.append(party)
        if key not in {'SILVER', 'FALKNER', 'HORIZON_ELDER_LI'}:
            scripts += (f'\n\t.ifndef HorizonM5Enabled\nHorizonM2b_{key}::\n'
                        f'\ttrainerbattle_single TRAINER_{key}, HorizonM2b_Text_TrainerIntro, '
                        'HorizonM2b_Text_TrainerDefeat\n'
                        '\tmsgbox HorizonM2b_Text_TrainerDefeat, MSGBOX_NPC\n\tend\n\t.endif\n')
    party_files = [tree / 'src/data/trainers.party']
    if (tree / 'test/horizon').is_dir():
        # TESTING uses trainer_control.party instead of the release database.
        party_files.append(tree / 'test/battle/trainer_control.party')
    for path in party_files:
        with path.open('a') as party_file:
            party_file.writelines(parties)
    text = opponents.read_text()
    anchor = '#define TRAINERS_COUNT_EMERALD     855'
    if text.count(anchor) != 1 or len(definitions) != 9:
        raise ValueError('Johto trainer IDs must fit the pinned Emerald trainer flag range')
    opponents.write_text(text.replace(anchor, '\n'.join(['#ifdef HORIZON_JOHTO_MAPS', *definitions,
                          '#define TRAINERS_COUNT_EMERALD     864', '#else', anchor, '#endif'])))
    (tree / 'data/scripts/horizon_johto_alpha.inc').write_text(scripts, encoding='utf-8')
    with (tree / 'data/event_scripts.s').open('a') as stream:
        stream.write('\n\t.include "data/scripts/horizon_johto_alpha.inc"\n')


def map_gameplay(m: dict, sole_approaches: set) -> tuple[list, list, str, str]:
    name = m['name']
    label = 'Johto_' + name
    objects = []
    anchors = {(w['x'], w['y']) for w in m['warps']}
    for x, y, graphics, script in OBJECTS.get(name, ()):
        if (x, y) in anchors | sole_approaches or m['blocks'][y * m['width'] + x] >> 10 != 12:
            raise ValueError(f'NPC at invalid position in {name}: {x},{y}')
        objects.append(dict(graphics_id='OBJ_EVENT_GFX_' + graphics, x=x, y=y, elevation=3,
                            movement_type='MOVEMENT_TYPE_FACE_DOWN', movement_range_x=0, movement_range_y=0,
                            trainer_type='TRAINER_TYPE_NONE', trainer_sight_or_berry_tree_id='0',
                            script=label + '_Nurse' if script == 'Nurse' else 'HorizonM2b_' + script, flag='0'))
    if name == 'NewBarkTown_PlayersHouse_1F':
        objects[0]['local_id'] = 'LOCALID_JOHTO_NEW_BARK_MOM'
    bgs = [dict(type='sign', x=x, y=y, elevation=0, player_facing_dir='BG_EVENT_PLAYER_FACING_ANY',
                script='HorizonM2b_' + script) for x, y, script in SIGNPOSTS.get(name, ())]
    hooks = []
    extra = ''
    music = 'MUS_LITTLEROOT'
    if name.endswith('_PokemonCenter_1F'):
        heal = 'HEAL_LOCATION_JOHTO_' + constant(name.removesuffix('_PokemonCenter_1F'))
        hooks.append(f'\tmap_script MAP_SCRIPT_ON_TRANSITION, {label}_SetRespawn\n')
        extra = (f'{label}_SetRespawn:\n\tsetrespawn {heal}\n\tend\n\n'
                 f'{label}_Nurse::\n\tsetvar VAR_0x800B, 1\n'
                 '\tcall Common_EventScript_PkmnCenterNurse\n\twaitmessage\n'
                 '\twaitbuttonpress\n\trelease\n\tend\n')
        music = 'MUS_POKE_CENTER'
    elif name.endswith('_PokemonCenter_2F'):
        music = 'MUS_POKE_CENTER'
    elif name == 'VioletCity':
        hooks.append('\tmap_script MAP_SCRIPT_ON_FRAME_TABLE, HorizonM2b_VioletOnFrame\n')
        music = 'MUS_RUSTBORO'
    elif name == 'VioletCity_Gym':
        music = 'MUS_GYM'
    elif name.startswith('SproutTower'):
        music = 'MUS_PETALBURG_WOODS'
    elif name.endswith('_Mart'):
        music = 'MUS_POKE_MART'
    elif name.startswith('Route') and '_' not in name:
        music = 'MUS_ROUTE101'
    elif name == 'CherrygroveCity':
        music = 'MUS_OLDALE'
    return objects, bgs, f'{label}_MapScripts::\n{"".join(hooks)}\t.byte 0\n\n{extra}', music
