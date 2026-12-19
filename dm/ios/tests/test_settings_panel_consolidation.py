"""The iOS gear opens the unified settings panel, which retains the old game menu actions."""
import unittest
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[1] / "Sources"


class SettingsPanelConsolidation(unittest.TestCase):
    def test_gear_presents_panel_instead_of_uimenu(self):
        source = (SOURCES / "DmGamepad.m").read_text()
        self.assertIn("dm_gamepad_present_settings()", source)
        self.assertNotIn("_menu.menu = CFBridgingRelease(dm_game_menu())", source)
        panel = (SOURCES / "SettingsPanel.swift").read_text()
        self.assertIn("dm_ios_present_settings_panel", panel)

    def test_panel_preserves_screenshot_controller_layout_and_live_settings(self):
        panel = (SOURCES / "SettingsPanel.swift").read_text()
        for action in ["front_screenshot_take()", "dm_pad_layout_set(Int32(value))", "dm_setting_live("]:
            self.assertIn(action, panel, action)
        self.assertIn('section == "Game"', panel)
        self.assertIn('section == "Controls"', panel)
        self.assertIn('setting.kind == "range"', panel)
        self.assertIn('dm_setting_live(setting.env, nil)', panel)
        self.assertIn("dm_gamepad_settings_panel_will_open()", panel)
        self.assertIn("dm_gamepad_settings_panel_did_close()", panel)
        self.assertIn("PrewarmUpload.setEnabled", panel)
        self.assertIn("dm_cheats_master_set", panel)
        self.assertIn("dm_cheat_toggle", panel)
        self.assertIn("dm_cheats_reload", panel)

    def test_footer_blends_into_panel_and_keeps_link_feedback_and_actions(self):
        panel = (SOURCES / "SettingsPanel.swift").read_text()
        footer = panel.split("// A compact footer stays on the page's surface", 1)[1].split("    private var heading", 1)[0]
        self.assertIn("DmCreditLine()", footer)
        self.assertIn("Button(action: onScreenshot)", footer)
        self.assertIn('Button("完成")', footer)
        self.assertNotIn(".background(Color(red: 0.11, green: 0.12, blue: 0.14))", footer)
        self.assertIn("Link(c.link, destination: c.url)", panel)
        self.assertIn(".tint(.blue)", panel)
        self.assertIn("isPressed", panel)
        self.assertIn("HStack(alignment: .center, spacing: 10)", footer)
        self.assertIn("ViewThatFits(in: .horizontal)", footer)
        self.assertIn("footerActions", footer)
        self.assertIn(".fixedSize(horizontal: true, vertical: false)", panel)
        self.assertIn("DmCreditLine().layoutPriority(1)", panel)

    def test_setting_rows_use_live_persistent_choice_callback(self):
        panel = (SOURCES / "SettingsPanel.swift").read_text()
        row = (SOURCES / "LauncherRow.swift").read_text()
        self.assertIn("m.choose(setting, value)", panel)
        self.assertIn("onChoose: ((Setting, String) -> Void)?", row)
        self.assertIn("set: { choose($0) }", row)


if __name__ == "__main__":
    unittest.main()
