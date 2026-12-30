"""Violet 4.0.0 ability choice for randomized encounters (source rows 24–26)."""

_BID = '709bfd66115298640155fcc4979dba15'


def ability(identity):
    if identity != ('01008F6008C5E000', _BID, _BID):
        raise ValueError('ability requires Violet 4.0.0 main')
    # DEF5F0 dominates both random sentinels FF and FE. Other input bytes
    # branch from DEFB58 to DEF61C, bypassing the RNG and the result store.
    # SP+3 is before the private copy at +8 and after nature/IV/shiny at +0..2.
    # Bypass before either bound's RNG split, never relocate BLR X8 or BL.
    # Both enabled edges reach the same STRB. This intentionally skips RNG
    # advancement like the source. W8 is dead, W0 is the result; the next
    # LDRH/ADRP/CMP at DEF61C overwrites flags before their next use.
    sites = (
        (0xDEF5F0, 0x3940FBE8, [[0x3940FBE8]] * 3, ('capture', 3)),
        (0xDEF5FC, 0xB5004034, [[0x14000007]] * 3, ('reuse', 3),
         dict(original=(0xDEFE00, 0xDEF600), variants=[(0xDEF618, 0xDEF600)] * 3)),
        (0xDEF618, 0x3900FBE0, [[word, 0x3900FBE0] for word in (0x52800000, 0x52800020, 0x52800040)],
         ('reuse', 3)),
        (0xDEFB5C, 0xB50029F4, [[0x17FFFEAF]] * 3, ('reuse', 3),
         dict(original=(0xDF0098, 0xDEFB60), variants=[(0xDEF618, 0xDEFB60)] * 3)),
    )
    choices = [dict(value=1, id='first', label='Ability 1'),
               dict(value=2, id='second', label='Ability 2'),
               dict(value=3, id='hidden', label='Ability Hidden')]
    group = ('ability', 'Random encounter ability', sites, dict(choices=choices, default_choice=1))
    review = dict(id='violet-400-ability', executor=True, status='ios-build-patch-pending-test',
                  behavior='Static: bypass both random ability draws only; gameplay and restoration pending',
                  source_sha256='2538758f4960a711f247e974153f933862a7b67d6cdaeaf415aded48583bf46e')
    return [(group, review)]
