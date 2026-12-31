"""Trails in the Sky 2nd Chapter (Asia) 1.0.3a cheat switches.

The source TXT is for main build 7e1de35bfa52f4a89320ed2eb9c09948. Every
source effect that writes game code is rebuilt as a pre-signed switch at its
original instruction site; the source's code caves (0x72e680 and later) are
not used because they lie outside the text segment. Button-gated and
multi-branch cave effects are not adapted here and remain in the source
audit as unsupported-static.
"""

from engine_patches import sora_allocator_reservation, sora_allocator_reservation_binding

# The SORA allocator's 10.0x reservation (11.27 GiB) does not fit an iPhone's
# 3.375 GiB alias region. This import-anchored rule lowers it to 2.75x (3.10
# GiB) on iOS and restores 10.0x on the Mac; it matches main 7e1de35b at
# 0x6a11c4. The 1.0.4 profile left this open because that build was not run
# on an iPhone; 1.0.3a is registered here and has now passed the matching-build
# iOS validation.
MATCH_CUTS = {'main': [sora_allocator_reservation]}
BINDING = sora_allocator_reservation_binding

_main = '0100E8B028B54000'
_main_bid = '7e1de35bfa52f4a89320ed2eb9c09948'
_identity = (_main, _main_bid, _main_bid)

CHEAT_SWITCHES = {
    _identity: [
        # Source row 3: the cave skips the HP store for entities whose first
        # word is <= 0xff (party), leaving enemy HP updates intact. Rebuild
        # branchlessly with caller-saved temporaries; no code cave is needed.
        ('hp', 'HP\u4e0d\u51cf', (
            (0x105e2c, 0xb9000c08,
             (0xb9400010, 0xb9400c11, 0x7103fe1f, 0x1a91c110, 0xb9000c10)),
        )),
        # Source rows 6 and 7 write ADD ..., LSL #10 at the two EXP sites.
        # That is 1024x; the source labels say 10x. Preserve the exact
        # source instruction and label the actual multiplier.
        ('exp', '\u7ecf\u9a8c\u500d\u7387\u00d71024\uff08\u6e90\u6807\u6ce810\u500d\uff09', (
            (0x107bd0, 0x0b150108, (0x0b152908,)),
        )),
        ('support-exp', '\u652f\u63f4\u7ecf\u9a8c\u500d\u7387\u00d71024\uff08\u6e90\u6807\u6ce810\u500d\uff09', (
            (0x106544, 0x0b010129, (0x0b012929,)),
        )),
        # Source row 8: NOP the w9 < 100 skip so the strong-attack path runs.
        # The original instruction is a direct branch, so this switch uses
        # the reviewed branch-site form instead of the straight-line form.
        ('power-attack', '\u65e0\u9650\u5f3a\u529b\u653b\u51fb', (
            (0x30f4a4, 0x5400048b, [[0xd503201f]], None,
             dict(original=(0x30f534, 0x30f4a8), variants=[None])),
        ), dict(choices=[dict(value=1, id='on',
                              label='\u65e0\u9650\u5f3a\u529b\u653b\u51fb')], default_choice=1)),
        # Source row 10: set bit 0 of the achievement byte before the test.
        ('achievement', '\u6210\u5c31\u7acb\u5373\u5b8c\u6210', (
            (0x143c20, 0x386e69ad,
             (0x386e69b0, 0x32000210, 0x382e69b0, 0x386e69ad)),
        )),
        # Source row 11: write the CP maximum back to the current CP field.
        ('cp', '\u65e0\u9650CP', (
            (0x105c3c, 0xb9001c08, (0xb9402010, 0xb9001c10)),
        )),
        # Source row 12: write the EP maximum back to the current EP field.
        ('ep', '\u65e0\u9650EP', (
            (0x105df0, 0xb9001408, (0xb9401810, 0xb9001410)),
        )),
    ],
}

# Frozen digests bind each review to the complete group, including the choice
# metadata. User validation on 2026-12-30 covered enabled behavior and disabled
# restoration on the exact Mac and iOS build.
_verified = 'ios-build-patch-ready'
_validation = dict(behavior_tested=True, disabled_restore_tested=True,
                   validation_build_id=_main_bid,
                   platform_status=dict(ios='ios-build-patch-ready', mac='mac-data-ready'))
CHEAT_SWITCH_REVIEWS = {
    _identity: {
        'hp': dict(id='trails2-hp', executor=True, status=_verified, **_validation,
                   behavior='Validated 2026-12-30 on Mac+iOS: branchless HP store guard for party ids <= 0xff; enabled and disabled restoration passed',
                   source_sha256='18f698908e56a477d6dcd5f68f5febc479b04bc8809b26972a2466b636aeb22b'),
        'exp': dict(id='trails2-exp', executor=True, status=_verified, **_validation,
                    behavior='Validated 2026-12-30 on Mac+iOS: source ADD W8,W8,W21,LSL #10 (1024x); enabled and disabled restoration passed',
                    source_sha256='16ae5263f60b76b19417a62fa6936f29967893061b20f7be92d48505da6c5c2b'),
        'support-exp': dict(id='trails2-support-exp', executor=True, status=_verified, **_validation,
                            behavior='Validated 2026-12-30 on Mac+iOS: source ADD W9,W9,W1,LSL #10 (1024x); enabled and disabled restoration passed',
                            source_sha256='dd149f7082a14f7193598a9e241c5d574d5334c40897842093b3a61937d65537'),
        'power-attack': dict(id='trails2-power-attack', executor=True, status=_verified, **_validation,
                             behavior='Validated 2026-12-30 on Mac+iOS: NOP the W9 < 100 branch; enabled and disabled restoration passed',
                             source_sha256='af3a05eaf0723e12dded4803212ad6aa4e009c047b6360647066aa94232cb700'),
        'achievement': dict(id='trails2-achievement', executor=True, status=_verified, **_validation,
                            behavior='Validated 2026-12-30 on Mac+iOS: set achievement flag bit before the test; enabled and disabled restoration passed',
                            source_sha256='f6b13eeb14631df890435da27dda7e3ad8beb48a376786e34d932d2e15502695'),
        'cp': dict(id='trails2-cp', executor=True, status=_verified, **_validation,
                   behavior='Validated 2026-12-30 on Mac+iOS: write the CP maximum to the current CP field; enabled and disabled restoration passed',
                   source_sha256='a6d0e2b9960104e5c4d4529f4a99a02044a9cfc6459717ef439bc15e987173a9'),
        'ep': dict(id='trails2-ep', executor=True, status=_verified, **_validation,
                   behavior='Validated 2026-12-30 on Mac+iOS: write the EP maximum to the current EP field; enabled and disabled restoration passed',
                   source_sha256='01ffe8380dae24b87041b228ac4517e938daa5435320ca45255a9e9bbd980bee'),
    },
}
