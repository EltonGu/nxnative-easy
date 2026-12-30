import unittest
from pathlib import Path

class FrontMacCheatUI(unittest.TestCase):
    def setUp(self):
        self.s = (Path(__file__).resolve().parents[1] / 'front_mac.m').read_text()

    def test_panel_does_not_expose_backend_report(self):
        self.assertNotIn('engine_str(dm_cheats_report())', self.s)
        self.assertIn('_details.stringValue = @""', self.s)
        self.assertIn('_header.toolTip = @""', self.s)

    def test_preview_and_user_note_remain(self):
        self.assertIn('dm_cheat_preview(_detailsFor, pv, sizeof pv)', self.s)
        self.assertIn('dm_cheat_note_at(_detailsFor)', self.s)

    def test_confirmed_reset_is_not_master_or_deselect_all(self):
        swift = (Path(__file__).resolve().parents[2] / 'mac/panel/MacSettingsPanelView.swift').read_text()
        for source in (self.s, swift):
            self.assertEqual(source.count('dm_cheats_reset_all()'), 1)
            self.assertIn('Reset All Cheats', source)
            self.assertIn('Restablecer todos los trucos', source)
            self.assertIn('DmCheatChoicesChanged', source)
            self.assertIn('dm_cheats_master_set(', source)
        self.assertIn('action:@selector(resetAllCheats:)', self.s)
        self.assertIn('if (response != NSAlertSecondButtonReturn) return;', self.s)
        self.assertIn('[self setPlainCheatsOn:NO]', self.s)
        self.assertIn('[self setPlainCheatsOn:YES]', self.s)
        self.assertIn('role: .destructive', swift)
        self.assertIn('role: .cancel', swift)
        self.assertIn('resetFailed = dm_cheats_reset_all() != 1', swift)

if __name__ == '__main__':
    unittest.main()
