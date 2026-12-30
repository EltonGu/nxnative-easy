"""Reviewed stock calls and non-linking bypasses; no production module needed."""
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import cheat_call as call
except ModuleNotFoundError as exc:
    if exc.name != 'cheat_call':
        raise
    call = None

BL, BLR = 0x94000010, 0xd63f0100
DIRECT = dict(target=0x80)
INDIRECT = dict(register=8, br_compatible=True)


class Calls(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(call, 'missing call lowerer')

    def lower(self, word=BL, pc=0x40, entry=0x100, text_end=0x100, **kw):
        return call.lower_call(word, pc, entry, text_end=text_end, **kw)

    def test_backward_call_cross_page_return(self):
        # BL -64, LR on the next page; entry is a page beyond LR.
        words = self.lower(0x97fffff0, 0xffc, 0x2000, 0x2000, target=0xfbc)
        self.assertEqual(words, [0xf0fffffe, 0x910003de, 0x17fffbED])
        self.assertEqual(self.lower(BLR, **INDIRECT)[2], 0xd61f0100)

    def test_rejects_unsupported_cases(self):
        for word, kw in [(BL, {}), (BL, dict(target=0x84)), (BL, INDIRECT), (BLR, DIRECT),
                         (BLR, dict(register=8)), (BLR, dict(register=8, br_compatible=1)),
                         (BLR, dict(register=9, br_compatible=True)), (0xd65f03c0, DIRECT),
                         (0xd61f0100, INDIRECT), (BLR | 1, INDIRECT), (BL, dict(**DIRECT, **INDIRECT)),
                         (BL+(1<<32), DIRECT), (True, DIRECT), (None, DIRECT)]:
            with self.subTest(word=word, kw=kw), self.assertRaises(ValueError): self.lower(word, **kw)
        for reg in (18, 30, 31):
            with self.assertRaises(ValueError): self.lower(0xd63f0000 | reg << 5, register=reg, br_compatible=True)
        for kw in (dict(pc=1), dict(entry=2), dict(entry=0x44), dict(entry=1<<64), dict(text_end=0x80),
                   dict(text_end=0x44), dict(entry=0x9000000), dict(text_end=True)):
            with self.subTest(kw=kw), self.assertRaises(ValueError): self.lower(**kw, **DIRECT)
        for bad in (0x5280003e, 0x52800032, 0x71000400, BLR, True, -1):
            with self.assertRaises(ValueError): call.lower_bypass(bad, 0x40, 0x100, text_end=0x100)

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple ARM64')
    def test_native_lr_flags_and_registers(self):
        code = ['.text']
        for name, words, stock in [('direct', self.lower(**DIRECT), True),
                                   ('indirect', self.lower(BLR, **INDIRECT), True),
                                   ('skip', call.lower_bypass(0x52800020, 0x40, 0x100, text_end=0x100), False)]:
            code.append(f'''.p2align 12
.globl _{name}
_{name}:
 mov x9, x30
 mov x10, sp
 mov x16, #123
 mov x17, #234
 adr x8, Lcallee{name}
 cmp w0, #0
 mrs x11, nzcv
 b Lsite{name}
 .space 0x40-(.-_{name})
Lsite{name}:
 b Lentry{name}
Lresume{name}:
 b Lcheck{name}
 .space 0x80-(.-_{name})
Lcallee{name}:
 mov w0, #2
 ret
Lcheck{name}:
 mrs x12, nzcv
 cmp x11, x12
 b.ne Lfail{name}
 cmp sp, x10
 b.ne Lfail{name}
 adr x12, Lcallee{name}
 cmp x8, x12
 b.ne Lfail{name}
 cmp x16, #123
 b.ne Lfail{name}
 cmp x17, #234
 b.ne Lfail{name}
 adr x12, Lresume{name}
 cmp x30, {'x12' if stock else 'x9'}
 b.ne Lfail{name}
 ret x9
Lfail{name}:
 mov w0, #0
 ret x9
 .space 0x100-(.-_{name})
Lentry{name}:
 .long {','.join(map(hex, words))}
''')
        with tempfile.TemporaryDirectory() as tmp:
            asm, driver, exe = [Path(tmp)/f for f in ('call.s', 'main.c', 'run')]
            asm.write_text('\n'.join(code))
            driver.write_text('''int direct(int), indirect(int), skip(int);
int main(void) {
 for (int x=-1; x<=1; ++x) if (direct(x)!=2 || indirect(x)!=2 || skip(x)!=1) return 1;
 return 0;
}''')
            subprocess.run(['clang', asm, driver, '-o', exe], check=True)
            subprocess.run([exe], check=True, timeout=10)
