"""Select Trinity's native 60 fps default and review Violet 4.0.0 cheat switches."""
from pathlib import Path
import runpy

from engine_patches import trinity_refresh_rate

MATCH_CUTS = {'main': trinity_refresh_rate}
BINDING = [{
    'what': 'Trinity 60 fps refresh rate', 'now': 'engine', 'goal': 'engine', 'purpose': 'frame rate',
    'why': "Violet opts into Trinity's FPS60 default. The host already honors the interval the engine requests",
    'checked': 'the refreshRate parser matches Violet 1.0.0 and 4.0.0 and Scarlet 4.0.0. Violet 4.0.0 selects a one-refresh interval and a 16.67 ms engine step on Mac',
}, {
    'what': 'Scarlet and Violet indoor movement accumulators', 'now': 'game', 'goal': 'game', 'purpose': 'frame rate',
    'why': 'Two game-owned Lua loops use a fixed 30 Hz step during indoor motion. The packer matches their typed constants and aligns them with the 60 Hz engine cadence.',
    'checked': 'both loops match on Scarlet and Violet 1.0.0 and 4.0.0. Scarlet 4.0.0 no longer flickers in the Mac bedroom while the player moves and the camera follows',
}]

# Exact 4.0.0 only. See docs/reports/cheats/01008F6008C5E000-709bfd6611529864-v4.0.0.md
# for source and NSO provenance. Ordinals below count substantive rows from 1,
# including the untrusted global Restore row. Off uses the verified NSO word.
_violet_400 = ('01008F6008C5E000', '709bfd66115298640155fcc4979dba15',
               '709bfd66115298640155fcc4979dba15')
_natures = ('Hardy', 'Lonely', 'Brave', 'Adamant', 'Naughty', 'Bold', 'Docile',
            'Relaxed', 'Impish', 'Lax', 'Timid', 'Hasty', 'Serious', 'Jolly',
            'Naive', 'Modest', 'Mild', 'Quiet', 'Bashful', 'Rash', 'Calm', 'Gentle',
            'Sassy', 'Careful', 'Quirky')

CHEAT_SWITCHES = {
    _violet_400: [
        # Rows 7–11: one ADD W20,W22,W20,LSL #n; mutually exclusive shift counts.
        ('candy-exp', 'Candy EXP multiplier', (
            (0x020F2688, 0x0B1402D4,
             [[0x0B1406D4], [0x0B140AD4], [0x0B140ED4], [0x0B1412D4], [0x0B1416D4]], None),
        ), dict(choices=[dict(value=n, id=f'{2**n}x', label=f'{2**n}x') for n in range(1, 6)],
                default_choice=1)),
        # Rows 28–52: one selector byte read by both setters. Off is distinct
        # from Hardy (immediate 0). The disabled paths replay the LDRH at guest SP.
        ('nature', 'Encounter nature', (
            (0x00DEF85C, 0x794077E1, [[0x52800001 | (n << 5)] for n in range(25)], ('capture', 0)),
            (0x00DEF868, 0x79407BE1, [[0x52800001 | (n << 5)] for n in range(25)], ('reuse', 0)),
        ), dict(choices=[dict(value=n, id=name.lower(), label=name) for n, name in enumerate(_natures, 1)],
                default_choice=1)),
        # Row 27: the six LDRB-to-MOV changes share a second selector snapshot.
        # Function 00DEF2B8 allocates 0xF0 bytes and sets X29 = SP+0xB0. The
        # copied input occupies SP+8..0x67, and the output starts at SP+0x68.
        # No access or address escape to SP+0/+1 was found. The setters form
        # one fall-through path with no direct branch into the middle. Neither
        # this scan nor the ABI proves absence of every computed incoming edge.
        # Each feature snapshots independently; this is not a joint revision.
        ('six-ivs', 'Encounter: Six perfect IVs', (
            (0x00DEF8C8, 0x394103E1, [[0x528003E1]], ('capture', 1)),
            (0x00DEF8D4, 0x39410BE1, [[0x528003E1]], ('reuse', 1)),
            (0x00DEF8E0, 0x394113E1, [[0x528003E1]], ('reuse', 1)),
            (0x00DEF8EC, 0x39411BE1, [[0x528003E1]], ('reuse', 1)),
            (0x00DEF8F8, 0x394123E1, [[0x528003E1]], ('reuse', 1)),
            (0x00DEF904, 0x39412BE1, [[0x528003E1]], ('reuse', 1)),
        ), dict(choices=[dict(value=1, id='perfect', label='Six perfect IVs')], default_choice=1)),
        # Row 55: change just the W21 inheritance count on this path, 5 -> 6.
        ('destiny-knot', 'Destiny Knot inherits 6 IVs', ((0x020F0334, 0x528000B5, (0x528000D5,)),)),
        # Row 64: MOVZ changes the divisor used by FDIV at 0x00D05914 from
        # 180.0f to 75.0f. This does not establish a camera angle limit.
        ('improved-camera', 'Improved Camera', ((0x00D058DC, 0x52A86697, (0x52A852D7,)),)),
        # Row 6: snapshot at each adjacent compare/back-edge pair. SP+0 is
        # outside this frame's referenced locals (first is SP+4). When enabled
        # both instructions are NOPs and the original incoming NZCV is kept.
        ('disable-exp-share', 'Disable EXP Share', (
            (0x01781BAC, 0xEB0802FF, [[0xD503201F]], ('capture', 0)),
            (0x01781BB0, 0x54FFE741, [[0xD503201F]], ('reuse', 0),
             dict(original=(0x01781898, 0x01781BB4), variants=[None])),
        ), dict(choices=[dict(value=1, id='disabled', label='Disable EXP Share')], default_choice=1)),
        # Row 12: 0197E3F0 can branch past 0197E428, so capture at the preceding
        # unchanged load. Both approaches reach 0197E434 with a valid snapshot
        # in private SP+0. Early returns skip the anchor and all consumers.
        # Off uses the real LDRB at 0197E4BC, not the incorrect TXT restore.
        ('fast-capture', '100% Fast Capture', (
            (0x0197E3EC, 0x3940A6A8, [[0x3940A6A8]], ('capture', 0)),
            (0x0197E428, 0x12000008, [[0x52800028]], ('reuse', 0)),
            (0x0197E434, 0x5400040A, [[0x14000020]], ('reuse', 0),
             dict(original=(0x0197E4B4, 0x0197E438), variants=[(0x0197E4B4, 0x0197E438)])),
            (0x0197E4BC, 0x39400668, [[0x52800028]], ('reuse', 0)),
            (0x0197E4C4, 0x52800068, [[0x52800028]], ('reuse', 0)),
        ), dict(choices=[dict(value=1, id='fast', label='100% Fast Capture')], default_choice=1)),
        # Rows 56–58: one choice for the loop setup. SP+0x18 is in an untouched
        # eight-byte gap between register saves. No branch enters between the
        # sites; stock and Masuda retain CBZ and its original exit. Do not mix
        # the two 64K recipes: their combined cost/semantics have not been tested.
        ('egg-rolls', 'Egg Shiny Rolls', (
            (0x020F0708, 0x528000C8, [[0x52800C08], [0x528000C8], [0x529FFFE8]], ('capture', 0x18)),
            (0x020F0714, 0x11000909, [[0x11008109], [0x11000909], [0x11000909]], ('reuse', 0x18)),
            (0x020F071C, 0x340001D6, [[0x110042D6], [0x529FFFF6], [0x340001D6]], ('reuse', 0x18),
             dict(original=(0x020F0754, 0x020F0720), variants=[None, None, (0x020F0754, 0x020F0720)])),
        ), dict(choices=[dict(value=1, id='16x', label='16x Shiny Chance'),
                        dict(value=2, id='64k-shiny', label='64K Shiny Rolls'),
                        dict(value=3, id='64k-masuda', label='64K Masuda Rolls')], default_choice=1)),
        # Rows 22–23: capture once before any calls or branches, at the end
        # of the prologue. Guest SP+2 is in the unused frame prefix, separate
        # from nature and IVs. Both observed external direct entries target
        # the prologue; the scan does not exclude arbitrary computed entries.
        # Reuse through both loops: never mix counter and compare conventions.
        ('encounter-shiny', 'Encounter Shiny Mode', (
            (0x00DEF2D0, 0xAA0803F3, [[0xAA0803F3], [0xAA0803F3]], ('capture', 2)),
            (0x00DEF3EC, 0x54000141, [[0x1400000A], [0x54000141]], ('reuse', 2),
             dict(original=(0x00DEF414, 0x00DEF3F0), variants=[(0x00DEF414, 0x00DEF3F0)] * 2)),
            (0x00DEF424, 0x54005180, [[0xD503201F], [0x54005180]], ('reuse', 2),
             dict(original=(0x00DEFE54, 0x00DEF428), variants=[None, (0x00DEFE54, 0x00DEF428)])),
            (0x00DEF430, 0x540036A1, [[0x140001B5], [0x540036A1]], ('reuse', 2),
             dict(original=(0x00DEFB04, 0x00DEF434), variants=[(0x00DEFB04, 0x00DEF434)] * 2)),
            (0x00DEF438, 0x340002C8, [[0x340002C8], [0x11000508]], ('reuse', 2),
             dict(original=(0x00DEF490, 0x00DEF43C), variants=[(0x00DEF490, 0x00DEF43C), None])),
            (0x00DEF448, 0x2A1F03F5, [[0x2A1F03F5], [0x531E7515]], ('reuse', 2)),
            (0x00DEF480, 0x3940FFE8, [[0x3940FFE8], [0x52800028]], ('reuse', 2)),
            (0x00DEF484, 0x110006B5, [[0x110006B5], [0x510006B5]], ('reuse', 2)),
            (0x00DEF488, 0x6B0802BF, [[0x6B0802BF], [0x6B15011F]], ('reuse', 2)),
            (0x00DEFB0C, 0x54000B61, [[0x1400005B], [0x54000B61]], ('reuse', 2),
             dict(original=(0x00DEFC78, 0x00DEFB10), variants=[(0x00DEFC78, 0x00DEFB10)] * 2)),
            (0x00DEFC84, 0x54FFC061, [[0xD503201F], [0x54FFC061]], ('reuse', 2),
             dict(original=(0x00DEF490, 0x00DEFC88), variants=[None, (0x00DEF490, 0x00DEFC88)])),
            (0x00DEFCB8, 0x2A1F03F7, [[0x2A1F03F7], [0x531E7517]], ('reuse', 2)),
            (0x00DEFCF4, 0x3940FFE8, [[0x3940FFE8], [0x52800028]], ('reuse', 2)),
            (0x00DEFCF8, 0x110006F7, [[0x110006F7], [0x510006F7]], ('reuse', 2)),
            (0x00DEFCFC, 0x6B0802FF, [[0x6B0802FF], [0x6B17011F]], ('reuse', 2)),
        ), dict(choices=[dict(value=1, id='force', label='Force Shiny'),
                        dict(value=2, id='4x', label='4x Shiny Chance')], default_choice=1)),
        # Row 53: each caller consumes its own predicate result immediately.
        # Skipping the original calls matches the source; it does not preserve
        # any side effects of the rule helpers. Row 54 shares the first call.
        # Its CMP+CSET reproduces the source's W0 and NZCV at 00BF4170;
        # the remaining original X1/X2 argument setup writes dead registers.
        ('ignore-evolution', 'Evolution conditions', (
            (0x00BF416C, 0x94000515, [[0x52800020], [0x7100071F, 0x1A9F17E0]], None,
             dict(call=dict(target=0x00BF55C0),
                  predicates=[None, dict(register=24, immediate=1, condition='eq')],
                  independence='Local W0 consumer at 00BF4170; no mode-dependent state passed to the other sites')),
            (0x01CF49DC, 0x9410128D, [[0x52800020], [0x9410128D]], None,
             dict(call=dict(target=0x020F9410),
                  independence='Local W0 consumer at 01CF49E0; no mode-dependent state passed to the other sites')),
            (0x020F75F8, 0x94000752, [[0x52800020], [0x94000752]], None,
             dict(call=dict(target=0x020F9340),
                  independence='Local W0 consumer at 020F75FC; no mode-dependent state passed to the other sites')),
        ), dict(choices=[dict(value=1, id='ignore', label='Ignore Evolution Conditions'),
                        dict(value=2, id='second-split', label='Force Second Split Evolution')], default_choice=1)),
        # Row 61 skips the original query and its initialization, as in the
        # TXT. Validate the output record and disabled behavior on device.
        ('iv-judge', 'Unlock IV Judge', (
            (0x01CD5980, 0x9400627E, [[0x52800020]], None, dict(call=dict(target=0x01CEE378))),
        ), dict(choices=[dict(value=1, id='unlock', label='Unlock IV Judge')], default_choice=1)),
    ],
}

# Frozen digests bind the review to the full groups (including V2 snapshots
# and choice metadata). Static rationale is recorded here; the user
# attestation for the final localized candidate is registered below.
_candidate = 'ios-build-patch-pending-test'
CHEAT_SWITCH_REVIEWS = {
    _violet_400: {
        'candy-exp': dict(id='violet-400-candy-exp', executor=True, status=_candidate,
                          behavior='Static: exact-build shifted ADD variants; gameplay pending',
                          source_sha256='3f50020fccee54f3aa8b36458d180030f3c4216f33880e368af6227a4ef3732f'),
        'nature': dict(id='violet-400-nature', executor=True, status=_candidate,
                       behavior='Static: W1 arguments at two setters; gameplay pending',
                       source_sha256='4e21578a16d7ed2c6384e8856a7547cf5083b83de3e99ecbbf07aa461ee22c32'),
        'six-ivs': dict(id='violet-400-six-ivs', executor=True, status=_candidate,
                        behavior='Static: W1 arguments at six setters; gameplay pending',
                        source_sha256='179e2159b71b6c0dddc221da3e56ef1f620ed6d73d8b134d228d00e24cb979d7'),
        'destiny-knot': dict(id='violet-400-row-54', executor=True, status=_candidate,
                             behavior='Static: exact-build W21 count change; gameplay pending',
                             source_sha256='f08b0a472a9512ccd7fd020d6ddd934dce147304f5b33702711f5808514b6ec5'),
        'improved-camera': dict(id='violet-400-improved-camera', executor=True, status=_candidate,
                                 behavior='Static: exact-build float divisor change; gameplay pending',
                                 source_sha256='cf9822b965840b6804634ed4c8d26dd067ba15be84febd6685ce96b41ffbd4da'),
        'disable-exp-share': dict(id='violet-400-disable-exp-share', executor=True, status=_candidate,
                                  behavior='Static: skip the exact loop back-edge; gameplay pending',
                                  source_sha256='88b965b5dfec3089566de3fcb5f48d55cac73ae0c5dbee7069289d4660aa4e3a'),
        'fast-capture': dict(id='violet-400-fast-capture', executor=True, status=_candidate,
                             behavior='Static: force exact capture result branch; gameplay pending',
                             source_sha256='bdd57b6712ea15e77a787b760dd0abf5b47ea4cdccce5133682a42feab92dd11'),
        'egg-rolls': dict(id='violet-400-egg-rolls', executor=True, status=_candidate,
                           behavior='Static: exact roll setup and exit variants; gameplay and timing pending',
                           source_sha256='93aeef40b86120c3f54af96cc5430feb082854c37e79cc26106d4b53c10cbab1'),
        'encounter-shiny': dict(id='violet-400-encounter-shiny', executor=True, status=_candidate,
                                behavior='Static: original edges and bounded retry arms; gameplay pending',
                                source_sha256='64c13014946dcf7cf5bc3bc0ddb7129ab207eaaf4b8242324af0658fe06f3bc5'),
        'ignore-evolution': dict(id='violet-400-ignore-evolution', executor=True, status=_candidate,
                                 behavior='Static: direct bypass or second-split predicate; rule helper effects and gameplay pending',
                                 source_sha256='0a52b5e5bc814eb106a13ca84bce41207841d721c2607da39f4b990c3d4a1839'),
        'iv-judge': dict(id='violet-400-iv-judge', executor=True, status=_candidate,
                         behavior='Static: exact query bypass; initialization and output record behavior pending',
                         source_sha256='00052ec8c0e48c25062e93cadf791ad8d51780a489950ac6550e2f9e03362c13'),
    },
}

# Required sibling: a missing recipe must fail the rewrite, not drop choices.
_profile_path = Path(__file__).resolve()
_encounter = runpy.run_path(str(_profile_path.with_name('encounter.py')))['encounter']
_recipes = [_encounter(_violet_400)]
for _name in ('ability', 'battle', 'items', 'timing'):
    _groups = runpy.run_path(str(_profile_path.with_name(f'{_name}.py')))[_name](_violet_400)
    if not _groups:
        raise ValueError(f'No Violet {_name} recipes for {_violet_400}')
    _recipes.extend(_groups)
for _group, _review in _recipes:
    if _group[0] in CHEAT_SWITCH_REVIEWS[_violet_400]:
        raise ValueError(f'Duplicate Violet cheat group {_group[0]}')
    CHEAT_SWITCHES[_violet_400].append(_group)
    CHEAT_SWITCH_REVIEWS[_violet_400][_group[0]] = _review

# Simplified Chinese display labels are a presentation overlay. Validate every
# original review digest before replacing only group/choice labels.
_labels_zh = runpy.run_path(str(_profile_path.with_name('labels_zh.py')))['localize']
_localized_digests = {
    'candy-exp': '84e6a9e29c47d6323403a839a9af95a6536810c2619585eddf11c1e850da0da0',
    'nature': '95aba016b999c600c56158a7dc7cfa13a5f39220d47c2740395f116f87c0cfd7',
    'six-ivs': '2c38b3235ac3497859a1cb5a146cf1fd7ee182d1db1a243bc1a7e918534cf242',
    'destiny-knot': '01f35c3e9eddc8d6baa1ff932009907e4d5784225deed977724d0a97167f3735',
    'improved-camera': '70173246849ebbfcbc3c210f8f8e552636bea6a6d042152068ccb541b51791a0',
    'disable-exp-share': 'f391bf12cf58f042cf6006a566f11e336ff120b40f394d62bd99e3d624f34e93',
    'fast-capture': '5f312ff08ca0bcc34bc820f03322479093689e5927c4f93d6a45121c25eb67b7',
    'egg-rolls': '71fe573aaa91d9e10730a55a630d3624e0c5f137da165042fcd3e3f00b6fca3d',
    'encounter-shiny': '83ed67c47bf391233e8aee2f825377f9872cdc1707aa89e96bf475682c0070df',
    'ignore-evolution': '48ad5bc51090c593b194eb373242d78f378eb5b6146001aaacae1a9f4a400ac8',
    'iv-judge': '2c3026eeb8536a84347eedd43e1d4dc13df2aa3f603aa78ab53cd8dea9a61faa',
    'encounter': '9736cca977a0fda7dd57e117a5424afc7ffd5d2398541dadcedf218ecb411128',
    'ability': '21b9443c743b2d2964a3a0d08bd26b02383da4ac0765b54fecc6970178712478',
    'battle-damage': '67000ff77e2aee96d475b41e3ab7051ce8112ec430ec138dd5a85bdf3188212f',
    'battle-pp': '2198202f954389a37f0ef1f8c735cc6fbd959c32ef4fa37ea2b67be28a216a4f',
    'items': 'e5e51de849bfa37bc9e432cbcc70d606771d87bb36305604d16617c645b9b571',
    'timing': 'b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e',
}
from cheat_switch import digest as _group_digest
_original_groups = CHEAT_SWITCHES[_violet_400]
if set(_localized_digests) != {group[0] for group in _original_groups}:
    raise ValueError('Violet localization group coverage mismatch')
for _group in _original_groups:
    _key = _group[0]
    _review = CHEAT_SWITCH_REVIEWS[_violet_400][_key]
    if _review.get('source_sha256') != _group_digest(_group):
        raise ValueError(f'Violet original review digest mismatch: {_key}')
    _original_digest = _review['source_sha256']
    _localized = _labels_zh(_group)
    if _group_digest(_localized) != _localized_digests[_key]:
        raise ValueError(f'Violet localized digest mismatch: {_key}')
    _review['original_source_sha256'] = _original_digest
    _review['source_sha256'] = _localized_digests[_key]
CHEAT_SWITCHES[_violet_400][:] = [_labels_zh(group) for group in _original_groups]


# User attestation, 2026-12-30: all cheats passed on Mac and iOS, both
# enabled behavior and disabled-state restoration. No independent run implied.
for _review in CHEAT_SWITCH_REVIEWS[_violet_400].values():
    del _review['status']
    _review.update(
        platform_status={'mac': 'mac-data-ready', 'ios': 'ios-build-patch-ready'},
        behavior_tested=True, disabled_restore_tested=True,
        validation_build_id=_violet_400[1],
        behavior='User attestation (2026-12-30): enabled behavior and disabled-state restoration passed on Mac and iOS',
    )
