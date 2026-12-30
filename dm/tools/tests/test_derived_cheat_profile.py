"""A shader-derived profile must not hide exact-build switch reviews."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
import build_ipa_from_nsp as builder
import cheat_features
import cheat_orchestration
import cheat_switch


class DerivedCheatProfile(unittest.TestCase):
    def test_source_review_survives_derivation_only_for_exact_identity(self):
        title = '0100000000000001'
        bid = '1' * 32
        group = ('sample', 'Sample', ((4, 0xD503201F, (0x52800020,)),))
        key = title, bid, bid
        evidence = dict(id='sample-id', executor=True, behavior='static only',
                        status='ios-build-patch-pending-test', source_sha256=cheat_switch.digest(group))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source'
            derived = Path(tmp) / 'derived'
            source.mkdir()
            derived.mkdir()
            (source / 'patches.py').write_text(
                f'CHEAT_SWITCHES = { {key: [group]}!r}\n'
                f'CHEAT_SWITCH_REVIEWS = { {key: {"sample": evidence}}!r}\n'
                'CUTS = {"wrong": []}\n')
            self.assertIn('patches.py', builder.DERIVED_SKIP)
            self.assertTrue(hasattr(builder, 'release_cheat_profile'))
            for tid, main, expected in [(title, bid, ['sample-id']), (title, '1'*31+'2', []),
                                        ('0100000000000002', bid, [])]:
                with self.subTest(title=tid, main=main):
                    module = Path(tmp) / 'main'
                    module.write_bytes(b'NSO0' + bytes(60) + bytes.fromhex(main) + bytes(16))
                    program = dict(title_id=tid, main_build_id=main, platform='ios')
                    profile = builder.release_cheat_profile(derived, source, program)
                    self.assertNotIn('CUTS', profile)
                    draft, rejected = cheat_features.prepare(program, {'main': module}, profile, [])
                    cheat_orchestration._apply_policy(draft, [], rejected, 'candidate')
                    self.assertEqual([f['id'] for f in draft['features']], expected)
