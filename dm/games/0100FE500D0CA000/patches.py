"""FFX v0 only. Match both the collection and the gameplay NRO, not its ordinal."""
CHEAT_SWITCHES = {
    ('0100FE500D0CA000', 'c581c65cd5743adf00063b815daafeb9', 'ecf2b302c9dbba3f7ded988ff47d68d6'): [
        # Inline the damage filter instead of calling a user-supplied code cave.
        # w6 is overwritten immediately afterwards. Skip the zero store when
        # [x23+0xa0] is nonzero and always perform the original load.
        ('hp', 'FFX: Infinite HP (not status effects)', (
            (0x343014, 0xb947c304, (0xb940a2e6, 0x35000046, 0xb907c31f, 0xb947c304)),
            (0x3450e8, 0xb9400108, (0x52800008,)),
        )),
        # Select the game's own 999,999,999 cap on both update paths.
        ('gil', 'FFX: Max gil on change', (
            (0x3752b0, 0x1a89b108, (0x2a0903e8,)),
            (0x375308, 0x1a8ab129, (0x2a0a03e9,)),
        )),
        # Preserve all four clamp calls. Select max MP at the resulting stores.
        ('mp', 'FFX: Infinite MP', (
            (0x342090, 0x4b090100, (0xb945ae60,)),
            (0x3430d0, 0xb905eae0, (0xb945aee0, 0xb905eae0)),
            (0x343168, 0xb905eae0, (0xb945aee0, 0xb905eae0)),
            (0x344a58, 0xb905ea60, (0xb945ae60, 0xb905ea60)),
            (0x34522c, 0xb905ea60, (0xb945ae60, 0xb905ea60)),
        )),
        ('od', 'FFX: Full Overdrive on read', (
            (0x347abc, 0x39574100, (0x39574500, 0x39174100)),
        )),
        ('items99', 'FFX: Item count 99 on change', (
            (0x37a86c, 0x52881988, (0x52800c60, 0x52881988)),
        )),
        # Only successful uses: retain the insufficient-level branch.
        ('slv77', 'FFX: S.Lv 77 after use', (
            (0x3755e4, 0x3900014b, (0x528009ab, 0x3900014b)),
        )),
        ('hit', 'FFX: 999999999 damage to enemies', (
            (0x343018, 0xb947bf05, (0xb940a2e6, 0x34000086, 0x52a77344, 0x72993fe4, 0xb907c304, 0xb947bf05)),
        )),
        ('items98', 'FFX: Replace consumables with 98 each on menu open', (
            (0x4cb69c, 0x78797a96, (0x11400b3c, 0x78397a9c, 0x78797a96)),
            (0x4cb6a4, 0x38796abc, (0x52800c5c, 0x38396abc, 0x38796abc)),
        )),
    ],
    ('0100FE500D0CA000', 'c581c65cd5743adf00063b815daafeb9', '9abe8e208a2aa147b83c965c88592951'): [
        ('gil', 'FFX-2: Max gil on change', (
            (0x267110, 0x1a89b108, (0x2a0903e8,)),
            (0x267170, 0x1a8ab129, (0x2a0a03e9,)),
        )),
        # Slots 0..2 take negative max HP as damage. The following site
        # preserves that decision for allies; w21 and flags are then reset.
        ('hp', 'FFX-2: Restore party HP on damage', (
            (0x226540, 0x2a0203f4, (0xb943b835, 0x4b1503f5, 0x71000c1f, 0x1a82b2b4)),
        )),
        ('kill', 'FFX-2: Max HP damage to enemies (some immune)', (
            (0x226544, 0xaa0103f3, (0xaa0103f3, 0xb943b835, 0x71000c1f, 0x1a95b294)),
        )),
        # Use a caller-saved temporary, never the frame pointer from the TXT.
        ('mp', 'FFX-2: Max MP on read', (
            (0x25e900, 0xb943ec00, (0xb943bc08, 0xb903ec08, 0xb943ec00)),
        )),
        ('items', 'FFX-2: Keep consumables on use', (
            (0x26fd20, 0x0b140300, (0x0b140300, 0x6b18001f, 0x1a80b300)),
        )),
        ('stop', 'FFX-2: Stop enemy battle gauges', (
            (0x27fae0, 0xb94a2e88, (0xb94a2e88, 0x71000edf, 0x1a9fb108)),
        )),
        ('exp2', 'FFX-2: 2x base EXP on post-battle reward', (
            (0x248f90, 0xb946d069, (0xb946d069, 0x0b090129)),
        )),
        ('items98', 'FFX-2: Replace consumables with 98 each on list load', (
            (0x40f638, 0x78777ab4, (0x11400af4, 0x78377ab4, 0x52800c54, 0x38376ad4, 0x78777ab4)),
        )),
        ('accessories98', 'FFX-2: Replace accessories with 98 each on list load', (
            (0x40f0d4, 0x78767a74, (0x114026d4, 0x78367a74, 0x52800c54, 0x38366ab4, 0x78767a74)),
        )),
        # B.PL consumes these flags. A NOP would use stale NZCV.
        ('timer', 'FFX-2: Pause countdown', ((0x3ac374, 0x6b000108, (0x6b1f0108,)),)),
        # Last Mission shares the NRO. Use distinct keys and only dungeon sites.
        ('lm_gil', 'Last Mission: 7777777 gil on read', (
            (0x206e24, 0xb9409000, (0x52a00ec8, 0x7295be28, 0xb9009008, 0x2a0803e0)),
        )),
        # KzCharaData_SetHp separates player, dress and enemy writes. Keep
        # the original clamps and callbacks, including the enemy path.
        ('lm_hp', 'Last Mission: Max player and dress HP on update', (
            (0x206a14, 0x7100029f, (0xb9401a74, 0x7100029f)),
            (0x206a34, 0xb9002a74, (0xb9402e74, 0xb9002a74)),
        )),
        ('lm_mp', 'Last Mission: Max player MP on update', (
            (0x206c70, 0x2a0103f4, (0x2a0103f4, 0xb9400a68, 0x12140d08, 0x35000048, 0xb9402274, 0xd503201f)),
        )),
        ('lm_books', 'Last Mission: Keep magic book uses', ((0x207aac, 0x71000508, (0x71000108,)),)),
        ('lm_kill', 'Last Mission: Lethal enemy damage (some immune)', ((0x214788, 0x93404101, (0xd2a77361,)),)),
        # Double the converted base, never mutate the source reward across reads.
        ('lm_exp2', 'Last Mission: 2x base EXP on reward calculation', (
            (0x20a880, 0x5e21d808, (0x5e21d808, 0x1e282908)),
        )),
        # kyDngGetStatus_Emu saves the object before calling GetStatus. Keep
        # the call intact; modify only player (0) or enemy (1), never dresses.
        ('lm_clear', 'Last Mission: Clear player status on query', (
            (0x1a37f4, 0xf9002260, (0xb9400808, 0x12140d08, 0x35000068, 0xb900401f, 0xb900641f, 0xf9002260)),
        )),
        ('lm_sleep', 'Last Mission: Sleep enemies on status query (some immune)', (
            (0x1a37fc, 0xb9002260, (0xf9402269, 0xb940092a, 0x12140d4a, 0x5140054a, 0x3500006a,
                                    0x52800200, 0xb9004120, 0xb9002260)),
        )),
        ('lm_dress', 'Last Mission: Level 99 on dress synthesis', ((0x2088e8, 0x1a893108, (0x2a0903e8,)),)),
    ],
}

# Frozen fingerprints of the specific groups exercised by the native off/on/off
# fixtures (see README). Never derive these at import time from CHEAT_SWITCHES.
CHEAT_SWITCH_REVIEWS = {
    ('0100FE500D0CA000', 'c581c65cd5743adf00063b815daafeb9', 'ecf2b302c9dbba3f7ded988ff47d68d6'): {
        'hp': dict(id='ffx-hp', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='48955bf03ed5ae666efd733942da4e88a74e98e2a2b9da28eb38f890468ba781'),
        'gil': dict(id='ffx-gil', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='858881ec9f2726dde49ffa9a4a6609168f4bb26b6acd25598d2c77c2cae317ff'),
        'mp': dict(id='ffx-mp', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='b6730559ae8ec2ab00d6f7bb0b276f6f0909396918de9e82d896fa9630c9cf5a'),
        'od': dict(id='ffx-od', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='93c46253327afdadbb9eb7a3b62f4ca8eda70626494e0df2a5bf46ddfea9bcda'),
        'items99': dict(id='ffx-items99', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='a65b41cd35e536c7736f2df61012745621ed7e52d3b060997f1d45da9e32be48'),
        'slv77': dict(id='ffx-slv77', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='ebe9df231d5ad26057df9396819c787d927a30433263859da733ed1c0ad7584b'),
        'hit': dict(id='ffx-hit', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='1acc6be078f4286ff587306ee5ef0081272daa4138a4344395dace572b8807bc'),
        'items98': dict(id='ffx-items98', executor=True, behavior='test_ffx_values: off/on/off',
                     source_sha256='9b1eb9169bf53b2ea6f3117937ae763e35cdef2d02aa546a4e056e544a7398df'),
    },
    ('0100FE500D0CA000', 'c581c65cd5743adf00063b815daafeb9', '9abe8e208a2aa147b83c965c88592951'): {
        'gil': dict(id='x2-gil', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='a486f4c8044d9d4977157d0dc4010a0e4ee0a7eed7c6956d8d68d0eaa1b4bd80'),
        'hp': dict(id='x2-hp', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='06d423eff74b489cb51fc738e656d617dcc28aa2d375944c3b36d79806765e2d'),
        'kill': dict(id='x2-kill', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='9ac2b0772cc4468a037bce4b750d174398b2466507587a1578595ff4a016e0e7'),
        'mp': dict(id='x2-mp', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='46e8624d8728b2aa1fe1670b1541c71503d3624db07d25bb36f70d425505eb71'),
        'items': dict(id='x2-items', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='8568af66abfae69b14e7caa080b2d571023688faac87d976f3e13dbad0734747'),
        'stop': dict(id='x2-stop', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='32c46d27b6d15446fed71b57dc974136a89bd3c96af04282c7fa075850b0b9ce'),
        'exp2': dict(id='x2-exp2', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='da311503c139010615d25ec32812f4c25e364469a349dd7875c882ade851f4d4'),
        'items98': dict(id='x2-items98', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='9b8dfb3cbc14d60648d03d0985dca40f0503e19f87a9f13d8e0065bf5d6d709c'),
        'accessories98': dict(id='x2-accessories98', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='a89f1143d27bf0439cba1b4abcce4209a2ca6c3d1565c81f415015615e457703'),
        'timer': dict(id='x2-timer', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='1a79da71f4d32daa67dc5168f218d3a15721f82f0f1a134809232f3b104d5944'),
        'lm_gil': dict(id='x2-lm_gil', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='22d8a8e0455d3ed5fbc35f1dd840c69d43bede7d0940186ad7adb2613324dee2'),
        'lm_hp': dict(id='x2-lm_hp', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='c8f9ab51f8ebc62e751f2ff5a1999cfd238398385552b7e9ab674f9c8fe4a359'),
        'lm_mp': dict(id='x2-lm_mp', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='2ed224eccc9a7f05ae2858aa50ed625bb23ff8436bba71a1b4d1e528013a70b7'),
        'lm_books': dict(id='x2-lm_books', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='b13125f334a77659b8a947287f39d1bbe9edfc4dda8c43d2140ee3fe24bd5aa1'),
        'lm_kill': dict(id='x2-lm_kill', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='5e890b352402855c0c9b46ada3d67e956eff200a2c81660c2aaa2e7bf3a398f6'),
        'lm_exp2': dict(id='x2-lm_exp2', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='30bef4f57fe80a7fded5e81cc7aa087a9fc190c10c2c8d0222fe0bc6d3b6f6e3'),
        'lm_clear': dict(id='x2-lm_clear', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='cbb1ace43cd0e9e606fd4c69d61dfb8c75a9f0e863311425da5083cf487619ce'),
        'lm_sleep': dict(id='x2-lm_sleep', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='e7a52e6bbe70cdc55fabce3d60f6331680667b0fe8d4ce3c852519a438d1ba77'),
        'lm_dress': dict(id='x2-lm_dress', executor=True, behavior='test_x2_values: off/on/off',
                     source_sha256='369642a597d0c4fb765441d3312cf372a95efe495cde83424fbb14c21ada78dd'),
    },
}
