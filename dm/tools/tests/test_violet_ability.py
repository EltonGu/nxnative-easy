import ctypes
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from cheat_switch import catalog, digest, variant_trampoline
from cheat_variant_binding import reviewed_edges

TITLE = '01008F6008C5E000'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = (TITLE, BID, BID)
RECIPE = TOOLS.parent / 'games' / TITLE / 'ability.py'


class VioletAbility(unittest.TestCase):
    def setUp(self):
        self.assertTrue(RECIPE.is_file(), 'missing ability recipe')
        self.recipe = runpy.run_path(str(RECIPE))['ability']
        (self.group, self.review), = self.recipe(IDENTITY)

    def test_exact_group(self):
        for i in range(3):
            wrong = list(IDENTITY)
            wrong[i] = '0' * len(wrong[i])
            with self.assertRaises(ValueError):
                self.recipe(tuple(wrong))
        self.assertEqual(self.review['source_sha256'], digest(self.group))
        self.assertEqual(self.review['status'], 'ios-build-patch-pending-test')
        self.assertEqual(self.review['id'], 'violet-400-ability')
        self.assertEqual([s[:2] for s in self.group[2]], [
            (0xDEF5F0, 0x3940FBE8), (0xDEF5FC, 0xB5004034),
            (0xDEF618, 0x3900FBE0), (0xDEFB5C, 0xB50029F4)])
        self.assertEqual([c['label'] for c in self.group[3]['choices']],
                         ['Ability 1', 'Ability 2', 'Ability Hidden'])
        profile = dict(CHEAT_SWITCHES={IDENTITY: [self.group]},
                       CHEAT_SWITCH_REVIEWS={IDENTITY: {'ability': self.review}})
        for platform_name in ('mac', 'ios'):
            program = dict(title_id=TITLE, main_build_id=BID, platform=platform_name,
                           modules=[dict(module='main', build_id=BID)])
            (row,), reviews = catalog(program, profile)
            self.assertEqual(row['source_sha256'], reviews['records'][row['key']]['source_sha256'])

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple arm64')
    def test_native_emitted_paths(self):
        # Preserve relative guest PCs. Substitute deterministic counters/results
        # for the two RNG callees, leaving BLR X8 and the BL at their own PCs.
        code = {
            0xDEF5F4: 'cmp w8, #255', 0xDEF5F8: 'b.ne Lfe',
            0xDEF600: 'adr x8, Lrng', 0xDEF604: 'nop', 0xDEF608: 'nop', 0xDEF60C: 'nop',
            0xDEF610: 'mov w0, #2', 0xDEF614: 'Lcall: blr x8', 0xDEF61C: 'Ldone: b Lcheck',
            0xDEFB54: 'Lfe: cmp w8, #254', 0xDEFB58: 'b.ne Ldone',
            0xDEFB60: 'adr x8, Lrng', 0xDEFB64: 'nop', 0xDEFB68: 'nop', 0xDEFB6C: 'nop',
            0xDEFB70: 'mov w0, #3', 0xDEFB74: 'b Lcall',
            0xDEFE00: 'mov x0, x20', 0xDEFE04: 'mov w1, #2',
            0xDEFE08: 'Lseed: bl Lseeded', 0xDEFE0C: 'b Lstore',
            0xDF0098: 'mov x0, x20', 0xDF009C: 'mov w1, #3', 0xDF00A0: 'b Lseed',
        }
        for i, site in enumerate(self.group[2]):
            pc, stock, variants, snapshot = site[:4]
            entry = 0xDF1000 + i * 0x200
            words = variant_trampoline(pc, entry, 0xDF1F00, stock, variants,
                                       snapshot=snapshot, edges=reviewed_edges(site, 0x343FC90))
            code[pc] = ('Lstore: ' if pc == 0xDEF618 else '') + f'b Lbody{i}'
            for j, word in enumerate(words):
                code[entry + j * 4] = (f'Lbody{i}: ' if not j else '') + f'.long {word}'
        asm = []
        for selector in (0, 1, 2, 3, 255):
            # Separate local labels per immutable selector fixture. Each image
            # starts at an aligned page so ADRP resolves to its own literal.
            lines = [f'''.text
.p2align 12
.globl _probe{selector}
_probe{selector}:
    stp x20, x30, [sp, #-16]!
    sub sp, sp, #0xf0
    mov x20, x1
    mov x13, x1
    mov x14, x30
    mov x9, sp
    mov x16, #77
    mov w10, #0
    mov w11, #0x4321
    movk w11, #0x56, lsl #16
    str w11, [sp]
    strb w0, [sp, #0x3e]
    b Lstart
Lrng:
    add w10, w0, #10
    mov w0, #42
    ret
Lseeded:
    add w10, w1, #20
    mov w0, #43
    ret
Lcheck:
    cmp sp, x9
    b.ne Lfail
    cmp x20, x13
    b.ne Lfail
    cbnz w10, Lcalled
    cmp x30, x14
    b.ne Lfail
Lcalled:
    cmp x16, #77
    b.ne Lfail
    ldr w12, [sp]
    movk w11, #{(selector << 8) | 0x56}, lsl #16
    cmp w12, w11
    b.ne Lfail
    ldrb w0, [sp, #0x3e]
    orr w0, w0, w10, lsl #8
    b Lexit
Lfail:
    mov w0, #-1
Lexit:
    add sp, sp, #0xf0
    ldp x20, x30, [sp], #16
    ret
.space 0x5f0 - (. - _probe{selector})
Lstart:''']
            cursor = 0xDEF5F0
            for pc, ins in sorted(code.items()):
                lines += [f'.space {pc - cursor}', ins]
                cursor = pc + 4
            lines += [f'.space {0xDF1F00 - cursor}', f'.long {selector}']
            asm.append('\n'.join(lines).replace('L', f'L{selector}_'))
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / 'probe.dylib'
            subprocess.run(['clang', '-dynamiclib', '-x', 'assembler', '-', '-o', str(lib)],
                           input='\n'.join(asm), text=True, check=True)
            probe = ctypes.CDLL(str(lib))
            for selector in (0, 1, 2, 3, 255, 0):
                run = getattr(probe, f'probe{selector}')
                for seeded in (0, 1):
                    for value in range(256):
                        expected = value
                        if value >= 254:
                            bound = 257 - value
                            expected = selector - 1 if selector in (1, 2, 3) else (
                                (42 + seeded) | ((10 + 10 * seeded + bound) << 8))
                        self.assertEqual(run(value, seeded), expected, (selector, seeded, value))
