"""Campaign scripts for the M4 mainland and its shared late-game route."""
import json
import re

from . import pilot
from .frlg_runtime import emerald_behaviors
from .m3 import object_event

GYMS = (
    ('Brock', 'BROCK', 'PewterCity_Gym', (6, 5), 'HIKER', 'ROCK_TOMB', 'Boulder'),
    ('Misty', 'MISTY', 'CeruleanCity_Gym', (8, 6), 'WOMAN_1', 'WATER_PULSE', 'Cascade'),
    ('Surge', 'LT_SURGE', 'VermilionCity_Gym', (5, 2), 'BLACK_BELT', 'SHOCK_WAVE', 'Thunder'),
    ('Erika', 'ERIKA', 'CeladonCity_Gym', (6, 4), 'WOMAN_2', 'GIGA_DRAIN', 'Rainbow'),
    ('Janine', 'JANINE', 'FuchsiaCity_Gym', (7, 13), 'NINJA_BOY', 'TOXIC', 'Soul'),
    ('Sabrina', 'SABRINA', 'SaffronCity_Gym', (14, 11), 'WOMAN_3', 'CALM_MIND', 'Marsh'),
    ('Blaine', 'BLAINE', 'SeafoamIslands_B4F', (15, 11), 'EXPERT_M', 'FIRE_BLAST', 'Volcano'),
    ('Blue', 'BLUE', 'ViridianCity_Gym', (2, 2), 'RIVAL_BRENDAN_NORMAL', 'EARTHQUAKE', 'Earth'),
)
GYM_TRAINERS = [(name, code, 'Leader',
                 'Cooltrainer F' if name in ('Misty', 'Erika', 'Janine', 'Sabrina') else 'Cooltrainer M')
                for name, code, *_ in GYMS]
TRAINERS = GYM_TRAINERS + [
    ('Blue', 'MENTOR', 'Cooltrainer', 'Cooltrainer M'),
    ('Proton', 'MOON', 'Magma Admin', 'Magma Admin'),
    ('Petrel', 'HIDEOUT', 'Magma Admin', 'Magma Admin'),
    ('Ariana', 'SILPH', 'Aqua Admin', 'Aqua Admin F'),
    ('Red', 'RED', 'Champion', 'Cooltrainer M'),
] + [(n, symbol + '_REMATCH', cls, pic) for n, symbol, cls, pic in GYM_TRAINERS]
GIFTS = (
    ('RockSmash', 5, 'PewterCity', (14, 20), 'HIKER'),
    ('Cut', 0, 'SSAnne_CaptainsOffice', (5, 4), 'SAILOR'),
    ('Fly', 1, 'Route16_House', (4, 2), 'WOMAN_1'),
    ('Strength', 3, 'FuchsiaCity_WardensHouse', (3, 5), 'OLD_MAN'),
    ('Surf', 2, 'FuchsiaCity', (24, 33), 'FISHERMAN'),
    ('Waterfall', 6, 'SeafoamIslands_1F', (8, 18), 'SAILOR'),
    ('RockClimb', 9, None, None, None),
)

LOCK = '\tlock\n\tfaceplayer\n'
END = '\trelease\n\tend\n'
PREFIX = 'HorizonKanto_'
SNORLAX_FLAG = 'FLAG_HIDE_HORIZON_KANTO_SNORLAX'
SILVER_CLIMB = (10, 9)


def trainer(symbol):
    return 'TRAINER_HORIZON_KANTO_' + symbol


def replace_text(path, before, after):
    body = path.read_text()
    if body.count(before) != 1:
        raise ValueError(f'Cannot install Kanto hook in {path.name}: {before!r}')
    path.write_text(body.replace(before, after))


def register(tree):
    header = (tree / 'include/horizon_gba_kanto_story.h').read_text()
    flags = {name: int(bit) for name, bit in re.findall(r'#define HORIZON_KANTO_(\w+) (\d+)', header)}
    slots = dict(re.findall(r'#define (TRAINER_HORIZON_KANTO_\w+) (\d+)',
                            (tree / 'include/horizon_gba_trainer_ids.h').read_text()))
    ids = [int(slots[trainer(code)]) for _, code, _, _ in TRAINERS]
    if len(set(ids)) != len(ids) or any(not 881 <= n <= 1903 for n in ids):
        raise ValueError('Kanto trainer IDs must occupy distinct regional slots')
    parties = []
    for name, code, cls, pic in TRAINERS:
        gender = 'Female' if pic.endswith(' F') else 'Male'
        species = 'Pidgey' if code == 'MENTOR' else 'Rattata'
        parties.append(f'\n=== {trainer(code)} ===\nName: {name}\nClass: {cls}\nPic: {pic}\n'
                       f'Gender: {gender}\nAI: Basic Trainer\n\n{species}\nLevel: 5\n')
    for path in (tree / 'src/data/trainers.party', tree / 'test/battle/trainer_control.party'):
        if path.exists():
            pilot.append(path, '\n'.join(parties))
    path = tree / 'include/constants/flags.h'
    body, found = re.subn(r'^#define FLAG_UNUSED_0x4CF\s+0x4CF[^\n]*$', f'#define {SNORLAX_FLAG} 0x4CF',
                          path.read_text(), flags=re.M)
    if found != 1:
        raise ValueError('Kanto Snorlax hide flag is occupied')
    path.write_text(body)
    items = (
        ('ROCK_CLIMB', 'Rock Climb', 'A guide to scaling\\nrock faces.'),
        ('MACHINE_PART', 'Machine Part', 'A part needed by\\nthe Power Plant.'),
        ('TRAIN_PASS', 'Train Pass', 'A pass for travel\\nby Magnet Train.'),
        ('RADIO_EXPANSION', 'Radio Card', 'Adds the KANTO\\nradio stations.'),
    )
    replace_text(tree / 'include/constants/items.h', '    ITEMS_COUNT,',
                 ''.join(f'    ITEM_HORIZON_{key},\n' for key, _, _ in items) + '    ITEMS_COUNT,')
    replace_text(tree / 'src/data/items.h', '    [ITEM_MYSTERY_EGG] =', ''.join(f'''    [ITEM_HORIZON_{key}] =
    {{
        .name = ITEM_NAME("{name}"),
        .description = COMPOUND_STRING("{desc}"),
        .iconPic = gItemIcon_Potion,
        .iconPalette = gItemIconPalette_Potion,
        .importance = 1,
        .pocket = POCKET_KEY_ITEMS,
        .type = ITEM_USE_BAG_MENU,
        .fieldUseFunc = ItemUseOutOfBattle_CannotUse,
    }},
''' for key, name, desc in items) + '    [ITEM_MYSTERY_EGG] =')
    specials = ('GetStoryFlag', 'SetStoryFlag', 'RecordRadioClimax', 'FirstClimax', 'RecordSilph',
                'CountBadges', 'GrantBadge', 'Gift', 'CanRideTrain', 'StartSilverTheft', 'RecordRed', 'CaveOpen')
    pilot.append(tree / 'data/specials.inc', '\n'.join(f'\tdef_special {PREFIX}{s}' for s in specials))
    return flags, {trainer(code): dict(global_id=int(slots[trainer(code)]), slot=int(slots[trainer(code)]) - 880)
                   for _, code, _, _ in TRAINERS}


class Campaign:
    def __init__(self, tree, records, rooms):
        self.tree = tree
        self.records = records
        self.rooms = {m['id']: m for m in rooms}
        self.scripts = []
        self.actors = {}
        self.changed = set()
        self.flags, self.trainer_slots = register(tree)

    def emit(self, label, body):
        self.scripts.append(f'{PREFIX}{label}::\n{body}')

    def say(self, label, content, mode='MSGBOX_DEFAULT'):
        self.emit('Text_' + label, f'\t.string "{content}$"\n')
        return f'\tmsgbox {PREFIX}Text_{label}, {mode}\n'

    def special(self, name, target='VAR_RESULT'):
        return f'\tspecialvar {target}, {PREFIX}{name}\n'

    def check(self, bit, label, *, if_set=True):
        return (f'\tsetvar VAR_0x8004, HORIZON_KANTO_{bit}\n' + self.special('GetStoryFlag')
                + f'\tgoto_if_eq VAR_RESULT, {int(if_set)}, {PREFIX}{label}\n')

    def mark(self, bit):
        return f'\tsetvar VAR_0x8004, HORIZON_KANTO_{bit}\n\tspecial {PREFIX}SetStoryFlag\n'

    def actor(self, room, label, point, graphic, **fields):
        if room in self.rooms:
            m = self.rooms[room]
        else:
            rec = self.records[room]
            m, layout = rec['map'], rec['layout']
            occupied = {(o['x'], o['y']) for o in m['object_events'] if (o['x'], o['y']) != point}
            portals = {(o['x'], o['y']) for o in m['warp_events']}
            def floor(x, y):
                return (0 <= x < layout.width and 0 <= y < layout.height
                        and not layout.blocks[y * layout.width + x] & 0xC00
                        and layout.metatile(layout.blocks[y * layout.width + x] & 1023).behavior in (0, 8))
            candidates = [(x, y) for y in range(layout.height) for x in range(layout.width)
                          if (x, y) not in occupied | portals and floor(x, y)
                          and any(floor(x + dx, y + dy) and (x + dx, y + dy) not in occupied | portals
                                  for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)))]
            if not candidates:
                raise ValueError(f'No walkable stand for {label} in {room}')
            point = min(candidates, key=lambda p: (abs(p[0] - point[0]) + abs(p[1] - point[1]), p))
            block = layout.blocks[point[1] * layout.width + point[0]]
            fields.setdefault('elevation', block >> 12)
        self.changed.add(m['id'])
        x, y = point
        script = fields.pop('script', PREFIX + label)
        obj = object_event(x, y, graphic, script) | fields
        for i, event in enumerate(m['object_events']):
            if (event['x'], event['y']) == point:
                if (event['script'] in ('EventScript_StrengthBoulder', 'EventScript_RockSmash')
                        or (event['script'] == 'EventScript_CutTree' and (self.tree / 'include/horizon_gba_m5.h').is_file())):
                    raise ValueError(f'Campaign actor overlaps field obstacle: {room}, {point}')
                m['object_events'][i] = obj
                break
        else:
            m['object_events'].append(obj)
        self.actors[label] = dict(map=m['id'], x=x, y=y, script=script)
        return obj

    def sign(self, room, point, label, *, direction='BG_EVENT_PLAYER_FACING_ANY'):
        m = self.records[room]['map']
        x, y = point
        m['bg_events'] = [b for b in m['bg_events'] if (b['x'], b['y']) != point]
        m['bg_events'].append(dict(type='sign', x=x, y=y, elevation=0, player_facing_dir=direction, script=PREFIX + label))

    def gyms(self, names):
        for badge, (name, code, room, point, gfx, tm, title) in enumerate(GYMS):
            symbol, rematch = trainer(code), trainer(code + '_REMATCH')
            body = LOCK
            if name == 'Blue':
                body += self.special('CountBadges') + f'\tgoto_if_lt VAR_RESULT, 7, {PREFIX}BorderRefusal\n'
            if name == 'Surge':
                body += self.check('SURGE_SWITCH', 'SurgeReady')
                self.emit(name, body + self.say('SurgeLocked', r'SURGE: Find the circuit breaker\nby the trash cans!') + END)
                body = ''
            self.say(name + 'Defeat', f'{name.upper()}: Well fought!')
            body += (f'\tgoto_if_defeated {symbol}, {PREFIX}{name}Reward\n'
                     + self.say(name, f'{name.upper()}: Ready for a GYM battle?')
                     + f'\ttrainerbattle_no_intro {symbol}, {PREFIX}Text_{name}Defeat\n'
                     + f'\tsetvar VAR_0x8004, {badge}\n\tspecial {PREFIX}GrantBadge\n'
                     + self.say(name + 'Badge', f'You earned the {title.upper()} BADGE!')
                     + f'\tgoto {PREFIX}{name}Reward\n')
            self.emit('SurgeReady' if name == 'Surge' else name, body)
            self.emit(name + 'Reward', self.check(f'TM_BASE + {badge}', name + 'Rematch')
                      + f'\tgiveitem ITEM_TM_{tm}\n\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n'
                      + self.mark(f'TM_BASE + {badge}') + END)
            self.emit(name + 'Rematch', self.say(name + 'Rematch', 'Would you like a rematch?', 'MSGBOX_YESNO')
                      + f'\tgoto_if_eq VAR_RESULT, NO, {PREFIX}End\n\tcleartrainerflag {rematch}\n'
                      + f'\ttrainerbattle_no_intro {rematch}, {PREFIX}Text_{name}Defeat\n' + END)
            self.actor(names[room], name, point, gfx)
        surge = names['VermilionCity_Gym']
        self.sign(surge, (5, 10), 'SurgeSwitch')
        self.emit('SurgeSwitch', self.mark('SURGE_SWITCH') + '\tcall HorizonKanto_SurgeDoors\n'
                  + '\tspecial DrawWholeMapView\n'
                  + self.say('SurgeSwitch', 'The Gym shutters opened!', 'MSGBOX_SIGN') + '\tend\n')

    def gift(self, label, action):
        receipt = min(action, 7)
        body = self.check(f'GIFT_BASE + {receipt}', label + 'Done')
        self.emit(label + 'Gift', body + f'\tsetvar VAR_0x8004, {action}\n' + self.special('Gift', 'VAR_0x8000')
                  + f'\tgiveitem VAR_0x8000\n\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n'
                  + self.mark(f'GIFT_BASE + {receipt}')
                  + self.say(label, r'Use it here once you earn the\nmatching KANTO BADGE.') + END)
        self.emit(label + 'Done', self.say(label + 'Done', 'Safe travels!') + END)

    def battle(self, label, code, needs, on_win, intro):
        symbol = trainer(code)
        self.say(label + 'Defeat', 'We have to regroup!')
        body = LOCK + ''.join(self.check(bit, 'BorderRefusal', if_set=False) for bit in needs)
        body += (f'\tgoto_if_defeated {symbol}, {PREFIX}{label}Won\n' + self.say(label, intro)
                 + f'\ttrainerbattle_no_intro {symbol}, {PREFIX}Text_{label}Defeat\n')
        self.emit(label, body + f'\tgoto {PREFIX}{label}Won\n')
        self.emit(label + 'Won', on_win + END)

    def power(self, names):
        repaired = self.say('PowerRestored', r'The generator is online!\nTell the LAVENDER radio staff.')
        self.emit('Director', LOCK + self.check('POWER', 'PowerDone') + self.check('PART', 'Repair')
                  + self.mark('THEFT') + self.say('PowerTheft', r'Our generator part was stolen.\nTry the pool at CERULEAN GYM.') + END)
        self.emit('Repair', '\tremoveitem ITEM_HORIZON_MACHINE_PART\n' + self.mark('POWER') + repaired + END)
        self.emit('PowerDone', repaired + END)
        self.actor(names['PowerPlant'], 'Director', (5, 35), 'SCIENTIST_1')
        self.emit('MachinePart', LOCK + self.check('THEFT', 'PartMissing', if_set=False)
                  + self.check('PART', 'PartMissing') + '\tgiveitem ITEM_HORIZON_MACHINE_PART\n'
                  + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n' + self.mark('PART') + END)
        self.emit('PartMissing', self.say('PartMissing', 'Nothing catches your eye.') + END)
        self.sign(names['CeruleanCity_Gym'], (5, 9), 'MachinePart')
        self.emit('Radio', LOCK + self.check('POWER', 'BorderRefusal', if_set=False)
                  + self.check('EXPANSION', 'RadioDone') + '\tgiveitem ITEM_HORIZON_RADIO_EXPANSION\n'
                  + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n' + self.mark('EXPANSION')
                  + f'\tgoto {PREFIX}RadioDone\n')
        self.emit('RadioDone', self.say('RadioDone', "Tune to the Poké Flute station\\nnear DIGLETT'S CAVE.") + END)
        self.actor('MAP_KANTO_LAVENDER_TOWN_RADIO_TOWER_1F', 'Radio', (7, 7), 'WOMAN_1')
        self.emit('Snorlax', LOCK + self.check('EXPANSION', 'SnorlaxAsleep', if_set=False)
                  + self.say('SnorlaxWake', 'The radio woke SNORLAX!')
                  + '\tsetwildbattle SPECIES_SNORLAX, 50\n\tdowildbattle\n')
        self.emit('SnorlaxAfterBattle', '\tspecialvar VAR_RESULT, GetBattleOutcome\n'
                  + f'\tgoto_if_eq VAR_RESULT, B_OUTCOME_WON, {PREFIX}SnorlaxClear\n'
                  + f'\tgoto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, {PREFIX}SnorlaxClear\n' + END)
        self.emit('SnorlaxAsleep', self.say('SnorlaxAsleep', 'SNORLAX is fast asleep.') + END)
        self.emit('SnorlaxClear', self.mark('SNORLAX') + f'\tsetflag {SNORLAX_FLAG}\n'
                  + '\tremoveobject LOCALID_HORIZON_KANTO_SNORLAX\n' + END)
        self.actor(names['Route11'], 'Snorlax', (6, 8), 'SPECIES(SNORLAX)', flag=SNORLAX_FLAG,
                   local_id='LOCALID_HORIZON_KANTO_SNORLAX')

    def travel(self, names):
        self.actor(names['CeladonCity_DepartmentStore_4F'], 'DollMart', (3, 13), 'MART_EMPLOYEE')
        self.emit('DollMart', LOCK + '\tpokemart HorizonKanto_DollStock\n' + END
                  + '\t.align 2\nHorizonKanto_DollStock:\n'
                    '\t.2byte ITEM_POKE_DOLL, ITEM_POKE_BALL, ITEM_POTION, ITEM_ANTIDOTE, '
                    'ITEM_PARALYZE_HEAL, ITEM_REPEL, ITEM_NONE\n')
        self.emit('Copycat', LOCK + self.check('POWER', 'BorderRefusal', if_set=False)
                  + self.check('TRAIN_PASS', 'TrainPassDone')
                  + '\tcheckitem ITEM_POKE_DOLL\n'
                  + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}DollMissing\n'
                  + self.say('DollTrade', 'Trade your Poké DOLL for a PASS?', 'MSGBOX_YESNO')
                  + f'\tgoto_if_eq VAR_RESULT, NO, {PREFIX}End\n'
                  + '\tgiveitem ITEM_HORIZON_TRAIN_PASS\n'
                  + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n\tremoveitem ITEM_POKE_DOLL\n'
                  + self.mark('TRAIN_PASS') + f'\tgoto {PREFIX}TrainPassDone\n')
        self.emit('DollMissing', self.say('DollMissing', r'Bring me a Poké DOLL from the\nCELADON department store.') + END)
        self.emit('TrainPassDone', self.say('TrainPassDone', 'Use my PASS at the train station.') + END)
        self.actor(names['SaffronCity_CopycatsHouse_2F'], 'Copycat', (5, 4), 'GIRL_1')
        self.actor('MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F', 'TrainFromSaffron', (7, 4), 'MAN_1')
        self.actor('MAP_KANTO_VERMILION_CITY_HARBOR_GATE', 'Harbor', (7, 7), 'SAILOR',
                   script=PREFIX + 'HarborInfo')
        self.emit('HarborInfo', self.say('HarborInfo', r'Board the ship for its captain.\nThe ferry desk is on the pier.', 'MSGBOX_NPC') + '\tend\n')

    def rockets(self, names, source):
        self.battle('MoonRocket', 'MOON', (), self.mark('MOON'),
                    r'PROTON: The Game Corner is off\nlimits to anyone without our code.')
        self.actor(names['MtMoon_B2F'], 'MoonRocket', (35, 12), 'MAXIE')
        corner = json.loads((source.tree / 'data/maps/CeladonCity_GameCorner/map.json').read_text())
        poster = next(b for b in corner['bg_events'] if b.get('script', '').endswith('_Poster'))
        self.sign(names['CeladonCity_GameCorner'], (poster['x'], poster['y']), 'Poster')
        self.emit('Poster', LOCK + self.check('MOON', 'BorderRefusal', if_set=False) + self.mark('POSTER')
                  + self.say('Poster', 'A passage opens behind the poster!') + END)
        for label, symbol, room, point in (
            ('LiftKey', 'LIFT_KEY', 'RocketHideout_B4F', (3, 2)),
            ('CardKey', 'CARD_KEY', 'SilphCo_5F', (22, 21)),
        ):
            self.emit(label, LOCK + self.check(symbol, 'End') + f'\tgiveitem ITEM_{symbol}\n'
                      + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n' + self.mark(symbol)
                      + f'\tsetflag FLAG_HIDE_HORIZON_KANTO_{symbol}\n'
                      + '\tremoveobject VAR_LAST_TALKED\n' + END)
            self.actor(names[room], label, point, 'ITEM_BALL', flag=f'FLAG_HIDE_HORIZON_KANTO_{symbol}')
        self.battle('HideoutBoss', 'HIDEOUT', ('MOON', 'POSTER', 'LIFT_KEY'), self.mark('HIDEOUT'),
                    r'PETREL: You found our lift key.\nYou still have to get past me!')
        self.actor(names['RocketHideout_B4F'], 'HideoutBoss', (19, 4), 'MAXIE')
        self.say('SilphDefeat', 'Our plans here are finished.')
        self.emit('SilphBoss', LOCK + self.check('HIDEOUT', 'BorderRefusal', if_set=False)
                  + self.check('CARD_KEY', 'BorderRefusal', if_set=False) + self.check('SILPH', 'SilphWon')
                  + self.special('FirstClimax') + f'\tgoto_if_eq VAR_RESULT, 2, {PREFIX}SilphHoldouts\n'
                  + self.say('SilphNeutral', r'ARIANA: SILPH has technology\nwe need. Stand aside!')
                  + f'\tgoto {PREFIX}SilphBattle\n')
        self.emit('SilphHoldouts', self.say('SilphHoldouts', r'ARIANA: JOHTO lost the broadcast.\nOur KANTO team still stands!')
                  + f'\tgoto {PREFIX}SilphBattle\n')
        self.emit('SilphBattle', f'\tgoto_if_defeated {trainer("SILPH")}, {PREFIX}SilphWon\n'
                  + f'\ttrainerbattle_no_intro {trainer("SILPH")}, {PREFIX}Text_SilphDefeat\n'
                  + f'\tgoto {PREFIX}SilphWon\n')
        self.emit('SilphWon', self.special('RecordSilph')
                  + f'\tgoto_if_eq VAR_RESULT, 2, {PREFIX}SilphEnd\n'
                  + self.say('SilphRetreat', r'ARIANA: We are pulling out.\nThe team in JOHTO will hear of this.') + END)
        self.emit('SilphEnd', self.say('SilphEnd', 'The KANTO operation is over.') + END)
        self.actor(names['SilphCo_11F'], 'SilphBoss', (6, 11), 'AQUA_MEMBER_F')

    def main(self, names, source):
        self.emit('End', END)
        self.emit('BorderRefusal', self.say('BorderRefusal', 'The way is closed for now.', 'MSGBOX_SIGN') + END)
        self.gyms(names)
        self.power(names)
        self.travel(names)
        self.rockets(names, source)
        self.say('MentorDefeat', 'Keep raising your team!')
        self.emit('Mentor', LOCK + '\tspecialvar VAR_RESULT, HorizonM3_IsGuestHere\n'
                  + f'\tgoto_if_eq VAR_RESULT, TRUE, {PREFIX}MentorGuest\n'
                  + self.check('MENTOR', 'MentorDone') + self.say('Mentor', 'BLUE: Ready for a practice match?')
                  + f'\ttrainerbattle_no_intro {trainer("MENTOR")}, {PREFIX}Text_MentorDefeat\n'
                  + self.mark('MENTOR') + END)
        self.emit('MentorGuest', self.say('MentorGuest', r'BLUE: A visitor? Welcome to KANTO.\nLook for me at VIRIDIAN GYM.') + END)
        self.emit('MentorDone', self.say('MentorDone', r'BLUE: See you again in VIRIDIAN.') + END)
        self.actor(names['Route22'], 'Mentor', (25, 4), 'RIVAL_BRENDAN_NORMAL')
        for label, action, room, point, gfx in GIFTS:
            self.gift(label, action)
            if room:
                self.emit(label, LOCK + f'\tgoto {PREFIX}{label}Gift\n')
                self.actor(names[room], label, point, gfx)
        self.emit('OakRevisit', '\t.ifdef HorizonM5Enabled\n\tcall HorizonM5_ProfessorGreeting\n\t.endif\n'
                  + '\tcall HorizonM3_OfferPass\n' + self.special('CountBadges')
                  + f'\tgoto_if_ge VAR_RESULT, 8, {PREFIX}RockClimbGift\n'
                  + self.say('OakRevisit', r'OAK: The S.S. AQUA sails from\nVERMILION HARBOR.') + END)
        local = 'LOCALID_HORIZON_KANTO_SILVER'
        hide = 'FLAG_HIDE_HORIZON_KANTO_SILVER'
        self.actor(names['PalletTown_ProfessorOaksLab'], 'Silver', (7, 6), 'RIVAL_BRENDAN_NORMAL',
                   local_id=local, flag=hide, script='HorizonKanto_Neutral')
        self.emit('OakSilver', self.special('StartSilverTheft')
                  + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}End\n'
                  + f'\tclearflag {hide}\n\taddobject {local}\n'
                  + self.say('OakSilver', r'SILVER: I am taking {STR_VAR_1}!')
                  + f'\tapplymovement {local}, {PREFIX}SilverExit\n\twaitmovement {local}\n'
                  + f'\tremoveobject {local}\n\tsetflag {hide}\n'
                  + self.say('OakAfterSilver', 'OAK: He slipped out the door!') + END)
        self.emit('SilverExit', '\twalk_down\n' * 5 + '\tstep_end\n')
        self.battle('Red', 'RED', (), '\tspecial HorizonKanto_RecordRed\n'
                    + self.say('RedVictory', 'Your victory is on record.'), 'RED: ...')


def warp(x, y, dest, index):
    return dict(x=x, y=y, elevation=0, dest_map=dest, dest_warp_id=str(index))


def new_endgame(tree, groups, layouts, by_layout, records, rooms, all_maps):
    """Install the original Route 28 approach and summit with existing art banks."""
    from struct import iter_unpack, pack

    template = all_maps['MAP_JOHTO_VICTORY_ROAD_1F']
    layout = by_layout[template['layout']]
    floor, wall, portal = 0x3205, 0x3602, 0x3206
    # Reuse a complete native cave face from the Victory Road bank. Append
    # its climbing variant so existing Victory Road metatiles keep their IDs.
    bank = tree / 'data/tilesets/secondary/johto_m4nativevictoryroad_1f'
    metatiles = bank / 'metatiles.bin'
    attributes = bank / 'metatile_attributes.bin'
    art, attrs = metatiles.read_bytes(), attributes.read_bytes()
    face = 1
    slot = len(attrs) // 2
    if slot >= 512 or len(art) != slot * 16:
        raise ValueError('Victory Road bank has no room for the Mt. Silver climb face')
    behavior = emerald_behaviors((tree / 'include/constants/metatile_behaviors.h').read_text())['MB_ROCK_CLIMB']
    metatiles.write_bytes(art + art[face * 16:(face + 1) * 16])
    layer = int.from_bytes(attrs[face * 2:(face + 1) * 2], 'little') & 0xF000
    attributes.write_bytes(attrs + pack('<H', layer | behavior))
    climb = 0x3600 | slot
    specs = (
        ('Kanto_Route28_Link', 'MAP_KANTO_ROUTE28_LINK', 'REGION_KANTO', 16, 16),
        ('Johto_MtSilverReserved', 'MAP_JOHTO_MT_SILVER_RESERVED', 'REGION_KANTO', 16, 16),
        ('Johto_MtSilverSummit', 'MAP_JOHTO_MT_SILVER_SUMMIT', 'REGION_JOHTO', 20, 17),
    )
    maps = []
    for name, key, region, width, height in specs:
        m = dict(template, id=key, name=name, region=region, map_layout_id=None,
                 connections=None, warp_events=[], coord_events=[], bg_events=[], object_events=[])
        m.pop('map_layout_id')
        m['layout'] = 'LAYOUT_' + key.removeprefix('MAP_')
        m['region_map_section'] = 'MAPSEC_INDIGO_PLATEAU'
        layout_dir = tree / 'data/layouts' / name
        layout_dir.mkdir(parents=True)
        entry = dict(layout, id=m['layout'], name=name + '_Layout', width=width, height=height,
                     blockdata_filepath=f'data/layouts/{name}/map.bin',
                     border_filepath=f'data/layouts/{name}/border.bin')
        by_layout[entry['id']] = entry
        layouts['layouts'].append(entry)
        blocks = [wall if x in (0, width - 1) or y in (0, height - 1) else floor
                  for y in range(height) for x in range(width)]
        if name == 'Kanto_Route28_Link':
            for y in range(4, 12):
                for x in range(1, 8):
                    blocks[y * width + x] = wall
            for x, y in ((12, 14), (4, 1)):
                blocks[y * width + x] = portal
        if name == 'Johto_MtSilverSummit':
            for y in range(1, 13):
                for x in (1, 2, 3, 4, 15, 16, 17, 18):
                    blocks[y * width + x] = wall
            climb_x, cliff_y = SILVER_CLIMB
            for x in range(5, 15):
                blocks[cliff_y * width + x] = wall
            blocks[cliff_y * width + climb_x] = climb
            blocks[15 * width + 10] = portal
        (tree / entry['blockdata_filepath']).write_bytes(pack(f'<{len(blocks)}H', *blocks))
        (tree / entry['border_filepath']).write_bytes(pack('<4H', wall, wall, wall, wall))
        directory = tree / 'data/maps' / name
        directory.mkdir()
        maps.append(m)
        all_maps[key] = m
        pilot.append(tree / 'data/event_scripts.s', f'\t.include "data/maps/{name}/scripts.inc"')
    route, unused, summit = maps
    groups['gMapGroup_KantoHgss'].append(route['name'])
    groups['gMapGroup_Johto'].extend((unused['name'], summit['name']))
    m = all_maps['MAP_JOHTO_VICTORY_ROAD_GATEHOUSE']
    entry = by_layout[m['layout']]
    path = tree / entry['blockdata_filepath']
    blocks = [b for b, in iter_unpack('<H', path.read_bytes())]
    width = entry['width']
    occupied = {(o['x'], o['y']) for o in m['warp_events'] + m['object_events']}
    at = min(((x, y) for x in range(1, width - 1) for y in range(2, 9)
              if (x, y) not in occupied and blocks[y * width + x] == 0x3203
              and blocks[(y + 1) * width + x] == 0x3203),
             key=lambda p: (abs(p[0] - 9) + abs(p[1] - 5), p))
    blocks[at[1] * width + at[0]] = 0x3205
    path.write_bytes(pack(f'<{len(blocks)}H', *blocks))
    m['warp_events'].append(warp(*at, route['id'], 0))
    m['bg_events'].append(dict(type='sign', x=at[0] - 1, y=at[1], elevation=0,
                               player_facing_dir='BG_EVENT_PLAYER_FACING_ANY', script=PREFIX + 'SilverSign'))
    route['warp_events'] = [warp(12, 14, m['id'], len(m['warp_events']) - 1), warp(4, 1, summit['id'], 0)]
    summit['warp_events'] = [warp(10, 15, route['id'], 1)]
    rooms.extend(maps)


def install(tree, source, records, rooms, by_layout, groups, layouts, all_maps):
    new_endgame(tree, groups, layouts, by_layout, records, rooms, all_maps)
    names = {r['row']['name']: key for key, r in records.items()}
    kanto = Campaign(tree, records, rooms)
    kanto.main(names, source)
    kanto.actor(names['VermilionCity'], 'GymCutTree', (19, 24), 'CUTTABLE_TREE',
                flag='FLAG_TEMP_9', script='EventScript_CutTree')
    kanto.actor('MAP_JOHTO_MT_SILVER_SUMMIT', 'Red', (10, 4), 'RED')
    kanto.actor(names['CeruleanCity'], 'CaveGuard', (2, 13), 'MAN_1')
    kanto.emit('CaveGuard', LOCK + kanto.special('CaveOpen')
               + f'\tgoto_if_ne VAR_RESULT, FALSE, {PREFIX}CaveGuardOpen\n'
               + kanto.say('CaveGuard', r'The cave is dangerous. You need\n16 BADGES to go inside.') + END)
    kanto.emit('CaveGuardOpen', kanto.say('CaveGuardOpen', 'You may enter. Watch your step!') + END)

    kanto.actor(names['SaffronCity'], 'SilphGuard', (18, 20), 'MAN_1')
    kanto.emit('SilphGuard', LOCK + kanto.check('SILPH', 'SilphGuardDone')
               + kanto.say('SilphGuard', 'SILPH is under ROCKET control.') + END)
    kanto.emit('SilphGuardDone', kanto.say('SilphGuardDone', 'SILPH is open again.') + END)
    replaces = tree / 'data/scripts/horizon_m3_pallet.inc'
    replace_text(replaces, 'PalletTown_ProfessorOaksLab_Frlg_MapScripts::\n\t.byte 0',
                 'PalletTown_ProfessorOaksLab_Frlg_MapScripts::\n'
                 '\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonKanto_HideSilver\n\t.byte 0')
    kanto.emit('HideSilver', '\tsetflag FLAG_HIDE_HORIZON_KANTO_SILVER\n\tend\n')
    kanto.emit('RadioRetreat', kanto.say('RadioRetreat', r'ARCHER: The team from SILPH has\nreturned. The broadcast goes on!') + '\treturn\n')
    kanto.emit('SilverSign', kanto.say('SilverSign', r'ROUTE 28\nThis way to MT. SILVER.', 'MSGBOX_SIGN') + '\tend\n')

    train = tree / 'data/maps/Johto_GoldenrodCity_MagnetTrainStation/map.json'
    goldenrod = json.loads(train.read_text())
    entry = by_layout[goldenrod['layout']]
    from struct import iter_unpack
    blocks = [b for b, in iter_unpack('<H', (tree / entry['blockdata_filepath']).read_bytes())]
    w = goldenrod['warp_events'][0]
    # Choose an empty floor in the entrance aisle, off the destination mat.
    occupied = {(o['x'], o['y']) for o in goldenrod['object_events'] + goldenrod['warp_events']}
    aisle = sorted(((x, y) for y in range(entry['height']) for x in range(entry['width'])
                    if (x, y) not in occupied and blocks[y * entry['width'] + x] == 0x320A),
                   key=lambda p: (abs(p[0] - w['x']) + abs(p[1] - w['y']), p))
    arrival, attendant = aisle[0], next(p for p in aisle[1:] if p[0] != aisle[0][0])
    goldenrod['object_events'].append(object_event(*attendant, 'MAN_1', PREFIX + 'TrainFromGoldenrod'))
    pilot.write_json(train, goldenrod)
    kanto.changed.add(goldenrod['id'])
    kanto.actors['TrainFromGoldenrod'] = dict(map=goldenrod['id'], x=attendant[0], y=attendant[1],
                                             script=PREFIX + 'TrainFromGoldenrod')
    for start, dest, (x, y) in (
        ('Saffron', goldenrod['id'], arrival),
        ('Goldenrod', 'MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F', (7, 8)),
    ):
        kanto.emit('TrainFrom' + start, LOCK + kanto.special('CanRideTrain')
                   + f'\tgoto_if_eq VAR_RESULT, FALSE, {PREFIX}TrainClosed\n'
                   + kanto.say('Train' + start, 'Board the MAGNET TRAIN?', 'MSGBOX_YESNO')
                   + f'\tgoto_if_eq VAR_RESULT, NO, {PREFIX}End\n'
                   + f'\twarp {dest}, {x}, {y}\n\twaitstate\n\tend\n')
    kanto.emit('TrainClosed', kanto.say('TrainClosed', r'You need working power, a PASS,\nand prior entry to both regions.') + END)
    path = tree / 'data/scripts/horizon_m3.inc'
    replace_text(path, '\tmsgbox HorizonM3_Text_OakReceived, MSGBOX_DEFAULT\n\tgoto HorizonM3_EndInteraction',
                 '\tmsgbox HorizonM3_Text_OakReceived, MSGBOX_DEFAULT\n\tgoto HorizonKanto_OakSilver')
    replace_text(path, 'HorizonM3_OakRevisit:\n\t.ifdef HorizonM5Enabled\n\tcall HorizonM5_ProfessorGreeting\n\t.endif\n'
                 '\tcall HorizonM3_OfferPass\n\tmsgbox HorizonM3_Text_OakRevisit, MSGBOX_DEFAULT\n\tgoto HorizonM3_EndInteraction',
                 'HorizonM3_OakRevisit:\n\tgoto HorizonKanto_OakRevisit')
    path = tree / 'include/constants/flags.h'
    for value, flag in ((0x4D0, 'LIFT_KEY'), (0x4D1, 'CARD_KEY'), (0x4D2, 'SILVER')):
        slot = f'0x{value:X}'
        body, count = re.subn(rf'^#define FLAG_UNUSED_{slot}\s+{slot}[^\n]*$',
                              f'#define FLAG_HIDE_HORIZON_KANTO_{flag} {slot}', path.read_text(), flags=re.M)
        if count != 1:
            raise ValueError(f'Kanto object flag {slot} is occupied')
        path.write_text(body)
    definitions = '\n'.join(f'.set HORIZON_KANTO_{name}, {bit}' for name, bit in kanto.flags.items())
    campaign = tree / 'data/scripts/horizon_kanto_campaign.inc'
    campaign.write_text(definitions + '\n\n' + '\n'.join(kanto.scripts))
    pilot.append(tree / 'data/event_scripts.s', '\t.include "data/scripts/horizon_kanto_campaign.inc"')
    changed = '\n'.join(f'    X({map_id}) \\' for map_id in sorted(kanto.changed))
    (tree / 'include/horizon_kanto_campaign_maps.h').write_text(
        '#define HORIZON_KANTO_CAMPAIGN_MAPS(X) \\\n' + changed + '\n    X(MAP_PALLET_TOWN)\n'
        f'#define HORIZON_KANTO_SILVER_CLIMB_X {SILVER_CLIMB[0]}\n'
        f'#define HORIZON_KANTO_SILVER_CLIFF_Y {SILVER_CLIMB[1]}\n')
    flags_header = (tree / 'include/constants/flags.h').read_text()
    native_prefixes = ('FLAG_VISITED_KANTO_', 'FLAG_HIDE_HORIZON_KANTO_', 'FLAG_HIDE_SEAFOAM_')
    native_flags = {name: int(value, 16) for name, value in re.findall(
        r'^#define (FLAG_\w+)\s+(0x[0-9A-Fa-f]+)\b', flags_header, re.M)
        if name.startswith(native_prefixes) or name == 'FLAG_HORIZON_KANTO_SEAFOAM_INITIALIZED'}
    registry = dict(
        hzsv_region='Kanto',
        legacy_default=0,
        flags=kanto.flags,
        tm_receipts={name: kanto.flags['TM_BASE'] + i for i, (name, *_) in enumerate(GYMS)},
        gift_receipts={name: kanto.flags['GIFT_BASE'] + min(action, 7) for name, action, *_ in GIFTS},
        native_flags=native_flags,
        temporary_flags={'VermilionGymApproachTree': 'FLAG_TEMP_9'},
        persistent_vars={},
        special_arguments={'story_bit_or_badge': 'VAR_0x8004', 'gift_item': 'VAR_0x8000'},
        trainer_slots=kanto.trainer_slots,
        actors=kanto.actors,
        transfer_receipts={'historic_pallet': '0x02000002', 'vermilion_harbor': '0x02012304'},
    )
    pilot.write_json(tree / 'm4-kanto-campaign-registry.json', registry)
    return registry


def open_doors(source, records, mapping, key):
    """Return packed replacements for the existing door courses."""
    rec = records[key]
    layout = rec['layout']
    def block(x, y):
        return layout.blocks[y * layout.width + x]
    def floor(x, y):
        b = block(x, y)
        return b >> 12 == 3 and not b & 0xC00 and layout.metatile(b & 1023).behavior == 0
    if key == 'MAP_VERMILION_CITY_GYM':
        points = {(x, y) for x in range(4, 7) for y in (6, 7)}
        receipt, label = 'SURGE_SWITCH', 'SurgeDoors'
    elif key.startswith('MAP_SILPH_CO_') and key != 'MAP_SILPH_CO_ELEVATOR':
        data = json.loads((source.tree / 'data/maps' / rec['row']['name'] / 'map.json').read_text())
        points = {(b['x'], b['y']) for b in data['bg_events'] if '_Door' in b.get('script', '')}
        receipt, label = 'CARD_KEY', 'CardDoors_' + key.removeprefix('MAP_SILPH_CO_')
    else:
        return None
    if not points:
        return None
    candidates = [(x, y) for y in range(layout.height) for x in range(layout.width)
                  if (x, y) not in points and floor(x, y)]
    if not candidates:
        raise ValueError(f'No floor replacement available for {key}')
    changes = []
    for x, y in sorted(points):
        px, py = min(candidates, key=lambda p: (abs(p[0] - x) + abs(p[1] - y), p))
        changes.append(f'\tsetmetatile {x}, {y}, {mapping[block(px, py) & 1023]}, FALSE\n')
    return receipt, label, ''.join(changes)
