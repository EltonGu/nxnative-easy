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
