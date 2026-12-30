"""Exercise the Foundation-only portion of the shared SwiftUI launcher source."""
from pathlib import Path
import shutil
import subprocess
import unittest


SOURCE = Path(__file__).resolve().parents[2] / 'ios/Sources/LauncherRow.swift'


@unittest.skipUnless(shutil.which('swift'), 'requires Swift')
class CheatCardTests(unittest.TestCase):
    def run_swift(self, assertions):
        model = SOURCE.read_text(encoding='utf-8').partition('import SwiftUI')[0]
        result = subprocess.run(['swift', '-'], input=model + '\n' + assertions,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_filter_identity(self):
        self.run_swift(r'''
let items = [
    CheatCardItem(id: 12, title: "Speed", section: nil, choices: ["Slow"], selected: 0, enabled: false),
    CheatCardItem(id: 7, title: "Speed", section: nil, choices: ["Fast", "Turbo"], selected: 1, enabled: true),
]
let matches = CheatCardModel.filtered(items, query: "  TURbo ", enabledOnly: false)
assert(matches.map(\.id) == [7])
assert(matches[0].selected == 1 && matches[0].choices == ["Fast", "Turbo"])
assert(CheatCardModel.filtered(items, query: "spe", enabledOnly: true).map(\.id) == [7])
assert(CheatCardModel.filtered(items, query: "slow", enabledOnly: true).isEmpty)
''')

    def test_empty_and_sections(self):
        self.run_swift(r'''
assert(CheatCardModel.filtered([], query: "", enabledOnly: false).isEmpty)
let items = ["Items", "Items", "Items", nil, " ", "Items"].enumerated().map { i, section in
    CheatCardItem(id: Int32(9 - i), title: "Test", section: section, choices: [], selected: 0, enabled: false)
}
assert(CheatCardModel.filtered(items, query: "absent", enabledOnly: false).isEmpty)
let all = CheatCardModel.filtered(items, query: " ", enabledOnly: false)
let rows = CheatCardModel.rows(all, columns: 2)
assert(rows.map { $0.items.map(\.id) } == [[9, 8], [7], [6, 5], [4]])
assert(rows.map(\.heading) == ["Items", nil, nil, "Items"])
assert(CheatCardModel.rows(all, columns: 1).map { $0.items.map(\.id) } == [[9], [8], [7], [6], [5], [4]])
assert(CheatCardModel.rows([], columns: 2).isEmpty)
''')

    def test_one_based_choices(self):
        self.run_swift('''
let item = CheatCardItem(id: 0, title: "Speed", section: nil, choices: ["Fast", "Turbo"], selected: 2, enabled: true)
assert(item.selectedLabel == "Turbo")
assert(item.choiceValue(at: 0) == 1)
assert(item.choiceValue(at: 1) == 2)
let unset = CheatCardItem(id: 7, title: "Speed", section: nil, choices: ["Fast", "Turbo"], selected: 0, enabled: false)
assert(unset.selectedLabel == nil)
''')

    def test_width(self):
        self.run_swift('''
assert(CheatCardModel.columns(width: 320, largeText: false) == 1)
assert(CheatCardModel.columns(width: 491.9, largeText: false) == 1)
assert(CheatCardModel.columns(width: 492, largeText: false) == 2)
assert(CheatCardModel.columns(width: 560, largeText: false) == 2)
assert(CheatCardModel.columns(width: 560, largeText: true) == 1)
''')
