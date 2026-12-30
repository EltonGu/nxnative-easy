import re
from pathlib import Path
import unittest


REPORT = Path(__file__).resolve().parents[3] / 'docs' / 'reports' / 'cheats' / (
    '01008F6008C5E000-709bfd6611529864-v4.0.0.md'
)


class VioletCheatAudit(unittest.TestCase):
    def test_report_accounts_for_65_substantive_toml_rows_once(self):
        text = REPORT.read_text(encoding='utf-8')
        rows = []
        in_rows = False
        for line in text.splitlines():
            if line.startswith('|source_ordinal|'):
                in_rows = True
                continue
            if in_rows and line.startswith('|---'):
                continue
            if in_rows and not line.startswith('|'):
                break
            if in_rows:
                cells = [part.strip() for part in line.strip('|').split('|')]
                if len(cells) >= 8 and cells[0].isdigit():
                    rows.append(cells)
        self.assertEqual(len(rows), 65)
        ordinals = [int(row[0]) for row in rows]
        ids = [row[1] for row in rows]
        self.assertEqual(len(set(ordinals)), 65)
        self.assertEqual(len(set(ids)), 65)
        self.assertEqual(ordinals, list(range(65)))
        self.assertIn('source.cheats.toml: 81 entries = 16 section placeholders + 65 substantive rows', text)

    def test_report_totals_match_rows_and_identity(self):
        text = REPORT.read_text(encoding='utf-8')
        match = re.search(r'^- total rows: (\d+)$', text, re.MULTILINE)
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), 65)
        self.assertIn('title ID: 01008F6008C5E000', text)
        self.assertIn('main build ID: 709bfd66115298640155fcc4979dba15', text)
        self.assertIn('Parser discrepancy:', text)


if __name__ == '__main__':
    unittest.main()
