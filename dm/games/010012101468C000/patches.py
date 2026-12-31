"""Metroid Prime Remastered v0 (010012101468C000, main 67c9ca14...).

Exact-build review of the source cheat TXT in the game root:
  cheats/67C9CA1428222752.txt
The two data rows are pointer-chain writes through a relocated main BSS
global. The moon-jump row is a button-gated code write: it restores the
original word while B is not held, so it cannot be represented by an
unconditional build-time replacement and stays report-only.
"""
CHEAT_REVIEWS = {
    'records': {
        'txt:1': dict(
            id='metroid-prime-infinite-health',
            title_id='010012101468C000',
            main_build_id='67c9ca1428222752f951021464a7b359',
            bindings=[dict(module='main',
                           build_id='67c9ca1428222752f951021464a7b359')],
            source_sha256='8aa7be51b73d75f57285cdb9d42fc6f96a2635646be3c47de06ab6fec6792446',
            meta_sha256=None,
            executor=True,
            behavior_tested=False,
            disabled_restore_tested=False,
            targets=[
                dict(
                    operation='load', width=8, region='main', offset=0x0459CC70,
                    module='main', writable=True, kind='data', alignment=8,
                    pointer_path='direct',
                    structure=('main BSS pointer slot 0x0459CC70; the RELATIVE '
                               'relocation at main+0x12129D0 points it at main data '
                               '0x21226A0'),
                    lifetime='module',
                    failure=('a failed read leaves the register unchanged and skips '
                             'the dependent write'),
                ),
                dict(
                    operation='load', width=8, region='main', offset=0x20,
                    module='main', writable=True, kind='data', alignment=8,
                    pointer_path=[
                        'main+0x0459CC70 -> main+0x21226A0 (relocated global)',
                        'main+0x21226A0+0x20 -> player status pointer field '
                        '(file address main+0x21226C0)',
                    ],
                    structure=('pointer field at main data object 0x21226A0+0x20 '
                               'that leads to the player status object'),
                    lifetime=('module; the pointer is populated at runtime and may '
                              'remain null until gameplay'),
                    failure=('a null or unmapped pointer fails the read and skips '
                             'the dependent store'),
                ),
                dict(
                    operation='store_pointer', width=4, region='heap', offset=0,
                    module='main', writable=True, kind='data', alignment=4,
                    pointer_path=[
                        'main+0x0459CC70 -> main+0x21226A0 (relocated global)',
                        'main+0x21226A0+0x20 -> player status object',
                        'player status+0x0C -> 32-bit health float',
                    ],
                    structure=('32-bit float health field at player status+0x0C; '
                               'the TXT adds 0x0C before the store'),
                    lifetime=('gameplay session; the player status object is '
                              'replaced on scene changes'),
                    failure=('an invalid pointer fails the write; the cheat stays '
                             'enabled and retries'),
                ),
            ],
        ),
        'txt:2': dict(
            id='metroid-prime-infinite-missiles',
            title_id='010012101468C000',
            main_build_id='67c9ca1428222752f951021464a7b359',
            bindings=[dict(module='main',
                           build_id='67c9ca1428222752f951021464a7b359')],
            source_sha256='8aa7be51b73d75f57285cdb9d42fc6f96a2635646be3c47de06ab6fec6792446',
            meta_sha256=None,
            executor=True,
            behavior_tested=False,
            disabled_restore_tested=False,
            targets=[
                dict(
                    operation='load', width=8, region='main', offset=0x0459CC70,
                    module='main', writable=True, kind='data', alignment=8,
                    pointer_path='direct',
                    structure=('main BSS pointer slot 0x0459CC70; the RELATIVE '
                               'relocation at main+0x12129D0 points it at main data '
                               '0x21226A0'),
                    lifetime='module',
                    failure=('a failed read leaves the register unchanged and skips '
                             'the dependent write'),
                ),
                dict(
                    operation='load', width=8, region='main', offset=0x20,
                    module='main', writable=True, kind='data', alignment=8,
                    pointer_path=[
                        'main+0x0459CC70 -> main+0x21226A0 (relocated global)',
                        'main+0x21226A0+0x20 -> player status pointer field '
                        '(file address main+0x21226C0)',
                    ],
                    structure=('pointer field at main data object 0x21226A0+0x20 '
                               'that leads to the player status object'),
                    lifetime=('module; the pointer is populated at runtime and may '
                              'remain null until gameplay'),
                    failure=('a null or unmapped pointer fails the read and skips '
                             'the dependent store'),
                ),
                dict(
                    operation='store_pointer', width=4, region='heap', offset=0,
                    module='main', writable=True, kind='data', alignment=4,
                    pointer_path=[
                        'main+0x0459CC70 -> main+0x21226A0 (relocated global)',
                        'main+0x21226A0+0x20 -> player status object',
                        'player status+0x4C -> 32-bit missile count',
                    ],
                    structure=('32-bit integer missile count at player status+0x4C; '
                               'the TXT adds 0x4C before the store'),
                    lifetime=('gameplay session; the player status object is '
                              'replaced on scene changes'),
                    failure=('an invalid pointer fails the write; the cheat stays '
                             'enabled and retries'),
                ),
            ],
        ),
    }
}
