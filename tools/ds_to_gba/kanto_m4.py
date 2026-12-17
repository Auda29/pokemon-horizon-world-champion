"""M4-only Kanto ledger and pinned art preflight.

The probes remain separate from kanto_runtime_maps.convert, which installs the
M4-only runtime headers, banks, services and encounters in the staging tree.
"""
from collections import defaultdict
import json
from pathlib import Path

from .frlg_adapter import FireRedSource, DONOR_COMMIT, pack_pair
from .native_assembly import GENERAL_ANIMATION_RANGES
from .kanto_geometry import reject_procedural_placeholders

LEDGER_PATH = Path(__file__).with_name('kanto_m4_ledger.json')


def ledger():
    data = json.loads(LEDGER_PATH.read_text())
    if data['donor_commit'] != DONOR_COMMIT:
        raise ValueError('Kanto ledger donor differs from pinned adapter')
    names, ids = set(), set()
    for row in data['maps'] + data['append_only']:
        number = int(row['base_hex'], 16)
        if row['name'] in names or number in ids or number & 255 >= 128:
            raise ValueError(f'Duplicate or unrepresentable Kanto map: {row}')
        names.add(row['name'])
        ids.add(number)
        if row['runtime_hex'] is not None and int(row['runtime_hex'], 16) & 255 >= 128:
            raise ValueError('Runtime map index does not fit signed warp field')
    return data


def preflight(donor, *, engine=None):
    """Pack each approved source-pair union, checking real block AND border refs.

    Behavior is neutralized only in this art-only probe. No resulting pack is
    installed into a runtime layout until behavior/callback/connection validation.
    """
    for name in ('kanto_m4.py', 'frlg_adapter.py', 'kanto_geometry.py'):
        reject_procedural_placeholders(Path(__file__).with_name(name).read_text())
    source = FireRedSource(donor)
    groups = defaultdict(list)
    for row in ledger()['maps']:
        if row['disposition'] in {'import', 'retain_m3'}:
            groups[row['primary'], row['secondary']].append(row)
    budgets = {}
    references = 0
    for (primary, secondary), rows in sorted(groups.items()):
        numbers = set()
        for row in rows:
            entry = source.layouts[row['layout']]
            if (entry['primary_tileset'], entry['secondary_tileset']) != (primary, secondary):
                raise ValueError(f"{row['name']}: ledger tileset mismatch")
            layout = source.layout(row['layout'])
            if (layout.width + 15) * (layout.height + 14) > 10240:
                raise ValueError(f"{row['name']}: Emerald map buffer exceeded")
            numbers.update(b & 1023 for b in layout.blocks)
            numbers.update(b & 1023 for b in source.words(entry['border_filepath']))
        output = pack_pair(layout, sorted(numbers), behavior=lambda _: 0,
                           animation_ranges=GENERAL_ANIMATION_RANGES if primary == 'gTileset_General' else ())
        references += len(numbers) * 8
        budgets[primary + '/' + secondary] = dict(
            layouts=sorted({r['layout'] for r in rows}),
            primary=output.primary.budget, secondary=output.secondary.budget)
    report = dict(status='art_preflight_only_not_runtime_import', donor_commit=DONOR_COMMIT,
                  source_pair_count=len(budgets), eight_reference_count=references,
                  tilesets=budgets, school_occluded_reference_repairs=source.repairs)
    if engine is not None:
        report['translation_probe'] = translation_probe(source, engine, groups)
    return report


def translation_probe(source, engine, groups):
    """Fail-closed behavior/animation probe; never install its unqualified banks.

    Report semantic gaps separately from bank overflows. Neither is silently
    neutralized. Tagged encounter bits still require an engine consumer.
    """
    from .frlg_runtime import BehaviorTranslator, animation_plan, pack_animated_pair

    translator = BehaviorTranslator(
        (source.tree / 'include/constants/metatile_behaviors.h').read_text(),
        (engine / 'include/constants/metatile_behaviors.h').read_text())
    packed, blocked = {}, {}
    for (primary, secondary), rows in sorted(groups.items()):
        numbers = set()
        for row in rows:
            layout = source.runtime_layout(row['layout'])
            numbers.update(b & 1023 for b in layout.blocks)
            numbers.update(b & 1023 for b in source.words(
                source.layouts[row['layout']]['border_filepath']))
        key = primary + '/' + secondary
        gaps = set()
        for n in numbers:
            try:
                translator(layout.metatile(n).behavior)
            except ValueError as exc:
                gaps.add(str(exc))
        animations = animation_plan(primary, secondary)
        for animation in animations:
            animation.frames(source.tree)  # Validate every upload, even for blocked pairs.
        if gaps:
            blocked[key] = sorted(gaps)
            continue
        output = pack_animated_pair(layout, sorted(numbers), animations, translator)
        packed[key] = dict(primary=output.primary.budget, secondary=output.secondary.budget,
                           behaviors={translator.name(layout.metatile(n).behavior):
                                      translator(layout.metatile(n).behavior) for n in sorted(numbers)},
                           animations=[a.name for a in animations])
    return dict(status='compiler_probe_not_runtime_import', tilesets=packed,
                blocked_pairs=blocked, encounter_format=dict(marker=0x800, mask=0x300, shift=8),
                engine_encounter_consumer_installed=False,
                pending_engine_predicates=['MB_CYCLING_ROAD_WATER reflection'],
                runtime_maps_installed=False)
