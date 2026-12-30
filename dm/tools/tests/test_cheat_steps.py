"""Review-only controls must not alter the signed V2 descriptor."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cheat_variant_binding as fx
from test_cheat_variant_binding import GROUP, META, TITLE, BID, IDENTITY, SUB, NOP, TOOLS, cf, cs, check, tool_inputs

STEPS = dict(lo=1, hi=2, up=0x2010, down=0xffffffff)
LEGACY = ('hp', 'HP', ((16, SUB, (NOP,)),))


class Steps(unittest.TestCase):
    setUp = fx.Binding.setUp

    def prepare(self, group=GROUP, **extra):
        review = dict(id='fixture', executor=True, behavior='synthetic switch', source_sha256=cs.digest(group), **extra)
        profile = dict(CHEAT_SWITCHES={IDENTITY: [group]}, CHEAT_SWITCH_REVIEWS={IDENTITY: {group[0]: review}})
        (self.root/TITLE/'patches.py').write_text(f'CHEAT_SWITCHES = {profile["CHEAT_SWITCHES"]!r}\n')
        draft, rejected = cf.prepare(self.program, {'main': self.src}, profile, [])
        self.assertFalse(rejected)
        return draft

    def test_optional(self):
        for group in (LEGACY, GROUP):
            self.assertNotIn('steps', self.prepare(group)['features'][0]['payload'])
        with self.assertRaises(ValueError):
            self.prepare(LEGACY, steps=STEPS)

    def test_invalid(self):
        for invalid in (None, [], {}, dict(STEPS, extra=1), dict(lo=1, hi=2, up=1),
                        dict(STEPS, lo=True), dict(STEPS, hi=2.0), dict(STEPS, up='1'),
                        dict(STEPS, lo=0), dict(STEPS, hi=3), dict(STEPS, lo=2),
                        dict(STEPS, down=False), dict(STEPS, down=0), dict(STEPS, up=-1),
                        dict(STEPS, up=2**32), dict(STEPS, down=STEPS['up'])):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.prepare(steps=invalid)

    def test_stage_and_audit(self):
        plain = self.prepare()
        draft = self.prepare(steps=STEPS)
        self.assertNotEqual(plain['review_sha256'], draft['review_sha256'])
        selection = self.root/'plan.json'
        selection.write_text(json.dumps(tool_inputs.switch_inputs(draft)))
        subprocess.run([sys.executable, '-B', TOOLS/'patch_nso.py', self.src, self.dm, 'main', BID, selection],
                       check=True, capture_output=True)
        expected = cf.finalize(self.prepare(steps=STEPS), self.dm, self.root)
        path = cf.stage_features(self.program, draft, self.dm, self.root)
        payload = expected['features'][0]['payload']
        self.assertEqual(payload.get('steps'), STEPS)
        line = fx.cheat_choice.descriptor(payload['selector'], *IDENTITY, *GROUP[:2], **META)
        self.assertIn(line, (self.dm/'main.fixups.tsv').read_text())
        self.assertEqual(check.audit_program(self.root, expected)['switch_count'], 1)
        for changed in (None, dict(STEPS, up=1), dict(STEPS, lo=True)):
            bad = deepcopy(expected)
            p = bad['features'][0]['payload']
            if changed is None:
                del p['steps']
            else:
                p['steps'] = changed
            path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                check.audit_program(self.root, expected)
            if changed and changed['lo'] is True:
                with self.assertRaises(ValueError):
                    check.audit_program(self.root, bad)
