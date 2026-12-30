"""Mac package admission uses the actual main NSO, not the TXT label."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_features as cf
from cheat_switch import digest


class MacAdmission(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.main = Path(tmp.name) / 'main'
        self.txt = self.main.with_name('2'*16 + '.txt')
        self.program = dict(platform='mac', title_id='1'*16, main_build_id='2'*32)
        header = bytearray(b'NSO0' + bytes(60) + bytes.fromhex('2'*32) + bytes(16))
        struct.pack_into('<II', header, 0x14, 0, 0x1000)
        struct.pack_into('<II', header, 0x24, 0x2000, 0x3000)
        struct.pack_into('<III', header, 0x34, 0x6000, 0x100, 0x80)
        self.main.write_bytes(header)

    def prepare(self, text, profile=None):
        self.txt.write_text(text)
        rows = cf.read_txt(self.txt)
        draft, rejected = cf.prepare(self.program, {'main': self.main}, profile or {}, rows)
        self.assertEqual(self.txt.read_text(), text)
        self.assertEqual(rows, cf.read_txt(self.txt))
        self.assertEqual(len(draft['_ir_records']) + len(draft['_ir_rejected']),
                         len(rows) + len((profile or {}).get('CHEAT_SWITCHES', {})))
        return [f['label'] for f in draft['features']], {r['key']: r['reason'] for r in rejected}

    def test_only_direct_writable_spans_survive(self):
        text = ''.join(f'[{name}]\n04000000 {off:08X} 00000001\n' for name, off in (
            ('Code', 4), ('RX padding', 0x2000), ('Mapped RO', 0x4000), ('Gap', 0x5000),
            ('Data', 0x6000), ('BSS', 0x617c), ('Outside', 0x6180), ('Unaligned', 0x6001)))
        text += ('[Heap]\n04100000 00006000 00000001\n'
                 '[Indirect]\n40010000 00000000 00000001\n04010000 00006000 00000001\n')
        self.assertEqual(self.prepare(text)[0], ['Mapped RO', 'Data', 'BSS'])
        self.main.write_bytes(b'NSO0' + bytes(60) + bytes.fromhex('2'*32) + bytes(16))
        self.assertEqual(self.prepare(text)[0], [])

    def test_reviewed_code_still_cannot_overlap_a_switch(self):
        text = ('[Other]\n04000000 00000008 D503201F\n'
                '[Unrelated label]\n08000000 00000010 00000000 00000000\n'
                '[Restore]\n04000000 00000014 00000000\n')
        self.txt.write_text(text)
        reviews = {}
        for row in cf.read_txt(self.txt)[:2]:
            access, = row['accesses']
            target = dict(access, kind='code', module='main', writable=True, alignment=access['width'],
                          structure='word', lifetime='module', failure='skip', pointer_path='direct')
            reviews[row['key']] = dict(self.program, id=row['id'], executor=True, changed_words_checked=True,
                source_sha256=row['source_sha256'], meta_sha256=row['meta_sha256'], targets=[target],
                bindings=[dict(module='main', build_id='2'*32)])
        group = ('bonus', 'Bonus', ((0x14, 0x51000400, (0xd503201f,)),))
        identity = ('1'*16, '2'*32, '2'*32)
        review = dict(id='bonus', executor=True, behavior='no decrement', source_sha256=digest(group))
        profile = dict(CHEAT_REVIEWS={'records': reviews}, CHEAT_SWITCHES={identity: [group]},
                       CHEAT_SWITCH_REVIEWS={identity: {'bonus': review}})
        labels, rejected = self.prepare(text, profile)
        self.assertEqual(labels, ['Other', 'Bonus'])
        for key in ('txt:1', 'txt:2'):
            self.assertIn('switch', rejected[key])

    def test_package_supersession_requires_reviewed_group_source_and_parser_ordinal(self):
        text = ('[Speed]\n04000000 00006000 00000001\n'
                '[Speed]\n04000000 00006004 00000002\n')
        self.txt.write_text(text)
        rows = cf.read_txt(self.txt)
        group = ('rate', 'Rate', ((0x14, 0x51000400, (0xd503201f,)),))
        identity = ('1'*16, '2'*32, '2'*32)
        claim = dict(source_sha256=rows[0]['source_sha256'], ordinal=1)
        review = dict(id='rate', executor=True, behavior='fixed rate', source_sha256=digest(group),
                      supersedes=[claim])
        profile = dict(CHEAT_SWITCHES={identity: [group]}, CHEAT_SWITCH_REVIEWS={identity: {'rate': review}})
        for platform in ('mac', 'ios'):
            draft, rejected = cf.prepare(dict(self.program, platform=platform), {'main': self.main}, profile, rows)
            self.assertEqual([f['id'] for f in draft['features']],
                             [rows[0]['id'], 'rate'] if platform == 'mac' else ['rate'])
            self.assertIn('superseded', next(r['reason'] for r in rejected if r['key'] == 'txt:1'))
            self.assertEqual([r['source_key'] for r in draft['_ir_rejected'] if 'superseded' in r['reason']], ['txt:1'])
        self.assertEqual(len(cf.resolve(self.program, rows, {})[0]['features']), 2)
        self.assertEqual(self.prepare(text + '\n', profile)[0], ['Speed', 'Speed', 'Rate'])
        review['source_sha256'] = '0'*64
        self.assertEqual(self.prepare(text, profile)[0], ['Speed', 'Speed'])
        review['source_sha256'] = digest(group)
        claim['ordinal'] = True
        with self.assertRaisesRegex(ValueError, 'supersession'):
            self.prepare(text, profile)

    def test_unsafe_master_blocks_data_before_closure(self):
        labels, rejected = self.prepare('{Base}\n04000000 00000004 00000001\n'
                                        '[Coins]\n04000000 00006000 00000001\n')
        self.assertEqual(labels, [])
        self.assertIn('dependency', rejected['txt:1'])
