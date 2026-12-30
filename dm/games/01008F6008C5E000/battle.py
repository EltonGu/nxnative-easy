"""Violet 4.0.0 battle leaves. Static candidates only, not gameplay evidence."""

_BID = '709bfd66115298640155fcc4979dba15'


def battle(identity):
    if identity != ('01008F6008C5E000', _BID, _BID):
        return []

    # Rows 2/5. Keep the stock HP load. W7 is caller-saved scratch used by
    # both source recipes. Stock CMP drives B.LS to the original KO dispatch;
    # CMP WZR,WZR forces LS without changing the object or the damage input.
    side = 0x3941C407  # ldrb w7, [x0,#0x71]
    stock = 0x6B21211F  # cmp w8, w1, uxth
    force = 0x6B1F03FF
    protect = [side, 0x34000047, 0xD65F03C0]  # zero side skips RET
    damage = ('battle-damage', 'Battle damage', (
        (0x02D3D7B0, stock, [protect + [stock],
                             [side, stock, 0x35000047, force, 0xD503201F],
                             protect + [force]], None,
         dict(local_flow=dict(arms=[[(1, 3), (2, 'ret')], [(2, 4)], [(1, 3), (2, 'ret')]],
                              leaf_evidence='02D3D7AC frameless leaf: only LDRH precedes CMP; LR and SP unchanged before stock RET at 02D3D7C0'))),
    ), dict(default_choice=1, choices=[
        dict(value=1, id='hp', label='Infinite HP'),
        dict(value=2, id='ohk', label='One-hit KO'),
        dict(value=3, id='both', label='Infinite HP + One-hit KO'),
    ]))

    # Rows 3/4. The stock bounds check and MADD already produced X8.
    # W9 (stride) is dead at this final load before RET. Never zero W0
    # while X0 is still needed. Zero side satisfies both source predicates,
    # so the combined arm gives zeroing priority and skips the refill.
    flag = 0x3941C409  # ldrb w9, [x0,#0x71]
    read = 0x3950C900  # ldrb w0, [x8,#0x432]
    pp = ('battle-pp', 'Battle PP', (
        (0x02D3C908, read, [
            [flag, 0x121F0129, 0x35000069, 0x3950CD00, 0x3910C900, read],
            [flag, 0x35000049, 0x3910C91F, read],
            # Nonzero skips STRB WZR. Zero jumps to the final read with
            # X0 intact. Otherwise apply the source bit-1 refill predicate.
            [flag, 0x35000049, 0x3910C91F, 0x340000A9,
             0x121F0129, 0x35000069, 0x3950CD00, 0x3910C900, read],
        ], None, dict(local_flow=dict(arms=[[(2, 5)], [(1, 3)], [(1, 3), (3, 8), (5, 8)]],
                                      leaf_evidence=''))),
    ), dict(default_choice=1, choices=[
        dict(value=1, id='pp', label='Infinite PP'),
        dict(value=2, id='enemy', label='Enemy Cannot Act'),
        dict(value=3, id='enemy-first', label='Infinite PP + Enemy Cannot Act (enemy first)'),
    ]))
    return [
        (damage, dict(id='violet-400-battle-damage', executor=True, status='ios-build-patch-pending-test',
                      behavior='Static: side-dependent damage return or KO path; side mapping and restoration pending',
                      source_sha256='f589bf2af9524f627cfca66ba7a6b9b21aaa216bdd9dac1309de7268d799f45d')),
        (pp, dict(id='violet-400-battle-pp', executor=True, status='ios-build-patch-pending-test',
                  behavior='Static: refill or zero move PP on read; action behavior and restoration pending',
                  source_sha256='1ebfa4c305ab10289aee2aed1ce2f5dc003961f4bf00cd3d51a48d8de17d5e9e')),
    ]
