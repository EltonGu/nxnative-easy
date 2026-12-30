"""Violet 4.0.0 encounter constructor, substantive source rows 13–21."""
from cheat_stack_fields import stack_field_words


_BID = '709bfd66115298640155fcc4979dba15'


def encounter(identity):
    """Return one selector group and its frozen static review for main only."""
    if identity != ('01008F6008C5E000', _BID, _BID):
        raise ValueError('encounter requires Violet 4.0.0 main')
    # DEF384 copies 0x60 bytes to SP+8; DEF3AC stores seeds at SP+0x68.
    # DEF3A0 is seed MOVK, NOT the source's displaced load. Replay the real
    # LDRB at DEF3B0 before the CBNZ. No snapshot needed at this single site.
    stock = 0x39402288
    frame = [0x30, 0x37]
    arms, choices = [], []
    # #13 full vs #14 limited. #15 resets only species/form; #16 sets both.
    # #17 means form zero (literal load from 343FD20, not PLT at 343FC20).
    # DEF82C/838/844/850 consume u16/u16/u16/u8. Neither reset stores NOP
    # literals as data. Inherit means no store to this new encounter's copy.
    for mode, species, pair in (
        ('full-keep', 'Full: keep species/form', []),
        ('full-ditto', 'Full: Ditto form 0', [[0x30, 2, 132], [0x32, 2, 0]]),
        ('full-form0', 'Full: keep species, form 0', [[0x32, 2, 0]]),
        ('limited', 'Item/level only', []),
    ):
        # #18 and #19 are exclusive. #20 resets item AND level without
        # clearing the species/form choice. #21 changes only the level byte.
        for item, label, value in (('keep', 'keep item', None), ('master', 'Master Ball', 1),
                                   ('pecha', 'Mythical Pecha Berry', 2550)):
            for level, text in (('keep', 'keep level'), ('100', 'level 100')):
                arm = [field.copy() for field in pair]
                if value is not None:
                    arm.append([0x34, 2, value])
                if level == '100':
                    arm.append([0x36, 1, 100])
                arms.append(arm)
                choices.append(dict(value=len(arms), id=f'{mode}-{item}-{level}',
                                    label=f'{species}; {label}; {text}'))
    variants = [list(stack_field_words(stock, frame, arm)) for arm in arms]
    site = (0x00DEF3B0, stock, variants, None, dict(stack_fields=dict(frame=frame, arms=arms)))
    group = ('encounter', 'Encounter modifier', (site,), dict(choices=choices, default_choice=1))
    review = dict(id='violet-400-encounter', executor=True, status='ios-build-patch-pending-test',
                  behavior='Static: typed overrides of copied encounter fields; gameplay and restoration pending',
                  source_sha256='e659fa5773da9eda81657f364857bfdd931a0fc879bccc708e1251cc9878bcb2')
    return group, review
