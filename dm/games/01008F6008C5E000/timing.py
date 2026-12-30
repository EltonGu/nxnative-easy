"""Violet 4.0.0 presentation argument and observed interval-table readers."""

_BID = '709bfd66115298640155fcc4979dba15'
# #62 argument only, #63 argument + EMU interval, then #65's four states.
# None replays the exact load. Presets alone do not implement L3 controls.
_INTERVALS = (None, 16666667, None, 50000000, 66666667, 100000000)


def _reader(pc, stock, proof):
    # RELA 03A6DE68 resolves 046D8BC0 to the five u64s at 03C2FBA8.
    # Test index 1, not the value: slot 0 (Trinity fallback) must stay intact.
    # For setters the result X2 aliases W2, so restore the index only before
    # the stock load. Other readers preserve their sign-extended index. All
    # valid indices are 0..4. Neither arithmetic nor local branches set NZCV.
    index, dest = (stock >> 16) & 31, stock & 31
    sub = 0xD1000400 | index << 5 | index
    add = 0x91000400 | index << 5 | index
    variants, edges = [], []
    for ns in _INTERVALS:
        if ns is None:
            variants.append([stock])
            edges.append([])
            continue
        # On a miss restore the index and read the original table. On a hit
        # Wdest is a nonzero constant, so its CBNZ skips the stock path.
        arm = [sub, 0]
        if index != dest:
            arm.append(add)
        arm.extend([0x52800000 | (ns & 0xFFFF) << 5 | dest, 0x72A00000 | (ns >> 16) << 5 | dest])
        hit = len(arm)
        arm.extend([0x35000060 | dest, add, stock, 0xD503201F])
        arm[1] = (0x35000000 if index == dest else 0xB5000000) | hit << 5 | index
        variants.append(arm)
        edges.append([(1, hit + 1), (hit, hit + 3)])
    return (pc, stock, variants, None, dict(independence=proof,
                                           local_flow=dict(arms=edges, leaf_evidence='')))


def timing(identity):
    if identity != ('01008F6008C5E000', _BID, _BID):
        raise ValueError('timing requires Violet 4.0.0 main')
    # Independent observations, not one call frame. No persistent table edit,
    # no forced index or fallback change, and no common stack snapshot.
    setter = 'Independent setter: signed W2 indexes one interval, then X2 tail-calls vtable +0x10'
    sites = (
        _reader(0x0092DD28, 0xF862D902, setter),
        _reader(0x00B83D2C, 0xF8697908, 'Independent divisor: X9 from LDRSW, X8 minus one feeds FDIV'),
        _reader(0x00D9643C, 0xF8747908, 'Independent divisor: preserve X20, X8 minus one feeds FDIV'),
        _reader(0x027B49C4, 0xF8747908, 'Independent conversion: preserve X20, X8 feeds SCVTF and FDIV'),
        (0x02B7A874, 0x11000681, [[0x52800021] if n < 2 else [0x11000681] for n in range(6)], None,
         dict(independence='Presentation only: W1 is the call argument, not the subsequent clock index W20')),
        _reader(0x02B7B310, 0xF862D902, setter),
        _reader(0x02B7B33C, 0xF862D902, setter),
    )
    choices = [dict(value=n, id=key, label=label) for n, (key, label) in enumerate((
        ('fps', '60 FPS: presentation only'), ('emu', '60 FPS EMU: presentation + slot 1 at 16.67 ms'),
        ('speed-33', 'Speed: slot 1 at 33.33 ms (default)'), ('speed-50', 'Speed: slot 1 at 50 ms'),
        ('speed-67', 'Speed: slot 1 at 66.67 ms'), ('speed-100', 'Speed: slot 1 at 100 ms'),
    ), 1)]
    group = ('timing', 'Presentation and slot 1 timing', sites, dict(choices=choices, default_choice=1))
    review = dict(id='violet-400-timing', executor=True, status='ios-build-patch-pending-test',
                  steps=dict(lo=3, hi=6, up=0x2010, down=0x8010),
                  supersedes=[dict(source_sha256='aae82c084fafb38bf7e3b714db0a2043fa4bc19e11b39dff2ded53757f2635f6',
                                   ordinal=77)],
                  behavior='Static: W1 and six observed slot 1 reads; actual cadence and gameplay pending',
                  source_sha256='6ca7c60a4cecfe1bc9b9608e5b93e918699a972eb7906b3b250f54d27b0d7388')
    return [(group, review)]
