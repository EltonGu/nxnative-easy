"""GameMenu.swift grows a 金手指 submenu: one row per cheat (check state toggled by
its tap), a master switch, and Reload. A text guard on the source; the real proof is
a device build and a tap (recorded in the game note)."""
import unittest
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
        for sym in ["dm_cheats_master()", "dm_cheats_master_set(", "dm_cheats_reload()",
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
