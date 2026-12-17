"""M4-only authored Sinnoh encounters and their persistent identities.

Composition tiers are selected by HorizonRules. A native party entry supplies
presentation and a legal fallback, never a second defeat identity for a tier.
"""
import json
from pathlib import Path
import re

from . import pilot

ROSTERS = Path(__file__).resolve().parents[2] / 'content/rules/trainers.json'


def named_encounters():
    rows = json.loads(ROSTERS.read_text())['sinnoh_trainers']
    if len(rows) != 28:
        raise ValueError('Sinnoh needs 8 leaders, 5 League opponents, 5 rivals and 10 Galactic bosses')
    for i, row in enumerate(rows):
        if row['global_id'] != 1904 + i or row['region'] != 3:
            raise ValueError('Sinnoh named encounter identity drift')
    return rows


def register_trainers(tree):
    header = (tree / 'include/horizon_gba_trainer_ids.h').read_text()
    declared = {name: int(n) for name, n in re.findall(r'#define (TRAINER_HORIZON_SINNOH_\w+) (\d+)', header)}
    parties, registry = [], {}
    for row in named_encounters():
        symbol = 'TRAINER_HORIZON_SINNOH_' + row['encounter']
        if declared.get(symbol) != row['global_id']:
            raise ValueError(f'{symbol}: missing or mismatched native trainer ID')
        cls = {'gym': 'Leader', 'elite': 'Elite Four', 'champion': 'Champion', 'boss': 'Cooltrainer'}[row['role']]
        female = row['name'] in ('Gardenia', 'Fantina', 'Maylene', 'Candice', 'Bertha', 'Cynthia', 'Mars', 'Jupiter')
        pic = 'Cooltrainer F' if female else 'Cooltrainer M'
        parties.append(f'\n=== {symbol} ===\nName: {row["name"]}\nClass: {cls}\nPic: {pic}\n'
                       f'Gender: {"Female" if female else "Male"}\nAI: Basic Trainer\n\nRattata\nLevel: 5\n')
        registry[symbol] = dict(global_id=row['global_id'], slot=row['global_id'] - 1903,
                                archetype=row['trainer_class'], role=row['role'],
                                tier_badges=[0, 4, 8, 16, 24])
    for path in (tree / 'src/data/trainers.party', tree / 'test/battle/trainer_control.party'):
        if path.exists():
            pilot.append(path, '\n'.join(parties))
    pilot.write_json(tree / 'm4-sinnoh-campaign-registry.json', dict(
        hzsv_region='Sinnoh', trainer_slots=registry, legacy_barry=dict(global_id=864, slot=864),
        reserved_global_id=2767, status='named_rosters_only'))
    return registry

# Public Platinum locations, in badge/action receipt order. Source anchors are
# projected through the same cropped matrix origin as every other event.
GIFTS = (
    ('RockSmash', 'OREBURGH_GATE_1F', (7, 20), 'HIKER', None),
    ('Cut', 'ETERNA_CITY', (23, 11), 'WOMAN_1', None),
    ('Defog', 'SOLACEON_RUINS_ROOM_7', (6, 7), 'ITEM_BALL', 0x4E2),
    ('Fly', 'VEILSTONE_CITY_GALACTIC_WAREHOUSE', (13, 8), 'ITEM_BALL', 0x4E3),
    ('Surf', 'CELESTIC_TOWN_CAVE', (10, 3), 'EXPERT_F', None),
    # One tile left of the DS anchor (21,10), leaving the cave's arrival step free.
    ('Strength', 'IRON_ISLAND', (20, 10), 'STEVEN', None),
    ('RockClimb', 'ROUTE_217', (8, 49), 'ITEM_BALL', 0x4E4),
    ('Waterfall', 'SUNYSHORE_CITY', (25, 5), 'WOMAN_1', None),
)


def install_gifts(tree, maps):
    from .m3 import object_event
    from .sinnoh_geometry import floor_component
    by = {m['header']: m for m in maps}
    scripts, actors = [], {}
    for i, (name, header, point, gfx, mirror) in enumerate(GIFTS):
        m = by[header]
        # Replace the source giver's ordinary public stand-in, if present.
        m['objects'] = [o for o in m['objects'] if (o['x'], o['y']) != point]
        blocked = {(o['x'], o['y']) for o in m['objects']} | {(w['x'], w['y']) for w in m['warps']}
        floor = floor_component(m['width'], m['height'], m['blocks'], point, elevations={3})
        if point not in floor or point in blocked:
            raise ValueError(f'{header}: the locked pickup anchor {point} is not available on foot')
        label = 'HorizonSinnoh_Gift' + name
        event = object_event(*point, gfx, label)
        if mirror:
            event['flag'] = 'FLAG_HIDE_HORIZON_SINNOH_GIFT_' + name.upper()
        m['objects'].append(event)
        actors[name] = dict(map=m['id'], packed_id=m['packed'], x=point[0], y=point[1],
                           receipt=184+i, mirror=mirror, script=label,
                           source_anchor=(21, 10) if name == 'Strength' else point)
        hide = '\tremoveobject VAR_LAST_TALKED\n' if mirror else ''
        giver = {'RockSmash': 'HIKER', 'Cut': 'CYNTHIA', 'Surf': 'ELDER', 'Strength': 'RILEY', 'Waterfall': 'JASMINE'}.get(name)
        intro = ''
        if giver:
            intro = f'\tmsgbox {label}Intro, MSGBOX_DEFAULT\n'
            scripts.append(f'{label}Intro:\n\t.string "{giver}: A field guide\\nfor your journey.$"\n')
        scripts.append(f'''{label}::
\tlock
\tfaceplayer
{intro}\tsetvar VAR_0x8004, {i}
\tspecialvar VAR_RESULT, HorizonSinnoh_DeliverGift
\tgoto_if_eq VAR_RESULT, 0, HorizonSinnoh_GiftFull
\tgoto_if_eq VAR_RESULT, 3, HorizonSinnoh_GiftDone
\tgoto_if_eq VAR_RESULT, 4, HorizonSinnoh_GiftLocked
{hide}\tbufferitemname STR_VAR_1, VAR_0x8005
\tmsgbox HorizonSinnoh_GiftReceivedText, MSGBOX_DEFAULT
\trelease
\tend
''')
    for label, text in (
        ('Full', r'Your BAG is full.\nMake room and come back.'),
        ('Done', r'You received my field guide.\nIts SINNOH Badge permits its use.'),
        ('Locked', r'Please finish the local task first.'),
    ):
        scripts.append(f'HorizonSinnoh_Gift{label}::\n\tmsgbox HorizonSinnoh_Gift{label}Text, MSGBOX_DEFAULT\n\trelease\n\tend\n'
                       f'HorizonSinnoh_Gift{label}Text:\n\t.string "{text}$"\n')
    scripts.append(r'''HorizonSinnoh_GiftReceivedText:
\t.string "A gift for your travels!\nReceived {STR_VAR_1}.$"
'''.replace('\\t', '\t'))
    path = tree / 'include/constants/flags.h'
    body = path.read_text()
    for name, _, _, _, mirror in GIFTS:
        if mirror is None:
            continue
        body, count = re.subn(rf'^#define FLAG_UNUSED_0x{mirror:X}\s+0x{mirror:X}[^\n]*$',
                              f'#define FLAG_HIDE_HORIZON_SINNOH_GIFT_{name.upper()} 0x{mirror:X}', body, flags=re.M)
        if count != 1:
            raise ValueError(f'Sinnoh pickup mirror 0x{mirror:X} is occupied')
    path.write_text(body)
    pilot.append(tree / 'data/specials.inc', '\tdef_special HorizonSinnoh_DeliverGift\n\tdef_special HorizonSinnoh_HasGift')
    pilot.append(tree / 'data/event_scripts.s', '\t.include "data/scripts/horizon_sinnoh_gifts.inc"')
    hiker = by['ROUTE_217_WEST_HOUSE']
    hiker['objects'] = [o for o in hiker['objects'] if (o['x'], o['y']) != (4, 5)]
    hiker['objects'].append(object_event(4, 5, 'HIKER', 'HorizonSinnoh_RockClimbHiker'))
    scripts.append(r'''HorizonSinnoh_RockClimbHiker::
\tlock
\tfaceplayer
\tsetvar VAR_0x8004, 6
\tspecialvar VAR_RESULT, HorizonSinnoh_HasGift
\tgoto_if_eq VAR_RESULT, TRUE, HorizonSinnoh_RockClimbHikerFound
\tmsgbox HorizonSinnoh_RockClimbHikerLostText, MSGBOX_DEFAULT
\trelease
\tend
HorizonSinnoh_RockClimbHikerFound:
\tmsgbox HorizonSinnoh_RockClimbHikerFoundText, MSGBOX_DEFAULT
\trelease
\tend
HorizonSinnoh_RockClimbHikerLostText:
\t.string "HIKER: I lost my ROCK CLIMB guide.\nIt must be outside near the house.$"
HorizonSinnoh_RockClimbHikerFoundText:
\t.string "HIKER: You found my field guide!\nThe Icicle Badge permits its use.$"
'''.replace('\\t', '\t'))
    (tree / 'data/scripts/horizon_sinnoh_gifts.inc').write_text('\n'.join(scripts))
    registry_path = tree / 'm4-sinnoh-campaign-registry.json'
    registry = json.loads(registry_path.read_text())
    registry.update(gift_actors=actors, status='development_named_rosters_and_d022',
                    pending=['ordered_gyms_and_puzzles', 'galactic_lakes_distortion', 'sinnoh_league_and_hall',
                             'campaign_release_verification'])
    pilot.write_json(registry_path, registry)
    return actors
