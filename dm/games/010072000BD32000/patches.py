"""WORLD OF FINAL FANTASY MAXIMA v1.0.1 (build 5767fd44c331b44b606a31d326ad656d): bake the 金手指 (cheat) effects into main.

iOS cannot run code-type cheats at runtime: the app's __TEXT pages are signed and
unwritable (there is no mach_vm_remap alias on the iPhone, so main_write_check
refuses every write into the code page). The `04000000` cheats in this game's
1.0.1 金手指 file are all code-type: each one rewrites a 4-byte instruction of
main. Baking them into the binary at build time is the only way they work on iOS:
the signed binary already carries the patch, so the runtime never has to write code.

This ships an "all cheats on" build. The in-game toggle is gone (a code patch
cannot be toggled at runtime on the iPhone); every effect below is permanent.

The 金手指 txt writes each value as a 32-bit word in big-endian hex display (e.g.
"0B0A0500"), while main stores instructions little-endian; so the file bytes to
write are struct.pack('<I', word). Each row below lists the original file bytes
and the replacement file bytes.

What is NOT here:
  - The pointer-type cheats (58/78/60/64 opcodes: 随处存档, 召唤计量表Max,
    迷影石格子全解锁, 战斗用道具数量, 莲恩装备二周目迷影石驱离敌人) are runtime
    memory writes to the game's heap; they cannot be baked into a static binary
    and do not run on iOS either.
  - 按住ZR键攻击秒杀 is gated on the ZR button (80000200 condition); a static code
    patch cannot read the controller, so it is skipped.

Addresses (all < text_end 0x961b58, i.e. the RX text region, which
mod_layout.relayout_module leaves in place — it only shifts .data/.bss up by D):

  0x2d1f4   金钱/经验 multiplier inline in add (lsl #1/#2/#3): add w0,w8,w10 -> add w0,w8,w10,lsl #N
  0x2aae8   经验 multiplier: add w8,w8,w10 -> add w8,w8,w10,lsl #N
  0x19afdc  金钱变动后最大: csel w10,w9,w10,lt -> nop (skip the clamp)
  0x230948  SP不减: subs w11,w11,w19 -> subs w11,w11,wzr
  0x2308c0  SP变动后最大: csel w10,w19,w10,lo -> nop (skip the clamp)
  0x56874   AP增加后最大: fadd s0,s1,s0 -> fmov s0,#12.0 (max AP value)
"""

CUTS = {'5767fd44c331b44b606a31d326ad656d': [
    (0x2d1f4, '00010a0b', '000d0a0b', 'shift the money gain left by 3 (8x)'),
    (0x2aae8, '08010a0b', '080d0a0b', 'shift the experience gain left by 3 (8x)'),
    (0x19afdc, '2ab18a1a', 'd503201f', 'skip the clamp csel to keep money at maximum'),
    (0x230948, '6b01136b', '6b011f6b', 'subtract zero to prevent SP loss'),
    (0x2308c0, '6a328a1a', 'd503201f', 'skip the clamp csel to keep SP at maximum'),
    (0x56874, '2028201e', '0010251e', 'set AP to the maximum of 12.0 on gain'),
],}

BINDING = [
    {'what': 'WORLD OF FINAL FANTASY MAXIMA cheats (8x money and experience, maximum money, SP and AP, no SP loss)', 'now': 'build',
     'goal': 'build', 'purpose': 'runtime',
     'why': 'each cheat replaces an instruction at a fixed offset in this build of `main`. iOS cannot write signed `__TEXT` at runtime, so the build includes the full set before signing and the effects cannot be toggled in play',
     'checked': 'World of Final Fantasy MAXIMA v1.0.1 build 5767fd44c331b44b606a31d326ad656d: each site original bytes and replacement decode verified against the extracted main (add lsl #3, nop, subs wzr, fmov #12); all offsets < text_end 0x961b58 so relayout (which only shifts .data) leaves them in place'},
]
