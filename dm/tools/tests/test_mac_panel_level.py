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

    def test_chinese_menu_titles(self):
        translations = dict(re.findall(r'@"([^"\n]+)"\s*:\s*@"([^"\n]+)"', HOST))
        for title in ('Keep on Top', 'Pause When Unfocused', 'Mute Sound', 'Reassign Players'):
            with self.subTest(title=title):
                self.assertTrue(f'addItemWithTitle:L(@"{title}")' in HOST)
                self.assertRegex(translations.get(title, ''), '[一-鿿]')
