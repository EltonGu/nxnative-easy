"""Exercise reviewed option groups through real rewrite, staging and package audit."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / 'tests')]
import cheat_choice
import cheat_features as cf
import cheat_package_check as check
import cheat_switch as cs
import tool_inputs
from test_exefs_patch import make_mod0_nso

TITLE, BID = '0100000000001234', 'ab'*16
IDENTITY = TITLE, BID, BID
NOP, SUB, ADD = 0xd503201f, 0x51000400, 0x11000400
META = dict(default_choice=2, choices=[dict(id='one', value=1, label='One'), dict(id='two', value=2, label='Two')])
SITES = ((8, SUB, ((NOP,), (ADD,)), ('capture', 7)), (12, ADD, ((SUB,), (NOP,)), ('reuse', 7)))
GROUP = ('speed', 'Speed', SITES, META)


class Binding(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dm = self.root/'dm'
        self.dm.mkdir()
        (self.root/TITLE).mkdir()
        env = patch.dict(os.environ, DM_GAME=TITLE, DM_GAMES_DIR=tmp.name, DM_REWRITE_J='1')
        env.start()
        self.addCleanup(env.stop)
        self.src = self.root/'main'
        self.src.write_bytes(make_mod0_nso([NOP, 0, SUB, ADD, SUB, 0xd65f03c0], b'', BID))
        self.program = dict(title_id=TITLE, main_build_id=BID, platform='mac')

    def rewrite(self, groups=(GROUP,)):
        profile = {IDENTITY: groups}
        reviews = {g[0]: dict(id='feature-'+g[0], executor=True, behavior='verified synthetic fixture',
                              source_sha256=cs.digest(g)) for g in groups}
        (self.root/TITLE/'patches.py').write_text(f'CHEAT_SWITCHES = {profile!r}\n')
        draft, rejected = cf.prepare(self.program, {'main': self.src},
                                     dict(CHEAT_SWITCHES=profile, CHEAT_SWITCH_REVIEWS={IDENTITY: reviews}), [])
        self.assertFalse(rejected)
        selection = self.root/'plan.json'
        selection.write_text(json.dumps(tool_inputs.switch_inputs(draft)))
        subprocess.run([sys.executable, '-B', TOOLS/'patch_nso.py', self.src, self.dm, 'main', BID, selection],
                       check=True, capture_output=True)
        return draft

    def test_staged_group_and_mutations(self):
        draft = self.rewrite((GROUP, ('hp', 'HP', ((16, SUB, (NOP,)),))))
        path = cf.stage_features(self.program, draft, self.dm, self.root)
        manifest = json.loads(path.read_text())
        self.assertEqual(check.audit_program(self.root, manifest)['switch_count'], 2)
        self.assertEqual(check.audit(self.root, BID[:16])['switch_count'], 2)
        first, second = manifest['features']
        self.assertEqual(first['source_sha256'], cs.digest(GROUP))
        p = first['payload']
        self.assertEqual((p['choices'], p['default_choice']), (META['choices'], 2))
        self.assertNotIn('choices', second['payload'])
        self.assertEqual(second['payload']['selector'], p['selector']+1)
        line = cheat_choice.descriptor(p['selector'], *IDENTITY, 'speed', 'Speed', 2, META['choices'])
        self.assertEqual(p['sha256'], sha256(line.encode()).hexdigest())
        fix = self.dm/'main.fixups.tsv'
        text = fix.read_text()
        self.assertIn(line, text)
        for bad in (line.replace('V2', 'V3'), line[:-2]+'!\n', line.replace(BID, 'cd'*16)):
            fix.write_text(text.replace(line, bad))
            with self.assertRaises(ValueError): check.audit(self.root, BID[:16])
            with self.assertRaises(ValueError): cf.finalize(draft, self.dm, self.root)
        fix.write_text(text)
        for field, value in [('default_choice', 1), ('choices', META['choices'][::-1]), ('sha256', '0'*64)]:
            bad = deepcopy(manifest)
            bad['features'][0]['payload'][field] = value
            path.write_text(json.dumps(bad))
            with self.assertRaises(ValueError): check.audit_program(self.root, bad)
        binary = self.dm/'main.patched.bin'
        image = bytearray(binary.read_bytes())
        old = sha256(image).hexdigest()
        entry = 12 + 4*(struct.unpack_from('<I', image, 12)[0] & 0x3ffffff)
        image[entry+4] ^= 1
        binary.write_bytes(image)
        fix.write_text(text.replace(old, sha256(image).hexdigest()))
        with self.assertRaises(ValueError): cf.finalize(draft, self.dm, self.root)

    def test_six_site_single_choice(self):
        self.src.write_bytes(make_mod0_nso([NOP, 0] + [SUB]*8 + [0xd65f03c0], b'', BID))
        sites = tuple((8 + i*4, SUB, [[NOP]], ('reuse' if i else 'capture', 13)) for i in range(6))
        group = ('bonus', 'Bonus', sites, dict(choices=META['choices'][:1], default_choice=1))
        draft = self.rewrite((('a', 'A', ((32, SUB, (NOP,)),)), group, ('b', 'B', ((36, SUB, (NOP,)),))))
        result = json.loads(cf.stage_features(self.program, draft, self.dm, self.root).read_text())
        self.assertEqual(check.audit_program(self.root, result)['switch_count'], 3)
        a, b, c = [f['payload'] for f in result['features']]
        self.assertEqual((a['selector']+1, c['selector']-1), (b['selector'], b['selector']))
        self.assertEqual(b['choices'], META['choices'][:1])

    def test_missing_selected_site(self):
        sites = (SITES[0], (12, SUB, SITES[1][2], SITES[1][3]))
        with self.assertRaises(subprocess.CalledProcessError): self.rewrite((('speed', 'Speed', sites, META),))

    def test_invalid_shapes(self):
        image = struct.pack('<4I', NOP, 0, SUB, ADD)
        for sites in ((SITES[0][:3]+(None,), SITES[1]), (SITES[0], SITES[1][:3]+(('reuse', 8),)),
                      (SITES[0], SITES[0]), ((8, SUB, ((NOP,),), None),),
                      ((8, SUB, ((NOP,), (0x14000001,)), None),)):
            with self.subTest(sites=sites), self.assertRaises(ValueError):
                cs.plan_switches({IDENTITY: [('speed', 'Speed', sites, META)]}, BID, BID, image, ())

    def test_far_translation(self):
        import cheat_variant_binding as vb
        site = (8, SUB, ((NOP,), (ADD,)), None)
        self.assertEqual(vb.site_words(site, -0x1004, 0x4000),
                         cs.variant_trampoline(0x2008, 0xffc, 0x6000, SUB, site[2]))

    def test_rewriter_dependencies(self):
        files = tool_inputs.rewriter_tool_files(TOOLS.parents[1])
        for name in ('cheat_variant_binding.py', 'cheat_choice.py', 'cheat_variant_plan.py',
                     'cheat_control_flow.py', 'cheat_call.py', 'cheat_stack_fields.py'):
            self.assertIn(TOOLS / name, files)

    def test_exact_descriptor_terminator(self):
        draft = self.rewrite()
        manifest = cf.stage_features(self.program, draft, self.dm, self.root)
        expected = json.loads(manifest.read_text())
        table = self.dm/'main.fixups.tsv'
        lines = table.read_bytes().splitlines(keepends=True)
        descriptor, = [line for line in lines if line.startswith(b'# CHEAT_SWITCH_V2\t')]
        prefix = b''.join(line for line in lines if line != descriptor)
        for ending in (b'', b'\r\n'):
            raw = prefix + descriptor[:-1] + ending
            table.write_bytes(raw)
            with self.subTest(path='finalize', ending=ending), self.assertRaises(ValueError):
                cf.finalize(draft, self.dm, self.root)
            # Refresh the outer stamp to exercise the independent descriptor gate.
            expected['outputs']['main']['fixups'] = sha256(raw).hexdigest()
            manifest.write_text(json.dumps(expected))
            with self.subTest(path='strict', ending=ending), self.assertRaises(ValueError):
                check.audit_program(self.root, expected)

    def test_profile_sibling_dependency(self):
        profile = self.root / TITLE / 'patches.py'
        profile.write_text('from pathlib import Path\nimport runpy\nrunpy.run_path(str(Path(__file__).with_name("encounter.py")))\n')
        sibling = profile.with_name('encounter.py')
        sibling.write_text('import cheat_stack_fields\n')
        self.assertIn(sibling, tool_inputs.rewriter_tool_files(TOOLS.parents[1], [profile]))
