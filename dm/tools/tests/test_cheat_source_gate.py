"""Normal packager boundary tests using synthetic programs and no game assets."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import sys
from types import SimpleNamespace
from unittest import mock

from dm.tools.tests import test_nsp_multi_program as multi


HOOK = '''
REQUIRED_SOURCE_BUILDS = {'11' * 16: ('ios', 'mac')}
def required_source_rows():
    return [dict(ordinal=1, role='global_restore', source_digest='a'*64),
            dict(ordinal=2, role='exclusive_choice', source_digest='a'*64)]
def reconcile_source_coverage(rows, manifest):
    choices = [c['id'] for f in manifest['features'] for c in f['payload'].get('choices', [])]
    missing = [] if 'required-choice' in choices else [2]
    return dict(covered_gameplay_ordinals=[] if missing else [2], missing_gameplay_ordinals=missing,
                unresolved_ordinals=missing, reset_covered=True, release_authorized=False)
'''


class NormalSourceGate(unittest.TestCase):
    def run_collection(self, platform, mode, hook=None, tamper=False):
        self.audit = None
        fixture = multi.EndToEndBuildOrder()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        nsp = multi.nsp
        make, parse, siblings = multi.make_profile, nsp.parse_args, nsp.other_programs

        def make_profile(root, app, **kwargs):
            result = make(root, app, **kwargs)
            if hook and app == multi.APP + 6:
                (root / f'{app:016X}' / 'coverage.py').write_text(hook)
            return result

        def other_programs(*args, **kwargs):
            programs = siblings(*args, **kwargs)
            if programs:
                self.audit = programs[6]['feature_root'].with_suffix('.audit.json')
            if tamper and programs:
                audit = self.audit
                report = json.loads(audit.read_text())
                report['summary']['package_mode'] = 'development'
                audit.write_text(json.dumps(report))
            return programs

        with mock.patch.object(multi, 'make_profile', side_effect=make_profile), \
             mock.patch.object(nsp, 'parse_args', side_effect=lambda argv: parse([*argv, '--cheat-package-mode', mode])), \
             mock.patch.object(nsp, 'other_programs', side_effect=other_programs):
            fixture.run_provisional_collection(platform)

    def test_required_child_choice_missing_even_with_consistent_empty_audit(self):
        for platform in ('ios', 'mac-app'):
            for mode in ('candidate', 'production'):
                with self.subTest(platform=platform, mode=mode), self.assertRaisesRegex(ValueError, 'missing gameplay.*2'):
                    self.run_collection(platform, mode, HOOK)

    def test_native_reset_proof_is_required_and_candidate_only(self):
        hook = HOOK.split('    choices =')[0] + """
    return dict(covered_gameplay_ordinals=[2], missing_gameplay_ordinals=[],
                unresolved_ordinals=[1], reset_covered=False, release_authorized=False)
"""
        for platform in ('ios', 'mac-app'):
            def proof(app):
                self.assertEqual(app.suffix, '.app')
                self.assertTrue((app / ('dm' if platform == 'ios' else 'Contents/Resources/dm')).is_dir())
                return True
            helper = SimpleNamespace(packaged_reset_available=proof)
            with self.subTest(platform=platform), mock.patch.dict(sys.modules, cheat_reset_proof=helper):
                self.run_collection(platform, 'candidate', hook)
                output = self.audit.with_suffix('.coverage.json')
                self.assertTrue(output.is_file())
                report = json.loads(output.read_text())
                self.assertIs(report.get('candidate_packaged_reset'), True)
                self.assertEqual(report['packaged_unresolved_ordinals'], [])
                self.assertIs(report['reset_covered'], False)
                self.assertIs(report['release_authorized'], False)
                self.assertEqual(report['unresolved_ordinals'], [1])
                self.assertEqual(report['package_mode'], 'candidate')
                with self.assertRaisesRegex(ValueError, 'reset'):
                    self.run_collection(platform, 'production', hook)
                helper.packaged_reset_available = lambda app: False
                with self.assertRaisesRegex(ValueError, 'reset'):
                    self.run_collection(platform, 'candidate', hook)

    def test_external_child_policy_checked_after_preparation(self):
        for platform in ('ios', 'mac-app'):
            with self.subTest(platform=platform), self.assertRaisesRegex(ValueError, 'wrong cheat audit mode'):
                self.run_collection(platform, 'production', tamper=True)

    def test_other_build_does_not_inherit_required_coverage(self):
        self.run_collection('ios', 'production', HOOK.replace("'11' * 16", "'22' * 16"))

    def test_violet_lost_catalog_rejected_despite_consistent_empty_policy(self):
        from cheat_ir import audit_summary
        from cheat_package_check import check_package_policy
        from cheat_source_gate import check_final_policy

        title = '01008F6008C5E000'
        bid = '709bfd66115298640155fcc4979dba15'
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / 'dm/games' / title
            profile.mkdir(parents=True)
            # Preserve only the real coverage contract, not the switch catalog.
            shutil.copy(Path(__file__).resolve().parents[2] / 'games' / title / 'coverage.py', profile)
            self.assertFalse((profile / 'patches.py').exists())
            audit = Path(tmp) / 'main.audit.json'
            for platform in ('ios', 'mac'):
                app = Path(tmp) / 'Game.app'
                root = app if platform == 'ios' else app / 'Contents/Resources'
                (root / 'dm').mkdir(parents=True)
                program = dict(title_id=title, main_build_id=bid, platform=platform, embed_tag='',
                               modules=[dict(module='main', build_id=bid)], review_sha256='0'*64)
                manifest = dict(program, version=1, features=[], files={}, outputs={}, sections={}, nro_sha256=None)
                (root / 'dm/cheat_features.json').write_text(json.dumps(manifest))
                for mode in ('candidate', 'production'):
                    with self.subTest(platform=platform, mode=mode):
                        policy = dict(version=1, program=program, records=[], candidate_notes=[],
                                      summary=dict(audit_summary([]), package_mode=mode, retained=0))
                        audit.write_text(json.dumps(policy))
                        check_package_policy(manifest, policy, mode)  # Retention alone cannot detect this loss.
                        with self.assertRaisesRegex(ValueError, 'missing gameplay'):
                            check_final_policy(root, manifest, [(audit, profile)], mode)
                        report = json.loads(audit.with_suffix('.coverage.json').read_text())
                        self.assertEqual(report['package_mode'], mode)
                        self.assertEqual(report['platform'], platform)
                        self.assertEqual(report['source_count'], 65)
                        self.assertEqual(report['missing_gameplay_ordinals'], list(range(2, 66)))
