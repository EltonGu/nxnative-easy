"""Check Violet's exact-build candidate profile against independent source evidence."""
from hashlib import sha256
from pathlib import Path
import runpy
import struct
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import cheat_switch
import nso

TITLE = '01008F6008C5E000'
BID = '709bfd66115298640155fcc4979dba15'
IDENTITY = TITLE, BID, BID
PROFILE = TOOLS.parent / 'games' / TITLE / 'patches.py'
ROOT = Path('/Volumes/zt512/switch_workspace/\u5b9d\u53ef\u68a6\uff1a\u7d2b [\u7248\u672c4.0.0]')
SOURCE = ROOT / TITLE / 'cheats' / '709BFD6611529864.txt'
MAIN = ROOT / f'{TITLE}-work' / 'extract/v786432/ExeFS/main'
ORDINALS = {
    'candy-exp': range(7, 12), 'nature': range(28, 53), 'six-ivs': (27,),
    'destiny-knot': (55,), 'improved-camera': (64,),
    'disable-exp-share': (6,), 'fast-capture': (12,), 'egg-rolls': (56, 57, 58),
    'encounter-shiny': (22, 23), 'ignore-evolution': (53, 54), 'iv-judge': (61,),
}
# Rebased recipes have their own semantic tests; their original words
# still belong in the shared exact-build and collision checks.
REBASED_GROUPS = {
    'battle-damage': (2, 5), 'battle-pp': (3, 4), 'encounter': range(13, 22),
    'ability': (24, 25, 26), 'items': (59, 60), 'timing': (62, 63, 65),
}
ORIGINALS = {
    0x0092DD28: 0xF862D902, 0x00B83D2C: 0xF8697908, 0x00D9643C: 0xF8747908,
    0x027B49C4: 0xF8747908, 0x02B7A874: 0x11000681, 0x02B7B310: 0xF862D902,
    0x02B7B33C: 0xF862D902,
    0x00042D0C: 0xCB080148, 0x02D3C908: 0x3950C900, 0x02D3D7B0: 0x6B21211F,
    0x00DEF3B0: 0x39402288, 0x00DEF5F0: 0x3940FBE8, 0x00DEF5FC: 0xB5004034,
    0x00DEF618: 0x3900FBE0, 0x00DEFB5C: 0xB50029F4,
    0x00BF416C: 0x94000515, 0x01CF49DC: 0x9410128D, 0x020F75F8: 0x94000752,
    0x01CD5980: 0x9400627E,
    0x00DEF2D0: 0xAA0803F3, 0x00DEF3EC: 0x54000141, 0x00DEF424: 0x54005180,
    0x00DEF430: 0x540036A1, 0x00DEF438: 0x340002C8, 0x00DEF448: 0x2A1F03F5,
    0x00DEF480: 0x3940FFE8, 0x00DEF484: 0x110006B5, 0x00DEF488: 0x6B0802BF,
    0x00DEFB0C: 0x54000B61, 0x00DEFC84: 0x54FFC061, 0x00DEFCB8: 0x2A1F03F7,
    0x00DEFCF4: 0x3940FFE8, 0x00DEFCF8: 0x110006F7, 0x00DEFCFC: 0x6B0802FF,
    0x01781BAC: 0xEB0802FF, 0x01781BB0: 0x54FFE741,
    0x0197E3EC: 0x3940A6A8, 0x0197E428: 0x12000008, 0x0197E434: 0x5400040A,
    0x0197E4BC: 0x39400668, 0x0197E4C4: 0x52800068,
    0x020F0708: 0x528000C8, 0x020F0714: 0x11000909, 0x020F071C: 0x340001D6,
    0x020F2688: 0x0B1402D4,
    0x00DEF85C: 0x794077E1, 0x00DEF868: 0x79407BE1,
    0x00DEF8C8: 0x394103E1, 0x00DEF8D4: 0x39410BE1, 0x00DEF8E0: 0x394113E1,
    0x00DEF8EC: 0x39411BE1, 0x00DEF8F8: 0x394123E1, 0x00DEF904: 0x39412BE1,
    0x020F0334: 0x528000B5, 0x00D058DC: 0x52A86697,
}


def groups(profile):
    return {group[0]: group for group in profile.get('CHEAT_SWITCHES', {}).get(IDENTITY, ())}


def source_rows(text):
    rows = []
    for line in text.splitlines():
        if line.startswith('['):
            if line.startswith('[--Section'):
                current = None
            else:
                current = []
                rows.append(current)
        elif line.strip() and current is not None:
            current.append(tuple(int(word, 16) for word in line.split()))
    return rows


class VioletVariantProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = runpy.run_path(str(PROFILE))
        cls.groups = groups(cls.profile)

    def test_exact_identity_and_nonoverlapping_original_sites(self):
        self.assertEqual(set(self.profile.get('CHEAT_SWITCHES', {})), {IDENTITY})
        self.assertEqual(set(self.groups), ORDINALS.keys() | REBASED_GROUPS.keys())
        actual = [(s[0], s[1]) for g in self.groups.values() for s in g[2]]
        self.assertEqual(len(actual), len(ORIGINALS))
        self.assertEqual(dict(actual), ORIGINALS)

    def test_option_sequences_and_guest_stack_snapshots(self):
        self.assertEqual(set(self.groups), ORDINALS.keys() | REBASED_GROUPS.keys())
        self.assertEqual([s[3] for s in self.groups['candy-exp'][2]], [None])
        self.assertEqual([s[3] for s in self.groups['nature'][2]], [('capture', 0), ('reuse', 0)])
        self.assertEqual([s[3] for s in self.groups['six-ivs'][2]], [('capture', 1)] + [('reuse', 1)] * 5)
        self.assertEqual([s[3] for s in self.groups['disable-exp-share'][2]], [('capture', 0), ('reuse', 0)])
        self.assertEqual([s[3] for s in self.groups['fast-capture'][2]], [('capture', 0)] + [('reuse', 0)] * 4)
        self.assertEqual([s[3] for s in self.groups['egg-rolls'][2]], [('capture', 0x18)] + [('reuse', 0x18)] * 2)
        self.assertEqual([c['id'] for c in self.groups['egg-rolls'][3]['choices']], ['16x', '64k-shiny', '64k-masuda'])
        nature = self.groups['nature'][3]['choices']
        self.assertEqual([c['id'] for c in nature], (
            'hardy lonely brave adamant naughty bold docile relaxed impish lax timid hasty serious '
            'jolly naive modest mild quiet bashful rash calm gentle sassy careful quirky').split())
        self.assertEqual([c['id'] for c in self.groups['candy-exp'][3]['choices']], ['2x', '4x', '8x', '16x', '32x'])
        shiny = self.groups['encounter-shiny']
        self.assertEqual([s[3] for s in shiny[2]], [('capture', 2)] + [('reuse', 2)] * 14)
        self.assertEqual([c['id'] for c in shiny[3]['choices']], ['force', '4x'])
        for key, group in self.groups.items():
            if key in {'destiny-knot', 'improved-camera'} | REBASED_GROUPS.keys():
                continue
            _, _, sites, meta = group
            self.assertEqual(meta['default_choice'], 1)
            self.assertEqual([c['value'] for c in meta['choices']], list(range(1, len(ORDINALS[key]) + 1)))
            self.assertTrue(all(len(s[2]) == len(meta['choices']) and all(v for v in s[2]) for s in sites))
        for key in ('destiny-knot', 'improved-camera'):
            self.assertEqual(len(self.groups[key]), 3)

    def test_review_binds_all_fields_and_records_user_attestation(self):
        reviews = self.profile.get('CHEAT_SWITCH_REVIEWS', {}).get(IDENTITY, {})
        self.assertEqual(set(reviews), ORDINALS.keys() | REBASED_GROUPS.keys())
        for key, review in reviews.items():
            group = self.groups[key]
            self.assertEqual(review['source_sha256'], cheat_switch.digest(group))
            self.assertEqual(review['platform_status'], {'mac': 'mac-data-ready', 'ios': 'ios-build-patch-ready'})
            self.assertIs(review.get('behavior_tested'), True)
            self.assertIs(review.get('disabled_restore_tested'), True)
            self.assertEqual(review['validation_build_id'], IDENTITY[1])
            self.assertIn('User attestation', review['behavior'])
            changed = (group[0], group[1] + ' changed', *group[2:])
            self.assertNotEqual(review['source_sha256'], cheat_switch.digest(changed))

    def test_branch_edges_match_original_and_active_guest_words(self):
        def edges(off, word):
            if word & 0x7c000000 == 0x14000000:
                imm, bits = word & 0x3ffffff, 26
            elif word & 0xff000010 == 0x54000000 or word & 0x7e000000 == 0x34000000:
                imm, bits = (word >> 5) & 0x7ffff, 19
            else:
                return None
            delta = (imm ^ (1 << (bits - 1))) - (1 << (bits - 1))
            return off + delta * 4, off + 4

        expected = {
            0x01781BB0: ((0x01781898, 0x01781BB4), [None]),
            0x0197E434: ((0x0197E4B4, 0x0197E438), [(0x0197E4B4, 0x0197E438)]),
            0x020F071C: ((0x020F0754, 0x020F0720), [None, None, (0x020F0754, 0x020F0720)]),
        }
        expected.update({
            0x00DEF3EC: ((0x00DEF414, 0x00DEF3F0), [(0x00DEF414, 0x00DEF3F0)] * 2),
            0x00DEF424: ((0x00DEFE54, 0x00DEF428), [None, (0x00DEFE54, 0x00DEF428)]),
            0x00DEF430: ((0x00DEFB04, 0x00DEF434), [(0x00DEFB04, 0x00DEF434)] * 2),
            0x00DEF438: ((0x00DEF490, 0x00DEF43C), [(0x00DEF490, 0x00DEF43C), None]),
            0x00DEFB0C: ((0x00DEFC78, 0x00DEFB10), [(0x00DEFC78, 0x00DEFB10)] * 2),
            0x00DEFC84: ((0x00DEF490, 0x00DEFC88), [None, (0x00DEF490, 0x00DEFC88)]),
        })
        actual = {}
        for key in ('disable-exp-share', 'fast-capture', 'egg-rolls', 'encounter-shiny'):
            self.assertIn(key, self.groups)
            for off, orig, variants, _snapshot, *annotated in self.groups[key][2]:
                decoded = edges(off, orig), [edges(off, word) for (word,) in variants]
                if annotated:
                    self.assertEqual(len(annotated), 1)
                    self.assertEqual(annotated[0], dict(original=decoded[0], variants=decoded[1]))
                    actual[off] = decoded
                else:
                    self.assertEqual(decoded, (None, [None] * len(variants)))
        self.assertEqual(actual, expected)

    def test_direct_call_targets_and_independent_result_consumers(self):
        expected = {
            'ignore-evolution': {0x00BF416C: 0x00BF55C0, 0x01CF49DC: 0x020F9410, 0x020F75F8: 0x020F9340},
            'iv-judge': {0x01CD5980: 0x01CEE378},
        }
        for key, targets in expected.items():
            self.assertIn(key, self.groups)
            sites = self.groups[key][2]
            self.assertEqual(len(sites), len(targets))
            for off, original, variants, snapshot, metadata in sites:
                self.assertEqual(original >> 26, 0x25)  # direct BL, not B or BLR
                imm = original & 0x3ffffff
                dest = off + ((imm ^ 0x2000000) - 0x2000000) * 4
                self.assertEqual(dest, targets[off])
                self.assertEqual(metadata['call'], {'target': dest})
                expected_variants = [[0x52800020]]
                fields = {'call'}
                if key == 'ignore-evolution':
                    fields.add('independence')
                    if off == 0x00BF416C:
                        fields.add('predicates')
                        expected_variants.append([0x7100071f, 0x1a9f17e0])
                        self.assertEqual(metadata.get('predicates'), [None, dict(register=24, immediate=1, condition='eq')])
                    else:
                        expected_variants.append([original])
                self.assertEqual(variants, expected_variants)
                self.assertIsNone(snapshot)
                self.assertEqual(set(metadata), fields)
                if len(sites) > 1:
                    self.assertTrue(metadata['independence'].strip())

    def test_required_timing_choices_and_reviewed_controls(self):
        self.assertIn('timing', self.groups)
        group = self.groups['timing']
        choices = group[3]['choices']
        self.assertEqual([(c['value'], c['id']) for c in choices], list(enumerate(
            ('fps', 'emu', 'speed-33', 'speed-50', 'speed-67', 'speed-100'), 1)))
        review = self.profile['CHEAT_SWITCH_REVIEWS'][IDENTITY]['timing']
        self.assertEqual(review['steps'], dict(lo=3, hi=6, up=0x2010, down=0x8010))
        self.assertEqual(review['source_sha256'], cheat_switch.digest(group))
        self.assertEqual(review['platform_status'], {'mac': 'mac-data-ready', 'ios': 'ios-build-patch-ready'})

    @unittest.skipUnless(SOURCE.is_file(), 'local Violet cheat source unavailable')
    def test_source_rows_and_exact_rebased_split_semantics(self):
        text = SOURCE.read_bytes()
        self.assertEqual(sha256(text).hexdigest(), 'aae82c084fafb38bf7e3b714db0a2043fa4bc19e11b39dff2ded53757f2635f6')
        rows = source_rows(text.decode())
        self.assertEqual(len(rows), 65)
        covered = [o for group in (ORDINALS, REBASED_GROUPS) for ordinals in group.values() for o in ordinals]
        self.assertEqual(len(covered), len(set(covered)))
        self.assertEqual(set(covered), set(range(2, 66)))
        self.assertEqual(len(self.groups), 17)
        for key, ordinals in ORDINALS.items():
            self.assertIn(key, self.groups)
            group = self.groups[key]
            for choice, ordinal in enumerate(ordinals):
                with self.subTest(key=key, ordinal=ordinal):
                    words = rows[ordinal - 1]
                    self.assertTrue(words)
                    self.assertTrue(all(len(w) == 3 and w[0] in (0x04000000, 0x04090000) for w in words))
                    if ordinal == 54:
                        self.assertEqual([(off, word) for _, off, word in words], [
                            (0x00BF4160, 0x52800000), (0x00BF4164, 0x7100071F),
                            (0x00BF4168, 0x54000041), (0x00BF416C, 0x52800020),
                        ])
                        self.assertEqual({s[0]: s[2][choice] for s in group[2]}, {
                            0x00BF416C: [0x7100071F, 0x1A9F17E0],
                            0x01CF49DC: [0x9410128D], 0x020F75F8: [0x94000752],
                        })
                        continue
                    expected = {off: [word] for _, off, word in words}
                    actual = {s[0]: list(s[2][choice] if len(group) == 4 else s[2]) for s in group[2]}
                    # A site not written by this source row must replay its stock word.
                    self.assertEqual(actual, {s[0]: expected.get(s[0], [s[1]]) for s in group[2]})
                    self.assertLessEqual(expected.keys(), actual.keys())

    @unittest.skipUnless(MAIN.is_file(), 'local Violet ExeFS main unavailable')
    def test_expected_words_match_extracted_nso(self):
        self.assertEqual(set(self.groups), ORDINALS.keys() | REBASED_GROUPS.keys())
        self.assertEqual(sha256(MAIN.read_bytes()).hexdigest(), 'f05bd7fedaf6f0ba1481005cb48b1e43067966aa12c28e6932eab9e7bc5750a4')
        module = nso.read(MAIN)
        self.assertEqual(module.build_id[:16].hex(), BID)
        for g in self.groups.values():
            for off, original, *_ in g[2]:
                with self.subTest(key=g[0], address=f'{off:#x}'):
                    self.assertLess(off, module.text_end)
                    self.assertEqual(struct.unpack_from('<I', module.image, off)[0], original)


if __name__ == '__main__':
    unittest.main()
