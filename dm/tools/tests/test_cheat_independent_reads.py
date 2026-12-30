"""Independent sites sample their own selector, never an event snapshot."""
from pathlib import Path
import platform
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cheat_variant_binding as fx
from test_cheat_variant_binding import SUB, ADD, NOP, META, BID, cf, cs, IDENTITY
from test_cheat_local_flow import SITE, RET
from test_exefs_patch import make_mod0_nso
import cheat_variant_binding as vb

A = (8, SUB, [[SUB], [ADD]], None, dict(independence='separate table reader'))
B = (12, ADD, [[0x35000040, SUB, ADD], [ADD]], None,
     dict(independence='separate calculation', local_flow=dict(arms=[[(0, 2)], []], leaf_evidence='')))


class Readers(unittest.TestCase):
    setUp = fx.Binding.setUp
    rewrite = fx.Binding.rewrite

    def test_separate_reads(self):
        self.src.write_bytes(make_mod0_nso([NOP, 0, SUB, ADD, RET], b'', BID))
        draft = self.rewrite((('reads', 'Reads', (A, B), META),))
        self.assertEqual(len(cf.finalize(draft, self.dm, self.root)['features']), 1)

    def test_full_width_only_for_independent_cbnz(self):
        for word in (0xb4000042, 0xb5000052, 0xb500005f, 0xb5000062, 0xb5ffffe2):
            with self.assertRaises(ValueError):
                vb.reviewed_edges((12, ADD, [[word, SUB, ADD], [ADD]], None, B[4]))
        with self.assertRaises(ValueError):
            vb.reviewed_edges((12, ADD, [[0xb5000042, SUB, ADD], [ADD]], None,
                               dict(local_flow=B[4]['local_flow'])))

    def test_invalid_groups(self):
        call = (12, 0x94000002, [[0x94000002], [0x52800020]], None, dict(call=dict(target=20), **A[4]))
        for sites in ((A, B[:4]), (A[:4], B), (A, call), (A, (*B[:4], dict(B[4], independence=' '))),
                      (A, (12, *SITE[1:4], dict(SITE[4], **A[4]))), (A, (*B[:3], ('reuse', 4), B[4])),
                      ((*A[:3], ('capture', 4), A[4]), (*B[:3], ('reuse', 4), B[4])),
                      ((8, SUB, [[0x14000002], [ADD]], None, A[4]), B),
                      (A, (*B[:4], dict(B[4], original=None))), (A,)):
            with self.subTest(sites=sites), self.assertRaises(ValueError):
                cs.plan_switches({IDENTITY: [('reads', 'Reads', sites, META)]}, BID, BID, bytes(32), ())

    @unittest.skipUnless(sys.platform == 'darwin' and platform.machine() == 'arm64', 'Apple ARM64')
    def test_native_index_restore(self):
        import subprocess
        import tempfile
        # LDR W0,[X0,W2,SXTW #2] or [X0,X2,LSL #2]. Use X-width
        # arithmetic for reversible adjustment even when only W2 is tested.
        for signed, load in ((1, 0xb862d800), (0, 0xb8627800)):
            arm = [load, 0xd1000442, 0x35000062 if signed else 0xb5000062, 0x528000e0, 0x72a00020, 0x91000442]
            site = (8, load, [arm], None, dict(independence='synthetic indexed read',
                    local_flow=dict(arms=[[(2, 5)]], leaf_evidence='')))
            with tempfile.TemporaryDirectory() as d:
                src, main, exe = [Path(d)/n for n in ('f.s', 'main.c', 'run')]
                main.write_text('''extern unsigned char flag;
unsigned f(unsigned *, unsigned long *, unsigned long, unsigned long);
int main(void){unsigned a[]={11,12,13,14}; unsigned long out[2];
 for(int i=-1;i<=2;i++)for(int j=0;j<3;j++)for(unsigned long k=0;k<16;k++){
  unsigned long x=(long)i;
  if(SIGNED)x=0x8765432100000000UL|(unsigned)i;
  flag=j==2?255:j;
  unsigned result=f(a+1,out,x,k<<28);
  if(result!=(j==1&&i==1?65543:a[1+i])||out[0]!=x||out[1]!=(k<<28))return 1;
 }return 0;}''')
                words = vb.site_words(site, 256, 4096, text_end=128)
                for link in range(2):
                    src.write_text(f'''.text
.p2align 12
.globl _f
_f:
 msr nzcv,x3
 nop
 b Lentry
 mrs x3,nzcv
 stp x2,x3,[x1]
 ret
 .space 256-(.-_f)
Lentry:
 .long {','.join(map(hex, words))}
.data
.globl _flag
_flag: .byte 0
''')
                    subprocess.run(['clang',f'-DSIGNED={signed}',src,main,'-o',exe],check=True)
                    symbols = subprocess.check_output(['nm',exe],text=True).splitlines()
                    addr = {s.split()[-1]:int(s.split()[0],16) for s in symbols if s.split()[-1] in ('_f','_flag')}
                    updated = vb.site_words(site,256,addr['_flag']-addr['_f'],text_end=128)
                    if link:
                        self.assertEqual(updated, words)
                    words = updated
                subprocess.run([exe],check=True,timeout=10)
