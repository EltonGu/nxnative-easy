import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cheat_ir import classify_rows
from cheat_orchestration import filter_package_records
from cheat_package_check import check_package_policy


PROGRAM = dict(title_id='0100000000000000', main_build_id='ab' * 16, platform='mac')


def pending_row():
    return dict(key='switch:pending', id='pending', label='Pending switch', ordinal=0,
                backend='precompiled_switch', category='', title_id=PROGRAM['title_id'],
                main_build_id=PROGRAM['main_build_id'], source_sha256='a' * 64,
                resource='dm/fixups.tsv', bindings=[dict(module='main', build_id=PROGRAM['main_build_id'])],
                accesses=[dict(operation='store_static')])


def review(row):
    return dict(id=row['id'], title_id=PROGRAM['title_id'], main_build_id=PROGRAM['main_build_id'],
                bindings=row['bindings'], source_sha256=row['source_sha256'],
                meta_sha256=row.get('meta_sha256'), executor=True, behavior='static review',
                status='mac-build-patch-pending-test')


class MacPendingSwitchPolicyTests(unittest.TestCase):
    def test_reviewed_mac_pending_switch_is_candidate_only_and_marked(self):
        row = pending_row()
        records, rejected = classify_rows(PROGRAM, [row], {'records': {row['key']: review(row)}}, platform='mac')
        self.assertEqual(rejected, [])
        self.assertEqual(records[0]['status'], 'mac-build-patch-pending-test')
        for mode in ('development', 'production'):
            kept, excluded = filter_package_records(records, platform='mac', package_mode=mode)
            self.assertEqual(kept, [], mode)
            self.assertEqual(excluded[0]['reason'], f'mac-build-patch-pending-test excluded from mac {mode}')
        kept, excluded = filter_package_records(records, platform='mac', package_mode='candidate')
        self.assertEqual([item['source_key'] for item in kept], [row['key']])
        self.assertIn('matching-build device validation', kept[0]['marker'])
        self.assertEqual(excluded, [])
        manifest = dict(PROGRAM, features=[dict(backend='precompiled_switch', payload=dict(records=[row['key']]))])
        report = dict(version=1, program=PROGRAM, records=kept,
                      candidate_notes=[f"{row['key']}: {kept[0]['marker']}"],
                      summary={'total': 1, 'by_status': {records[0]['status']: 1},
                               'by_platform': {'mac': 1},
                               'by_platform_status': {'mac:' + records[0]['status']: 1},
                               'package_mode': 'candidate', 'retained': 1})
        check_package_policy(manifest, report, 'candidate')
        with self.assertRaises(ValueError):
            check_package_policy(manifest, dict(report, summary=dict(report['summary'], package_mode='production')),
                                 'production')

    def test_verified_mac_precompiled_switch_remains_production_ready(self):
        row = pending_row()
        evidence = review(row)
        evidence.update(status='mac-data-ready', behavior_tested=True,
                      disabled_restore_tested=True, validation_build_id=PROGRAM['main_build_id'])
        records, rejected = classify_rows(PROGRAM, [row], {'records': {row['key']: evidence}}, platform='mac')
        self.assertEqual(rejected, [])
        self.assertEqual(records[0]['status'], 'mac-data-ready')
        kept, excluded = filter_package_records(records, platform='mac', package_mode='production')
        self.assertEqual([item['source_key'] for item in kept], [row['key']])
        self.assertEqual(excluded, [])

    def test_explicit_platform_status_controls_production_admission(self):
        row = pending_row()
        statuses = {'mac': 'mac-data-ready', 'ios': 'ios-build-patch-ready'}
        for platform, status in statuses.items():
            other = 'ios' if platform == 'mac' else 'mac'
            good = dict(review(row), status=status, behavior_tested=True,
                        disabled_restore_tested=True, validation_build_id=PROGRAM['main_build_id'])
            cases = [(statuses, {}, True), ({other: statuses[other]}, {}, False),
                     ({platform: statuses[other]}, {}, False), ({platform: []}, {}, False),
                     ({platform: 'unknown'}, {}, False), (None, {}, False),
                     ({platform: 'ios-build-patch-pending-test' if platform == 'ios' else
                       'mac-build-patch-pending-test'}, {}, False),
                     (statuses, {'behavior_tested': False}, False),
                     (statuses, {'disabled_restore_tested': False}, False),
                     (statuses, {'validation_build_id': 'cd' * 16}, False)]
            for mapping, overrides, expected in cases:
                with self.subTest(platform=platform, mapping=mapping, overrides=overrides):
                    item = dict(good, platform_status=mapping, **overrides)
                    records, rejected = classify_rows(PROGRAM, [row], {'records': {row['key']: item}},
                                                      platform=platform)
                    kept, _ = filter_package_records(records, platform=platform, package_mode='production')
                    self.assertEqual(bool(kept), expected)
                    if expected:
                        self.assertEqual(rejected, [])
                        self.assertEqual(kept[0]['status'], status)

    def test_mac_ready_switch_without_complete_evidence_is_excluded(self):
        row = pending_row()
        evidence = review(row)
        for changes in ({'behavior_tested': False, 'disabled_restore_tested': True,
                         'validation_build_id': PROGRAM['main_build_id']},
                        {'behavior_tested': True, 'disabled_restore_tested': True,
                         'validation_build_id': 'cd' * 16}):
            with self.subTest(changes=changes):
                item = dict(evidence, status='mac-data-ready', **changes)
                records, rejected = classify_rows(PROGRAM, [row], {'records': {row['key']: item}}, platform='mac')
                self.assertEqual(rejected, [])
                self.assertEqual(records[0]['status'], 'mac-build-patch-pending-test')
                kept, excluded = filter_package_records(records, platform='mac', package_mode='production')
                self.assertEqual(kept, [])
                self.assertEqual(len(excluded), 1)

    def test_pending_status_on_non_switch_backend_is_excluded(self):
        row = dict(source_key='txt:0', platform='mac', status='mac-build-patch-pending-test', backend='data_vm')
        kept, excluded = filter_package_records([row], platform='mac', package_mode='candidate')
        self.assertEqual(kept, [])
        self.assertIn('excluded', excluded[0]['reason'])

    def test_alternate_mac_ready_switch_statuses_need_evidence(self):
        row = pending_row()
        evidence = review(row)
        evidence.update(status='mac-data-ready', behavior_tested=True,
                        disabled_restore_tested=True, validation_build_id=PROGRAM['main_build_id'])
        records, rejected = classify_rows(PROGRAM, [row], {'records': {row['key']: evidence}}, platform='mac')
        valid, excluded = filter_package_records(records, platform='mac', package_mode='production')
        self.assertEqual(len(valid), 1)
        self.assertEqual(excluded, [])
        for status in ('mac-only', 'mac-runtime-ready', 'mac-code-ready'):
            with self.subTest(status=status):
                bad = dict(valid[0], status=status, behavior_tested=False,
                           disabled_restore_tested=False, validation_build_id='wrong')
                kept, rejected_rows = filter_package_records([bad], platform='mac', package_mode='production',
                                                             expected_identity=PROGRAM)
                self.assertEqual(kept, [])
                self.assertEqual(len(rejected_rows), 1)

    def test_package_policy_rejects_swapped_mac_identity(self):
        row = pending_row()
        evidence = review(row)
        evidence.update(status='mac-data-ready', behavior_tested=True,
                        disabled_restore_tested=True, validation_build_id=PROGRAM['main_build_id'])
        records, rejected = classify_rows(PROGRAM, [row], {'records': {row['key']: evidence}}, platform='mac')
        kept, excluded = filter_package_records(records, platform='mac', package_mode='production',
                                                expected_identity=PROGRAM)
        self.assertEqual(rejected, [])
        self.assertEqual(len(kept), 1)
        manifest = dict(PROGRAM, features=[dict(backend='precompiled_switch', payload=dict(records=[row['key']]))])
        summary = {'total': 1, 'by_status': {'mac-data-ready': 1}, 'by_platform': {'mac': 1},
                   'by_platform_status': {'mac:mac-data-ready': 1}, 'package_mode': 'production', 'retained': 1}
        report = dict(version=1, program=PROGRAM, records=kept, candidate_notes=[], summary=summary)
        check_package_policy(manifest, report, 'production')
        for identity in ({'title_id': '0200000000000000', 'main_build_id': PROGRAM['main_build_id']},
                         {'title_id': PROGRAM['title_id'], 'main_build_id': 'cd' * 16}):
            with self.subTest(identity=identity):
                bad = dict(kept[0], identity=dict(kept[0]['identity'], **identity),
                           validation_build_id=identity['main_build_id'])
                with self.assertRaises(ValueError):
                    check_package_policy(manifest, dict(report, records=[bad]), 'production')

    def test_package_policy_rejects_mac_ready_switch_without_evidence(self):
        row = dict(source_key='switch:missing', id='missing', platform='mac', status='mac-data-ready',
                   backend='precompiled_switch', identity=dict(title_id=PROGRAM['title_id'],
                   main_build_id=PROGRAM['main_build_id']))
        manifest = dict(PROGRAM, features=[dict(backend='precompiled_switch', payload=dict(records=[row['source_key']]))])
        report = dict(version=1, program=PROGRAM, records=[dict(row, retained=True)], candidate_notes=[],
                      summary={'total': 1, 'by_status': {'mac-data-ready': 1}, 'by_platform': {'mac': 1},
                               'by_platform_status': {'mac:mac-data-ready': 1}, 'package_mode': 'production', 'retained': 1})
        with self.assertRaises(ValueError):
            check_package_policy(manifest, report, 'production')

    def test_legacy_mac_data_and_code_statuses_remain_ready(self):
        rows = [dict(source_key='data', platform='mac', status='mac-data-ready'),
                dict(source_key='code', platform='mac', status='mac-code-ready')]
        kept, excluded = filter_package_records(rows, platform='mac', package_mode='production')
        self.assertEqual([item['source_key'] for item in kept], ['data', 'code'])
        self.assertEqual(excluded, [])


if __name__ == '__main__':
    unittest.main()
