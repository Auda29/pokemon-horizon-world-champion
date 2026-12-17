"""M4-only Johto campaign. Called after the frozen legacy converters."""
import json
import re
from . import pilot
from .johto import map_id
from .m3 import object_event
from .johto_actors import ACTORS
from .johto_m4_rooms import CIANWOOD_SWITCH

GYMS = (
    ('Falkner', 'VioletCity_Gym', 'ROOST', 'Zephyr', None),
    ('Bugsy', 'AzaleaTown_GymArena', 'U_TURN', 'Hive', 'PROTON'),
    ('Whitney', 'GoldenrodCity_Gym', 'ATTRACT', 'Plain', None),
    ('Morty', 'EcruteakCity_Gym', 'SHADOW_BALL', 'Fog', 'BEASTS'),
    ('Chuck', 'CianwoodCity_Gym', 'FOCUS_PUNCH', 'Storm', None),
    ('Jasmine', 'OlivineCity_Gym', 'IRON_TAIL', 'Mineral', 'JASMINE'),
    ('Pryce', 'MahoganyTown_GymLeaderRoom', 'ICE_BEAM', 'Glacier', 'SIGNAL'),
    ('Clair', 'BlackthornCity_Gym', 'DRAGON_CLAW', 'Rising', 'ROCKET_CLIMAX'),
)
BOSSES = ('Proton', 'Petrel', 'Ariana', 'Archer')
ELITE = ('Will', 'Koga', 'Bruno', 'Karen', 'Lance')
DUEL_SCENES = {
    'Will': ('SIDNEY', r'Will: Can you see the move\nbefore it happens?', 'You saw right through me.'),
    'Koga': ('NINJA_BOY', r'Koga: One opening is enough.\nTry to keep your guard up.', 'I left myself wide open.'),
    'Bruno': ('BLACK_BELT', r'Bruno: My team trains on stone.\nLet us see what you can break!', 'Your footing never faltered.'),
    'Karen': ('GLACIA', r'Karen: I know what my team can do.\nDo you know yours as well?', 'You know your partners well.'),
    'Lance': ('STEVEN', r'Lance: You have come far.\nNow face my dragons!', 'The Indigo title is yours.'),
    'Clair': ('WINONA', r'Clair: My dragons know no fear.\nCan your team face them?', 'You earned a trial at the Den.'),
    'Archer': ('MAXIE', r'Archer: The signal is still live.\nI will keep it on the air!', 'The broadcast ends here.'),
}
FEMALE = {'Whitney', 'Jasmine', 'Clair', 'Ariana', 'Karen'}
PORTRAITS = {
    'Bugsy': 'Bug Catcher', 'Whitney': 'Beauty', 'Morty': 'Psychic M',
    'Chuck': 'Black Belt', 'Jasmine': 'Lady', 'Pryce': 'Expert M',
    'Clair': 'Cooltrainer F', 'Proton': 'Magma Admin', 'Petrel': 'Magma Admin',
    'Ariana': 'Aqua Admin F', 'Archer': 'Magma Admin', 'Will': 'Psychic M',
    'Koga': 'Expert M', 'Bruno': 'Black Belt', 'Karen': 'Cooltrainer F',
    'Lance': 'Dragon Tamer',
}
TRAINERS = tuple(g[0] for g in GYMS[1:]) + BOSSES + ELITE
PICKUPS = (
    ('Cut', 'IlexForest', 0, 'CUT'),
    ('Surf', 'EcruteakCity_DanceTheater', 2, 'SURF'),
    ('Fly', 'CianwoodCity', 1, 'FLY'),
    ('Strength', 'Route42', 3, 'STRENGTH'),
    ('RockSmash', 'Route36', 5, 'SMASH'),
    ('Whirlpool', 'RocketHQ_B2F', 8, 'WHIRLPOOL'),
    ('Waterfall', 'IcePath_1F', 6, 'WATERFALL'),
)


def install(tree, maps):
    by_name = {m['name']: m for m in maps}
    # Reserve an existing save variable so the arrival trigger survives the warp.
    path = tree / 'include/constants/vars.h'
    path.write_text(path.read_text().replace('VAR_UNUSED_0x404E', 'VAR_HORIZON_INDIGO_SAVE_PENDING'))
    header = (tree / 'include/horizon_gba_m4.h').read_text()
    flags = dict(re.findall(r'#define (HORIZON_M4_FLAG_\w+) (\d+)', header))
    definitions = [f'.set {key}, {value}' for key, value in flags.items()]
    specials = ('CountJohtoBadges', 'RadioTowerOpen', 'JohtoGift', 'GrantJohtoBadge', 'IndigoBegin', 'IndigoRecord',
                'RedGyarados', 'SyncRoute36Templates', 'HasJohtoBadge')
    pilot.append(tree / 'data/specials.inc', '\n'.join('\tdef_special HorizonM4_' + s for s in specials))
    opponents = tree / 'include/constants/opponents.h'
    text = opponents.read_text()
    text = text.replace('#define TRAINERS_COUNT_EMERALD     864', '\n'.join(
        [f'#define TRAINER_{"HORIZON_" if n == "Jasmine" else ""}{n.upper()} {i}' for i, n in enumerate(TRAINERS, 865)]
        + ['#define TRAINERS_COUNT_EMERALD     881']))
    text = text.replace('#define TRAINERS_COUNT_EMERALD     865', '#define TRAINERS_COUNT_EMERALD     881')
    # System flags are pinned by M3; partner IDs must follow all real trainers.
    text = text.replace('#define MAX_TRAINERS_COUNT_EMERALD 865', '#define MAX_TRAINERS_COUNT_EMERALD 881')
    opponents.write_text(text)
    # The new templates are deliberately small: HorizonRules builds the full
    # authored tier roster before battle, resets moves, and applies prospective T.
    parties = ''
    for name in TRAINERS:
        cls = 'Leader' if name in [g[0] for g in GYMS] else 'Champion' if name == 'Lance' else 'Elite Four' if name in ELITE else 'Magma Admin'
        pic = PORTRAITS[name]
        gender = 'Female' if name in FEMALE else 'Male'
        parties += f'\n\n=== TRAINER_{"HORIZON_" if name == "Jasmine" else ""}{name.upper()} ===\nName: {name}\nClass: {cls}\nPic: {pic}\nGender: {gender}\nAI: Basic Trainer\n\nRattata\nLevel: 5\n'
    for path in (tree / 'src/data/trainers.party', tree / 'test/battle/trainer_control.party'):
        if path.exists():
            pilot.append(path, parties)
    # Johto's two story key items are real bag objects with per-region receipt flags.
    path = tree / 'include/constants/items.h'
    path.write_text(path.read_text().replace('    ITEMS_COUNT,', '    ITEM_HORIZON_WHIRLPOOL,\n    ITEM_HORIZON_SQUIRT_BOTTLE,\n    ITEM_HORIZON_SECRET_POTION,\n    ITEMS_COUNT,'))
    path = tree / 'src/data/items.h'
    text = path.read_text()
    entries = ''
    for symbol, name, description in (
        ('WHIRLPOOL', 'Whirlpool', 'A guide to crossing\\nwhirlpools.'),
        ('SQUIRT_BOTTLE', 'SquirtBottle', 'Water for a tree\\non Route 36.'),
        ('SECRET_POTION', 'SecretPotion', 'Medicine for the\\nsick Ampharos.'),
    ):
        entries += f'''    [ITEM_HORIZON_{symbol}] =
    {{
        .name = ITEM_NAME("{name}"),
        .description = COMPOUND_STRING("{description}"),
        .iconPic = gItemIcon_Potion,
        .iconPalette = gItemIconPalette_Potion,
        .importance = 1,
        .pocket = POCKET_KEY_ITEMS,
        .type = ITEM_USE_BAG_MENU,
        .fieldUseFunc = ItemUseOutOfBattle_CannotUse,
    }},
'''
    text = text.replace('    [ITEM_MYSTERY_EGG] =', entries + '    [ITEM_MYSTERY_EGG] =')
    text = text.replace('.description = COMPOUND_STRING("?????"), // Todo', '.description = COMPOUND_STRING("Attacks and\\nreturns to the party."),', 1)
    path.write_text(text)
    path = tree / 'include/constants/flags.h'
    native_flags = ['BEASTS', 'RAGE', 'WATERFALL', 'LIGHTHOUSE_JASMINE'] + ['ELECTRODE_' + str(i) for i in range(1, 7)]
    text = path.read_text()
    for i, name in enumerate(native_flags, 0x266):
        old = f'#define FLAG_UNUSED_0x{i:03X}  0x{i:03X} // Unused Flag'
        if old not in text:
            raise ValueError(f'Native flag is no longer free: {i:x}')
        text = text.replace(old, f'#define FLAG_HIDE_HORIZON_{name} 0x{i:03X}')
    path.write_text(text)
    scripts = '\n'.join(definitions) + '\n'
    actors = {}

    def emit(label, body):
        nonlocal scripts
        scripts += '\nHorizonM4_' + label + '::\n' + body + '\n'

    def message(label, text):
        emit('Text_' + label, '\t.string "' + text + '$"')
        return 'HorizonM4_Text_' + label

    def say(label, text, mode='MSGBOX_DEFAULT'):
        return f'\tmsgbox {message(label, text)}, {mode}\n'

    def duel_text(name, intro, graphic):
        if name in DUEL_SCENES:
            graphic, intro, defeat = DUEL_SCENES[name]
            return graphic, say(name, intro), message(name + 'Defeat', defeat)
        return graphic, say(name, intro), 'HorizonM2b_Text_TrainerDefeat'

    def flag(name):
        return 'HORIZON_M4_FLAG_' + name

    def check(name, label):
        return f'\tjohto_if_flag {flag(name)}, HorizonM4_{label}\n'

    def setflag(name):
        return f'\tjohto_set_flag {flag(name)}\n'

    release = '\tgoto HorizonM2b_Release\n'
    wait = 'StoryWait'
    emit(wait, say(wait, r'There is still work to do in Johto.\nSpeak with the people nearby.') + release)
    emit('StoryGate', say('StoryGate', r'The way is closed for now.\nFollow the local Johto story.', 'MSGBOX_SIGN') + '\tend')

    def require(name):
        return (f'\tsetvar VAR_0x8004, {flag(name)}\n'
                '\tspecialvar VAR_RESULT, HorizonM2b_GetStoryFlag\n'
                f'\tgoto_if_eq VAR_RESULT, FALSE, HorizonM4_{wait}\n')

    def actor(name, label, graphic='MAN_2', script=None, **event_fields):
        m = by_name[name]
        path = tree / 'data/maps' / ('Johto_' + name) / 'map.json'
        data = json.loads(path.read_text())
        placement = ACTORS[label]
        if placement['map'] != name:
            raise ValueError(f'Wrong actor map: {label}: {name}')
        x, y = placement['x'], placement['y']
        event_fields.setdefault('movement_type', 'MOVEMENT_TYPE_FACE_' + ('UP', 'DOWN', 'LEFT', 'RIGHT')[placement['donor_facing']])
        if label in ('Amphy', 'Rage'):
            if label == 'Rage':
                event_fields['elevation'] = 1
            event_fields['graphics_id'] = 'OBJ_EVENT_GFX_SPECIES' + ('_SHINY(GYARADOS)' if label == 'Rage' else '(AMPHAROS)')
        if label == 'Waterfall':
            event_fields.update(flag='FLAG_HIDE_HORIZON_WATERFALL', local_id='LOCALID_HORIZON_WATERFALL')
        if label in ('Suicune', 'Raikou', 'Entei'):
            event_fields.update(flag='FLAG_HIDE_HORIZON_BEASTS', local_id='LOCALID_HORIZON_' + label.upper())
        if label == 'Rage':
            event_fields.update(flag='FLAG_HIDE_HORIZON_RAGE', local_id='LOCALID_HORIZON_RAGE')
        if label == 'LighthouseJasmine':
            event_fields.update(flag='FLAG_HIDE_HORIZON_LIGHTHOUSE_JASMINE', local_id='LOCALID_HORIZON_LIGHTHOUSE_JASMINE')
        event_fields['graphics_id'] = placement['sprite']
        data['object_events'].append(object_event(x, y, graphic, script or 'HorizonM4_' + label) | event_fields)
        pilot.write_json(path, data)
        actors[label] = dict(map=map_id(name), x=x, y=y, script=script or 'HorizonM4_' + label)

    for badge, (name, room, tm, title, needs) in enumerate(GYMS):
        if badge == 0:
            # Retain Falkner's proven script, but make Flash duplicates advance its local receipt.
            continue
        symbol = 'TRAINER_' + ('HORIZON_' if name == 'Jasmine' else '') + name.upper()
        body = '\tlock\n\tfaceplayer\n' + (require(needs) if needs else '')
        if name == 'Chuck':
            emit('Chuck', body + check('CIANWOOD_SWITCH', 'ChuckReady')
                 + say('ChuckWaterfall', r'Chuck: I cannot hear you!\nTurn off the waterfall upstairs.') + release)
            body = ''
        body += f'\tgoto_if_defeated {symbol}, HorizonM4_{name}Reward\n'
        graphic = 'WOMAN_1' if name in FEMALE else 'BOY_1' if name == 'Bugsy' else 'MAN_2'
        graphic, intro, defeat = duel_text(name, f'{name}: Show me the trust\\nyou have in your team!', graphic)
        body += intro + f'\ttrainerbattle_no_intro {symbol}, {defeat}\n\tgoto HorizonM4_{name}Reward\n'
        emit('ChuckReady' if name == 'Chuck' else name, body)
        if name == 'Clair':
            emit(name + 'Reward', setflag('CLAIR') + say('ClairTest', r'Clair: Visit the shrine in the Den.\nThe Elder will test your heart.') + release)
        else:
            emit(name + 'Reward', f'\tsetvar VAR_0x8004, {badge}\n\tspecial HorizonM4_GrantJohtoBadge\n'
                 + check('TM_BASE + ' + str(badge), name + 'After')
                 + f'\tgiveitem ITEM_TM_{tm}\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'
                 + setflag('TM_BASE + ' + str(badge))
                 + say(name+'Badge', f'You earned the {title} Badge!') + f'\tgoto HorizonM4_{name}After\n')
            after = ''
            emit(name+'After', after + release)
            emit(name+'Done', say(name+'Done', f'{name}: Keep training together!') + release)
        actor(room, name, graphic)

    room = 'CianwoodCity_Gym'
    directory = tree / 'data/maps' / ('Johto_' + room)
    path = directory / 'map.json'
    data = json.loads(path.read_text())
    x, y = CIANWOOD_SWITCH
    data['bg_events'].append(dict(type='sign', x=x, y=y, elevation=0,
                                  player_facing_dir='BG_EVENT_PLAYER_FACING_NORTH',
                                  script='HorizonM4_CianwoodSwitch'))
    pilot.write_json(path, data)
    path = directory / 'scripts.inc'
    path.write_text(path.read_text().replace(
        '\t.byte 0', '\tmap_script MAP_SCRIPT_ON_LOAD, HorizonM4_CianwoodWaterfallOnLoad\n\t.byte 0', 1))
    changes = ''.join(f'\tsetmetatile {x}, {y}, {cell}, {solid}\n'
                      for (x, y), (cell, solid) in by_name[room]['stopped_waterfall'].items())
    emit('CianwoodWaterfallOnLoad', check('CIANWOOD_SWITCH', 'CianwoodWaterfallStopped') + '\tend')
    emit('CianwoodWaterfallStopped', '\tcall HorizonM4_CianwoodDryChannel\n\tend')
    emit('CianwoodDryChannel', changes + '\treturn')
    emit('CianwoodSwitch', '\tlockall\n' + check('CIANWOOD_SWITCH', 'CianwoodSwitchDone')
         + setflag('CIANWOOD_SWITCH') + '\tcall HorizonM4_CianwoodDryChannel\n\tspecial DrawWholeMapView\n'
         + say('CianwoodSwitchStopped', 'The waterfall slows to a trickle.') + '\treleaseall\n\tend')
    emit('CianwoodSwitchDone', say('CianwoodSwitchAlreadyStopped', 'The waterfall is already off.')
         + '\treleaseall\n\tend')

    def battle(name, room, receipt, needs=None):
        body = '\tlock\n\tfaceplayer\n' + (require(needs) if needs else '') + check(receipt, name+'Done')
        graphic, intro, defeat = duel_text(name, f'{name}: You came this far?\\nLet us see how strong you are!',
                                          'WOMAN_1' if name in FEMALE else 'MAN_1')
        body += intro + f'\tgoto_if_defeated TRAINER_{name.upper()}, HorizonM4_{name}Won\n\ttrainerbattle_no_intro TRAINER_{name.upper()}, {defeat}\n\tgoto HorizonM4_{name}Won\n'
        emit(name, body)
        after = (r'Archer: Shut down the transmitter.\nYou will hear no more from me.' if name == 'Archer'
                 else r'This operation is over for now.\nWe will have to regroup.')
        emit(name+'Won', setflag(receipt) + say(name+'After', after) + release)
        emit(name+'Done', say(name+'Done', 'There is nothing more to do here.') + release)
        actor(room, name, graphic)
    battle('Proton', 'SlowpokeWell_B1F', 'PROTON')
    battle('Petrel', 'RocketHQ_B3F', 'PETREL', 'RAGE')
    battle('Ariana', 'RocketHQ_B2F', 'ARIANA', 'PETREL')
    battle('Archer', 'RadioTower_ObservationDeck', 'ROCKET_CLIMAX', 'SIGNAL')
    scripts = scripts.replace(
        'HorizonM4_ArcherWon::\n\tjohto_set_flag HORIZON_M4_FLAG_ROCKET_CLIMAX',
        'HorizonM4_ArcherWon::\n\tjohto_set_flag HORIZON_M4_FLAG_ROCKET_CLIMAX'
        '\n\tspecial HorizonKanto_RecordRadioClimax')

    scripts = scripts.replace(
        '\tmsgbox HorizonM4_Text_Archer, MSGBOX_DEFAULT',
        '\tspecialvar VAR_RESULT, HorizonKanto_FirstClimax\n'
        '\tcall HorizonM4_ArcherIntro')
    emit('ArcherIntro', '\tgoto_if_eq VAR_RESULT, 1, HorizonKanto_RadioRetreat\n'
         '\tmsgbox HorizonM4_Text_Archer, MSGBOX_DEFAULT\n\treturn')
    # Belt and suspenders: the Archer actor itself also checks seven local badges.
    scripts = scripts.replace('HorizonM4_Archer::\n\tlock', 'HorizonM4_Archer::\n\tspecialvar VAR_RESULT, HorizonM4_RadioTowerOpen\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM4_StoryWait\n\tlock')

    for label, room, action, receipt in PICKUPS:
        needs = {'Fly':None, 'Whirlpool':'SIGNAL'}.get(label)
        body = '\tlock\n\tfaceplayer\n' + (require(needs) if needs else '')
        if label == 'Fly':
            body += '\tsetvar VAR_0x8004, 4\n\tspecialvar VAR_RESULT, HorizonM4_HasJohtoBadge\n\tgoto_if_ne VAR_RESULT, FALSE, HorizonM4_FlyReady\n' + release
            emit(label, body)
            body = ''
        body += check(receipt, label+'Done')
        body += f'\tsetvar VAR_0x8004, {action}\n\tspecialvar VAR_0x8000, HorizonM4_JohtoGift\n\tgiveitem VAR_0x8000\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'
        body += ('\tsetflag FLAG_HIDE_HORIZON_WATERFALL\n\tremoveobject LOCALID_HORIZON_WATERFALL\n' if label == 'Waterfall' else '')
        body += setflag(receipt) + say(label+'Gift', r'A field skill for your travels!\nAlready know it? Enjoy a candy.') + release
        if label == 'Fly':
            emit('FlyReady', body)
        else:
            emit(label, body)
        emit(label+'Done', say(label+'Done', r'You have received this field skill.\nIts local badge allows its use.') + release)
        fields = {'local_id': 'LOCALID_JOHTO_ROUTE36_ROCK_SMASH'} if label == 'RockSmash' else {}
        actor(room, label, 'ITEM_BALL' if label == 'Waterfall' else 'GENTLEMAN' if label == 'Surf' else 'HIKER' if label in ('Strength', 'RockSmash') else 'WOMAN_1', **fields)

    def wild_battle_completion(label, completion):
        emit(label + 'AfterBattle', '\tspecialvar VAR_RESULT, GetBattleOutcome\n'
             f'\tgoto_if_eq VAR_RESULT, B_OUTCOME_WON, HorizonM4_{label}Complete\n'
             f'\tgoto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, HorizonM4_{label}Complete\n' + release)
        emit(label + 'Complete', completion + release)

    hide_flag = 'FLAG_HIDE_HORIZON_ROUTE36_SUDOWOODO'
    local_id = 'LOCALID_JOHTO_ROUTE36_SUDOWOODO'
    path = tree / 'include/constants/flags.h'
    path.write_text(path.read_text().replace('#define FLAG_UNUSED_0x265  0x265 // Unused Flag',
                                            f'#define {hide_flag} 0x265'))
    actor('Route36', 'Sudowoodo', 'SUDOWOODO', flag=hide_flag, local_id=local_id)
    path = tree / 'data/maps/Johto_Route36/scripts.inc'
    path.write_text(path.read_text().replace(
        '\t.byte 0', '\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM4_SudowoodoOnTransition\n'
        '\tmap_script MAP_SCRIPT_ON_RESUME, HorizonM4_SudowoodoOnResume\n\t.byte 0', 1))
    emit('SudowoodoOnTransition', check('SUDOWOODO', 'SudowoodoSetHidden') + '\tend')
    emit('SudowoodoSetHidden', f'\tsetflag {hide_flag}\n\tend')
    # Continue can restore a live object from an older save without a map transition.
    emit('SudowoodoOnResume', '\tspecial HorizonM4_SyncRoute36Templates\n'
         + check('SUDOWOODO', 'SudowoodoRemoveOnResume') + '\tend')
    emit('SudowoodoRemoveOnResume', f'\tsetflag {hide_flag}\n\tremoveobject {local_id}\n\tend')
    emit('Sudowoodo', '\tlock\n\tfaceplayer\n'+require('BOTTLE')+check('SUDOWOODO','SudowoodoDone')
         + say('Sudowoodo', r'The SquirtBottle wakes the tree!\nSudowoodo attacks!')
         + '\tsetwildbattle SPECIES_SUDOWOODO, 20\n\tdowildbattle\n')
    wild_battle_completion('Sudowoodo', setflag('SUDOWOODO')
                           + f'\tsetflag {hide_flag}\n\tremoveobject {local_id}\n')
    emit('SudowoodoDone', say('SudowoodoDone', 'The northern road is clear.') + release)
    emit('BurnedSilver', '\tlock\n\tfaceplayer\n'+check('BURNED_RIVAL','BurnedSilverDone')
         + say('BurnedSilver', r'Silver: You are still training?\nThen show me what you learned!')
         + '\ttrainerbattle_no_intro TRAINER_SILVER, HorizonM2b_Text_TrainerDefeat\n' + setflag('BURNED_RIVAL') + release)
    emit('BurnedSilverDone', say('BurnedSilverDone', 'Silver: I will find my own way.') + release)
    actor('BurnedTower_1F','BurnedSilver','BOY_1')
    emit('Beasts','\tlock\n\tfaceplayer\n'+require('BURNED_RIVAL')+check('BEASTS','BeastsDone')
         + say('Beasts',r'Three shadows leap into the light!\nThe legendary beasts have awoken.') + setflag('BEASTS') + '\tsetflag FLAG_HIDE_HORIZON_BEASTS\n' + ''.join('\tremoveobject LOCALID_HORIZON_' + beast + '\n' for beast in ('SUICUNE', 'RAIKOU', 'ENTEI')) + release)
    emit('BeastsDone',say('BeastsDone',r'The beasts have awakened.\nMorty is back at Ecruteak Gym.')+release)
    path = tree / 'data/maps/Johto_BurnedTower_B1F/map.json'
    data = json.loads(path.read_text())
    data['bg_events'].append(dict(type='sign', x=15, y=16, elevation=0, player_facing_dir='BG_EVENT_PLAYER_FACING_ANY', script='HorizonM4_Beasts'))
    pilot.write_json(path, data)
    for beast in ('Suicune', 'Raikou', 'Entei'):
        actor('BurnedTower_B1F', beast, beast.upper(), script='HorizonM4_Beasts')
    emit('Amphy','\tlock\n\tfaceplayer\n'+check('JASMINE','AmphyDone')+setflag('AMPHY')
         + check('POTION','AmphyCure')+say('Amphy',r'Jasmine: Amphy is terribly sick.\nCianwood has a special medicine.')+release)
    emit('AmphyCure','\tremoveitem ITEM_HORIZON_SECRET_POTION\n'+setflag('JASMINE')
         +'\tsetflag FLAG_HIDE_HORIZON_LIGHTHOUSE_JASMINE\n\tremoveobject LOCALID_HORIZON_LIGHTHOUSE_JASMINE\n'
         +say('AmphyCure',r'Amphy shines brightly once more!\nJasmine returns to Olivine Gym.')+release)
    emit('AmphyDone',say('AmphyDone',r'Amphy lights the sea once again.\nJasmine is waiting in her Gym.')+release)
    actor('OlivineLighthouse_6F','LighthouseJasmine','WOMAN_1',script='HorizonM4_Amphy')
    actor('OlivineLighthouse_6F','Amphy',script='HorizonM4_AmphyPokemon')
    emit('AmphyPokemon', '\tlock\n\tfaceplayer\n' + check('JASMINE', 'AmphyDone')
         + say('AmphyPokemon', r'Amphy shivers weakly.\nJasmine is caring for it.') + release)
    emit('Pharmacy','\tlock\n\tfaceplayer\n'+require('AMPHY')+check('POTION','PharmacyDone')
         +'\tgiveitem ITEM_HORIZON_SECRET_POTION\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'+setflag('POTION')+release)
    emit('PharmacyDone',say('PharmacyDone',r'Please take the SecretPotion\nto Jasmine in the lighthouse.')+release)
    actor('CianwoodCity_Mart','Pharmacy','SCIENTIST_1')
    emit('Rage','\tlock\n\tfaceplayer\n'+check('RAGE','RageDone')
         +say('Rage',r'The red Gyarados thrashes wildly!\nThe radio signal has enraged it.')
         +'\tsetwildbattle SPECIES_GYARADOS, 30\n\tspecial HorizonM4_RedGyarados\n\tdowildbattle\n')
    wild_battle_completion('Rage', setflag('RAGE') + '\tsetflag FLAG_HIDE_HORIZON_RAGE\n\tremoveobject LOCALID_HORIZON_RAGE\n')
    emit('RageDone',say('RageDone',r'Lance: Search beneath the shop\nin Mahogany. I will meet you there.')+release)
    actor('LakeOfRage','Rage','LAPRAS')
    actor('LakeOfRage','RageLance','STEVEN')
    emit('RageLance', '\tlock\n\tfaceplayer\n'+check('RAGE','RageDone')+say('RageLance',r'Lance: A radio signal enraged\nthe red Gyarados. Help it!')+release)
    for i in range(1, 7):
        label = 'Electrode' + str(i)
        native_flag = 'FLAG_HIDE_HORIZON_ELECTRODE_' + str(i)
        local = 'LOCALID_HORIZON_ELECTRODE_' + str(i)
        emit(label, '\tlock\n\tfaceplayer\n' + require('ARIANA')
             + '\tsetwildbattle SPECIES_ELECTRODE, 23\n\tdowildbattle\n')
        emit(label+'AfterBattle', '\tspecialvar VAR_RESULT, GetBattleOutcome\n'
             + f'\tgoto_if_eq VAR_RESULT, B_OUTCOME_WON, HorizonM4_{label}Complete\n'
             + f'\tgoto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, HorizonM4_{label}Complete\n' + release)
        emit(label+'Complete', f'\tsetflag {native_flag}\n\tremoveobject {local}\n\tgoto HorizonM4_CheckSignal\n')
        actor('RocketHQ_B2F', label, 'VOLTORB', flag=native_flag, local_id=local)
    emit('CheckSignal', ''.join(f'\tgoto_if_unset FLAG_HIDE_HORIZON_ELECTRODE_{i}, HorizonM2b_Release\n' for i in range(1, 7))
         + setflag('SIGNAL') + say('Signal',r'The last transmitter falls silent.\nMahogany Gym is open again!') + release)
    for room, receipt, hide in (('LakeOfRage', 'RAGE', 'RAGE'), ('BurnedTower_B1F', 'BEASTS', 'BEASTS'),
                               ('IcePath_1F', 'WATERFALL', 'WATERFALL'), ('OlivineLighthouse_6F', 'JASMINE', 'LIGHTHOUSE_JASMINE')):
        path = tree / 'data/maps' / ('Johto_' + room) / 'scripts.inc'
        hook = 'Sync' + hide
        text = path.read_text()
        existing = re.search(r'map_script MAP_SCRIPT_ON_TRANSITION, (\w+)', text)
        finish = '\treturn' if existing else '\tend'
        if existing:
            label = existing[1] + ':\n'
            if text.count(label) != 1:
                raise ValueError('Missing existing transition body: ' + room)
            text = text.replace(label, label + '\tcall HorizonM4_' + hook + '\n')
        else:
            text = text.replace('\t.byte 0', '\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM4_' + hook + '\n\t.byte 0', 1)
        path.write_text(text)
        emit(hook, check(receipt, hook + 'Hide') + finish)
        emit(hook + 'Hide', '\tsetflag FLAG_HIDE_HORIZON_' + hide + '\n' + finish)
    path = tree / 'data/maps/Johto_RocketHQ_B2F/scripts.inc'
    path.write_text(path.read_text().replace('\t.byte 0', '\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM4_SyncSignal\n\t.byte 0', 1))
    emit('SyncSignal', check('SIGNAL', 'SyncSignalHide') + '\tend')
    emit('SyncSignalHide', ''.join(f'\tsetflag FLAG_HIDE_HORIZON_ELECTRODE_{i}\n' for i in range(1, 7)) + '\tend')
    # Clair withholds the badge until the Elder's question is answered.
    emit('Elder','\tlock\n\tfaceplayer\n'+require('CLAIR')
         +say('ElderQuestion',r'Do you treat your partners\nwith care and respect?', 'MSGBOX_YESNO')
         +'\tgoto_if_ne VAR_RESULT, YES, HorizonM2b_Release\n'
         +'\tsetvar VAR_0x8004, 7\n\tspecial HorizonM4_GrantJohtoBadge\n'
         +check('TM_BASE + 7','ElderDone')+'\tgiveitem ITEM_TM_DRAGON_CLAW\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'
         +setflag('TM_BASE + 7')+say('ElderBadge',r'You earned the Rising Badge!\nAll eight Johto Badges are yours.')+release)
    emit('ElderDone',say('ElderDone',r'Your partners believe in you.\nThe Indigo League awaits.')+release)
    actor('DragonsDen_Shrine','Elder','OLD_MAN')
    actor('BlackthornCity_MoveReminderHouse','Reminder','OLD_MAN',script='Common_EventScript_MoveRelearner')
    actor('BlackthornCity_MoveReminderHouse','Tutor','MAN_1')
    emit('Tutor','\tlock\n\tfaceplayer\n\tcall HorizonM4_OfferTutorLesson\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'
         +'\tsetvar VAR_0x8005, MOVE_SWAGGER\n\tcall MoveTutor_EventScript_OpenBox\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'
         +'\tremovemoney 4000\n\tgoto HorizonM4_TutorFinished\n')
    actor('GoldenrodCity_FlowerShop', 'Florist', 'WOMAN_1')
    emit('Florist', '\tlock\n\tfaceplayer\n\tsetvar VAR_0x8004, 2\n\tspecialvar VAR_RESULT, HorizonM4_HasJohtoBadge\n'
         + '\tgoto_if_eq VAR_RESULT, FALSE, HorizonM4_StoryWait\n' + check('BOTTLE', 'FloristDone')
         + '\tgiveitem ITEM_HORIZON_SQUIRT_BOTTLE\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n'
         + setflag('BOTTLE') + say('FloristGift', r'Take this SquirtBottle!\nTry watering the tree on Route 36.') + release)
    emit('FloristDone', say('FloristDone', 'The flowers are blooming nicely!') + release)
    actor('IlexForest', 'CutTree', 'CUTTABLE_TREE')
    emit('CutTree', '\tlock\n\tfaceplayer\n' + require('CUT')
         + '\tgoto EventScript_CutTree\n')
    for i in range(1, 4):
        actor('VictoryRoad_Gatehouse', 'Guard' + str(i), 'MAN_2', script='HorizonM4_Guard')
    emit('Guard', say('Guard', r'We inspect all eight JOHTO BADGES\nor all eight KANTO BADGES.\pThe north door checks your case.\nPrepare well for Victory Road.') + '\tend')
    for name in ELITE:
        graphic, intro, defeat = duel_text(name, None, None)
        if name == 'Lance':
            scripts += '\n\t.ifdef HorizonM5Enabled\n'
            regional = say('LanceRegionalChampion', r'LANCE: A Regional Champion!\nMy dragons welcome the challenge.')
            world = say('LanceWorldChampion', r'LANCE: Welcome, World Champion.\nMy dragons are ready.')
            scripts += '\t.endif\n'
            intro = (
                '\t.ifdef HorizonM5Enabled\n'
                '\tspecialvar VAR_RESULT, HorizonM5_CareerTitleTier\n'
                '\tgoto_if_eq VAR_RESULT, 1, HorizonM4_LanceRegionalIntro\n'
                '\tgoto_if_eq VAR_RESULT, 2, HorizonM4_LanceWorldIntro\n'
                '\t.endif\n'
                + intro
                + '\t.ifdef HorizonM5Enabled\n'
                '\tgoto HorizonM4_LanceBattle\n'
                'HorizonM4_LanceRegionalIntro:\n'
                + regional
                + '\tgoto HorizonM4_LanceBattle\n'
                'HorizonM4_LanceWorldIntro:\n'
                + world
                + 'HorizonM4_LanceBattle:\n'
                '\t.endif\n'
            )
        emit(name,'\tlock\n\tfaceplayer\n'+f'\tgoto_if_defeated TRAINER_{name.upper()}, HorizonM4_{name}Done\n'
             +intro+f'\ttrainerbattle_no_intro TRAINER_{name.upper()}, {defeat}\n\tgoto HorizonM4_{name}Done\n')
        emit(name+'Done',say(name+'Done',r'Well fought! The next door is open.\nCarry your team forward.')+release)
        actor('IndigoPlateau_'+name+'Room',name,graphic)
    emit('IndigoHall','\tlockall\n\tspecialvar VAR_RESULT, HorizonM4_IndigoRecord\n'
         +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonM4_StoryWait\n'
         +say('IndigoHall',r'Indigo Hall of Fame\nYour team has won the League!\pYour journey continues with all\nyour partners and Badges.')
         +'\tsetvar VAR_HORIZON_INDIGO_SAVE_PENDING, TRUE\n'
         +'\twarp MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, 8, 13\n\twaitstate\n\tend')
    path = tree / 'data/maps/Johto_IndigoPlateau_HallOfFame/scripts.inc'
    path.write_text(path.read_text().replace('\t.byte 0', '\tmap_script MAP_SCRIPT_ON_FRAME_TABLE, HorizonM4_HallOnFrame\n\t.byte 0',1))
    emit('HallOnFrame','\tmap_script_2 VAR_TEMP_0, 0, HorizonM4_HallStart\n\t.2byte 0')
    emit('HallStart','\tsetvar VAR_TEMP_0, 1\n\tgoto HorizonM4_IndigoHall')
    # Reset the gauntlet only at the League reception, never at intermediate rooms.
    path = tree / 'data/maps/Johto_IndigoPlateau_PokemonCenter_1F/scripts.inc'
    path.write_text(path.read_text()
                    .replace('\t.byte 0', '\tmap_script MAP_SCRIPT_ON_FRAME_TABLE, HorizonM4_IndigoCenterOnFrame\n\t.byte 0', 1)
                    .replace('_SetRespawn:\n','_SetRespawn:\n\tspecial HorizonM4_IndigoBegin\n'))
    emit('IndigoCenterOnFrame',
         '\tmap_script_2 VAR_HORIZON_INDIGO_SAVE_PENDING, TRUE, HorizonM4_IndigoArrivalSave\n\t.2byte 0')
    emit('IndigoArrivalSave', '\tlockall\n\tsetvar VAR_HORIZON_INDIGO_SAVE_PENDING, FALSE\n'
         '\tcall Common_EventScript_SaveGame\n'+release)
    alpha = tree / 'data/scripts/horizon_johto_alpha.inc'
    text = alpha.read_text().replace('\tgiveitem ITEM_HM_FLASH', '\tsetvar VAR_0x8004, 4\n\tspecialvar VAR_0x8000, HorizonM4_JohtoGift\n\tgiveitem VAR_0x8000')
    text = text.replace('Horizon Alpha complete!\\n','Violet City chapter complete!\\n')
    for reward in ("FalknerReward", "ElderReward"):
        text = text.replace(f"HorizonM2b_{reward}:\n", f"HorizonM2b_{reward}::\n")
    alpha.write_text(text)
    # Add the Gen IV reusable Bugsy TM only in this converter/profile.
    path = tree / 'include/constants/tms_hms.h'
    path.write_text(path.read_text().replace('#define HORIZON_JOHTO_TM(F) F(ROOST)', '#define HORIZON_JOHTO_TM(F) F(ROOST) F(U_TURN)'))
    (tree / 'data/scripts/horizon_johto_story.inc').write_text(scripts)
    pilot.append(tree / 'data/event_scripts.s','\t.include "data/scripts/horizon_johto_story.inc"')
    pilot.write_json(tree / 'm4-johto-story-actors.json', actors)
    return actors
