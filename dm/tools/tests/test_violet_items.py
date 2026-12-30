"""Exact Violet item recipe and native AArch64 selector checks."""
import ctypes
from hashlib import sha256
import os
from pathlib import Path
import platform
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import cheat_features
import cheat_switch
import cheat_variant_binding as binding

PROFILE = TOOLS.parent / 'games/01008F6008C5E000/items.py'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = ('01008F6008C5E000', BID, BID)


class ItemRecipe(unittest.TestCase):
    def setUp(self):
        self.assertTrue(PROFILE.exists(), 'missing item recipe')
        self.items = runpy.run_path(str(PROFILE))['items']
        (self.group, self.review), = self.items(IDENTITY)
        self.site, = self.group[2]

    def test_exact_identity_and_frozen_pending_review(self):
        for i in range(3):
            with self.assertRaises(ValueError):
                self.items(IDENTITY[:i] + ('0' * len(IDENTITY[i]),) + IDENTITY[i+1:])
        self.assertEqual(self.review['source_sha256'], cheat_switch.digest(self.group))
        self.assertEqual(self.review['status'], 'ios-build-patch-pending-test')
        self.assertFalse(self.review.get('behavior_tested'))
        self.assertEqual(self.site[:2], (0x42d0c, 0xcb080148))
        self.assertEqual([(c['value'], c['id']) for c in self.group[3]['choices']], [(1, 'keep'), (2, '990')])
        module = dict(module='main', build_id=BID)
        binding.validate_group(self.group, dict(title_id=IDENTITY[0], main_build_id=BID, modules=[module]), module)

    @unittest.skipUnless(os.getenv('VIOLET_WORK'), 'provide exact-build VIOLET_WORK for raw evidence')
    def test_raw_source_and_stock(self):
        import nso
        root = Path(os.environ['VIOLET_WORK'])
        txt = root / 'cheats/709BFD6611529864.txt'
        main = root / 'extract/v786432/ExeFS/main'
        self.assertEqual(sha256(main.read_bytes()).hexdigest(), 'f05bd7fedaf6f0ba1481005cb48b1e43067966aa12c28e6932eab9e7bc5750a4')
        self.assertEqual(sha256(txt.read_bytes()).hexdigest(), 'aae82c084fafb38bf7e3b714db0a2043fa4bc19e11b39dff2ded53757f2635f6')
        image = nso.read(main).image
        self.assertEqual(struct.unpack_from('<3I', image, self.site[0]-4), (0xf9400108, self.site[1], 0xf90002c8))
        rows = cheat_features.read_txt(txt)
        for idx, site, base, tail in [(69, 0x42d0c, 0x343fd2c, [0x2a1f03e8, 0xcb080148]),
                                      (70, 0x42d10, 0x420be4, [0x52807bc8, 0xf90002c8])]:
            writes = [tuple(int(s, 16) for s in line.split()[1:]) for line in rows[idx]['raw'].splitlines()[1:] if line.strip()]
            self.assertEqual(writes[0], (site, 0x94000000 | ((base-site)//4)))
            words = [0xd2805461, 0xf2a040a1, 0x6b01029f, 0x54000041, *tail, 0xd65f03c0]
            self.assertEqual(writes[1:], [(base+4*i, word) for i, word in enumerate(words)])

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'native Apple Silicon')
    def test_native_dispatch_flags_stack_scratch_and_adjacent_data(self):
        # Assemble the actual dispatch at +0x100, resume at +4, constant selector at +0x800.
        site = (0, *self.site[1:])
        words = binding.site_words(site, 0x100, 0x800)
        body = '\n'.join(f'.long {word}' for word in words)
        asm = ''.join(f'''
.text
.globl _probe{mode}
_probe{mode}:
    stp x20, x22, [sp, #-16]!
    mov x20, x0
    mov x10, x1
    mov x8, x2
    add x22, x3, #8
    mov x16, #0x5678
    mov x9, sp
    msr nzcv, x4
    b Lsite{mode}
.p2align 14
Lsite{mode}:
    b Lentry{mode}
    str x8, [x22]
    mrs x11, nzcv
    stp x11, x16, [x3, #24]
    mov x11, sp
    sub x11, x11, x9
    stp x11, x10, [x3, #40]
    stp x20, x1, [x3, #56]
    ldp x20, x22, [sp], #16
    ret
.space 0x100 - (. - Lsite{mode})
Lentry{mode}:
{body}
.space 0x800 - (. - Lsite{mode})
.long {mode}
''' for mode in range(3))
        with tempfile.TemporaryDirectory() as folder:
            dylib = Path(folder) / 'probe.dylib'
            subprocess.run(['clang', '-dynamiclib', '-x', 'assembler', '-', '-o', dylib], input=asm, text=True, check=True)
            lib = ctypes.CDLL(str(dylib))
            u64 = ctypes.c_uint64
            for mode in range(3):
                probe = getattr(lib, f'probe{mode}')
                probe.argtypes = [u64, u64, u64, ctypes.POINTER(u64), u64]
                probe.restype = None
                for tag in (0x020502a3, 0x020502a2, 0x820502a3, 0xffffffff020502a3):
                    for lhs, rhs in ((33, 2), (0, 1), (2**64-1, 2**63), (2**32, 0)):
                        for flags in (0, 0x60000000, 0xf0000000):
                            out = (u64*9)(11, 0, 22)
                            probe(tag, lhs, rhs, out, flags)
                            arm = mode if tag & 0xffffffff == 0x020502a3 else 0
                            value = ((lhs-rhs) % 2**64, lhs, 990)[arm]
                            self.assertEqual(list(out), [11, value, 22, flags, 0x5678, 0, lhs, tag, lhs])
