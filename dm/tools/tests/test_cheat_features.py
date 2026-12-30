import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cheat_features import read_txt, resolve
from cheat_ir import classify_rows


IOS = dict(title_id='0100000000000000', main_build_id='ab' * 16, platform='ios')
MAC = dict(IOS, platform='mac')
MAIN = [{'module': 'main', 'build_id': IOS['main_build_id']}]
STORE = '04000000 00001000 00000064\n'
GOLD = '[Gold]\n' + STORE
TARGET = dict(operation='store_static', width=4, region='main', offset=4096,
              module='main', writable=True, kind='data', alignment=4,
              pointer_path='direct', structure='wallet.gold', lifetime='process',
              failure='unmapped write discarded')


def review(row, **changes):
    evidence = dict(id=row['id'], title_id=IOS['title_id'], main_build_id=IOS['main_build_id'],
                    bindings=MAIN, source_sha256=row['source_sha256'],
                    meta_sha256=row.get('meta_sha256'), executor=True, targets=[TARGET])
    return dict(evidence, **changes)


class Catalog(unittest.TestCase):
    def parse(self, text, meta=None):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'ABABABABABABABAB.txt'
            path.write_text(text)
            if meta:
                path.with_suffix('.meta.tsv').write_text(meta)
            return read_txt(path)

    def test_admission(self):
        rows = self.parse(GOLD + '[Code]\n' + STORE + '[Pointer]\n580F0000 00001200\n'
                          '640F0000 00000000 00000001\n[Needs master]\n' + STORE +
                          '[Power - on]\n' + STORE)
        rows[0]['id'] = 'gold'
        rows[3]['requires'] = ['absent-master']
        records = {r['key']: review(r) for r in rows if r['label'] != 'Pointer'}
        records['txt:1']['targets'] = [dict(TARGET, kind='code')]
        draft, rejected = resolve(IOS, rows, {'records': records})
        self.assertEqual(([f['id'] for f in draft['features']], len(rejected)), (['gold'], 4))
        self.assertTrue(all(r['reason'] and r['backend'] == 'data_vm' and
                            r['main_build_id'] == IOS['main_build_id'] for r in rejected))
        self.assertEqual(draft['version'], 1)
        feature = draft['features'][0]
        self.assertEqual(feature['source_sha256'], rows[0]['source_sha256'])
        self.assertEqual(feature['payload'], dict(resource='cheats/ABABABABABABABAB.txt',
                         records=['txt:0'], sha256=hashlib.sha256(GOLD.encode()).hexdigest()))

    def test_review_is_exact_and_exhaustive(self):
        row, = self.parse(GOLD)
        for change in [dict(title_id='0' * 16), dict(main_build_id='ab' * 8 + '00' * 8),
                       dict(bindings=[]), dict(source_sha256='0' * 64), dict(executor=False),
                       dict(meta_sha256='0' * 64), dict(targets=[]), dict(targets=[TARGET]*2)]:
            with self.subTest(change=change):
                self.assertFalse(resolve(IOS, [row], {'records': {'txt:0': review(row, **change)}})[0]['features'])
        for field in TARGET:
            target = TARGET.copy()
            del target[field]
            with self.subTest(field=field):
                self.assertFalse(resolve(IOS, [row], {'records': {'txt:0': review(row, targets=[target])}})[0]['features'])
        for change in [dict(width=8), dict(alignment=2), dict(region='heap'), dict(offset=0),
                       dict(writable=False), dict(operation='inject'), dict(pointer_path='unknown')]:
            records = {'txt:0': review(row, targets=[dict(TARGET, **change)])}
            self.assertFalse(resolve(IOS, [row], {'records': records})[0]['features'])

    def test_same_label_distinct_ids_and_conflicts(self):
        a, b = self.parse(GOLD + GOLD)
        draft, _ = resolve(MAC, [a, b], {})
        self.assertEqual([f['id'] for f in draft['features']], [a['id'], b['id']])
        self.assertNotEqual(a['id'], b['id'])
        self.assertEqual(len(resolve(MAC, [a, a], {})[0]['features']), 1)
        with self.assertRaises(ValueError):
            resolve(MAC, [a, dict(b, id=a['id'])], {})

    def test_alias_and_explicit_selection(self):
        row, = self.parse(GOLD)
        switch = dict(key='switch:wealth', id='wealth', label='More', category='Items',
                      backend='precompiled_switch', bindings=MAIN, source_sha256='a'*64,
                      title_id=IOS['title_id'], main_build_id=IOS['main_build_id'],
                      resource='dm/fixups.tsv')
        reviews = {'aliases': {row['id']: 'wealth'}, 'records': {
            'txt:0': review(row), 'switch:wealth': review(switch, targets=[], behavior='on adds; off unchanged')}}
        with self.assertRaises(ValueError):
            resolve(IOS, [row, switch], reviews)
        reviews['select'] = {'wealth': 'precompiled_switch'}
        draft, rejected = resolve(IOS, [row, switch], reviews)
        self.assertEqual([(f['id'], f['backend']) for f in draft['features']], [('wealth', 'precompiled_switch')])
        self.assertEqual(len(rejected), 1)
        # A precompiled iOS switch without an explicit trusted review status must fail closed.
        reviews['records']['switch:wealth'].pop('status', None)
        pending, _ = resolve(IOS, [switch], reviews)
        # resolve() is the legacy manifest path; production uses prepare() to attach IR status.
        self.assertEqual(len(pending['features']), 1)
        records, _ = classify_rows(IOS, [switch], reviews, platform='ios')
        self.assertEqual(records[0]['status'], 'ios-build-patch-pending-test')
        bad = dict(switch, bindings=[dict(module='main', build_id='0'*32)])
        self.assertFalse(resolve(IOS, [bad], reviews)[0]['features'])

    def test_dependencies_and_metadata(self):
        body = '80000001\n' + STORE + '20000000\n'
        rows = self.parse('{Setup}\n400F0000 00000000 00000001\n[Buy]\n' + body +
                          '[Reset]\n' + STORE, 'name\tkind\tpair\tsection\nBuy\tpatch-on\tReset\tItems\nReset\tpatch-off\tBuy\tItems\n')
        self.assertEqual(rows[1]['ordinal'], 1)
        self.assertEqual(rows[1]['raw'], '[Buy]\n' + body)
        self.assertEqual(rows[1]['metadata']['section'], 'Items')
        self.assertEqual(rows[2]['role'], 'restore')
        draft, _ = resolve(MAC, rows, {})
        self.assertEqual([f['payload']['records'] for f in draft['features']], [['txt:0','txt:1','txt:2']])
        for partial in [rows[1:], rows[:2], rows[::2]]:
            self.assertFalse(resolve(MAC, partial, {})[0]['features'])

    def test_shared_register_and_malformed_programs(self):
        rows = self.parse('[Setup]\n400F0000 00000000 00000001\n[Use]\n640F0000 00000000 00000002\n')
        self.assertIn('txt:0', rows[1]['requires'])
        self.assertFalse(resolve(MAC, rows[1:], {})[0]['features'])
        for bad in ['80000001\n' + STORE, 'FFFFFFFF\n', '04000000 00001000\n']:
            row, = self.parse('[Bad]\n' + bad)
            self.assertFalse(resolve(IOS, [row], {'records': {'txt:0': review(row)}})[0]['features'])

    def test_stable_review_id_and_immutable_body(self):
        row, = self.parse(GOLD, '# build ABABABABABABABAB v1\nname\tsection\nGold\tItems\n')
        records = {'txt:0': review(row, id='wallet')}
        draft, _ = resolve(IOS, [row], {'records': records})
        self.assertEqual(draft['features'][0]['id'], 'wallet')
        self.assertEqual(draft['features'][0]['category'], 'Items')
        self.assertFalse(resolve(IOS, [dict(row, raw=GOLD + STORE)], {'records': records})[0]['features'])

    def test_saved_register_producer_is_required(self):
        rows = self.parse('[Setup]\n400F0000 00000000 00000001\nC10F0F10\n'
                          '[Use]\nC10F0F00\n640F0000 00000000 00000002\n')
        self.assertIn('txt:0', rows[1]['requires'])
        self.assertEqual(len(resolve(MAC, rows, {})[0]['features']), 2)
        self.assertFalse(resolve(MAC, rows[1:], {})[0]['features'])

    def test_pointer_requires_reviewed_path(self):
        row, = self.parse('[Pointer]\n580F0000 00001000\n640F0000 00000000 00000001\n')
        load = dict(TARGET, operation='load', width=8, alignment=8)
        store = dict(TARGET, operation='store_pointer', region='heap', offset=0)
        records = {'txt:0': review(row, targets=[load, store])}
        self.assertFalse(resolve(IOS, [row], {'records': records})[0]['features'])
        store['pointer_path'] = ['main+0x1000 -> wallet', 'wallet+0x0 -> gold']
        self.assertEqual(len(resolve(IOS, [row], {'records': records})[0]['features']), 1)

    def test_mac_code_needs_changed_word_check(self):
        row, = self.parse(GOLD)
        records = {'txt:0': review(row, targets=[dict(TARGET, kind='code')])}
        self.assertFalse(resolve(MAC, [row], {'records': records})[0]['features'])
        records['txt:0']['changed_words_checked'] = True
        self.assertTrue(resolve(MAC, [row], {'records': records})[0]['features'])
        self.assertFalse(resolve(IOS, [row], {'records': records})[0]['features'])
