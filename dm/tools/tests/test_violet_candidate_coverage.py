"""The static source audit must not be confused with packaged runtime records."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'docs/reports/cheats/01008F6008C5E000-709bfd6611529864-v4.0.0.md'
NOTE = ROOT / 'dm/games/01008F6008C5E000/README.md'


class CandidateCoverageDocumentation(unittest.TestCase):
    def test_historical_pilot_distinguishes_static_rows_from_runtime_records(self):
        report = REPORT.read_text(encoding='utf-8')
        self.assertIn('- total rows: 65', report)
        pilot = ' '.join(report.split('## Historical single-word pilot\n', 1)[1]
                         .split('## Audited rows\n', 1)[0].split())
        self.assertIn('txt=0 switches=1', pilot)
        self.assertIn('candidate runtime audit has four records', pilot)
        self.assertIn('not all 65 static source rows', pilot)
        self.assertIn('No device installation, matching-build behavior test or disabled-restoration test was performed', pilot)
        self.assertIn('Zero features are retained for production', pilot)

    def test_current_candidate_does_not_inherit_interim_ipa_certification(self):
        note = ' '.join(NOTE.read_text(encoding='utf-8').split())
        report = REPORT.read_text(encoding='utf-8')
        current = ' '.join(report.split('## Current candidate\n', 1)[1]
                           .split('## Historical single-word pilot\n', 1)[0].split())

        for doc in (note, current):
            self.assertIn('**64 gameplay source rows**', doc)
            self.assertIn('55 patch sites', doc)
            self.assertRegex(doc, r'interim unsigned 16-group IPA passed strict package check')
            self.assertNotIn('candidate runtime audit has four records', doc)
            self.assertNotIn('no IPA has been built.', doc)

        self.assertIn('is not evidence for a final 17-group package, delivery, or Mac/iPhone gameplay', note)
        self.assertIn('17 switch groups', note)
        self.assertIn('17 pending', current)
        self.assertIn('user confirmed that all cheats passed on Mac and iOS', note)
        self.assertIn('not an independent test run', note)
        self.assertIn('does not establish the contents of a final 17-group package', current)
        self.assertIn('not delivery, Mac/iPhone gameplay results, or production approval', current)


if __name__ == '__main__':
    unittest.main()
