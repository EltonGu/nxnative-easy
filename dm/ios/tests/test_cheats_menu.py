"""GameMenu.swift grows a 金手指 submenu: one row per cheat (check state toggled by
its tap), a master switch, and Reload. A text guard on the source; the real proof is
a device build and a tap (recorded in the game note)."""
import unittest
import shutil
import subprocess
from pathlib import Path

SW = Path(__file__).resolve().parents[1] / "Sources" / "GameMenu.swift"


class CheatsMenu(unittest.TestCase):
    def setUp(self):
        self.s = SW.read_text()

    def test_menu_builds_cheats_submenu(self):
        self.assertIn("dm_cheats_found()", self.s)
        self.assertIn("dm_cheat_toggle(", self.s)
        self.assertIn("dm_cheat_on_at(", self.s)
        self.assertTrue("cheatRows" in self.s or "dm_cheats_ncheats()" in self.s)
        # the submenu is titled 金手指
        self.assertIn("金手指", self.s)
        # master, reload, and the disabled-row path are wired
        for sym in ["dm_cheats_master()", "dm_cheats_master_set(", "dm_cheats_reload()", "dm_cheats_reset_all()",
                    "dm_cheat_kind_at(", "dm_cheat_why_at("]:
            self.assertIn(sym, self.s, sym)

    def test_new_text_cases_are_appended(self):
        s = self.s
        # existing five cases stay first, in order (stable positions for older front ends)
        first = s[s.index("case moreSettings"):]
        first_line = first.splitlines()[0]
        for name in ["moreSettings", "controllerLayout", "tap", "fixedSetting", "screenshot"]:
            self.assertIn(name, first_line)
        # the new cases come after screenshot on the same case line
        after = first_line[first_line.index("screenshot"):]
        for name in ["cheats", "cheatsOn", "cheatsReload"]:
            self.assertIn(name, after, name)

    def test_quit_text_keeps_legacy_index(self):
        cases = self.s.split('case moreSettings,', 1)[1].split('\n', 1)[0]
        self.assertEqual([x.strip() for x in ('moreSettings,' + cases).split(',')],
                         ['moreSettings', 'controllerLayout', 'tap', 'fixedSetting', 'screenshot',
                          'cheats', 'cheatsOn', 'cheatsReload', 'quitGame', 'cheatsReset'])

    @unittest.skipUnless(shutil.which('swift'), 'requires Swift')
    def test_legacy_text_provider_and_reset_fallback(self):
        enum = self.s.split('enum GameMenuText:', 1)[1].split('\n@_cdecl', 1)[0]
        enum = enum.replace('var text: String { Self.line(self, in: getenv("DM_GAME_MENU_TEXT").flatMap { String(validatingCString: $0) }) }', '')
        subprocess.run(['swift', '-'], check=True, text=True, input='import Foundation\nenum GameMenuText:' + enum + '''
let legacy = (0..<9).map { "old-\\($0)" }.joined(separator: "\\n")
precondition(GameMenuText.quitGame.rawValue == 8)
precondition(GameMenuText.line(.quitGame, in: legacy) == "old-8")
precondition(GameMenuText.line(.cheatsReset, in: legacy) == "全部恢复默认")
precondition(GameMenuText.line(.cheatsReset, in: legacy + "\\ncustom-reset") == "custom-reset")
precondition(GameMenuText.line(.quitGame, in: nil) == "退出游戏")
''')

    def test_original_panel_shell_surrounds_cheats(self):
        panel = (SW.parent / 'SettingsPanel.swift').read_text()
        shell = panel.split('private var rail:', 1)[0]
        self.assertIn('SettingsBackdrop().ignoresSafeArea()', shell)
        self.assertIn('.background(SettingsGlassCard(radius: 18))', shell)
        self.assertNotIn('CheatNativeBackdrop', shell)
        self.assertNotIn('shortCheats', shell)
        self.assertIn('rail.frame(width: 168)', shell)
        self.assertIn('topBar\n', shell)
        self.assertIn('.padding(.vertical, narrow ? 16 : 22).padding(.horizontal, narrow ? 16 : 28)', shell)
        self.assertIn('h.modalPresentationStyle = .fullScreen', panel)
        self.assertNotIn('h.view.isOpaque = false', panel)
        self.assertIn('.background(CheatNativeBackdrop())', panel)
        self.assertIn('pinnedViews: pinControls ? [.sectionHeaders, .sectionFooters] : []', panel)
        for callback in ['onClose()', 'front_ios_quit()', 'front_screenshot_take()', 'dm_gamepad_open_editor()']:
            self.assertIn(callback, panel)

    def test_compact_panel_cheat_actions_keep_semantics(self):
        panel = (SW.parent / 'SettingsPanel.swift').read_text()
        self.assertIn('Label(dm_cheats_master() == 0 ? "启用" : "暂停"', panel)
        self.assertIn('Text("重置").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())', panel)
        self.assertIn('Text("刷新").frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())', panel)
        self.assertIn('.alert("恢复金手指默认值"', panel)
        self.assertIn('dm_cheats_master_set(dm_cheats_master() == 0 ? 1 : 0)', panel)
        self.assertIn('dm_cheats_reload()', panel)
        self.assertIn('resetCheats()', panel)
        self.assertIn('.accessibilityValue(dm_cheats_master() == 0 ? "已暂停" : "运行中")', panel)

    def test_chinese_texts_present(self):
        for t in ["金手指", "全部金手指", "重载"]:
            self.assertIn(t, self.s)

    def test_submenu_only_when_cheats_found(self):
        # the guard wraps the 金手指 submenu; dropping it would show an empty menu (review finding #4)
        s = self.s
        self.assertIn("if dm_cheats_found() != 0", s)
        guard = s.index("if dm_cheats_found() != 0")
        append = s.index("items.append(UIMenu(title: GameMenuText.cheats.text", guard)
        self.assertLess(guard, append)


if __name__ == "__main__":
    unittest.main()
