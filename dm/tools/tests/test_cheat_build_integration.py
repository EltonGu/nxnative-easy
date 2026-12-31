import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cheat_discovery import discover_sources, stage_matching_source
from cheat_inventory import build_source_inventory
from cheat_source_gate import UnresolvedInventory, check_inventory_coverage


class CheatBuildIntegrationTests(unittest.TestCase):
    def test_pikmin3_deluxe_matching_bid_is_inventoried_and_staged(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            title = root / '0100F4C009322000' / 'cheats'
            title.mkdir(parents=True)
            bid = '0123456789ABCDEF'
            (title / f'{bid}.txt').write_text('[Feature]\\n04000000 12345678\\n')
            work = root / 'work'
            discovery = discover_sources(root, '0100F4C009322000', work)
            staged = stage_matching_source(discovery, bid, work)
            self.assertIsNotNone(staged)
            self.assertEqual(staged.read_text(), (title / f'{bid}.txt').read_text())
            self.assertTrue(json.loads((work / 'cheat-source-inventory.json').read_text())['source_present'])
            inventory = build_source_inventory(discovery, {'title_id': '0100F4C009322000', 'main_build_id': bid + '0' * 16}, staged)
            self.assertEqual(inventory['effects'][0]['status'], 'awaiting_classification')

    def test_pikmin4_mismatching_bid_is_accounted_not_staged(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            title = root / '0100B7C00933A000' / 'cheats'
            title.mkdir(parents=True)
            source_bid = 'AAAAAAAAAAAAAAAA'
            (title / f'{source_bid}.txt').write_text('[Feature]\\n04000000 12345678\\n')
            work = root / 'work'
            discovery = discover_sources(root, '0100B7C00933A000', work)
            self.assertIsNone(stage_matching_source(discovery, 'BBBBBBBBBBBBBBBB', work))
            inventory = build_source_inventory(discovery, {'title_id': '0100B7C00933A000', 'main_build_id': 'BBBBBBBBBBBBBBBB' + '0' * 16}, None)
            self.assertEqual(inventory['effects'][0]['status'], 'version_mismatch')
            with self.assertRaises(UnresolvedInventory):
                check_inventory_coverage(inventory, {'title_id': '0100B7C00933A000', 'main_build_id': 'BBBBBBBBBBBBBBBB' + '0' * 16, 'features': []}, 'production')
            inventory['effects'][0].update(status='unsupported', reason='source BID does not match final BID')
            report = check_inventory_coverage(inventory, {'title_id': '0100B7C00933A000', 'main_build_id': 'BBBBBBBBBBBBBBBB' + '0' * 16, 'features': []}, 'production')
            self.assertEqual(report['disposition_counts'], {'unsupported': 1})

    def test_no_cheat_inventory_is_empty_and_coverage_passes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            title = root / '0100000000000000'
            title.mkdir()
            work = root / 'work'
            discovery = discover_sources(root, '0100000000000000', work)
            inventory = build_source_inventory(discovery, {'title_id': '0100000000000000', 'main_build_id': 'C' * 32}, None)
            manifest = {'title_id': '0100000000000000', 'main_build_id': 'C' * 32, 'features': []}
            self.assertIs(inventory['source_present'], False)
            self.assertEqual(inventory['effects'], [])
            self.assertEqual(check_inventory_coverage(inventory, manifest, 'production')['source_count'], 0)

    def test_reentry_recomputes_inventory_after_identity_and_digest_changes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            title = root / '0100000000000000' / 'cheats'
            title.mkdir(parents=True)
            source = title / ('A' * 16 + '.txt')
            source.write_text('[Feature]\\n04000000 12345678\\n')
            work = root / 'work'
            initial = discover_sources(root, '0100000000000000', work)
            initial_inventory = build_source_inventory(initial, {'title_id': '0100000000000000', 'main_build_id': 'A' * 32}, None)
            source.write_text('[Feature]\\n04000000 87654321\\n')
            final = discover_sources(root, '0100000000000000', work)
            final_inventory = build_source_inventory(final, {'title_id': '0100000000000000', 'main_build_id': 'B' * 32, 'module_build_ids': {'main': 'B' * 32}}, None)
            self.assertNotEqual(initial_inventory['source_files'][0]['sha256'], final_inventory['source_files'][0]['sha256'])
            self.assertEqual(final_inventory['final_identity']['main_build_id'], 'B' * 32)
            self.assertEqual(final_inventory['effects'][0]['status'], 'version_mismatch')


if __name__ == '__main__':
    unittest.main()
