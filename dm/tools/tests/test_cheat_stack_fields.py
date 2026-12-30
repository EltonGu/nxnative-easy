import ctypes
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cheat_stack_fields import stack_field_words


STOCK = 0x39402288  # ldrb w8, [x20, #8]
FRAME = (0x30, 0x37)
FULL = ((0x30, 2, 132), (0x32, 2, 0), (0x34, 2, 2550), (0x36, 1, 100))


class StackFields(unittest.TestCase):
    def test_exact_replay_and_scaled_stores(self):
        self.assertEqual(stack_field_words(STOCK, FRAME, []), (STOCK,))
        self.assertEqual(stack_field_words(STOCK, FRAME, FULL), (
            0x52801088, 0x790063E8, 0x52800008, 0x790067E8,
            0x52813EC8, 0x79006BE8, 0x52800C88, 0x3900DBE8, STOCK))
        # Different output register, maximal load and word-store displacement.
        self.assertEqual(stack_field_words(0x397FFC03, (16380, 16384), [(16380, 4, 0x1234ABCD)]),
                         (0x529579A3, 0x72A24683, 0xB93FFFE3, 0x397FFC03))

    def test_only_replayable_load(self):
        for stock in (0x39402108, 0x39402292, 0x3940225F, 0x3940225A,
                      0x394023E8, 0x3940229F, 0x39002288, 0x38402288,
                      0x79402288, 0x139402288, STOCK - 2**32, None):
            with self.subTest(stock=stock), self.assertRaises(ValueError):
                stack_field_words(stock, FRAME, ())

    def test_invalid_intervals_and_fields(self):
        for frame in (None, (), (0,), (0, 0), (-1, 4), (8, 7), (True, 4), (0, 16385)):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                stack_field_words(STOCK, frame, ())
        for fields in (None, [()], [(48, 1)], [(47, 1, 1)], [(54, 2, 1)],
                       [(49, 2, 1)], [(48, 3, 1)], [(48, 1, -1)], [(48, 1, 256)],
                       [(48, 2, 65536)], [(48, 4, 2**32)], [(48, True, 1)],
                       [(48.0, 1, 1)], [(48, 1, False)], [(48, 2, 0), (49, 1, 1)],
                       [(50, 1, 1), (48, 1, 1)], [(48, 1, 0)] * 2):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                stack_field_words(STOCK, FRAME, fields)
        for offset, width in ((4096, 1), (8192, 2)):
            with self.assertRaises(ValueError):
                stack_field_words(STOCK, (0, 16384), [(offset, width, 0)])

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple arm64')
    def test_native_encounter_frame_and_flags(self):
        # Feed each path a fresh 0xf0-byte frame, including three independent
        # snapshot bytes, the input copy, RNG seeds, and saved-register slots.
        cases = {'off': (), 'full': FULL, 'partial': FULL[2:], 'form': FULL[1:2]}
        assembly = []
        for name, fields in cases.items():
            words = '\n'.join(f'.long {word}' for word in stack_field_words(STOCK, FRAME, fields))
            assembly.append(f'''
.text
.p2align 2
.globl _{name}
_{name}:
    stp x19, x20, [sp, #-16]!
    sub sp, sp, #0xf0
    mov x20, x1
    mov x19, sp
    mov x9, #0
1:  ldr x10, [x0, x9]
    str x10, [sp, x9]
    add x9, x9, #8
    cmp x9, #0xf0
    b.ne 1b
    mov x8, #-1
    msr nzcv, x2
    {words}
    mrs x11, nzcv
    cmp sp, x19
    b.ne 3f
    cmp x20, x1
    b.ne 3f
    cmp x11, x2
    b.ne 3f
    mov x9, #0
2:  ldr x10, [sp, x9]
    str x10, [x0, x9]
    add x9, x9, #8
    cmp x9, #0xf0
    b.ne 2b
    mov x0, x8
    b 4f
3:  mov x0, #-1
4:  add sp, x19, #0xf0
    ldp x19, x20, [sp], #16
    ret
''')
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / 'probe.dylib'
            subprocess.run(['clang', '-dynamiclib', '-x', 'assembler', '-', '-o', str(lib)],
                           input='\n'.join(assembly), text=True, check=True)
            probe = ctypes.CDLL(str(lib))
            for name in ('off', 'full', 'partial', 'form', 'off'):
                run = getattr(probe, name)
                run.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint64]
                run.restype = ctypes.c_uint64
                for flag, nzcv in ((0, 0xA0000000), (0xFE, 0x50000000)):
                    source = bytes(range(8)) + bytes([flag])
                    frame = ctypes.create_string_buffer(bytes(range(240)), 240)
                    expected = bytearray(frame.raw)
                    for offset, width, value in cases[name]:
                        expected[offset:offset + width] = value.to_bytes(width, 'little')
                    self.assertEqual(run(frame, source, nzcv), flag)
                    self.assertEqual(frame.raw, expected)
