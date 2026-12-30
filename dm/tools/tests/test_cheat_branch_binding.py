"""Reviewed terminal edges through selection, rewrite, and final verification."""
from pathlib import Path
import sys
import struct
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cheat_variant_binding as fixture
from test_cheat_variant_binding import BID, META, NOP, ADD, SUB, IDENTITY, cf, cs
from test_exefs_patch import make_mod0_nso
import cheat_variant_binding as vb

COND = (8, 0x54000081, [[NOP], [0x14000004]], ('capture', 9),
        dict(original=(24, 12), variants=[None, (24, 12)]))
ZERO = (12, 0x34ffffa0, [[0x52800020], [ADD]], ('reuse', 9),
        dict(original=(0, 16), variants=[None, None]))
GROUP = ('chance', 'Chance', (COND, ZERO), META)


class BranchBinding(unittest.TestCase):
    setUp = fixture.Binding.setUp
    rewrite = fixture.Binding.rewrite

    def test_real_group(self):
        self.src.write_bytes(make_mod0_nso([NOP, 0, COND[1], ZERO[1], SUB, NOP, ADD, 0xd65f03c0], b'', BID))
        draft = self.rewrite((GROUP,))
        feature, = cf.finalize(draft, self.dm, self.root)['features']
        self.assertEqual(feature['source_sha256'], cs.digest(GROUP))
        image = (self.dm/'main.patched.bin').read_bytes()
        for site in (COND, ZERO):
            off = site[0]
            entry = off + 4*(struct.unpack_from('<I', image, off)[0] & 0x3ffffff)
            words = vb.site_words(site, entry, feature['payload']['selector'], text_end=4096)
            self.assertEqual(image[entry:entry+4*len(words)], struct.pack(f'<{len(words)}I', *words))
            self.assertEqual(words[-3], (site[1] & ~0xffffe0) | 0x40)
            for i, dest in [(-2, off + 4), (-1, site[4]['original'][0])]:
                self.assertEqual(words[i] >> 26, 5)
                delta = (words[i] & 0x1ffffff) - (words[i] & 0x2000000)
                self.assertEqual(entry + 4*(len(words)+i+delta), dest)

    def test_missing_stale_and_unsupported(self):
        image = struct.pack('<8I', NOP, 0, COND[1], ZERO[1], SUB, NOP, ADD, NOP)
        for site in (COND[:4], (*COND[:4], None), (*COND[:4], dict(COND[4], original=None)),
                     (*COND[:4], dict(COND[4], variants=[None, None])),
                     (*COND[:4], dict(COND[4], original=(28, 12))),
                     (*COND[:4], dict(COND[4], variants=[None, (24, 16)])),
                     (8, 0x94000004, *COND[2:]), (8, COND[1], [[NOP], [0x94000004]], *COND[3:])):
            with self.subTest(site=site), self.assertRaises(ValueError):
                cs.plan_switches({IDENTITY: [('chance', 'Chance', (site, ZERO), META)]}, BID, BID, image, ())

    def test_emission_refuses_unreviewed_arms(self):
        for site in (COND[:4], (*COND[:4], dict(COND[4], variants=[None, None])),
                     (8, COND[1], [[NOP], [NOP, 0x14000004]], *COND[3:]),
                     (8, COND[1], [[0x94000004], [0x14000004]], *COND[3:])):
            with self.subTest(site=site), self.assertRaises(ValueError):
                vb.site_words(site, 0x1000, 0x4000, text_end=32)

    def test_far_branch_and_bounds(self):
        for entry in (-0x1004, 0x1000):
            words = vb.site_words(COND, entry, 0x4000, text_end=32)
            self.assertEqual(words[-1], 0x14000000 | (((24-entry)//4-len(words)+1) & 0x3ffffff))
        for end in (24, 12):
            with self.assertRaises(ValueError): vb.site_words(COND, -0x1004, 0x4000, text_end=end)
        with self.assertRaises(ValueError): vb.site_words(COND, -(1 << 27), 0x4000, text_end=32)

    def test_relocated_entry_boundaries(self):
        import subprocess
        # Window 16..28: ldxr w18,[x0]; add w18,w18,#1; stxr w1,w18,[x0].
        # Retry 32..44: ldxr w2,[x0]; cmp w2,w3; b.eq 24 (store-exclusive).
        self.src.write_bytes(make_mod0_nso([NOP, 0, SUB, NOP, 0x885f7c12, 0x11000652,
                                            0x88017c12, NOP, 0x885f7c02, 0x6b03005f,
                                            0x54ffff80, 0xd65f03c0], b'', BID))
        # The minimal MOD0 lacks unwind data: func_of otherwise examines each
        # x18 instruction separately. Supply only the missing function boundary.
        from unittest.mock import patch
        run = subprocess.run
        def with_unwind(args, **kwargs):
            start = ('import sys,runpy; sys.argv=sys.argv[1:]; sys.path.insert(0,sys.argv[0].rsplit("/",1)[0]); '
                     'import nso_code; nso_code.fde_table=lambda image: [(8,0)]; runpy.run_path(sys.argv[0])')
            return run([*args[:2], '-c', start, *args[2:]], **kwargs)
        wrapper = patch.object(subprocess, 'run', with_unwind)
        wrapper.start()
        self.addCleanup(wrapper.stop)
        for dest in (16, 28, 32, 44, 20, 24, 36, 40):
            edge = (dest, 12)
            site = (8, SUB, [[0x14000000 | ((dest-8)//4)], [NOP]], None,
                    dict(original=None, variants=[edge, None]))
            group = ('jump', 'Jump', (site,), META)
            with self.subTest(dest=dest):
                if dest in (16, 28, 32, 44):
                    draft = self.rewrite((group,))
                    cf.finalize(draft, self.dm, self.root)
                else:
                    with self.assertRaises(subprocess.CalledProcessError) as error:
                        self.rewrite((group,))
                    self.assertIn(b'switch edge into window or retry block', error.exception.stderr)
