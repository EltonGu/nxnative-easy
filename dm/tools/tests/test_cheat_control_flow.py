"""Synthetic guest branches; Capstone independently decodes relocated edges."""
import importlib.util
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest

import capstone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if importlib.util.find_spec('cheat_control_flow'):
    import cheat_control_flow as flow
else:
    flow = None

PC = 0x10000000
ENTRY = 0x10400000
# Guest encodings and destinations are independent of the lowering helpers.
CASES = [(0x14000004, 'b', PC+16), (0x17fffffc, 'b', PC-16),
         (0x54000080, 'b.eq', PC+16), (0x54ffff81, 'b.ne', PC-16),
         (0x34000080, 'cbz', PC+16), (0xb5ffff80, 'cbnz', PC-16),
         (0x36f80080, 'tbz', PC+16), (0xb7ffff80, 'tbnz', PC-16)]


class DirectBranch(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(flow, 'missing non-linking branch lowerer')

    def test_direct_edges(self):
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
        md.detail = True
        for word, kind, target in CASES:
            with self.subTest(kind=kind, target=target):
                branch = flow.decode_branch(word, PC)
                self.assertEqual((branch.target, branch.continuation), (target, PC+4))
                words = flow.lower_branch(word, PC, ENTRY, target=target, continuation=PC+4)
                code = list(md.disasm(b''.join(w.to_bytes(4, 'little') for w in words), ENTRY))
                self.assertEqual([i.mnemonic for i in code], [kind] if kind == 'b' else [kind, 'b', 'b'])
                self.assertEqual([i.operands[-1].imm for i in code],
                                 [target] if kind == 'b' else [ENTRY+8, PC+4, target])
                if kind != 'b':
                    orig = next(md.disasm(word.to_bytes(4, 'little'), PC))
                    self.assertEqual(orig.op_str.split(',')[:-1], code[0].op_str.split(',')[:-1])

    def test_invalid(self):
        for word in (True, None, -1, 1 << 32, 0x94000004, 0xd63f0100, 0xd61f0100, 0xd65f03c0,
                     0x54000090, 0xd503201f, 0x34000092):
            with self.subTest(word=word), self.assertRaises(ValueError):
                flow.decode_branch(word, PC)
        for field, value in [('target', PC+12), ('target', PC+17), ('continuation', PC+8), ('entry', 3),
                             ('entry', True), ('pc', -4), ('pc', 2), ('target', None), ('entry', 1 << 64),
                             ('entry', PC+(1 << 27)+4), ('entry', PC), ('entry', PC+16)]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                kwargs = dict(pc=PC, entry=ENTRY, target=PC+16, continuation=PC+4)
                flow.lower_branch(0x54000080, **dict(kwargs, **{field: value}))
        for word, pc in [(0x17ffffff, 0), (0x14000001, (1 << 64)-4)]:
            with self.assertRaises(ValueError): flow.decode_branch(word, pc)

    def test_long_branch_limits(self):
        target = PC+16
        for delta in (-(1 << 27), (1 << 27)-4):
            self.assertEqual(len(flow.lower_branch(0x14000004, PC, target-delta,
                                                    target=target, continuation=PC+4)), 1)
        for delta in (-(1 << 27)-4, 1 << 27):
            with self.assertRaises(ValueError):
                flow.lower_branch(0x14000004, PC, target-delta, target=target, continuation=PC+4)
        # The first outgoing B reaches but the second, backward edge does not.
        with self.assertRaises(ValueError):
            flow.lower_branch(0x54ffff81, PC, PC+(1 << 27), target=PC-16, continuation=PC+4)

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'native Apple ARM64')
    def test_native_preservation(self):
        asm, driver = ['.text'], ['#include <stdint.h>', '#include <assert.h>']
        calls = []
        for i, (word, kind, target) in enumerate(CASES):
            # Layout: backward target at pc-16, forward target pc+16, entry pc+64.
            words = flow.lower_branch(word, PC, PC+64, target=target, continuation=PC+4)
            asm.extend([f'.globl _f{i}', f'_f{i}:', 'mov x9, x30', 'cmp x1, #0', 'mrs x10, nzcv',
                        f'b Lentry{i}', f'Ltaken{i}:', 'mov w2, #1', f'b Lcheck{i}', 'nop', 'nop',
                        f'b Lentry{i}', 'mov w2, #0', f'b Lcheck{i}', 'nop', f'b Ltaken{i}',
                        '.space 44', f'Lentry{i}:', '.long '+','.join(map(hex, words)), f'Lcheck{i}:',
                        'mrs x11, nzcv', 'cmp x10, x11', f'b.ne Lfail{i}', 'cmp x9, x30', f'b.ne Lfail{i}',
                        'mov w0, w2', 'ret', f'Lfail{i}:', 'mov w0, #2', 'ret x9'])
            driver.append(f'int f{i}(uint64_t, int);')
            for x in (0, 1, 1 << 31, 1 << 63):
                for flag in (0, 1):
                    taken = {'b': True, 'b.eq': not flag, 'b.ne': bool(flag), 'cbz': x & 0xffffffff == 0,
                             'cbnz': x != 0, 'tbz': not x & (1 << 31), 'tbnz': bool(x & (1 << 63))}[kind]
                    calls.append(f'assert(f{i}({x}ULL,{flag}) == {int(taken)});')
        with tempfile.TemporaryDirectory() as tmp:
            src, main, exe = [Path(tmp)/name for name in ('branch.s', 'main.c', 'branch')]
            src.write_text('\n'.join(asm)+'\n')
            main.write_text('\n'.join(driver+['int main(void) {', *calls, '}']))
            subprocess.run(['clang', src, main, '-o', exe], check=True)
            subprocess.run([exe], check=True, timeout=10)
