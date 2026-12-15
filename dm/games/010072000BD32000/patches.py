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
    (0x2d1f4, '00010a0b', '000d0a0b', '金钱8倍: money add shifted left 3 (x8)'),
    (0x2aae8, '08010a0b', '080d0a0b', '经验8倍: exp add shifted left 3 (x8)'),
    (0x19afdc, '2ab18a1a', 'd503201f', '金钱变动后最大: skip the clamp csel (money stays at max)'),
    (0x230948, '6b01136b', '6b011f6b', 'SP不减: SP subtraction subtracts zero'),
    (0x2308c0, '6a328a1a', 'd503201f', 'SP变动后最大: skip the clamp csel (SP stays at max)'),
    (0x56874, '2028201e', '0010251e', 'AP增加后最大: AP set to 12.0 on gain'),
],}

BINDING = [
    {'what': 'WORLD OF FINAL FANTASY MAXIMA cheat effects (金钱8倍/经验8倍/金钱最大/SP不减/SP最大/AP最大)', 'now': 'build',
     'goal': 'build', 'purpose': 'platform',
     'why': 'every cheat here rewrites an instruction of main (04000000 code-type), and iOS cannot write its signed __TEXT at runtime (no mach_vm_remap alias on the iPhone). Baking the patch into the signed binary is the only way they run',
     'kept': 'this build ships one fixed set (money/exp 8x, money+SP max, SP不减, AP max); a code patch cannot be toggled at runtime on iOS',
     'checked': 'World of Final Fantasy MAXIMA v1.0.1 build 5767fd44c331b44b606a31d326ad656d: each site original bytes and replacement decode verified against the extracted main (add lsl #3, nop, subs wzr, fmov #12); all offsets < text_end 0x961b58 so relayout (which only shifts .data) leaves them in place'},
]
