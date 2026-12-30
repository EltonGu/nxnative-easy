"""Static recipe checks. Set VIOLET_BATTLE_WORK to also check the source dump."""
import hashlib
import os
from pathlib import Path
import runpy
import struct
import sys
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import cheat_switch

TITLE = '01008F6008C5E000'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = TITLE, BID, BID
PROFILE = TOOLS.parent / 'games' / TITLE / 'battle.py'


class BattleTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(PROFILE.is_file(), 'missing exact-build battle recipes')
        self.battle = runpy.run_path(str(PROFILE))['battle']

    def test_wrong_title_or_either_build_returns_no_groups(self):
        for i in range(3):
            other = list(IDENTITY)
            other[i] = '0' * len(other[i])
            self.assertEqual(self.battle(tuple(other)), [])

    def test_static_only_exact_site_reviews(self):
        pairs = self.battle(IDENTITY)
        self.assertEqual(len(pairs), 2)
        self.assertEqual({s[0]: s[1] for g, _ in pairs for s in g[2]},
                         {0x02D3D7B0: 0x6B21211F, 0x02D3C908: 0x3950C900})
        for group, review in pairs:
            self.assertEqual(review['status'], 'ios-build-patch-pending-test')
            self.assertFalse(review.get('behavior_tested'))
            self.assertFalse(review.get('disabled_restore_tested'))
            self.assertEqual(cheat_switch.digest(group), review['source_sha256'])

    @unittest.skipUnless(os.getenv('VIOLET_BATTLE_WORK'), 'requires local Violet 4.0.0 inputs')
    def test_actual_main_and_original_txt(self):
        import nso
        import cheat_features
        root = Path(os.environ['VIOLET_BATTLE_WORK'])
        main = root / 'extract/v786432/ExeFS/main'
        txt = root / 'cheats/709BFD6611529864.txt'
        self.assertEqual(hashlib.sha256(txt.read_bytes()).hexdigest(),
                         'aae82c084fafb38bf7e3b714db0a2043fa4bc19e11b39dff2ded53757f2635f6')
        self.assertEqual(cheat_switch.file_digest(main),
                         'f05bd7fedaf6f0ba1481005cb48b1e43067966aa12c28e6932eab9e7bc5750a4')
        image = nso.read(main)
        self.assertEqual(image.build_id[:16].hex(), BID)
        rows = cheat_features.read_txt(txt)
        self.assertEqual([rows[i]['accesses'][0]['offset'] for i in range(2, 6)],
                         [0x02D3D7AC, 0x02D3C908, 0x02D3C904, 0x02D3D7B0])
        self.assertEqual(struct.unpack_from('<I', image.image, 0x02D3C904)[0], 0x9B090108)
        self.assertEqual(struct.unpack_from('<I', image.image, 0x02D3D7AC)[0], 0x7940B408)
        groups = [g for g, _ in self.battle(IDENTITY)]
        with patch.dict(os.environ, DM_GAME=TITLE):
            selected = cheat_switch.plan_switches({IDENTITY: groups}, BID, BID,
                                                   image.image[:image.text_end], set())
        self.assertEqual(selected, groups)

    @unittest.skipUnless(sys.platform == 'darwin' and os.uname().machine == 'arm64', 'Apple silicon')
    def test_native_leaf_sentinels(self):
        # Exercise the word streams against guarded object fields, including
        # high pointer bits, all side predicates and the stock fallthrough.
        import subprocess
        import tempfile
        source = ['.text', '.p2align 2']
        for group, _ in self.battle(IDENTITY):
            (site,) = group[2]
            hp = site[0] == 0x02D3D7B0
            if not hp:
                self.assertEqual(group[3]['choices'][-1]['id'], 'enemy-first')
            for i, arm in enumerate([[site[1]], *site[2]]):
                name = ('hp' if hp else 'pp') + str(i)
                source += ['.globl _' + name, '_' + name + ':',
                           'ldrh w8, [x0,#0x5a]' if hp else 'add x8,x0,#0x16']
                source.extend(f'.long {word}' for word in arm)
                if hp:
                    source += ['b.ls 1f', 'sub w8,w8,w1', 'strh w8,[x0,#0x5a]', 'ret',
                               '1: strh wzr,[x0,#0x5a]', 'ret']
                else:
                    source.append('ret')
        driver = r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
#define HP(n) extern void hp##n(uint8_t*,unsigned)
#define PP(n) extern unsigned pp##n(uint8_t*,unsigned)
HP(0); HP(1); HP(2); HP(3); PP(0); PP(1); PP(2); PP(3);
int main(void) {
    void (*damage[])(uint8_t*,unsigned)={hp0,hp1,hp2,hp3};
    unsigned (*moves[])(uint8_t*,unsigned)={pp0,pp1,pp2,pp3};
    uint8_t actor[0x500], want[0x500];
    for (unsigned side=0;side<256;side++) {
        for(int mode=0;mode<4;mode++) for(int hit=9;hit<=11;hit++) {
            memset(actor,0xa5,sizeof actor); actor[0x71]=side;
            actor[0x5a]=10; actor[0x5b]=0;
            memcpy(want,actor,sizeof actor);
            if (!(side && (mode&1))) want[0x5a]=(!side && (mode&2)) || hit>=10 ? 0 : 10-hit;
            damage[mode](actor,hit);
            assert(!memcmp(actor,want,sizeof actor));
        }
        for(int mode=0;mode<4;mode++) {
            memset(actor,0xa5,sizeof actor); actor[0x71]=side;
            actor[0x448]=7; actor[0x449]=13;
            memcpy(want,actor,sizeof actor);
            want[0x448]=mode==1 && !(side&2) ? 13 : mode==2 && !side ? 0 : 7;
            if (mode==3) want[0x448]=!side ? 0 : (side&2) ? 7 : 13;
            assert(moves[mode](actor,1)==want[0x448]);
            assert(!memcmp(actor,want,sizeof actor));
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'arms.s').write_text('\n'.join(source)+'\n')
            (root/'main.c').write_text(driver)
            subprocess.run(['clang', 'arms.s', 'main.c', '-o', 'check'], cwd=root, check=True)
            subprocess.run(['./check'], cwd=root, check=True)
