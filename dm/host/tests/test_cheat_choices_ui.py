import unittest
import shutil
import subprocess
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
SETTINGS = (DM / 'ios/Sources/SettingsPanel.swift').read_text()
MAC = (DM / 'mac/panel/MacSettingsPanelView.swift').read_text()
IOS = (DM / 'ios/Sources/GameMenu.swift').read_text()
APPKIT = (DM / 'host/front_mac.m').read_text()


class ChoiceUI(unittest.TestCase):
    def test_empty_cheat_page_fills_space_above_footer(self):
        for source, name in ((MAC, 'MacCheatsPanelContent'), (SETTINGS, 'CheatsPanelContent')):
            with self.subTest(panel=name):
                body = source.split('private struct ' + name, 1)[1].split('var body: some View {', 1)[1]
                populated, empty = body.split('Text("此游戏没有金手指")', 1)
                self.assertIn('if dm_cheats_found() != 0 {', populated)
                self.assertNotIn('items.isEmpty', populated.split('if dm_cheats_found()', 1)[0])
                self.assertRegex(empty, r'^\.foregroundStyle\(\.secondary\)\.padding\(20\)\s*'
                                 r'\.frame\(maxWidth: \.infinity, maxHeight: \.infinity, alignment: \.topLeading\)')
                if source == SETTINGS:
                    self.assertNotIn('ScrollView {', populated)
                    self.assertIn('heading()', populated)
                    self.assertLess(empty.index('footer()'), empty.index('ScrollView {'))

    def test_cards_preserve_actions(self):
        for source in (SETTINGS, MAC):
            with self.subTest(platform='ios' if source == SETTINGS else 'mac'):
                self.assertIn('CheatCardGrid(', source)
                self.assertIn('dm_cheat_toggle(', source)
                self.assertIn('dm_cheat_choice_set(', source)
                self.assertIn('dm_cheats_master_set(', source)
                self.assertIn('dm_cheats_reload()', source)
                self.assertIn('dm_cheats_reset_all()', source)
                self.assertIn('dm_cheat_section_at(id)', source)
                self.assertIn('dm_cheats_master()', source)
                self.assertIn('enabledCount', source)
                self.assertIn('cheatSearch', source)
                self.assertRegex(source, r'let _ = tick')
                self.assertIn('confirmReset = true', source)
                self.assertIn('snapshot.filter(\\.enabled).count', source)
        host = (DM / 'mac/panel/MacPanel.swift').read_text()
        self.assertIn('.modalPresentationStyle = .fullScreen', SETTINGS)
        self.assertIn('private var cheatPage: some View', SETTINGS)
        cheat_page = SETTINGS.split('private var cheatPage: some View', 1)[1].split('private var page:', 1)[0]
        self.assertIn('CheatsPanelContent(', cheat_page)
        self.assertIn('pageFooter', cheat_page)
        content = SETTINGS.split('private struct CheatsPanelContent<', 1)[1]
        self.assertEqual(content.count('ScrollView {'), 1)
        self.assertIn('pinnedViews: pinControls ? [.sectionHeaders, .sectionFooters] : []', content)
        self.assertIn('Section {', content)
        self.assertIn('toolbar(snapshot)', content)
        self.assertIn('footer()', content)
        self.assertNotIn('ScrollView {\n                            if narrow {', SETTINGS)
        self.assertIn('minHeight: 44', SETTINGS)
        self.assertIn('minHeight: 44', MAC)
        self.assertIn('.contentShape(Rectangle())', SETTINGS)
        self.assertIn('win.contentView = host', host)
        self.assertIn('SettingsGlassCard', MAC)
        self.assertIn('.background(CheatNativeBackdrop())', SETTINGS)
        self.assertIn('if cat == PANEL_CAT_CHEATS {', SETTINGS)
        self.assertIn('if cat == PANEL_CAT_CHEATS {', MAC)
        self.assertIn('accessibilityIdentifier("cheatMaster")', SETTINGS + MAC)
        self.assertIn('dm_cheats_master() == 0 ? "已暂停" : "运行中"', SETTINGS)
        self.assertIn('dm_cheats_master() == 0\n                            ? resetText("Paused"', MAC)
        self.assertIn(': resetText("Running"', MAC)
        self.assertIn('SettingsBackdrop().ignoresSafeArea()', SETTINGS)
        self.assertIn('DmCheatChoicesChanged', host)
        self.assertIn('44', (DM / 'ios/Sources/LauncherRow.swift').read_text())

    def test_cheat_glass_accessibility(self):
        for source in (SETTINGS, MAC):
            with self.subTest(platform='ios' if source == SETTINGS else 'mac'):
                shared = (DM / 'ios/Sources/LauncherRow.swift').read_text()
                self.assertIn('accessibilityLabel(item.title)', source if 'accessibilityLabel(item.title)' in source else shared)
                self.assertIn('accessibilityValue(label)', shared)
                self.assertIn('SettingsGlassCard', source)
                self.assertIn('accessibilityReduceTransparency', shared)
                self.assertIn('blur', shared)

    @unittest.skipUnless(shutil.which('swift'), 'requires Swift')
    def test_choice_snapshot_is_one_based_and_never_partially_labeled(self):
        for source in (IOS, MAC):
            with self.subTest(platform='ios' if source == IOS else 'mac'):
                self.assertTrue('struct CheatChoices {' in source)
                snapshot = source.split('struct CheatChoices {', 1)[1].split('\n}', 1)[0]
                subprocess.run(['swift', '-'], check=True, timeout=30, input='''
import Foundation
func dm_cheat_choice_count_at(_ row: Int32) -> Int32 { row }
func dm_cheat_choice_selected_at(_ row: Int32) -> Int32 { row == 4 ? 0 : row }
func dm_cheat_choice_label_at(_ row: Int32, _ value: Int32, _ out: UnsafeMutablePointer<CChar>, _ size: Int) -> Int32 {
    if row == 3 && value == 2 { return 0 }
    let bytes = "Value \\(value)".utf8CString
    precondition(bytes.count <= size)
    for i in bytes.indices { out[i] = bytes[i] }
    return 1
}
struct CheatChoices {''' + snapshot + '''
}
precondition(CheatChoices(0) == nil && CheatChoices(1) == nil)
precondition(CheatChoices(3) == nil && CheatChoices(4) == nil)
let choices = CheatChoices(25)!
precondition(choices.selected == 25 && choices.labels.count == 25)
precondition(choices.labels.first == "Value 1" && choices.labels.last == "Value 25")
''', text=True)

    def test_panels_keep_toggle_and_refresh_after_picker(self):
        for source in (SETTINGS, MAC):
            with self.subTest(platform='ios' if source == SETTINGS else 'mac'):
                self.assertTrue('dm_cheat_toggle(' in source and 'CheatChoices(' in source)
                self.assertIn('CheatCardGrid(', source)
                self.assertTrue('tick &+= 1' in source.split('dm_cheat_choice_set(', 1)[-1][:140])
        self.assertTrue('DmCheatChoicesChanged' in MAC)

    def test_ios_menu_keeps_toggle_and_checked_options(self):
        self.assertTrue('dm_cheat_toggle(' in IOS and 'dm_cheat_choice_set(' in IOS)
        self.assertTrue('choices.selected ? .on : .off' in IOS)

    def test_appkit_menu_and_classic_panel_keep_ask(self):
        self.assertTrue('dm_cheat_choice_label_at(' in APPKIT)
        self.assertTrue('DM_CHEAT_ASK' in APPKIT and 'dm_cheat_value_get(' in APPKIT)
        self.assertTrue('NSPopUpButton' in APPKIT and 'selectItemWithTag:' in APPKIT)
        self.assertTrue('dm_cheat_choice_set(' in APPKIT and 'DmCheatChoicesChanged' in APPKIT)
        self.assertTrue('item.state = value == selected' in APPKIT)
