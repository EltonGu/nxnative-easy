import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from cheat_discovery import SourceDiscovery
from cheat_inventory import build_source_inventory, merge_inventory_records, write_inventory_bundle


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.txt = self.root / 'ABABABABABABABAB.txt'
        self.txt.write_text('[Setup]\n04000000 00001000 00000064\n[Power on]\n04000000 00001000 00000065\n[Power off]\n04000000 00001000 00000000\n')
        self.digest = hashlib.sha256(self.txt.read_bytes()).hexdigest()
        self.discovery = SourceDiscovery(True, [{"path": str(self.txt), "relative_path": self.txt.name,
            "source_bid": 'ABABABABABABABAB', 'sha256': self.digest}],
            [{"path": str(self.txt), "relative_path": self.txt.name,
            "source_bid": 'ABABABABABABABAB', 'sha256': self.digest}], [], self.root)

    def tearDown(self): self.tmp.cleanup()

    def test_exact_bid_preserves_every_row_with_stable_one_based_keys(self):
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8, 'main_build_id':'ab'*16, 'platform':'ios'}, self.txt)
        self.assertTrue(inv['source_present'])
        self.assertEqual([e['ordinal'] for e in inv['effects']], [1, 2, 3])
        self.assertEqual([e['source_key'] for e in inv['effects']], ['txt:0', 'txt:1', 'txt:2'])
        self.assertTrue(all(e['source_sha256'] == self.digest for e in inv['effects']))
        self.assertEqual(inv['effects'][2]['kind'], 'data_vm')
        self.assertEqual(inv['effects'][2]['semantic_role'], 'restore')

    def test_bid_mismatch_is_explicit_pending(self):
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8, 'main_build_id':'cd'*16, 'platform':'ios'}, None)
        self.assertTrue(inv['source_present'])
        self.assertEqual(inv['effects'][0]['status'], 'version_mismatch')
        self.assertFalse(inv['effects'][0]['retained'])
        self.assertIn('ABABABABABABABAB', inv['effects'][0]['reason'])

    def test_mismatch_merge_stays_pending_and_non_retained(self):
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8, 'main_build_id':'cd'*16, 'platform':'ios'}, self.txt)
        merged = merge_inventory_records(inv, [{'source_key':'txt:0', 'backend':'precompiled_switch', 'retained':True, 'reason':'IR ready'}])
        row = merged['effects'][0]
        self.assertEqual(row['status'], 'version_mismatch')
        self.assertFalse(row['retained'])
        self.assertIn('does not match', row['reason'])

    def test_restore_role_is_separate_from_backend_kind(self):
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8, 'main_build_id':'ab'*16, 'platform':'ios'}, self.txt)
        row = inv['effects'][2]
        self.assertEqual(row['kind'], 'data_vm')
        self.assertEqual(row['semantic_role'], 'restore')

    def test_staged_path_maps_to_original_discovery_by_bid_and_digest(self):
        staged = self.root / 'work' / self.txt.name
        staged.parent.mkdir()
        staged.write_bytes(self.txt.read_bytes())
        import cheat_features
        rows = cheat_features.read_txt(staged)
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8, 'main_build_id':'ab'*16, 'platform':'ios'}, staged, rows=rows)
        self.assertEqual(len(inv['effects']), 3)
        self.assertEqual(inv['effects'][0]['source_sha256'], self.digest)
        self.assertEqual(inv['source_files'][0]['source_bid'], 'ABABABABABABABAB')

    def test_original_mutation_after_staging_is_rejected(self):
        from cheat_orchestration import _verify_source_snapshot
        staged = self.root / 'work' / self.txt.name
        staged.parent.mkdir()
        staged.write_bytes(self.txt.read_bytes())
        original_digest = self.digest
        self.txt.write_text(self.txt.read_text() + '[Changed]\n04000000 00001000 00000067\n')
        with self.assertRaises(ValueError):
            _verify_source_snapshot(self.discovery, staged, original_digest)

    def test_snapshot_rows_and_digest_can_be_reused(self):
        import cheat_features
        rows = cheat_features.read_txt(self.txt)
        self.txt.write_text(self.txt.read_text() + '[Later]\n04000000 00001000 00000066\n')
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8, 'main_build_id':'ab'*16, 'platform':'ios'}, self.txt, rows=rows)
        self.assertEqual(len(inv['effects']), 3)
        self.assertTrue(all(e['source_sha256'] == self.digest for e in inv['effects']))

    def test_malformed_utf8_is_one_explicit_record(self):
        bad = self.root / 'bad.txt'; bad.write_bytes(b'\xff')
        d = SourceDiscovery(True, [{"path":str(bad),"relative_path":"bad.txt","source_bid":"ABABABABABABABAB","sha256":hashlib.sha256(b'\xff').hexdigest()}], [], [], self.root)
        inv = build_source_inventory(d, {'title_id':'01'*8,'main_build_id':'ab'*16,'platform':'ios'}, bad)
        self.assertEqual(len(inv['effects']), 1)
        self.assertEqual(inv['effects'][0]['status'], 'unsupported')

    def test_bundle_writes_all_outputs(self):
        inv = build_source_inventory(self.discovery, {'title_id':'01'*8,'main_build_id':'ab'*16,'platform':'ios'}, self.txt)
        paths = write_inventory_bundle(self.root / 'out', inv)
        self.assertEqual(set(paths), {'source_inventory.json','coverage.json','pending.json','migration_report.md'})
        self.assertEqual(json.loads(paths['source_inventory.json'].read_text()), inv)
        self.assertEqual(json.loads(paths['coverage.json'].read_text())['unresolved_ordinals'], [1, 2, 3])


if __name__ == '__main__': unittest.main()
