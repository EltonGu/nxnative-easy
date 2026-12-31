"""Animal Crossing: New Horizons v3.0.3 (01006F8002326000) cheat policy.

Code-type source effects are handled through the build-time precompiled switch
path.  Button-gated code effects (super jump, wall clip, speed multipliers and
time acceleration) are not converted to static switches and remain excluded.
Data-type effects stay on the runtime data_vm path with static target reviews.

The packaged TXT is the profile-local normalized copy of the supplied 3.0.3
source (zero-offset register A made explicit for standalone heap rows).  The
original input TXT is left untouched.
"""

_TITLE = '01006F8002326000'
_MAIN = 'ff1d1c05670db6021c85b624a710b963'
_IDENTITY = (_TITLE, _MAIN, _MAIN)
_TXT_SHA = 'cf30489c221eff07db7e73537009187e5f9c9e766dbd57218420e0e5bd6186b2'

CHEAT_SWITCHES = {
    _IDENTITY: [
        # Source row 35: NOP the unconditional time store at main+0x981B28.
        # The source row 36 restore code is covered by disabling the switch.
        ('time-stop', '\u65f6\u95f4\u505c\u6b62', (
            (0x981b28, 0xf9203260, (0xd503201f,)),
        )),
    ],
}

_SWITCH_DIGEST = '8af13d545f86820383f6a136695479e16677f169b23fe70ef6c639aa84a37578'
CHEAT_SWITCH_REVIEWS = {
    _IDENTITY: {
        'time-stop': dict(
            id='acnh-time-stop',
            executor=True,
            status='ios-build-patch-pending-test',
            platform_status=dict(ios='ios-build-patch-pending-test', mac='mac-build-patch-pending-test'),
            behavior_tested=False,
            disabled_restore_tested=False,
            behavior='Source row 35: replace str x0,[x19,#0x4060] at main+0x981B28 (F9203260) with NOP (D503201F); enabled behavior and disabled restoration await matching-build device validation',
            source_sha256=_SWITCH_DIGEST,
            supersedes=[dict(source_sha256=_TXT_SHA, ordinal=35)],
        ),
    },
}

_DATA_STRUCTURE = (
    'fixed heap-relative 8-byte value pair (two 32-bit fields) at the exact v3.0.3 '
    'source offset; field layout and in-game meaning pending runtime validation'
)
_DATA_LIFETIME = 'heap allocation valid while the island/session heap is live; source v3.0.3 address'
_DATA_FAILURE = 'executor bounds-checks the heap write; a rejected write leaves game memory unchanged'
_DATA1_STRUCTURE = (
    'fixed heap-relative 1-byte scalar at the exact v3.0.3 source offset; '
    'in-game meaning pending runtime validation'
)


def _data_review(row_id, label, width, offset, structure):
    return dict(
        id=row_id,
        executor=True,
        behavior='Source v3.0.3 data effect: %s; runtime value and restoration pending matching-build device validation' % label,
        behavior_tested=False,
        disabled_restore_tested=False,
        title_id=_TITLE,
        main_build_id=_MAIN,
        bindings=[dict(module='main', build_id=_MAIN)],
        source_sha256=_TXT_SHA,
        meta_sha256=None,
        targets=[dict(
            kind='data', operation='store_static', width=width, offset=offset, region='heap',
            module='main', writable=True, alignment=width, pointer_path='direct',
            structure=structure, lifetime=_DATA_LIFETIME, failure=_DATA_FAILURE,
        )],
    )


CHEAT_REVIEWS = {
    'records': {
        'txt:18': _data_review(
            'acnh-miles-cap', 'Nook Miles cap 9,999,999', 8, 0xB27961C8, _DATA_STRUCTURE),
        'txt:19': _data_review(
            'acnh-resort-coin-cap', 'resort coin cap 999', 8, 0xB449E6C8, _DATA_STRUCTURE),
        'txt:20': _data_review(
            'acnh-bag-bells-cap', 'bag bells cap 999,999', 8, 0xB27BB810, _DATA_STRUCTURE),
        'txt:21': _data_review(
            'acnh-resort-ticket-max', 'resort tickets max', 8, 0xB27F7D60, _DATA_STRUCTURE),
        'txt:27': _data_review(
            'acnh-fast-dialogue', 'fast dialogue text', 1, 0x0BD9B9FC, _DATA1_STRUCTURE),
        'txt:30': _data_review(
            'acnh-full-stamina', 'full stamina', 1, 0xB9763A00, _DATA1_STRUCTURE),
    },
}
