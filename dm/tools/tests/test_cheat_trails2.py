"""Native value checks for the Trails in the Sky 2nd Chapter switch profile."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_switch

TITLE = '0100E8B028B54000'
MAIN = '7e1de35bfa52f4a89320ed2eb9c09948'
PROFILE = Path(__file__).resolve().parents[2] / 'games' / TITLE / 'patches.py'


class Trails2Values(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and os.uname().machine == 'arm64',
                         'native Apple ARM64')
    def test_trails2_values(self):
        groups = runpy.run_path(str(PROFILE))['CHEAT_SWITCHES'][TITLE, MAIN, MAIN]
        # power-attack is the branch site; its target 0x30f534 is below the
        # macOS arm64 image base, so exercise it through the framework's
        # branch-site unit tests and keep this native fixture on the six
        # straight-line sites.
        straight = [g for g in groups if g[0] != 'power-attack']
        sites = [(index, original, words) for index, (_, _, rows) in enumerate(straight)
                 for _, original, words in rows]
        wrappers = [
            ('stp x19,x20,[sp,#-16]!; mov x19,x0; mov w8,w1',
             'ldr w0,[x19,#12]; ldp x19,x20,[sp],#16'),
            ('mov w8,w0; mov w21,w1', 'mov w0,w8'),
            ('mov w9,w0', 'mov w0,w9'),
            ('mov x13,x0; mov x14,x1', 'mov w0,w13'),
            ('stp x19,x20,[sp,#-16]!; mov x19,x0; mov w8,w1',
             'ldr w0,[x19,#28]; ldp x19,x20,[sp],#16'),
            ('stp x19,x20,[sp,#-16]!; mov x19,x0; mov w8,w1',
             'ldr w0,[x19,#20]; ldp x19,x20,[sp],#16'),
        ]
        self.run_sites(sites, wrappers, '''#include <assert.h>
int f0(int *, int), f1(int, int), f2(int, int), f3(unsigned char *, int);
int f4(int *, int), f5(int *, int);
volatile unsigned char flags[6];
int main(void) {
    for (int key = 0; key < 6; ++key) {
        for (int phase = 0; phase < 3; ++phase) {
            for (int i = 0; i < 6; ++i) flags[i] = phase == 1 && i == key;
            int ent[6] = {0};
            ent[0] = 5; ent[3] = 42; ent[4] = 100;
            assert(f0(ent, 77) == (flags[0] ? 42 : 77));
            assert(ent[3] == (flags[0] ? 42 : 77));
            ent[0] = 0x100; ent[3] = 42;
            assert(f0(ent, 77) == 77 && ent[3] == 77);
            ent[0] = 0xff; ent[3] = 42;
            assert(f0(ent, 77) == (flags[0] ? 42 : 77) && ent[3] == (flags[0] ? 42 : 77));
            assert(f1(7, 3) == (flags[1] ? 7 + (3 << 10) : 10));
            assert(f2(5, 2) == (flags[2] ? 5 + (2 << 10) : 7));
            unsigned char ach[4] = {0xFE, 0x00, 0x01, 0x80};
            int got = f3(ach, 0);
            assert(got == (flags[3] ? 0xFF : 0xFE));
            assert(ach[0] == (flags[3] ? 0xFF : 0xFE));
            assert(f3(ach, 2) == 1 && ach[2] == 1);
            assert(f3(ach, 3) == (flags[3] ? 0x81 : 0x80));
            int cp[10] = {0};
            cp[7] = 12; cp[8] = 500;
            assert(f4(cp, 34) == (flags[4] ? 500 : 34));
            assert(cp[7] == (flags[4] ? 500 : 34));
            int ep[10] = {0};
            ep[5] = 9; ep[6] = 250;
            assert(f5(ep, 20) == (flags[5] ? 250 : 20));
            assert(ep[5] == (flags[5] ? 250 : 20));
        }
    }
}''')

    def run_sites(self, sites, wrappers, source):
        self.assertEqual(len(sites), len(wrappers))
        with tempfile.TemporaryDirectory() as tmp:
            asm, driver, exe = (Path(tmp) / s for s in ('values.s', 'values.c', 'values'))
            driver.write_text(source)
            addresses = {'_flags': 0x4000, **{f'_site{i}': i * 512 for i in range(len(sites))}}
            for link in range(2):
                lines = ['.text']
                for i, (index, original, payload) in enumerate(sites):
                    off = addresses[f'_site{i}']
                    words = cheat_switch.trampoline(
                        off, off + 256, addresses['_flags'] + index, original, payload)
                    before, after = (part.replace('; ', '\n') for part in wrappers[i])
                    lines.extend([f'.globl _f{i}', f'_f{i}:', before,
                                  f'.globl _site{i}', f'_site{i}:',
                                  f'b Lentry{i}', after, 'ret',
                                  f'.space 256-(.-_site{i})',
                                  f'Lentry{i}:', '.long ' + ','.join(map(hex, words))])
                asm.write_text('\n'.join(lines) + '\n')
                subprocess.run(['clang', driver, asm, '-o', exe], check=True)
                symbols = subprocess.check_output(['nm', exe], text=True).splitlines()
                layout = {s.split()[-1]: int(s.split()[0], 16) for s in symbols
                          if s.split()[-1] in addresses}
                if link:
                    self.assertEqual(layout, addresses)
                addresses = layout
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
