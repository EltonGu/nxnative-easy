"""Build guards for switchable, profile-owned patches."""
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import cheat_switch
except ModuleNotFoundError as e:
    if e.name != 'cheat_switch':
        raise
    cheat_switch = None

TITLE = '0100000000001234'
MAIN = 'ab' * 16
MODULE = 'cd' * 16
IMAGE = struct.pack('<II', 0x51000400, 0x51000421)
SITES = ((0, 0x51000400, (0xd503201f,)), (4, 0x51000421, (0xd503201f,)))


class TestSwitches(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(cheat_switch, 'missing profile validator')
        env = patch.dict(os.environ, DM_GAME=TITLE)
        env.start()
        self.addCleanup(env.stop)
        self.profile = {(TITLE, MAIN, MODULE): [('gil', 'Infinite gil', SITES)]}

    def plan(self, main=MAIN, module=MODULE, image=IMAGE, occupied=()):
        return cheat_switch.plan_switches(self.profile, main, module, image, occupied)

    def test_title_descriptor(self):
        self.assertTrue(hasattr(cheat_switch, 'descriptor'), 'missing title-aware fixup writer')
        self.assertEqual(cheat_switch.descriptor(65536, MAIN, MODULE, 'hp', 'HP'),
                         f'# CHEAT_SWITCH\t0x10000\t0100000000001234\t{MAIN}\t{MODULE}\thp\tHP\n')
        with patch.dict(os.environ, DM_GAME='0100000000001235'):
            self.assertEqual(self.plan(), [])

    def run_native(self, replacement):
        import platform
        import subprocess
        import tempfile
        if platform.system() != 'Darwin' or platform.machine() != 'arm64':
            self.skipTest('native Apple ARM64 fixture')
        self.assertTrue(hasattr(cheat_switch, 'trampoline'), 'missing dual-path emitter')
        # Link twice to learn the real Mach-O data offset, then exercise the
        # same signed text with two independent writable selectors.
        with tempfile.TemporaryDirectory() as d:
            asm, driver, exe = (Path(d) / n for n in ('case.s', 'driver.c', 'case'))
            driver.write_text('''#include <stdio.h>
int hp(int), gil(int);
volatile unsigned char flags[2] = {0, 0};
int main(void) {
    int h = 8, g = 8;
    int masks[] = {0, 1, 3, 2, 0};
    for (int i = 0; i < 5; i++) {
        flags[0] = masks[i] & 1;
        flags[1] = masks[i] >> 1;
        h = hp(h); g = gil(g);
        printf("%d:%d ", h, g);
    }
}''')
            addresses = {'hp': 0, 'gil': 4096, 'flags': 8192}
            for _ in range(2):
                cases = ['.text']
                for i, name in enumerate(('hp', 'gil')):
                    off = addresses[name]
                    words = cheat_switch.trampoline(off, off + 256, addresses['flags'] + i,
                                                    0x51000400, replacement)
                    cases.append(f'''.globl _{name}
_{name}:
 b Lentry{i}
 ret
 .space 248
Lentry{i}:
 .long {','.join(map(hex, words))}
''')
                asm.write_text('\n'.join(cases))
                subprocess.run(['clang', driver, asm, '-o', exe], check=True)
                symbols = subprocess.check_output(['nm', exe], text=True).splitlines()
                layout = {s.split()[-1][1:]: int(s.split()[0], 16) for s in symbols
                          if s.split() and s.split()[-1] in ('_hp', '_gil', '_flags')}
                if _ == 1:
                    self.assertEqual(layout, addresses)
                addresses = layout
            return subprocess.check_output([exe], text=True).strip()

    def test_disabled_matches_original(self):
        self.assertEqual(self.run_native((0xd503201f,)), '7:7 7:6 7:6 6:6 5:5')

    def test_toggle_roundtrip(self):
        self.assertEqual(self.run_native((0x11000400, 0x11000400)), '7:7 9:6 11:8 10:10 9:9')

    def test_ffx_events(self):
        self.check_events('ecf2b302c9dbba3f7ded988ff47d68d6', {
            'hp': [0x343014, 0x3450e8], 'gil': [0x3752b0, 0x375308],
            'mp': [0x342090, 0x3430d0, 0x343168, 0x344a58, 0x34522c], 'od': [0x347abc],
            'items99': [0x37a86c], 'slv77': [0x3755e4], 'hit': [0x343018], 'items98': [0x4cb69c, 0x4cb6a4]})

    def test_x2_events(self):
        self.check_events('9abe8e208a2aa147b83c965c88592951', {
            'gil': [0x267110, 0x267170], 'hp': [0x226540], 'kill': [0x226544],
            'mp': [0x25e900], 'items': [0x26fd20], 'stop': [0x27fae0],
            'exp2': [0x248f90], 'items98': [0x40f638], 'accessories98': [0x40f0d4],
            'timer': [0x3ac374],
            'lm_gil': [0x206e24], 'lm_hp': [0x206a14, 0x206a34],
            'lm_mp': [0x206c70], 'lm_books': [0x207aac], 'lm_kill': [0x214788],
            'lm_exp2': [0x20a880], 'lm_clear': [0x1a37f4], 'lm_sleep': [0x1a37fc],
            'lm_dress': [0x2088e8]})

    def check_events(self, module, expected):
        import runpy
        title = '0100FE500D0CA000'
        main = 'c581c65cd5743adf00063b815daafeb9'
        os.environ['DM_GAME'] = title
        profile = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'games' / title / 'patches.py'))['CHEAT_SWITCHES']
        rows = profile[title, main, module]
        self.assertEqual(set(expected), {key for key, _, _ in rows})
        sites = {key: [o for o, _, _ in group] for key, _, group in rows}
        for key, offsets in expected.items():
            self.assertEqual(sites.get(key), offsets, key)
        image = bytearray(0x500000)
        for _, _, group in rows:
            for off, word, _ in group:
                struct.pack_into('<I', image, off, word)
        self.assertEqual(cheat_switch.plan_switches(profile, main, module, image, ()), rows)
        self.assertEqual(len(sites), len(rows))
        for wrong_main, wrong_module in [(main[:16] + '0'*16, module), (main, module[:16] + '0'*16)]:
            self.assertEqual(cheat_switch.plan_switches(profile, wrong_main, wrong_module, image, ()), [])
        for key, offsets in sites.items():
            remaining = [row for row in rows if row[0] != key]
            for off in offsets:
                with self.subTest(key=key, offset=hex(off)):
                    self.assertEqual(cheat_switch.plan_switches(profile, main, module, image, {off}), remaining)
                    image[off] ^= 1
                    self.assertEqual(cheat_switch.plan_switches(profile, main, module, image, ()), remaining)
                    image[off] ^= 1

    @unittest.skipUnless(sys.platform == 'darwin' and os.uname().machine == 'arm64', 'native Apple ARM64')
    def test_ffx_values(self):
        """Run each FFX event with controlled game registers, including off after on."""
        import runpy
        profile = Path(__file__).resolve().parents[2] / 'games/0100FE500D0CA000/patches.py'
        groups = runpy.run_path(str(profile))['CHEAT_SWITCHES'][
            '0100FE500D0CA000', 'c581c65cd5743adf00063b815daafeb9', 'ecf2b302c9dbba3f7ded988ff47d68d6']
        sites = [(index, original, words) for index, (_, _, rows) in enumerate(groups)
                 for _, original, words in rows]
        # Each wrapper enters with the same registers its game site uses.
        wrappers = [
            ('stp x23,x24,[sp,#-16]!; mov x23,x0; mov x24,x1', 'mov w0,w4; ldp x23,x24,[sp],#16'),
            ('mov x8,x0', 'mov w0,w8'),
            ('mov w8,w0; mov w9,w1; cmp w8,w9', 'mov w0,w8'),
            ('mov w9,w0; mov w10,w1; cmp w9,w10', 'mov w0,w9'),
        ]
        wrappers.append(('str x19,[sp,#-16]!; mov x19,x0; mov w8,#42; mov w9,#5', 'ldr x19,[sp],#16'))
        for reg in ('x23', 'x23', 'x19', 'x19'):
            wrappers.append((f'str {reg},[sp,#-16]!; mov {reg},x0; mov w0,#37', f'ldr {reg},[sp],#16'))
        wrappers.extend([
            ('mov x8,x0', 'nop'), ('nop', 'nop'), ('mov x10,x0; mov w11,#3', 'mov w0,w11'),
            ('stp x23,x24,[sp,#-16]!; mov x23,x0; mov x24,x1; mov w4,#13',
             'add w0,w4,w5; ldp x23,x24,[sp],#16'),
            ('stp x20,x25,[sp,#-16]!; stp x22,x28,[sp,#-16]!; mov x20,x0; mov x25,#1',
             'mov w0,w22; ldp x22,x28,[sp],#16; ldp x20,x25,[sp],#16'),
            ('stp x21,x25,[sp,#-16]!; str x28,[sp,#-16]!; mov x21,x0; mov x25,#1',
             'mov w0,w28; ldr x28,[sp],#16; ldp x21,x25,[sp],#16'),
        ])
        self.run_sites(sites, wrappers, '''#include <assert.h>
int f0(int *, int *), f1(int *), f2(int,int), f3(int,int);
int f4(int *), f5(int *), f6(int *), f7(int *), f8(int *);
int f9(unsigned char *), f10(int), f11(unsigned char *), f12(int *,int *);
int f13(unsigned short *), f14(unsigned char *);
volatile unsigned char flags[8];
int main(void) {
    int a[41] = {0}, b[497] = {0}, v = 7, cap = 999999999;
    int masks[] = {0, 1, 3, 2, 0};
    for (int i=0; i<5; ++i) {
        int hp = masks[i]&1, gil = masks[i]>>1;
        flags[0] = hp; flags[1] = gil;
        for (int side=0; side<2; ++side) {
            a[40] = side; b[496] = 123;
            int expected = hp && !side ? 0 : 123;
            assert(f0(a,b) == expected && b[496] == expected);
        }
        assert(f1(&v) == (hp ? 0 : 7));
        assert(f2(125,cap) == (gil ? cap : 125));
        assert(f3(432,cap) == (gil ? cap : 432));
        assert(f2(cap+1,cap) == cap && f3(cap+1,cap) == cap);
    }
    for (int key=2; key<8; ++key) for (int step=0; step<3; ++step) {
        flags[key] = step == 1;
        int mp[379] = {0}; mp[0x5ac/4] = 83;
        int expected = flags[2] ? 83 : 37;
        assert(f4(mp) == expected);
        int (*stores[])(int *) = {f5,f6,f7,f8};
        for (int i=0;i<4;i++) {
            mp[0x5e8/4] = 0;
            assert(stores[i](mp) == expected && mp[0x5e8/4] == expected);
        }
        unsigned char od[0x5d2] = {0}, level = 4;
        od[0x5d0] = 17; od[0x5d1] = 100;
        assert(f9(od) == (flags[3]?100:17) && od[0x5d0] == (flags[3]?100:17));
        assert(f10(8) == (flags[4]?99:8));
        assert(f11(&level) == (flags[5]?77:3) && level == (flags[5]?77:3));
        for (int side=0; side<2; ++side) {
            a[40] = side; b[495] = 2; b[496] = 13;
            int damage = flags[6] && side ? cap : 13;
            assert(f12(a,b) == damage+2 && b[496] == damage);
        }
        unsigned short ids[] = {9,12,15}; unsigned char counts[] = {3,4,5};
        assert(f13(ids) == (flags[7]?0x2001:12) && ids[1] == (flags[7]?0x2001:12));
        assert(f14(counts) == (flags[7]?98:4) && counts[1] == (flags[7]?98:4));
        assert(ids[0]==9 && ids[2]==15 && counts[0]==3 && counts[2]==5);
    }
}''')
    @unittest.skipUnless(sys.platform == 'darwin' and os.uname().machine == 'arm64', 'native Apple ARM64')
    def test_x2_values(self):
        import runpy
        profile = Path(__file__).resolve().parents[2] / 'games/0100FE500D0CA000/patches.py'
        groups = runpy.run_path(str(profile))['CHEAT_SWITCHES'][
            '0100FE500D0CA000', 'c581c65cd5743adf00063b815daafeb9', '9abe8e208a2aa147b83c965c88592951']
        sites = [(index, original, words) for index, (_, _, rows) in enumerate(groups)
                 for _, original, words in rows]
        wrappers = [
            ('mov w8,w0; mov w9,w1; cmp w8,w9', 'mov w0,w8'),
            ('mov w9,w0; mov w10,w1; cmp w9,w10', 'mov w0,w9'),
            ('stp x20,x21,[sp,#-16]!', 'mov w0,w20; ldp x20,x21,[sp],#16'),
            ('stp x20,x21,[sp,#-16]!; str x19,[sp,#-16]!; mov w20,w2',
             'mov w0,w20; ldr x19,[sp],#16; ldp x20,x21,[sp],#16'),
            ('nop', 'nop'),
            ('stp x24,x20,[sp,#-16]!; mov w24,w0; mov w20,w1', 'ldp x24,x20,[sp],#16'),
            ('stp x20,x22,[sp,#-16]!; mov x20,x0; mov w22,w1', 'mov w0,w8; ldp x20,x22,[sp],#16'),
            ('mov x3,x0', 'mov w0,w9'),
            ('stp x20,x21,[sp,#-16]!; stp x22,x23,[sp,#-16]!; mov x21,x0; mov x22,x1; mov x23,#1',
             'mov w0,w20; ldp x22,x23,[sp],#16; ldp x20,x21,[sp],#16'),
            ('stp x19,x20,[sp,#-16]!; stp x21,x22,[sp,#-16]!; mov x19,x0; mov x21,x1; mov x22,#1',
             'mov w0,w20; ldp x21,x22,[sp],#16; ldp x19,x20,[sp],#16'),
            ('mov w8,w1; cmp wzr,w0', 'csel w0,w8,wzr,pl'),
            ('nop', 'nop'),
            *[('stp x19,x20,[sp,#-16]!; mov x19,x0; mov w20,w1',
               'mov w0,w20; ldp x19,x20,[sp],#16')] * 3,
            ('mov w8,w0', 'csel w0,wzr,w8,lt'),
            ('mov x8,x0', 'mov w0,w1'),
            ('str d8,[sp,#-16]!; fmov s0,w0', 'fcvtzs w0,s8; ldr d8,[sp],#16'),
            ('str x19,[sp,#-16]!; mov x19,x1', 'ldr w0,[x0,#64]; ldr x19,[sp],#16'),
            ('str x19,[sp,#-16]!; mov x19,x1', 'ldr w0,[x19,#32]; ldr x19,[sp],#16'),
            ('mov w8,w0; mov w9,#99; cmp w8,w9', 'mov w0,w8'),
        ]
        self.run_sites(sites, wrappers, '''#include <assert.h>
int f0(int,int), f1(int,int), f2(int,int*,int), f3(int,int*,int), f4(int*);
int f5(int,int), f6(int*,int), f7(int*), f8(unsigned short*,unsigned char*);
int f9(unsigned short*,unsigned char*), f10(int,int);
int f11(int*), f12(int*,int), f13(int*,int), f14(int*,int), f15(int), f16(int), f17(int);
int f18(int*,void*), f19(int,void*), f20(int);
volatile unsigned char flags[19];
int main(void) {
    int a[700] = {0}, cap=999999999;
    a[0x3b8/4]=500; a[0x3bc/4]=80; a[0xa2c/4]=12; a[0x6d0/4]=125;
    for (int key=0; key<=19; ++key) for (int phase=0; phase<3; ++phase) {
        for(int i=0;i<19;i++) flags[i]=phase==1 && (key==i || key==19);
        int obj[40]={0}; void *vm[12]={0};
        obj[36]=37; obj[6]=115; obj[11]=72; obj[8]=31;
        assert(f11(obj)==(flags[10]?7777777:37) && obj[36]==(flags[10]?7777777:37));
        assert(f12(obj,9)==(flags[11]?115:9));
        assert(f13(obj,7)==(flags[11]?72:7) && obj[10]==(flags[11]?72:7));
        assert(f15(5)==(flags[13]?5:4) && f15(0)==0);
        assert(f16(0x1ffff)==(flags[14]?0x3b9b0000:-1));
        assert(f17(128)==(flags[15]?256:128));
        for(int type=0;type<=5;type++) {
            obj[2]=(type<<12)|2; obj[16]=3; obj[25]=7;
            assert(f14(obj,4)==(flags[12] && !type?31:4));
            int v=f18(obj,vm);
            assert(vm[8]==obj && v==(flags[16] && !type?0:3));
            assert(obj[25]==(flags[16] && !type?0:7));
            assert(f19(v,vm)==(flags[17] && type==1?16:v));
            assert(obj[16]==(flags[17] && type==1?16:v));
        }
        assert(f20(4)==(flags[18]?99:4) && f20(121)==99);
        assert(f0(23,cap)==(flags[0]?cap:23) && f1(17,cap)==(flags[0]?cap:17));
        for(int slot=0;slot<6;slot++) {
            int v=f2(slot,a,34);
            assert(v==(flags[1]&&slot<3?-500:34));
            assert(f3(slot,a,v)==(flags[2]&&slot>=3?500:v));
            assert(f6(a,slot)==(flags[5]&&slot>=3?0:12));
        }
        a[0x3ec/4]=32;
        assert(f4(a)==(flags[3]?80:32) && a[0x3ec/4]==(flags[3]?80:32));
        assert(f5(5,-1)==(flags[4]?5:4) && f5(5,2)==7);
        assert(f7(a)==(flags[6]?250:125) && a[0x6d0/4]==125);
        for(int k=0;k<2;k++) {
            unsigned short ids[]={7,8,9}; unsigned char counts[]={1,2,3};
            int expected=flags[7+k]?(k?0x9001:0x2001):8;
            assert((k?f9:f8)(ids,counts)==expected && ids[1]==expected);
            assert(counts[1]==(flags[7+k]?98:2) && counts[0]==1 && counts[2]==3 && ids[0]==7 && ids[2]==9);
        }
        assert(f10(2,8)==(flags[9]?8:6) && f10(3,1)==(flags[9]?1:0));
    }
}''')

    def run_sites(self, sites, wrappers, source):
        import subprocess
        import tempfile
        self.assertEqual(len(sites), len(wrappers))
        with tempfile.TemporaryDirectory() as tmp:
            asm, driver, exe = (Path(tmp) / s for s in ('values.s', 'values.c', 'values'))
            driver.write_text(source)
            addresses = {'_flags': 0x4000, **{f'_site{i}': i*512 for i in range(len(sites))}}
            for link in range(2):
                lines = ['.text']
                for i, (index, original, payload) in enumerate(sites):
                    off = addresses[f'_site{i}']
                    words = cheat_switch.trampoline(off, off+256, addresses['_flags']+index, original, payload)
                    # Apple ARM64 treats semicolons as comments.
                    before, after = (part.replace('; ', '\n') for part in wrappers[i])
                    lines.extend([f'.globl _f{i}', f'_f{i}:', before, f'.globl _site{i}', f'_site{i}:',
                                  f'b Lentry{i}', after, 'ret', f'.space 256-(.-_site{i})',
                                  f'Lentry{i}:', '.long ' + ','.join(map(hex, words))])
                asm.write_text('\n'.join(lines) + '\n')
                subprocess.run(['clang', driver, asm, '-o', exe], check=True)
                symbols = subprocess.check_output(['nm', exe], text=True).splitlines()
                layout = {s.split()[-1]: int(s.split()[0], 16) for s in symbols if s.split()[-1] in addresses}
                if link:
                    self.assertEqual(layout, addresses)
                addresses = layout
            subprocess.run([exe], check=True)

    def test_excluded_switch_not_emitted(self):
        import json, subprocess, tempfile
        from test_exefs_patch import make_mod0_nso
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / TITLE).mkdir()
            profile = {(TITLE, MAIN, MAIN): [('gil', 'Infinite gil', ((8, 0x51000400, (0xd503201f,)),))]}
            (root / TITLE / 'patches.py').write_text(f'CHEAT_SWITCHES = {profile!r}\n')
            src = root / 'main'
            src.write_bytes(make_mod0_nso([0xd503201f, 0, 0x51000400, 0xd65f03c0], b'', MAIN))
            selection = root / 'selection.json'
            selection.write_text(json.dumps(dict(title_id=TITLE, main_build_id=MAIN, platform='ios',
                review_sha256='a'*64, switches=[])))
            subprocess.run([sys.executable, '-B', Path(cheat_switch.__file__).with_name('patch_nso.py'),
                            src, root, 'main', MAIN, selection], check=True, stdout=subprocess.PIPE,
                           env=dict(os.environ, DM_GAMES_DIR=d, DM_REWRITE_J='1'))
            fixups = (root / 'main.fixups.tsv').read_text()
            self.assertNotIn('CHEAT_SWITCH', fixups)
            self.assertEqual((root / 'main.patched.bin').read_bytes()[8:12], IMAGE[:4])

    def test_rewriter(self):
        import subprocess
        import tempfile
        from test_exefs_patch import make_mod0_nso
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / TITLE).mkdir()
            main = root / 'main'
            main.write_bytes(make_mod0_nso([0xd503201f, 0, 0x51000400, 0xd65f03c0], b'', MAIN))
            env = dict(os.environ, DM_GAMES_DIR=d, DM_REWRITE_J='1')
            def rewrite():
                subprocess.run([sys.executable, '-B', Path(cheat_switch.__file__).with_name('patch_nso.py'),
                                main, root, 'main'], env=env, check=True, stdout=subprocess.PIPE)
                return (root / 'main.patched.bin').read_bytes(), (root / 'main.fixups.tsv').read_text()
            baseline = rewrite()
            profile = {(TITLE, MAIN, MAIN): [('gil', 'Infinite gil', ((8, 0x51000400, (0xd503201f,)),))]}
            (root / TITLE / 'patches.py').write_text(f'CHEAT_SWITCHES = {profile!r}\n')
            patched, metadata = rewrite()
            self.assertIn('# CHEAT_SWITCH\t', metadata)
            self.assertIn('\tgil\tInfinite gil\n', metadata)
            self.assertNotEqual(patched[8:12], baseline[0][8:12])
            env['DM_GAME'] = '0100000000005678'
            self.assertEqual(rewrite(), baseline)

    def test_sibling_nros(self):
        # Same instruction sites, different modules in the same application.
        import subprocess
        import tempfile
        from test_nso import make_nro
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / TITLE).mkdir()
            groups = [(key, key.upper(), ((0x100 + off, word, repl),))
                      for key, (off, word, repl) in zip(('hp', 'gil'), SITES)]
            profile = {(TITLE, MAIN, MODULE): groups}
            (root / TITLE / 'patches.py').write_text(f'CHEAT_SWITCHES = {profile!r}\n')
            ro = bytearray(0x80)
            struct.pack_into('<4si', ro, 0, b'MOD0', 0x20)
            struct.pack_into('<qQqQ', ro, 0x20, 6, 0x1060, 5, 0x1060)
            image, _ = make_nro((bytes(256) + IMAGE, ro, bytes(32)))
            struct.pack_into('<I', image, 4, 0x1000)
            env = dict(os.environ, DM_GAMES_DIR=d, DM_REWRITE_J='1')
            for name, bid, main, count in [('target', MODULE, MAIN, 2),
                                            ('sibling', 'ef' * 16, MAIN, 0),
                                            ('update', MODULE, 'ef' * 16, 0)]:
                image[0x40:0x50] = bytes.fromhex(bid)
                src = root / (name + '.nro')
                src.write_bytes(image)
                subprocess.run([sys.executable, '-B', Path(cheat_switch.__file__).with_name('patch_nso.py'),
                                src, root, name, main], env=env, check=True, stdout=subprocess.PIPE)
                meta = (root / (name + '.fixups.tsv')).read_text()
                self.assertEqual(meta.count('# CHEAT_SWITCH\t'), count, name)
                code = (root / (name + '.patched.bin')).read_bytes()
                for off in (0x100, 0x104):
                    self.assertEqual(code[off:off+4] != image[off:off+4], bool(count), name)

    def test_generated_branch_must_reach_both_ways(self):
        with self.assertRaisesRegex(ValueError, 'entry'):
            cheat_switch.trampoline(0, -(1 << 27)-4, 0x4000, 0x51000400, [0xd503201f])
        with self.assertRaisesRegex(ValueError, 'return'):
            cheat_switch.trampoline(0, (1 << 27)-4, 0x4000, 0x51000400, [0xd503201f])

    def test_exact_match(self):
        self.assertEqual(self.plan(), [('gil', 'Infinite gil', SITES)])

    def test_wrong_module(self):
        self.assertEqual(self.plan(module=MODULE[:16] + '00' * 8), [])
        self.assertEqual(self.plan(main=MAIN[:16] + '00' * 8), [])
        with patch.dict(os.environ, DM_GAME='0100000000005678'):
            self.assertEqual(self.plan(), [])

    def test_conflicting_site(self):
        self.assertEqual(self.plan(occupied={4}), [])
        self.assertEqual(self.plan(image=IMAGE[:4]), [])
        self.assertEqual(self.plan(image=IMAGE[:4] + bytes(4)), [])
        self.profile[TITLE, MAIN, MODULE].append(('hp', 'HP', SITES[1:]))
        self.assertEqual(self.plan(), [])

    def test_local_skip_only(self):
        # CBNZ may skip a store within the enabled path, never leave it.
        def admits(words):
            self.profile[TITLE, MAIN, MODULE] = [('hp', 'HP', ((0, 0x51000400, words),))]
            return bool(self.plan())
        self.assertTrue(admits((0x35000046, 0xb907c31f, 0xb947c304)))
        self.assertTrue(admits((0x34000046, 0xb907c31f, 0xb947c304)))
        self.assertFalse(admits((0x34000066, 0xb907c31f, 0xb947c304)))
        for branch in (0x35000066, 0x35ffffe6, 0x35000006, 0x35000052):
            self.assertFalse(admits((branch, 0xb907c31f, 0xb947c304)))

    def test_non_relocatable(self):
        for word in (0x14000001, 0x10000000, 0x58000000, 0xaa1203e0):
            self.profile[TITLE, MAIN, MODULE] = [('gil', 'Gil', ((0, 0x51000400, (word,)),))]
            self.assertEqual(self.plan(), [])


if __name__ == '__main__':
    unittest.main()
