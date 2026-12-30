import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cheat_features import read_txt
from cheat_ir import classify_rows, audit_summary


IOS = dict(title_id='0100000000000000', main_build_id='ab' * 16, platform='ios')
MAC = dict(IOS, platform='mac')
MAIN = [{'module': 'main', 'build_id': IOS['main_build_id']}]
STORE = '04000000 00001000 00000064\n'
TARGET = dict(operation='store_static', width=4, region='main', offset=4096,
              module='main', writable=True, kind='data', alignment=4,
              pointer_path='direct', structure='wallet.gold', lifetime='process',
              failure='unmapped write discarded')


def reviewed(row, **changes):
    value = dict(id=row['id'], title_id=IOS['title_id'], main_build_id=IOS['main_build_id'],
                 bindings=MAIN, source_sha256=row['source_sha256'],
                 meta_sha256=row.get('meta_sha256'), executor=True, targets=[TARGET])
    value.update(changes)
    return value


class CheatIR(unittest.TestCase):
    def parse(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ABABABABABABABAB.txt'
            path.write_text(text)
            return read_txt(path)

    def test_ios_data_is_runtime_ready_and_preserves_identity(self):
        row, = self.parse('[Gold]\n' + STORE)
        records, rejected = classify_rows(IOS, [row], {'records': {'txt:0': reviewed(row)}},
                                          platform='ios')
        self.assertEqual(rejected, [])
        self.assertEqual(records[0]['status'], 'ios-runtime-ready')
        self.assertEqual(records[0]['id'], row['id'])
        self.assertEqual(records[0]['ordinal'], 0)
        self.assertEqual(records[0]['source_sha256'], row['source_sha256'])
        self.assertEqual(records[0]['operations'][0]['operation'], 'data_write')

    def test_mac_code_is_classified_independently(self):
        row, = self.parse('[Patch]\n' + STORE)
        review = reviewed(row, targets=[dict(TARGET, kind='code')], changed_words_checked=True)
        records, rejected = classify_rows(MAC, [row], {'records': {'txt:0': review}}, platform='mac')
        self.assertEqual(rejected, [])
        self.assertEqual(records[0]['status'], 'mac-code-ready')
        self.assertEqual(records[0]['operations'][0]['operation'], 'instruction_replace')

    def test_malformed_rows_fail_closed_and_every_row_is_reported_once(self):
        rows = self.parse('[Good]\n' + STORE + '[Bad]\nFFFFFFFF\n')
        records, rejected = classify_rows(IOS, rows, {}, platform='ios')
        self.assertEqual(records, [])
        self.assertEqual([item['ordinal'] for item in rejected], [0, 1])
        self.assertTrue(all(item['status'] == 'unsupported-static' for item in rejected))
        self.assertEqual(len({item['ordinal'] for item in rejected}), len(rows))

    def test_unknown_operation_is_unsupported_and_summary_counts(self):
        row, = self.parse('[Odd]\n' + STORE)
        row['accesses'][0]['operation'] = 'mystery'
        records, rejected = classify_rows(IOS, [row], {}, platform='ios')
        self.assertEqual(records, [])
        self.assertEqual(rejected[0]['reason'], 'unknown operation')
        summary = audit_summary(records + rejected)
        self.assertEqual(summary['total'], 1)
        self.assertEqual(summary['by_status']['unsupported-static'], 1)
        self.assertEqual(summary['by_platform']['ios'], 1)
