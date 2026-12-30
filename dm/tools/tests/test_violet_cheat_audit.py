from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import unittest


REPORT = Path(__file__).resolve().parents[3] / 'docs' / 'reports' / 'cheats' / (
    '01008F6008C5E000-709bfd6611529864-v4.0.0.md'
)


SOURCE = Path('/Volumes/zt512/switch_workspace/宝可梦：紫 [版本4.0.0]/'
              '01008F6008C5E000/cheats/709BFD6611529864.txt')
DIGEST = 'aae82c084fafb38bf7e3b714db0a2043fa4bc19e11b39dff2ded53757f2635f6'
BID = '709bfd66115298640155fcc4979dba15'
COLUMNS = ('source_ordinal stable_id label original_source_line txt_index module operation '
           'mac_backend mac_status ios_backend ios_status evidence reason retained').split()


class VioletCheatAudit(unittest.TestCase):
    def setUp(self):
        self.text = REPORT.read_text(encoding='utf-8')
        self.table = [line[1:-1].split('|') for line in self.text.splitlines() if line.startswith('|')]
        self.rows = [dict(zip(self.table[0], cells)) for cells in self.table[2:]]

    def test_exact_txt_and_module(self):
        lines = self.text.splitlines()
        self.assertIn(f'- source: `{SOURCE}`', lines)
        self.assertIn(f'- source SHA256: `{DIGEST}`', lines)
        self.assertIn('- title ID: 01008F6008C5E000', lines)
        self.assertIn(f'- main build ID: {BID}', lines)
        self.assertIn(f'- module build ID: main {BID}', lines)
        self.assertIn(BID + '1c7cc79a000000000000000000000000', self.text)

    def test_schema_and_accounting(self):
        self.assertEqual(self.table[0], COLUMNS)
        self.assertIn('- total rows: 65', self.text.splitlines())
        self.assertEqual(len(self.rows), 65)
        indices = sorted(set(range(81)) - {1, 13, 14, 26, 27, 31, 32, 59, 60, 67, 68, 71, 72, 78, 79, 80})
        for i, row in enumerate(self.rows):
            self.assertEqual(len(self.table[i + 2]), len(COLUMNS))
            self.assertTrue(all(value.strip() for value in row.values()))
            self.assertEqual(int(row['source_ordinal']), i)
            self.assertEqual(row['stable_id'], f'violet-4.0.0-row-{i:02}')
            self.assertEqual(int(row['txt_index']), indices[i])
            self.assertEqual(row['module'], 'main')
            self.assertRegex(row['evidence'], r'^audit:L[0-9]+(?:–[0-9]+)?; main[+][0-9A-F]{8}$')
            self.assertLessEqual(set(row['operation'].split(',')),
                                 {'instruction_replace', 'branch', 'cave', 'data_write'})

    @unittest.skipUnless(SOURCE.is_file(), 'external Violet source not mounted')
    def test_raw_digest_and_header_mapping(self):
        self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), DIGEST)
        headers = [(i, line[1:-1]) for i, line in enumerate(SOURCE.read_text().splitlines(), 1)
                   if line.startswith('[')]
        self.assertEqual([(int(r['original_source_line']), r['label']) for r in self.rows],
                         [pair for pair in headers if not pair[1].startswith('--Section')])

    def test_only_pending_row_has_the_generated_descriptor(self):
        pending = [i for i, row in enumerate(self.rows)
                   if row['ios_status'] == 'ios-build-patch-pending-test']
        self.assertEqual(pending, [54])
        self.assertEqual(self.rows[54]['ios_backend'], 'ios_build_patch')
        raw = self.text.split('```json\n')[1].split('```')[0]
        self.assertEqual(sha256(raw.encode()).hexdigest(),
                         'f38a98ccdc4c34a779702ebcd4223cce8784386cd666d4ced5c69d767eb664d4')
        descriptor = json.loads(raw)
        self.assertEqual(descriptor['source_sha256'], DIGEST)
        self.assertEqual(descriptor['label'], self.rows[54]['label'])
        self.assertEqual(descriptor['module_build_id'], BID)
        self.assertEqual(descriptor['sites'], [[0x020F0334, 0x528000B5, [0x528000D5]]])
        self.assertEqual(descriptor['selector'], 0x047D8000)

    def test_status_totals_and_release_block(self):
        self.assertIn('Production packaging is blocked', self.text)
        self.assertTrue(all(row.get('retained') == 'no' for row in self.rows))
        for platform in ('mac', 'ios'):
            counts = Counter(row[platform + '_status'] for row in self.rows)
            allowed = {'unsupported-static', 'unsupported-platform', 'conflict'}
            if platform == 'mac':
                allowed.add('mac-runtime-pending-test')
            else:
                allowed.add('ios-build-patch-pending-test')
            self.assertLessEqual(set(counts), allowed)
            summary = ', '.join(f'{counts[k]} `{k}`' for k in sorted(counts))
            self.assertIn(f'- {platform} status counts: {summary}', self.text.splitlines())
        for i in (6, 30, 54):
            self.assertEqual(self.rows[i]['mac_status'], 'mac-runtime-pending-test')
        self.assertEqual(self.rows[64]['mac_status'], 'unsupported-static')
        self.assertEqual(self.rows[64]['operation'], 'data_write')
        self.assertEqual(self.rows[64]['ios_status'], 'unsupported-static')


if __name__ == '__main__':
    unittest.main()
