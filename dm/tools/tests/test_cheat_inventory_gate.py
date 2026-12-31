"""Inventory coverage must not depend on a game-specific coverage hook."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_orchestration as orch
import cheat_source_gate as gate
from cheat_ir import audit_summary
from cheat_package_check import check_package_policy


PROGRAM = dict(title_id='1'*16, main_build_id='2'*32, platform='ios')
EMPTY = dict(PROGRAM, features=[])


def effect(n, status, reason='unsupported opcode'):
    return dict(ordinal=n, source_key=f'txt:{n}', status=status, reason=reason,
                retained=status == 'retained')


class InventoryGate(unittest.TestCase):
    def check(self, rows, manifest=EMPTY, **fields):
        inventory = dict(source_present=True, effects=rows, **fields)
        return gate.check_inventory_coverage(inventory, manifest, 'production')

    def test_explicit_dispositions_allow_empty_package(self):
        report = self.check([effect(1, 'unsupported'), effect(2, 'excluded', 'wrong platform')])
        self.assertEqual(report['unresolved_ordinals'], [])
        self.assertEqual(report['disposition_counts'], {'unsupported': 1, 'excluded': 1})

    def test_unclassified_or_unexplained_effect_blocks_release(self):
        for status in ('pending', 'awaiting_classification', 'version_mismatch', 'unknown'):
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, '1'):
                self.check([effect(1, status)])
        for reason in ('  ', None, 'awaiting classification'):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                self.check([effect(1, 'excluded', reason)])

    def test_no_missing_or_duplicate_ordinals_or_keys(self):
        first = effect(1, 'excluded')
        for rows in ([], [first, effect(3, 'excluded')], [first, first],
                     [first, dict(first, ordinal=2)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.check(rows)
        with self.assertRaises(ValueError):
            self.check([first], source_count=2)

    def test_retained_union_must_match_both_ways(self):
        manifest = dict(EMPTY, features=[dict(payload=dict(records=['txt:1']))])
        with self.assertRaises(ValueError):
            self.check([effect(1, 'retained')])
        with self.assertRaises(ValueError):
            self.check([effect(1, 'excluded')], manifest)
        with self.assertRaises(ValueError):
            self.check([dict(effect(1, 'retained'), source_key='other')], manifest)
        self.check([effect(1, 'retained')], manifest)

    def test_build_handoff_reports_reasons_not_installation_instructions(self):
        inv = dict(source_present=True, effects=[effect(1, 'unsupported'), effect(2, 'excluded', 'wrong platform')])
        text = orch.cheat_build_summary(inv, dict(retained=0, package_mode='production'))
        self.assertIn('unsupported opcode', text)
        self.assertIn('wrong platform', text)
        self.assertIn('retained=0', text)
        self.assertNotIn('install', text.lower())

    def test_package_policy_rechecks_inventory_not_just_ir(self):
        inv = dict(source_present=True, effects=[effect(1, 'pending')])
        report = dict(version=1, program=PROGRAM, records=[], candidate_notes=[], inventory=inv,
                      summary=dict(audit_summary([]), package_mode='production'))
        with self.assertRaises(ValueError):
            check_package_policy(EMPTY, report, 'production')

    def test_external_audit_binds_inventory_and_combines_profile_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit = root/'game.audit.json'
            inv = dict(source_present=True, effects=[effect(1, 'pending')])
            summary = dict(audit_summary([]), package_mode='production')
            (root/'coverage.py').write_text('''
REQUIRED_SOURCE_BUILDS = {'2'*32: ('ios',)}
def required_source_rows():
    return [dict(ordinal=i, source_digest='a'*64) for i in (1, 2)]
def reconcile_source_coverage(rows, manifest):
    return dict(covered_gameplay_ordinals=[1], missing_gameplay_ordinals=[2], unresolved_ordinals=[2])
''')
            orch.write_cheat_audit(audit, PROGRAM, [], summary, inventory=inv)
            with self.assertRaises(ValueError):
                gate.check_final_policy(root/'Game.app', EMPTY, [(audit, root)], 'production')
            coverage = json.loads(audit.with_suffix('.coverage.json').read_text())
            self.assertEqual(coverage['packaged_unresolved_ordinals'], [1, 2])
            inv['effects'] = [effect(1, 'unsupported')]
            orch.write_cheat_audit(audit, PROGRAM, [], summary, inventory=inv)
            report = json.loads(audit.read_text())
            self.assertTrue(report['summary']['source_present'])
            self.assertEqual(report['summary']['unsupported_reasons'], ['unsupported opcode'])
            self.assertEqual(len(report['summary']['inventory_sha256']), 64)
            check_package_policy(EMPTY, report, 'production')
            report['inventory']['effects'][0]['reason'] = 'changed'
            with self.assertRaises(ValueError):
                check_package_policy(EMPTY, report, 'production')

    def test_final_build_cannot_downgrade_to_inventory_free_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit = root/'program.audit.json'
            orch.write_cheat_audit(audit, PROGRAM, [], dict(audit_summary([]), package_mode='production'))
            with self.assertRaisesRegex(ValueError, 'inventory'):
                gate.check_final_policy(root/'Game.app', EMPTY, [(audit, root)], 'production')

    def test_package_policy_binds_one_based_retained_and_excluded_ordinals(self):
        from cheat_discovery import discover_sources
        from cheat_inventory import build_source_inventory, merge_inventory_records
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            txt = root / PROGRAM['title_id'] / 'cheats' / ('2'*16 + '.txt')
            txt.parent.mkdir(parents=True)
            txt.write_text('[Keep]\n04000000 00000004 00000001\n[Drop]\nBAD\n')
            discovery = discover_sources(root, PROGRAM['title_id'], root/'work')
            inv = build_source_inventory(discovery, PROGRAM, txt)
            digest = discovery.selected[0]['sha256']
            rows = [dict(ordinal=1, source_key='txt:0', backend='data_vm', retained=True,
                         platform='ios', status='ios-runtime-ready', source_sha256=digest),
                    dict(ordinal=2, source_key='txt:1', backend='data_vm', retained=False,
                         platform='ios', status='unsupported-static', source_sha256=digest, reason='bad opcode')]
            merge_inventory_records(inv, rows)
            manifest = dict(PROGRAM, features=[dict(backend='data_vm', payload=dict(records=['txt:0']))])
            audit = orch.write_cheat_audit(root/'audit.json', PROGRAM, rows,
                dict(audit_summary(rows), package_mode='production'), inventory=inv)
            report = json.loads(audit.read_text())
            coverage = check_package_policy(manifest, report, 'production')
            self.assertEqual(coverage['disposition_counts'], {'retained': 1, 'excluded': 1})
            for change in (dict(ordinal=0), dict(ordinal=3), dict(ordinal=True), dict(ordinal=1),
                           dict(source_key='txt:0'), dict(source_sha256='0'*64)):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'ordinal'):
                    check_package_policy(manifest, dict(report, records=[rows[0], dict(rows[1], **change)]), 'production')

    def test_duplicate_ir_ordinal_cannot_hide_dropped_txt_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            inv = dict(source_present=True, effects=[effect(1, 'excluded'), effect(2, 'excluded')])
            inv['effects'][0]['source_sha256'] = 'a'*64
            rows = [dict(ordinal=1, source_key='txt:1', backend='data_vm', retained=False, source_sha256='a'*64,
                         platform='ios', status='unsupported-static', reason='unsupported opcode')]*2
            audit = orch.write_cheat_audit(Path(tmp)/'audit.json', PROGRAM, rows,
                dict(audit_summary(rows), package_mode='production'), inventory=inv)
            with self.assertRaisesRegex(ValueError, 'ordinal'):
                check_package_policy(EMPTY, json.loads(audit.read_text()), 'production')

    def test_builtin_switch_has_no_external_txt_ordinal(self):
        key = 'switch:' + '2'*32 + ':sample'
        manifest = dict(PROGRAM, features=[dict(backend='precompiled_switch', payload=dict(records=[key]))])
        inv = dict(source_present=False, effects=[], retained_switches=[key])
        gate.check_inventory_coverage(inv, manifest, 'candidate')
        with self.assertRaisesRegex(ValueError, 'absent'):
            gate.check_inventory_coverage(dict(inv, retained_switches=[]), manifest, 'candidate')
