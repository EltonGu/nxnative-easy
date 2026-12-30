"""Coverage reports are independent of the executable version-1 manifest."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_orchestration as orch
import cheat_package_check as checker
from cheat_ir import audit_summary

PENDING = 'ios-build-patch-pending-test'
PROGRAM = dict(platform='ios', title_id='1'*16, main_build_id='2'*32)


def record(key, status, **extra):
    return dict(source_key=key, id=key, platform='ios', status=status, **extra)


class AuditTests(unittest.TestCase):
    def test_modes_and_reasons(self):
        rows = [record('a', 'ios-runtime-ready'), record('b', 'ios-build-patch-ready'),
                record('c', PENDING), record('d', 'unsupported-static', reason='missing site'),
                record('e', 'conflict'), record('f', 'unsupported-platform'), record('g', 'unknown'),
                record('h', 'ios-runtime-ready', dependencies=['d'])]
        for mode in ('development', 'candidate', 'production'):
            kept, excluded = orch.filter_package_records(rows, platform='ios', package_mode=mode)
            self.assertEqual([r['id'] for r in kept], list('ab' if mode == 'production' else 'abc'))
            self.assertEqual(next(r for r in excluded if r['id']=='d')['reason'], 'missing site')
            self.assertEqual(len(kept)+len(excluded), len(rows))
            if mode != 'production':
                self.assertIn('matching-build device validation', kept[-1]['marker'])
        self.assertNotIn('retained', rows[0])
        with self.assertRaises(ValueError):
            orch.filter_package_records([], platform='ios', package_mode='prod')

    def test_ios_switch_ready_label_alone_is_not_production_evidence(self):
        rows = [record('ready-label', 'ios-build-patch-ready', backend='precompiled_switch')]
        kept, excluded = orch.filter_package_records(rows, platform='ios', package_mode='production')
        self.assertEqual(kept, [])
        manifest = dict(PROGRAM, features=[dict(backend='precompiled_switch', payload=dict(records=['ready-label']))])
        report_rows = [dict(rows[0], retained=True)]
        report = dict(version=1, program=PROGRAM, records=report_rows, candidate_notes=[],
                      summary=dict(audit_summary(report_rows), package_mode='production', retained=1))
        with self.assertRaisesRegex(ValueError, 'cheat audit retention mismatch'):
            checker.check_package_policy(manifest, report, 'production')
        self.assertEqual(excluded[0]['reason'], 'missing build-patch validation evidence')
        validated = dict(rows[0], identity=dict(title_id=PROGRAM['title_id'], main_build_id=PROGRAM['main_build_id']),
                         behavior_tested=True, disabled_restore_tested=True,
                         validation_build_id=PROGRAM['main_build_id'])
        kept, _ = orch.filter_package_records([validated], platform='ios', package_mode='production')
        self.assertEqual([r['source_key'] for r in kept], ['ready-label'])

    def test_legacy_ios_switch_status_fails_closed(self):
        rows = [record('legacy', 'ios-runtime-ready', backend='precompiled_switch')]
        kept, excluded = orch.filter_package_records(rows, platform='ios', package_mode='production')
        self.assertEqual(kept, [])
        self.assertEqual(excluded[0]['reason'], 'unreviewed iOS switch status')

    def test_mac_has_its_own_gate(self):
        rows = [dict(platform='mac', status=s) for s in ('mac-data-ready', 'mac-code-ready',
                'mac-runtime-ready', 'mac-only', PENDING, 'conflict')]
        kept, excluded = orch.filter_package_records(rows, platform='mac', package_mode='production')
        self.assertEqual((len(kept), len(excluded)), (4, 2))

    def test_release_check_requires_consistent_external_marker_and_coverage(self):
        rows = [record('s', PENDING, backend='precompiled_switch')]
        kept, _ = orch.filter_package_records(rows, platform='ios', package_mode='candidate')
        manifest = dict(PROGRAM, features=[dict(backend='precompiled_switch', payload=dict(records=['s']))])
        with tempfile.TemporaryDirectory() as folder:
            path = orch.write_cheat_audit(Path(folder)/'reports/a.json', PROGRAM, kept,
                                          dict(audit_summary(kept), package_mode='candidate'))
            report = json.loads(path.read_text())
            self.assertEqual(report['version'], 1)
            self.assertIn('matching-build device validation', report['candidate_notes'][0])
            checker.check_package_policy(manifest, report, 'candidate')
            with self.assertRaises(ValueError):
                checker.check_package_policy(manifest, report, 'production')
            for change in (dict(candidate_notes=[]), dict(records=[]), dict(program=dict(PROGRAM, title_id='0'*16))):
                with self.assertRaises(ValueError):
                    checker.check_package_policy(manifest, dict(report, **change), 'candidate')

    def test_real_mac_staging_reports_all_source_rows_outside_manifest(self):
        from cheat_release import digest
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root/'main'
            from test_exefs_patch import make_mod0_nso
            source.write_bytes(make_mod0_nso([0xd503201f, 0, 0xd65f03c0], b'', PROGRAM['main_build_id'],
                                             ro_off=0x4000, data_off=0x5000))
            txt = root/('2'*16+'.txt')
            txt.write_text('[Good]\n04000000 00005004 00000001\n[Bad]\ninvalid\n')
            modules = root/'modules'
            modules.mkdir()
            def rewrite(path, _):
                plan = digest(json.loads(path.read_text()))
                empty = sha256(b'').hexdigest()
                (modules/'main.patched.bin').write_bytes(b'')
                (modules/'main.changed.tsv').write_bytes(b'')
                (modules/'main.fixups.tsv').write_text(f"# BUILD_ID\t{PROGRAM['main_build_id']}\n"
                    f'# CHEAT_PLAN\t{plan}\n# CHEAT_IMAGE\t{empty}\n# CHEAT_CHANGED\t{empty}\n')
            result = orch.prepare_release_features(dict(PROGRAM, platform='mac'), {'main':source}, {},
                txt, modules, root/'resources', root/'selection', rewrite)
            self.assertIn('audit_path', result)
            report = json.loads(result['audit_path'].read_text())
            self.assertEqual([r['retained'] for r in report['records']], [True, False])
            self.assertEqual(report['summary']['total'], 2)
            self.assertTrue(report['records'][1]['reason'])
            self.assertFalse(result['audit_path'].is_relative_to(root/'resources'))
            manifest = result['expected']
            self.assertEqual([f['label'] for f in manifest['features']], ['Good'])
            for word in ('_ir_', 'reason', 'status', 'Bad'):
                self.assertNotIn(word, json.dumps(manifest))
            checker.check_package_policy(manifest, report, 'production')

    def test_trusted_pending_switch_filtered_before_rewrite(self):
        import cheat_features
        from cheat_switch import digest
        from tool_inputs import switch_inputs
        bid = PROGRAM['main_build_id']
        identity = (PROGRAM['title_id'], bid, bid)
        group = ['sample', 'Sample', [[4, 1, [2]]]]
        review = dict(id='sample', executor=True, source_sha256=digest(group),
                      behavior='awaiting matching device', status=PENDING)
        profile = dict(CHEAT_SWITCHES={identity: [group]}, CHEAT_SWITCH_REVIEWS={identity: {'sample': review}})
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/'main'
            source.write_bytes(b'NSO0'+bytes(60)+bytes.fromhex(bid)+bytes(16))
            for mode in ('candidate', 'development', 'production'):
                draft, refused = cheat_features.prepare(PROGRAM, {'main': source}, profile, [])
                records = orch._apply_policy(draft, [], refused, mode)
                self.assertEqual(records[0]['status'], PENDING)
                self.assertEqual(bool(switch_inputs(draft)['switches']), mode != 'production')
                self.assertEqual(bool(refused), mode == 'production')
                self.assertNotIn(PENDING, json.dumps(draft))

    def test_package_record_unions_and_relabelled_production(self):
        for statuses in ([], ['ios-runtime-ready'], ['ios-build-patch-ready'],
                         ['ios-runtime-ready', 'ios-build-patch-ready'], [PENDING]):
            rows = [record(str(i), s, retained=True, backend='data_vm' if s == 'ios-runtime-ready'
                           else 'precompiled_switch',
                           identity=dict(title_id=PROGRAM['title_id'], main_build_id=PROGRAM['main_build_id']),
                           behavior_tested=True, disabled_restore_tested=True,
                           validation_build_id=PROGRAM['main_build_id'])
                    for i, s in enumerate(statuses)]
            features = [dict(backend=r['backend'], payload=dict(records=[r['source_key']])) for r in rows]
            report = dict(version=1, program=PROGRAM, records=rows, candidate_notes=[],
                          summary=dict(audit_summary(rows), package_mode='production'))
            manifest = dict(PROGRAM, features=features)
            if PENDING in statuses:
                with self.assertRaises(ValueError):
                    checker.check_package_policy(manifest, report, 'production')
            else:
                checker.check_package_policy(manifest, report, 'production')
