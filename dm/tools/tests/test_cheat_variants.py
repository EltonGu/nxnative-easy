"""Executable coverage for generic variant trampolines."""
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_switch


class TestVariantTrampoline(unittest.TestCase):
    @unittest.skipUnless(platform.system() == 'Darwin' and platform.machine() == 'arm64',
                         'native Apple ARM64 fixture')
    def test_snapshot_reuse_is_stable_until_next_capture(self):
        self._run_native_snapshot()

    def test_rejects_malformed_inputs(self):
        for args in (
            (0, 256, 0x4000, 0x51000400, []),
            (0, 256, 0x4000, 0x51000400, [()]),
            (0, 256, 0x4000, 0x51000400, [[0x100000000]]),
            (2, 256, 0x4000, 0x51000400, [[0xd503201f]]),
            (0, 256, 0x4000, -1, [[0xd503201f]]),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                cheat_switch.variant_trampoline(*args)

    def test_rejects_more_than_255_variants(self):
        with self.assertRaises(ValueError):
            cheat_switch.variant_trampoline(0, 256, 0x4000, 0x51000400,
                                            [[0xd503201f]] * 256)

    def test_snapshot_capture_and_reuse_use_original_guest_sp_offset(self):
        base = (0x1000, 0x2000, 0x4000, 0xb94003e0, [[0xd503201f]])
        capture = cheat_switch.variant_trampoline(*base, snapshot=('capture', 24))
        reuse = cheat_switch.variant_trampoline(*base, snapshot=('reuse', 24))
        self.assertEqual((capture[3] >> 5) & 31, 31)
        self.assertEqual((capture[3] >> 10) & 4095, 40)
        self.assertEqual(capture[3] & 31, 16)
        self.assertEqual((reuse[1] >> 5) & 31, 31)
        self.assertEqual((reuse[1] >> 10) & 4095, 40)
        self.assertEqual(reuse[1] & 31, 16)
        self.assertEqual(cheat_switch.variant_trampoline(*base),
                         cheat_switch.variant_trampoline(*base, snapshot=None))

    def test_snapshot_rejects_malformed_or_unencodable_offsets(self):
        for snapshot in (('capture', -1), ('reuse', 4080), ('capture', True),
                         ('other', 0), ('capture', 1.5), ('capture',), ('reuse', 0, 1),
                         'capture'):
            with self.subTest(snapshot=snapshot), self.assertRaises(ValueError):
                cheat_switch.variant_trampoline(0, 256, 0x4000, 0x51000400,
                                                [[0xd503201f]], snapshot=snapshot)

    @unittest.skipUnless(platform.system() == 'Darwin' and platform.machine() == 'arm64',
                         'native Apple ARM64 fixture')
    def test_native_variant_dispatch_preserves_machine_state(self):
        for count in (5, 25, 255):
            with self.subTest(variants=count):
                self._run_native_dispatch(count)

    def _link_native(self, root, assembly, executable, emit):
        function_address = selector_address = 0
        for _ in range(8):
            assembly.write_text(emit(function_address, selector_address))
            subprocess.run(['clang', root / 'driver.c', assembly, '-o', executable], check=True, timeout=30)
            symbols = subprocess.check_output(['nm', executable], text=True, timeout=30).splitlines()
            layout = {line.split()[-1]: int(line.split()[0], 16) for line in symbols
                      if line.split() and line.split()[-1] in ('_invoke', '_selector')}
            new_function, new_selector = layout['_invoke'], layout['_selector']
            if (new_function, new_selector) == (function_address, selector_address):
                return
            function_address, selector_address = new_function, new_selector
        self.fail('link layout did not stabilize')

    def _run_native_dispatch(self, count):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, assembly, executable = (root / name for name in ('driver.c', 'case.s', 'case'))
            source.write_text(r'''#include <stdio.h>
volatile unsigned char selector;
int invoke(void);
int main(void) {
  for (int i=0; i<256; ++i) {
    selector = (unsigned char)i;
    printf("%d ", invoke());
  }
  return 0;
}
''')

            def emit(function_address, selector_address):
                site = function_address + 20
                entry = function_address + 256
                words = cheat_switch.variant_trampoline(
                    site, entry, selector_address, 0xb94003e0,
                    [[0x52800000 | (i << 5)] for i in range(1, count + 1)])
                return ('.text\n.globl _invoke\n_invoke:\n'
                        '  sub sp, sp, #16\n  mov w0, #77\n  str w0, [sp]\n'
                        '  mov x16, #123\n  cmp w0, #0\n  b Lentry\n'
                        '  mov x9, x16\n  mrs x10, nzcv\n'
                        '  mov x11, #123\n  eor x9, x9, x11\n  cbnz x9, Lbad\n'
                        '  lsr x10, x10, #28\n  and x10, x10, #15\n'
                        '  sub x10, x10, #2\n  cbnz x10, Lbad\n'
                        '  add sp, sp, #16\n  ret\nLbad: brk #1\n'
                        '  .space 256-(.-_invoke)\nLentry:\n  .long '
                        + ','.join(hex(word) for word in words) + '\n')

            self._link_native(root, assembly, executable, emit)
            result = subprocess.check_output([executable], text=True, timeout=30)
            actual = [int(value) for value in result.split()]
            self.assertEqual(actual, [77] + list(range(1, count + 1)) + [77] * (255 - count))

    def _run_native_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, assembly, executable = (root / name for name in ('driver.c', 'snapshot.s', 'snapshot'))
            source.write_text(r'''#include <stdio.h>
volatile unsigned char selector;
int invoke(void);
int main(void) {
  selector = 2; printf("%d ", invoke());
  printf("%d\n", invoke());
  return 0;
}
''')

            def emit(function_address, selector_address):
                entry1, entry2 = function_address + 512, function_address + 1536
                first = cheat_switch.variant_trampoline(
                    function_address + 12, entry1, selector_address, 0xd503201f,
                    [[0x528002a0, 0xb94013e2, 0x0b020000],
                     [0x528002c0, 0xb94013e2, 0x0b020000]],
                    snapshot=('capture', 32))
                second = cheat_switch.variant_trampoline(
                    function_address + 28, entry2, selector_address, 0xb94013e0,
                    [[0x528003e0, 0xb94013e2, 0x0b020000],
                     [0x52800400, 0xb94013e2, 0x0b020000]],
                    snapshot=('reuse', 32))
                return ('.text\n.globl _invoke\n_invoke:\n'
                        '  sub sp, sp, #64\n  mov w0, #11\n  str w0, [sp, #16]\n'
                        'Lsite1: b Lfirst\n  mov w10, w0\n'
                        '  adrp x9, _selector@PAGE\n  strb wzr, [x9, _selector@PAGEOFF]\n'
                        'Lsite2: b Lsecond\n  add w0, w0, w10, lsl #8\n'
                        '  add sp, sp, #64\n  ret\n'
                        '  .if Lsite1-_invoke != 12\n  .error "wrong capture site"\n  .endif\n'
                        '  .if Lsite2-_invoke != 28\n  .error "wrong reuse site"\n  .endif\n'
                        '  .space 512-(.-_invoke)\nLfirst:\n  .long '
                        + ','.join(hex(word) for word in first)
                        + '\n  .space 1024-(.-Lfirst)\nLsecond:\n  .long '
                        + ','.join(hex(word) for word in second) + '\n')

            self._link_native(root, assembly, executable, emit)
            result = subprocess.check_output([executable], text=True, timeout=30)
            self.assertEqual([int(value) for value in result.split()], [43 + 33 * 256, 11 + 11 * 256])

    def test_emitted_dispatch_has_bounded_flag_neutral_tests(self):
        words = cheat_switch.variant_trampoline(
            0x100000100, 0x100000200, 0x100004000, 0xb94003e0,
            [[0xd503201f]] * 255)
        for word in words[3:3 + 255 * 9]:
            if word & 0x7e000000 in (0x36000000, 0x37000000):
                self.assertEqual(word & 31, 16)
        self.assertEqual(len(words), 3 + 255 * 9 + 1 + 255 * 3 + 3)
        self.assertTrue(all((word & 0x7e000000) in (0x36000000, 0x37000000)
                            for word in words[3:3 + 255 * 9:9]))


if __name__ == '__main__':
    unittest.main()
