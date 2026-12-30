"""Reviewed Simplified Chinese display labels for Violet 4.0.0 only."""
from pathlib import Path
import runpy
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import cheat_switch

TITLE = '01008F6008C5E000'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = TITLE, BID, BID
PROFILE = TOOLS.parent / 'games' / TITLE / 'patches.py'
EXPECTED_IDS = {
    'candy-exp', 'nature', 'six-ivs', 'destiny-knot', 'improved-camera',
    'disable-exp-share', 'fast-capture', 'egg-rolls', 'encounter-shiny',
    'ignore-evolution', 'iv-judge', 'encounter', 'ability', 'battle-damage',
    'battle-pp', 'items', 'timing',
}


class VioletLocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = runpy.run_path(str(PROFILE))
        cls.groups = {g[0]: g for g in cls.profile['CHEAT_SWITCHES'][IDENTITY]}

    def test_all_reviewed_groups_and_choices_have_simplified_chinese_labels(self):
        self.assertEqual(set(self.groups), EXPECTED_IDS)
        for key, group in self.groups.items():
            with self.subTest(key=key):
                self.assertRegex(group[1], r'[\u4e00-\u9fff]')
                if len(group) == 4:
                    choices = group[3]['choices']
                    self.assertTrue(choices)
                    self.assertTrue(all(repr(c['label']).isascii() is False for c in choices))
                    self.assertTrue(all(any('\u4e00' <= ch <= '\u9fff' for ch in c['label'])
                                        for c in choices))

    def test_stable_ids_values_and_review_digests_are_preserved(self):
        reviews = self.profile['CHEAT_SWITCH_REVIEWS'][IDENTITY]
        for key, group in self.groups.items():
            with self.subTest(key=key):
                self.assertEqual(reviews[key]['id'], f'violet-400-{key}' if key != 'destiny-knot'
                                 else 'violet-400-row-54')
                self.assertEqual(reviews[key]['source_sha256'], cheat_switch.digest(group))
                if len(group) == 4:
                    self.assertEqual([c['value'] for c in group[3]['choices']],
                                     list(range(1, len(group[3]['choices']) + 1)))

    def test_exact_identity_and_sites_are_unchanged(self):
        self.assertEqual(set(self.profile['CHEAT_SWITCHES']), {IDENTITY})
        self.assertEqual(self.profile['_violet_400'], IDENTITY)
        self.assertEqual(self.groups['destiny-knot'][2][0][:2], (0x020F0334, 0x528000B5))
        self.assertEqual(self.groups['improved-camera'][2][0][:2], (0x00D058DC, 0x52A86697))


if __name__ == '__main__':
    unittest.main()
