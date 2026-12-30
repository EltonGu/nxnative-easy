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
from cheat_switch import catalog, digest

TITLE = '01008F6008C5E000'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = (TITLE, BID, BID)
RECIPE = TOOLS.parent / 'games' / TITLE / 'timing.py'
TABLE = (16666667, 33333334, 50000000, 66666667, 83333334)


class VioletTiming(unittest.TestCase):
    def setUp(self):
        self.assertTrue(RECIPE.is_file(), 'missing timing recipe')
        self.recipe = runpy.run_path(str(RECIPE))['timing']
        (self.group, self.review), = self.recipe(IDENTITY)

    def test_exact_binding_and_single_owner(self):
        for i in range(3):
            wrong = list(IDENTITY)
            wrong[i] = '0' * len(wrong[i])
            with self.assertRaises(ValueError):
                self.recipe(tuple(wrong))
        self.assertEqual(self.review['id'], 'violet-400-timing')
        self.assertEqual(self.review['status'], 'ios-build-patch-pending-test')
        self.assertEqual(self.review['source_sha256'], digest(self.group))
        self.assertEqual([c['id'] for c in self.group[3]['choices']],
                         ['fps', 'emu', 'speed-33', 'speed-50', 'speed-67', 'speed-100'])
        self.assertEqual([s[:2] for s in self.group[2]], [
            (0x92DD28, 0xF862D902), (0xB83D2C, 0xF8697908), (0xD9643C, 0xF8747908),
            (0x27B49C4, 0xF8747908), (0x2B7A874, 0x11000681),
            (0x2B7B310, 0xF862D902), (0x2B7B33C, 0xF862D902)])
        self.assertEqual(self.review['steps'], dict(lo=3, hi=6, up=0x2010, down=0x8010))
        for _, stock, variants, _, _ in self.group[2]:
            if stock != 0x11000681:
                # SXTW addresses ignore the upper 32 bits. LSL uses the full index.
                for arm in variants:
                    if len(arm) > 1:
                        self.assertEqual(arm[1] >> 24, 0x35 if stock == 0xF862D902 else 0xB5)
        profile = dict(CHEAT_SWITCHES={IDENTITY: [self.group]},
                       CHEAT_SWITCH_REVIEWS={IDENTITY: {'timing': self.review}})
        for name in ('mac', 'ios'):
            program = dict(title_id=TITLE, main_build_id=BID, platform=name,
                           modules=[dict(module='main', build_id=BID)])
            (row,), reviews = catalog(program, profile)
            self.assertEqual(row['source_sha256'], reviews['records'][row['key']]['source_sha256'])

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple arm64')
    def test_native_all_slots_and_modes(self):
        assembly = []
        for pc, stock, variants, _, _ in self.group[2]:
            for mode, arm in enumerate([[stock], *variants]):
                words = '\n'.join(f'.long {word}' for word in arm)
                result = 'x1' if pc == 0x2B7A874 else f'x{stock & 31}'
                assembly.append(f'''
.text
.p2align 2
.globl _probe{pc}_{mode}
_probe{pc}_{mode}:
    str x20, [sp, #-16]!
    mov x8, x0
    mov x9, x1
    mov x2, x1
    mov x20, x1
    mov x10, x1
    cmp xzr, xzr
    mrs x11, nzcv
    {words}
    mrs x12, nzcv
    mov x0, {result}
    cmp x11, x12
    b.ne 1f
    cmp x9, x10
    b.ne 1f
    cmp x20, x10
    b.eq 2f
1:  mov x0, #-1
2:  ldr x20, [sp], #16
    ret
''')
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / 'clock.dylib'
            subprocess.run(['clang', '-dynamiclib', '-x', 'assembler', '-', '-o', str(lib)],
                           input='\n'.join(assembly), text=True, check=True)
            probe = ctypes.CDLL(str(lib))
            table = (ctypes.c_uint64 * len(TABLE))(*TABLE)
            for pc, *_ in self.group[2]:
                for mode, slot1 in enumerate((33333334, 33333334, 16666667, 33333334,
                                              50000000, 66666667, 100000000)):
                    run = getattr(probe, f'probe{pc}_{mode}')
                    run.restype = ctypes.c_uint64
                    run.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
                    for index, interval in enumerate(TABLE):
                        expected = slot1 if index == 1 else interval
                        if pc == 0x2B7A874:
                            expected = 1 if mode in (1, 2) else index + 1
                        self.assertEqual(run(table, index), expected, (hex(pc), mode, index))
                        if pc in (0x92DD28, 0x2B7B310, 0x2B7B33C):
                            self.assertEqual(run(table, (1 << 32) | index), expected)
                        self.assertEqual(tuple(table), TABLE)
