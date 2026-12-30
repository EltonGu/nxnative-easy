import importlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TITLE = '01008F6008C5E000'
MAIN = '709bfd66115298640155fcc4979dba15'
MODULE = 'c1c80268f07394ea0eca8bd0b1e3f0d4'
LABEL = 'Nature — 性格'
CHOICES = [dict(value=1, id='hardy', label='Hardy'), dict(value=2, id='brave', label='勇敢')]
# From shasum over the independently written UTF-8 TSV, with the final LF.
GOLDEN = '2d1da4f6821ff54563d742fce83460af046f58a314a23500c74e4d7573a89a9e'


class CheatChoiceTests(unittest.TestCase):
    def setUp(self):
        try:
            self.codec = importlib.import_module('cheat_choice')
        except ModuleNotFoundError as e:
            if e.name != 'cheat_choice':
                raise
            self.fail('Python cheat choice codec not implemented')

    def test_digest_matches_utf8_tsv_golden_vector(self):
        self.assertEqual(self.codec.metadata_digest('nature', LABEL, 2, CHOICES), GOLDEN)
        self.assertNotEqual(self.codec.metadata_digest('nature', LABEL, 1, CHOICES), GOLDEN)

    def test_descriptor_matches_exact_line(self):
        expected = (
            '# CHEAT_SWITCH_V2\t0x47d8000\t01008F6008C5E000\t709bfd66115298640155fcc4979dba15\t'
            'c1c80268f07394ea0eca8bd0b1e3f0d4\tnature\t'
            '2d1da4f6821ff54563d742fce83460af046f58a314a23500c74e4d7573a89a9e\n'
        )
        self.assertEqual(self.codec.descriptor(0x47d8000, TITLE, MAIN, MODULE, 'nature', LABEL, 2, CHOICES), expected)

    def test_accepts_maximum_count_and_utf8_label_size(self):
        choices = [dict(value=i, id=f'choice-{i}', label='材' * 32) for i in range(1, 256)]
        line = self.codec.descriptor(2**64 - 1, TITLE, MAIN, MODULE, 'a' * 32, 'é' * 48, 255, choices)
        self.assertTrue(line.startswith('# CHEAT_SWITCH_V2\t0xffffffffffffffff\t'))
        self.assertLess(len(line.encode('utf-8')), 256)
        self.assertTrue(self.codec.descriptor(0, TITLE, MAIN, MODULE, 'x', 'X', 1, choices[:1]).startswith('# CHEAT_SWITCH_V2\t0x0\t'))

    def test_rejects_bad_keys_or_labels(self):
        for key in ('', 'Nature', 'nature.1', 'nature\n', 'x' * 33, '性格', None):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.codec.metadata_digest(key, LABEL, 1, CHOICES)
        for label in ('', ' X', 'X ', 'X\tY', 'X\nY', '\x00', '\u202e', '\ud800', 'é' * 49, 1):
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.codec.metadata_digest('nature', label, 1, CHOICES)
            with self.subTest(choice_label=label), self.assertRaises(ValueError):
                self.codec.metadata_digest('nature', LABEL, 1, [dict(CHOICES[0], label=label)])

    def test_rejects_bad_default_even_if_an_integer_comparison_would_match(self):
        for default in (False, True, 0, -1, 3, 1.0, '1', None):
            with self.subTest(default=default), self.assertRaises(ValueError):
                self.codec.metadata_digest('nature', LABEL, default, CHOICES)

    def test_rejects_noncanonical_choice_tables(self):
        cases = (None, (), tuple(CHOICES), [], CHOICES * 128, [{}], [1], CHOICES[::-1],
                 [dict(CHOICES[0], value=True)], [dict(CHOICES[0], value=1.0)],
                 [dict(CHOICES[0], value=0)], [dict(CHOICES[0], value=2)],
                 [CHOICES[0], dict(CHOICES[1], value=1)], [CHOICES[0], dict(CHOICES[1], value=3)],
                 [CHOICES[0], dict(CHOICES[1], id='hardy')], [dict(CHOICES[0], unknown=1)],
                 [dict(CHOICES[0], id='Hardy')], [dict(CHOICES[0], id='')], [dict(CHOICES[0], id='x' * 33)])
        for i, choices in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                self.codec.metadata_digest('nature', LABEL, 1, choices)

    def test_rejects_bad_descriptor_identity(self):
        valid = [0x47d8000, TITLE, MAIN, MODULE, 'nature', LABEL, 2, CHOICES]
        for index, replacements in enumerate((
                (True, -1, 2**64, 1.0, '1'), (TITLE.lower(), TITLE[:-1], TITLE + '\n', None),
                (MAIN.upper(), MAIN[:16], MAIN + '\t', None), (MODULE.upper(), MODULE[:16], MODULE + '\n', None))):
            for replacement in replacements:
                args = valid.copy()
                args[index] = replacement
                with self.subTest(index=index, replacement=replacement), self.assertRaises(ValueError):
                    self.codec.descriptor(*args)


if __name__ == '__main__':
    unittest.main()
