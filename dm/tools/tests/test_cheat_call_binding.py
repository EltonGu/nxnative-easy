"""Verify reviewed calls in the actual grouped switch pipeline."""
from pathlib import Path
import sys
import platform
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cheat_variant_binding as fixture
from test_cheat_variant_binding import BID, META, NOP, IDENTITY, cf, cs
from test_exefs_patch import make_mod0_nso
import cheat_variant_binding as vb

BL, BLR, MOV = 0x94000004, 0xd63f0100, 0x52800020
A = (8, BL, [[BL], [MOV]], None, dict(call=dict(target=24), independence='separate caller'))
B = (12, BLR, [[MOV], [BLR]], None, dict(call=dict(register=8, br_compatible=True,
     evidence='synthetic unguarded callee'), independence='alternate entry'))


class CallBinding(unittest.TestCase):
    setUp = fixture.Binding.setUp
    rewrite = fixture.Binding.rewrite

    def test_mixed_calls(self):
        self.src.write_bytes(make_mod0_nso([NOP, 0, BL, BLR, NOP, NOP, 0xd65f03c0], b'', BID))
        group = ('result', 'Result', (A, B), META)
        draft = self.rewrite((group,))
        feature, = cf.finalize(draft, self.dm, self.root)['features']
        self.assertEqual(feature['source_sha256'], cs.digest(group))
        for entry in (-0x2004, 0x4000):
            for site in (A, B):
                code = vb.site_words(site, entry, 0x3000, text_end=32)
                self.assertEqual(code.count(MOV), 1)
                self.assertEqual(code.count(0x910003de | ((site[0]+4)<<10)), 2)
                if site == B:
                    self.assertEqual(code.count(0xd61f0100), 2)
                else:
                    delta = (code[-1] & 0x1ffffff) - (code[-1] & 0x2000000)
                    self.assertEqual(entry + 4*(len(code)-1+delta), 24)

    def test_review_required(self):
        for site in (A[:4], (*A[:4], dict(call=dict(target=28))), (*A[:4], dict(call=dict(target=24))),
                     (*B[:4], dict(B[4], call=dict(register=8, br_compatible=True))),
                     (*B[:4], dict(B[4], call=dict(B[4]['call'], br_compatible=False))),
                     (*A[:2], [[MOV], [NOP]], *A[3:]), (*A[:2], [[MOV, MOV], [BL]], *A[3:])):
            with self.subTest(site=site), self.assertRaises(ValueError):
                cs.plan_switches({IDENTITY: [('result', 'Result', (site, B), META)]}, BID, BID, bytes(32), ())

    def test_stack_rewrite(self):
        from cheat_stack_fields import stack_field_words
        stock = 0x39400028
        self.src.write_bytes(make_mod0_nso([NOP, 0, stock, NOP, 0xd65f03c0], b'', BID))
        recipe = dict(frame=[0, 32], arms=[[], [[0, 1, 3], [2, 2, 5], [4, 4, 65537]]])
        words = [stack_field_words(stock, recipe['frame'], arm) for arm in recipe['arms']]
        site = (8, stock, words, None, dict(stack_fields=recipe))
        draft = self.rewrite((('fields', 'Fields', (site,), META),))
        cf.finalize(draft, self.dm, self.root)
        self.assertIsNone(vb.reviewed_edges(site))
        words[1] = (NOP, stock)
        with self.assertRaises(ValueError): vb.reviewed_edges(site)

    def test_predicate(self):
        stock = (8, BL, [[MOV], [0x7100071f, 0x1a9f17e0]], None,
                 dict(call=dict(target=24), predicates=[None, dict(register=24, immediate=1, condition='eq')]))
        self.src.write_bytes(make_mod0_nso([NOP, 0, BL, NOP, NOP, NOP, 0xd65f03c0], b'', BID))
        draft = self.rewrite((('split', 'Split', (stock,), META),))
        cf.finalize(draft, self.dm, self.root)
        for bad in (dict(register=18), dict(register=31), dict(register=True), dict(immediate=2),
                    dict(immediate=-1), dict(immediate=4096), dict(condition='ne'), dict(extra=1)):
            spec = dict(stock[4]['predicates'][1], **bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                vb.reviewed_edges((*stock[:4], dict(stock[4], predicates=[None, spec])))
        for arm in ([0x7100071f, MOV], [MOV], [BL], [0x7100071f, 0x1a9f17e0, NOP]):
            with self.assertRaises(ValueError): vb.reviewed_edges((8, BL, [[MOV], arm], None, stock[4]))

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple ARM64')
    def test_native_predicate(self):
        import cheat_call, subprocess, tempfile
        spec = dict(register=1, immediate=7, condition='eq')
        words = cheat_call.lower_predicate([0x71001c3f, 0x1a9f17e0], 0, 256, text_end=128, predicate=spec)
        with tempfile.TemporaryDirectory() as tmp:
            asm, main, exe = [Path(tmp)/n for n in ('predicate.s', 'main.c', 'run')]
            asm.write_text(f'''.text
.globl _predicate
_predicate:
 b Lentry
 mrs x2,nzcv
 orr x0,x0,x2
 ret
 .space 240
Lentry:
 .long {','.join(map(hex, words))}
''')
            main.write_text('''unsigned long predicate(int,int);
int main(void){return predicate(0,6)!=0x80000000UL || predicate(0,7)!=0x60000001UL || predicate(0,8)!=0x20000000UL;}''')
            subprocess.run(['clang',asm,main,'-o',exe],check=True)
            subprocess.run([exe],check=True,timeout=10)
