"""Contracts between the Mac game window, its menus and both panel front ends."""
import re
import unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
HOST = (DM / 'host/front_mac.m').read_text()
SWIFT = (DM / 'mac/panel/MacPanel.swift').read_text()


class MacPanelLevelTests(unittest.TestCase):
    def test_both_open_paths_use_the_classic_panel_level(self):
        for action in ('toggle', 'show'):
            body = HOST.split(f'static void mac_panel_{action}_all(void) {{')[1].split('\n}')[0]
            self.assertIn('dm_mac_panel_toggle(mac_panel_level())', body)
        self.assertTrue('_panel.level = mac_panel_level();' in HOST)
        self.assertTrue('g_win.level >= NSFloatingWindowLevel ? g_win.level + 1 : NSFloatingWindowLevel' in HOST)
        before_show = SWIFT.split('buildWindowIfNeeded(m)')[1].split('makeKeyAndOrderFront')[0]
        self.assertIn('syncLevel(level)', before_show)
        self.assertTrue('.fullScreenAuxiliary' in SWIFT)

    def test_top_toggle_and_fullscreen_exit_resync_both_panels(self):
        for event in ('v.syncKeepOnTop =', 'NSWindowDidExitFullScreenNotification object:win'):
            callback = HOST.split(event, 1)[1].split('}', 1)[0]
            self.assertRegex(callback, r'win\.level = [^;]+;\s*mac_panel_sync_level\(\);')
        sync = HOST.split('static void mac_panel_sync_level(void) {')[1].split('\n}')[0]
        self.assertIn('[g_cheats_panel syncWindowLevel]', sync)
        self.assertIn('dm_mac_panel_sync_level(mac_panel_level())', sync)
        self.assertTrue('@_cdecl("dm_mac_panel_sync_level")' in SWIFT)
        self.assertTrue('window?.level = NSWindow.Level(rawValue: level)' in SWIFT)

    def test_zero_shortcut_is_local_to_the_settings_panel(self):
        self.assertIn('class SettingsWindow: NSPanel', SWIFT)
        self.assertIn('let win = SettingsWindow(', SWIFT)
        handler = SWIFT.split('override func sendEvent(_ event: NSEvent)', 1)[1].split('super.sendEvent(event)', 1)[0]
        for guard in ('event.type == .keyDown', 'event.keyCode == 29',
                      'intersection(.deviceIndependentFlagsMask).isEmpty',
                      'attachedSheet == nil', '!(firstResponder is NSText)', '!event.isARepeat'):
            self.assertIn(guard, handler)
        self.assertIn('win.onHide = { [weak self] in self?.hide() }', SWIFT)

    def test_cheats_use_the_same_native_shell_as_other_categories(self):
        view = (DM / 'mac/panel/MacSettingsPanelView.swift').read_text()
        self.assertIn('win.contentView = host', SWIFT)
        self.assertNotIn('win.titleVisibility = .hidden', SWIFT)
        self.assertNotIn('win.titlebarAppearsTransparent = true', SWIFT)
        self.assertIn('rail.frame(width: 168)', view)
        self.assertIn('.frame(minWidth: 760, minHeight: 520)', view)
        self.assertIn('.background(SettingsBackdrop())', view)

    def test_compact_cheat_actions_keep_state_and_descriptive_confirmation(self):
        view = (DM / 'mac/panel/MacSettingsPanelView.swift').read_text()
        cheats = view.split('private struct MacCheatsPanelContent: View')[1]
        toolbar, dialog = cheats.split('.alert(', 1)
        self.assertIn('dm_cheats_master() == 0 ? "启用" : "暂停"', toolbar)
        self.assertIn('"已暂停"', toolbar)
        self.assertIn('"运行中"', toolbar)
        self.assertIn('resetText("Reset All Cheats…", "Restablecer todos los trucos…", "重置")', toolbar)
        self.assertIn('Text("刷新")', toolbar)
        self.assertIn('"重置全部金手指？"', dialog)
        self.assertNotIn('.disabled(', toolbar)

    def test_compact_cheat_actions_do_not_use_touch_sized_button_labels(self):
        view = (DM / 'mac/panel/MacSettingsPanelView.swift').read_text()
        for callback in ('dm_cheats_master_set(', 'confirmReset = true', 'dm_cheats_reload()'):
            with self.subTest(callback=callback):
                label = view.split(callback, 1)[1].split('label: {', 1)[1].split('}', 1)[0]
                self.assertIn('minHeight: 20', label)

    def test_chinese_menu_titles(self):
        translations = dict(re.findall(r'@"([^"\n]+)"\s*:\s*@"([^"\n]+)"', HOST))
        for title in ('Keep on Top', 'Pause When Unfocused', 'Mute Sound', 'Reassign Players'):
            with self.subTest(title=title):
                self.assertTrue(f'addItemWithTitle:L(@"{title}")' in HOST)
                self.assertRegex(translations.get(title, ''), '[一-鿿]')
