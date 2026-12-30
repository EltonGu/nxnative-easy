from itertools import product
from pathlib import Path
import runpy
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from cheat_switch import catalog, digest
from cheat_stack_fields import stack_field_words

TITLE = '01008F6008C5E000'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = (TITLE, BID, BID)
RECIPE = TOOLS.parent / 'games' / TITLE / 'encounter.py'


class VioletEncounter(unittest.TestCase):
    def setUp(self):
        self.assertTrue(RECIPE.is_file(), 'missing encounter recipe')
        self.recipe = runpy.run_path(str(RECIPE))['encounter']
        self.group, self.review = self.recipe(IDENTITY)

    def test_exact_candidate(self):
        for index in range(3):
            wrong = list(IDENTITY)
            wrong[index] = '0' * len(wrong[index])
            with self.assertRaises(ValueError):
                self.recipe(tuple(wrong))
        self.assertEqual(self.group[0], 'encounter')
        self.assertEqual(self.review['id'], 'violet-400-encounter')
        self.assertEqual(self.review['status'], 'ios-build-patch-pending-test')
        self.assertEqual(self.review['source_sha256'], digest(self.group))
        profile = dict(CHEAT_SWITCHES={IDENTITY: [self.group]},
                       CHEAT_SWITCH_REVIEWS={IDENTITY: {'encounter': self.review}})
        for platform in ('mac', 'ios'):
            program = dict(title_id=TITLE, main_build_id=BID, platform=platform,
                           modules=[dict(module='main', build_id=BID)])
            (row,), reviews = catalog(program, profile)
            self.assertEqual(row['source_sha256'], reviews['records'][row['key']]['source_sha256'])

    def test_every_choice_and_scoped_resets(self):
        # Only the post-seed load, never the stale seed, PLT or RX padding.
        (site,) = self.group[2]
        address, stock, variants, snapshot, evidence = site
        self.assertEqual((address, stock, snapshot), (0xDEF3B0, 0x39402288, None))
        fields = evidence['stack_fields']
        self.assertEqual(fields['frame'], [0x30, 0x37])
        choices = self.group[3]['choices']
        self.assertEqual([c['value'] for c in choices], list(range(1, 25)))
        self.assertEqual(len({c['label'] for c in choices}), 24)
        self.assertEqual(self.group[3]['default_choice'], 1)
        expected = {}
        for mode, item, level in product(('full-keep', 'full-ditto', 'full-form0', 'limited'),
                                         ('keep', 'master', 'pecha'), ('keep', '100')):
            arm = []
            if mode == 'full-ditto':
                arm.append([48, 2, 132])
            if mode in ('full-ditto', 'full-form0'):
                arm.append([50, 2, 0])
            if item != 'keep':
                arm.append([52, 2, 1 if item == 'master' else 2550])
            if level == '100':
                arm.append([54, 1, 100])
            expected[f'{mode}-{item}-{level}'] = arm
        self.assertEqual([c['id'] for c in choices], list(expected))
        self.assertEqual(fields['arms'], list(expected.values()))
        self.assertEqual(variants, [list(stack_field_words(stock, (48, 55), arm))
                                    for arm in expected.values()])
        self.assertEqual([i for i, words in enumerate(variants, 1) if words == [stock]], [1, 19])
