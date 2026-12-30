from pathlib import Path
import platform
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cheat_variant_binding as fx
from test_cheat_variant_binding import SUB, ADD, NOP, META, BID, cf
import cheat_variant_binding as vb
from test_exefs_patch import make_mod0_nso

RET = 0xd65f03c0
ARMS = [[0x34000040, RET, ADD], [0x35000040, SUB, ADD]]
PROOF = 'Synthetic frameless leaf: unchanged guest SP and incoming LR at entry'
FLOW = dict(arms=[[(0, 2), (1, 'ret')], [(0, 2)]], leaf_evidence=PROOF)
SITE = (8, SUB, ARMS, None, dict(local_flow=FLOW))


class LocalFlow(unittest.TestCase):
    setUp = fx.Binding.setUp
    rewrite = fx.Binding.rewrite

    def test_rewrite(self):
        self.src.write_bytes(make_mod0_nso([NOP, 0, SUB, RET], b'', BID))
        draft = self.rewrite((('local', 'Local', (SITE,), META),))
        self.assertEqual(len(cf.finalize(draft, self.dm, self.root)['features']), 1)
        no_ret = (8, SUB, [ARMS[1]], None, dict(local_flow=dict(arms=[[(0, 2)]], leaf_evidence='')))
        self.assertIsNone(vb.reviewed_edges(no_ret))

    def test_invalid(self):
        for annotation in (dict(FLOW, leaf_evidence=''), dict(FLOW, leaf_evidence='unknown'),
                           dict(FLOW, arms=[[], []]), dict(FLOW, arms=[[(0, 1), (1, 'ret')], [(0, 2)]]),
                           dict(FLOW, arms=[[(0, 2), (1, 'ret')]]), dict(FLOW, extra=1)):
            with self.subTest(annotation=annotation), self.assertRaises(ValueError):
                vb.reviewed_edges((*SITE[:4], dict(local_flow=annotation)))
        for bad in (0x34000000, 0x34ffffe0, 0x34000060, 0xb4000040, 0x34000052, 0x3500005f,
                    0x94000002, 0x14000002, 0xd65f0100, 0x910043ff, 0xaa0103fe):
            with self.subTest(word=hex(bad)), self.assertRaises(ValueError):
                vb.reviewed_edges((8, SUB, [[bad, RET, ADD], ARMS[1]], None, SITE[4]))
        with self.assertRaises(ValueError): vb.reviewed_edges(SITE[:4])

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple ARM64')
    def test_native(self):
        import subprocess
        import tempfile
        words = vb.site_words(SITE, 256, 4096, text_end=128)
        with tempfile.TemporaryDirectory() as d:
            src, main, exe = [Path(d)/n for n in ('f.s', 'main.c', 'run')]
            # Resolve flag address from the linked image, then emit at the final layout.
            for _ in range(2):
                src.write_text(f'''.text
.p2align 12
.globl _f
_f:
 nop
 nop
 b Lentry
 add w0,w0,#4
 ret
 .space 256-(.-_f)
Lentry:
 .long {','.join(map(hex, words))}
.data
.globl _flag
_flag: .byte 0
''')
                main.write_text('''extern unsigned char flag; int f(int);
int main(void){ int want[][2]={{3,8},{5,5},{4,10},{3,8}};
 for(int i=0;i<4;i++){flag=i==3?255:i; if(f(0)!=want[i][0]||f(5)!=want[i][1])return 1;}return 0;}''')
                subprocess.run(['clang',src,main,'-o',exe],check=True)
                symbols = subprocess.check_output(['nm',exe],text=True).splitlines()
                addr = {s.split()[-1]:int(s.split()[0],16) for s in symbols if s.split()[-1] in ('_f','_flag')}
                updated = vb.site_words(SITE,256,addr['_flag']-addr['_f'],text_end=128)
                if _: self.assertEqual(updated, words)
                words = updated
            subprocess.run([exe],check=True,timeout=10)
