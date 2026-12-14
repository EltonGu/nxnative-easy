"""Guard the presentation boundaries of the four built-game settings views."""
from pathlib import Path
import unittest

DM = Path(__file__).resolve().parents[2]


class SettingsGlass(unittest.TestCase):
    def test_cover_is_launch_only(self):
        for path, icon in [('mac/Launcher.swift', 'NSApp.applicationIconImage'),
                           ('ios/Sources/Launcher.swift', 'appIcon()')]:
            with self.subTest(path=path):
                source = (DM / path).read_text()
                self.assertIn(f'SettingsBackdrop(cover: {icon}.map', source)
                self.assertNotRegex(source, r'Link\([^\n]*\)\.(tint|foregroundStyle|buttonStyle)')
                self.assertNotRegex(source, r'(?m)^\s*\.tint\(')
                self.assertIn('.scrollContentBackground(.hidden)', source)
                self.assertIn('CloudSavePanel(model: cloud)', source)
                self.assertEqual(source.count('Link('), 2)
        for path in ['mac/panel/MacSettingsPanelView.swift', 'ios/Sources/SettingsPanel.swift']:
            with self.subTest(path=path):
                source = (DM / path).read_text()
                self.assertTrue('SettingsBackdrop()' in source and 'SettingsGlassCard(' in source)
                self.assertNotIn('SettingsBackdrop(cover:', source)
                self.assertIn('DmCreditLine()', source)
                self.assertEqual(source.count('.accessibilityAddTraits(cat == c ? .isSelected : [])'),
                                 2 if path.startswith('ios') else 1)
                self.assertIn('CheatsPanelContent()', source)

    def test_decorations_are_passive_and_support_opaque_surfaces(self):
        shared = (DM / 'ios/Sources/LauncherRow.swift').read_text()
        self.assertGreaterEqual(shared.count('accessibilityReduceTransparency'), 2)
        self.assertGreaterEqual(shared.count('.allowsHitTesting(false)'), 2)
        self.assertIn('if !reduceTransparency, let cover', shared)
