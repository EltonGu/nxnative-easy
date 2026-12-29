# Final Fantasy X / X-2 HD Remaster — switch pilot

This is a patch-only entry, not a registered compatibility profile. Testing used a generated v0 profile on Easy 1.38.4. The [switch definitions](patches.py) give the original words checked in the FFX gameplay NRO, not the collection launcher. On this build the loader identified it as `nro484`. The X-2 NRO (`9abe8e208a2aa147b83c965c88592951`) received neither switch. Do not select by ordinal or copy these sites to another release.

## Mac gameplay

In a fresh isolated game, the first highway boss reduced Tidus/Auron from 520/1030 to 390/773 HP. Enabling HP during the fight left both at 390/773 through another gravity attack. Disabling it and defending through further attacks produced 220/435. Re-enabling HP and enabling gil still allowed the party to defeat the boss and save at the highway sphere. HP prevents damage here; it does not refill existing losses or guarantee protection against status effects.

The resulting 26,880-byte slot contained 999,999,999 at 0x1c and 0x3d90. This supports the gil result but is not a shop test. The native instruction test covers both update paths, including disabled behavior. Switching off does not reverse a previous gain. A purchase after disabling remains untested.

## FFX first batch (Mac, v0)

Fresh family28 replay, disposable save, no TXT. In `run/boss/`, `bossbase0.png` and `prehp4.png` show the first Gravity reducing 520/954 to 390/716. HP alone: `protected40.png` shows Gravity and `afterhp2.png` the next command at 390/716. After switching off, `restored12.png` and `restored25.png` show 293/537 then 220/403. Auron had already taken damage in the preceding encounter; the different starting HP from the pilot is expected.

HP and gil were re-enabled together for the boss kill (`live.log` lines 5873–5874; `payout0.png` through `payout89.png`), then disabled before saving. `saved7.png` confirms the new highway slot; `save/ffx_001` is 26,880 bytes with 999,999,999 at both 0x1c and 0x3d90. No other switch was enabled during the fight. MP, OD, item counts, S.Lv, enemy damage and menu replacement have native test coverage only, not gameplay confirmation.

The isolated family28 Mac build produced 5,752/5,752 shaders and eight descriptors only in the FFX module. With no TXT, `run/boss/live.log` recorded all eight preference changes on and off. `test_ffx_values` executes all 15 sites on Apple ARM64 with controlled inputs, including side checks, neighboring inventory slots and independent off/on/off transitions. These tests do not establish which events a playthrough will reach.

The original v0 gameplay image matched all eight groups in [the profile](patches.py). MP keeps the four clamp calls and selects the maximum at the following stores. OD reads the cap byte next to the current gauge. Item 99 uses the clamp result site before the count comparison. S.Lv 77 changes only successful spends. Enemy damage checks the same side field as HP at the adjacent load. The menu option replaces item IDs as well as counts; test only on a disposable save. No EXP multiplier belongs to this batch.

Deferred: both encounter modes target the same conditional branch at 0x338e78 (0x54000b00). Independent binary selectors cannot safely own it, and the original branch cannot be copied into a trampoline unchanged.

## FFX-2 first batch (Mac, v0)

The third launcher entry loads `9abe8e208a2aa147b83c965c88592951` (`x2stage` run, `run/x2/live.log:1913`). With only FFX HP selected, the ten FFX-2 switches started independently: switching them on and back off one at a time without a TXT produced 20 transitions at lines 2185–2218. The Mac build emitted 10 rows here, 8 in FFX and none elsewhere; 5,752/5,752 shaders ready.

`test_x2_values` runs each selector off/on/off and all together on Apple ARM64. HP and enemy damage select opposite sides of slot 3 at adjacent sites. MP uses a temporary instead of overwriting the frame pointer. Item use preserves increases. The enemy gauge stops at its decrement input. EXP doubles the base reward at 0x248f90 before the per-character bonus and clamp, not AP or gil. The list switches replace IDs and counts; disabling does not restore previous inventory. Countdown subtracts zero to keep the following sign test valid. Encounter normal/disabled/ZL-fast share 0x21c21c and are deferred: no button-dependent three-way selector.

In the first concert fight with an isolated save, `base0.png` to `base2.png` showed 114/149 → 114/144. HP on restored 114/149 (`health5.png`), off allowed 98/144 (`normal2.png`). Stopping gauges did not cancel the pending hit; `freeze1.png` through `freeze4.png` remained at 98/122. Resuming with HP on restored 114/149 in `heal2.png`. With enemy damage, HP, gil and EXP enabled, attacking reached the victory line (`strike8.png`) and disabling all reached the quick-heal tutorial (`post3.png`). This does not measure enemy damage or rewards. Other effects are native-tested only.

## Last Mission first batch (Mac, v0)

The fourth launcher entry shows LAST MISSION (`lmstage/run/mission/title0.png`) but loads the **same** `9abe8e208a2aa147b83c965c88592951` as X-2 (`live.log:1695`). Both lists are visible in that module. The nine `lm_` IDs have separate selectors and dungeon sites; this is not a launch-mode filter. With no TXT, cycling each one gave 18 transitions. `test_x2_values` covers the combined 19 selectors individually and together, including six object types for MP and status.

`KzCharaData_SetHp` selects max HP only on player and dress paths, preserving enemy writes. MP excludes non-player types. `KzLmBattleUpdate` supplies lethal damage only to the enemy path. `KzCharaData_CalcExp` doubles the converted base before modifiers without compounding the stored value. The two status switches bracket the original getter in `kyDngGetStatus_Emu`; clearing status is not immunity between queries. Gil is written on read, books keep remaining uses and dress synthesis selects the game's 99 cap. Disabling stops future overrides, not past changes.

On the Mac (`lmstage`, `run/mission/`), live selector captures `sel-1.bin`, `sel10.bin` through `sel18.bin`, `sel-2.bin` showed all 19 bytes zero, only the selected byte high, then all zero. On floor 1 Yuna started with 0 gil (`yuna10.png`); enabling gil showed the counter rising (`moneyon0.png`), disabling it left 7,777,777 (`steady5.png`, `east4.png`). No spending test or gameplay confirmation of the other eight effects. The combined Mac build has 8 + 19 descriptors across 1,435 layout files.

## Other validation

The combined v0 split IPA passed ZIP CRC, 27 exact profile row comparisons, iOS shader image byte comparison and RomFS size/index checks. Project-standard ad hoc entitlements only, no installation profile. No device test. The Mac run changed preferences through the file watcher, not by clicking the settings UI.

This package uses built-in `CHEAT_SWITCH` descriptors and intentionally ships no external `<build ID>.txt`. Before delivery, audit the work folder or unpacked app with `python3 dm/tools/cheat_package_check.py <folder> --build-id C581C65CD5743ADF`; expect `mode=built-in CHEAT_SWITCH`. The switch byte is installed at build time and remains gated by the exact main and gameplay-NRO build IDs; a newer game build must be revalidated and rebuilt.

## Found on this game

- [Built-in switches for signed code](../../../docs/reference/cheats.md#built-in-switches-for-signed-code)
