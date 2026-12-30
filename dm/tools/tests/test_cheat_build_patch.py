"""Synthetic NSO coverage for build-only instruction switches."""
import hashlib
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from test_exefs_patch import make_mod0_nso
import cheat_switch
import nso
try:
    import cheat_build_patch as backend
except ModuleNotFoundError as e:
    if e.name != 'cheat_build_patch':
        raise
    backend = None

TITLE, BID = '0100000000001234', 'ab' * 16
SUB, NOP = 0x51000400, 0xd503201f


class InstructionSwitch(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(backend, 'missing static switch backend')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / TITLE).mkdir()
        env = patch.dict(os.environ, DM_GAME=TITLE, DM_GAMES_DIR=tmp.name, DM_REWRITE_J='1')
        env.start()
        self.addCleanup(env.stop)
        self.src, self.out = root / 'main', root / 'out'
        self.src.write_bytes(make_mod0_nso([NOP, 0, SUB, 0xd65f03c0], bytes(16), BID))
        self.module = nso.read(self.src)
        self.binding = dict(module='main', build_id=BID)
        self.identity = dict(title_id=TITLE, main_build_id=BID, bindings=[self.binding])
        self.op = dict(operation='instruction_replace', module='main', region='text', width=4,
                       offset=8, expected_words=[SUB], replacement_words=[NOP])
        self.row = dict(id='hp', label='HP', identity=self.identity, source_sha256='1'*64,
                        operations=[self.op])

    def build(self, occupied=None):
        return backend.build_instruction_switch(self.row, self.src, self.out, selected_sites=occupied)

    def test_exact_switch_and_catalog(self):
        result = self.build()
        selector = result['selector']
        line = f'# CHEAT_SWITCH\t{selector:#x}\t{TITLE}\t{BID}\t{BID}\thp\tHP\n'
        self.assertIn(line, (self.out / 'main.fixups.tsv').read_text())
        self.assertEqual(result['payload_sha256'], hashlib.sha256(line.encode()).hexdigest())
        self.assertEqual(result['feature_id'], 'hp')
        self.assertEqual(result['sites'], [[8, SUB, [NOP]]])
        image = (self.out / 'main.patched.bin').read_bytes()
        self.assertEqual(image[selector], 0)
        branch, = struct.unpack_from('<I', image, 8)
        self.assertEqual(branch >> 26, 5)
        entry = 8 + (branch & 0x3ffffff)*4
        words = struct.unpack_from('<10I', image, entry)
        self.assertEqual((words[5], words[8]), (NOP, SUB))
        self.assertEqual(nso.read(self.src), self.module)
        program = dict(title_id=TITLE, main_build_id=BID, modules=[self.binding])
        rows, _ = cheat_switch.generated_catalog(program, {}, [result])
        self.assertEqual(rows[0]['sites'], result['sites'])
        for field in ('title_id', 'main_build_id', 'module_build_id', 'payload_sha256', 'selector', 'sites'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                cheat_switch.generated_catalog(program, {}, [dict(result, **{field: None})])

    def test_consistent_digest_does_not_authorize_unsafe_site(self):
        result = self.build()
        program = dict(title_id=TITLE, main_build_id=BID, modules=[self.binding])
        for sites in ([[9, SUB, [NOP]]], [[8, SUB, [NOP, 0x14000001]]], [[8, SUB, [0x14000001]]],
                      [[8, SUB, [NOP]], [12, SUB, [NOP]]], [[8, 0xd65f03c0, [NOP]]], []):
            bad = dict(result, sites=sites, group_sha256=cheat_switch.digest(['hp', 'HP', sites]))
            with self.subTest(sites=sites), self.assertRaises(backend.InstructionRefusal):
                cheat_switch.generated_catalog(program, {}, [bad])

    def test_malformed_inputs(self):
        for item in (None, 42, []):
            with self.subTest(item=item):
                with self.assertRaisesRegex(backend.InstructionRefusal, 'invalid IR'):
                    backend.build_instruction_switch(item, self.src, self.out)
                self.assertEqual(backend.validate_instruction_sites(item, self.module, set()), (False, 'invalid IR'))
        for item in (object(), float('nan')):
            with patch.dict(self.row, extra=item), self.assertRaisesRegex(backend.InstructionRefusal, 'serialization'):
                self.build()
        program = dict(title_id=TITLE, main_build_id=BID, modules=[self.binding])
        descriptor = self.build()
        for args in ((None, {}, [descriptor]), ({}, {}, [descriptor]), (dict(program, modules=[None]), {}, [descriptor]),
                     (program, {}, [None]), (program, None, [descriptor]), (program, {}, None),
                     (program, {'CHEAT_SWITCHES': []}, [descriptor])):
            with self.subTest(args=args), self.assertRaisesRegex(backend.InstructionRefusal, 'invalid'):
                cheat_switch.generated_catalog(*args)

    def test_disjoint_baseline_preserved(self):
        self.out.mkdir()
        baseline = self.out / 'main.changed.tsv'
        contents = f'# BUILD_ID\t{BID}\n0xc\t0x4\n'
        baseline.write_text(contents)
        self.assertEqual(self.build()['sites'], [[8, SUB, [NOP]]])
        self.assertEqual(baseline.read_text(), contents)
        self.assertTrue((self.out / 'main.patched.bin').is_file())

    def test_existing_profile_overlap(self):
        profile = {(TITLE, BID, BID): [('other', 'Other', [[8, SUB, [NOP]]])]}
        (self.src.parent / TITLE / 'patches.py').write_text(f'CHEAT_SWITCHES = {profile!r}\n')
        with self.assertRaisesRegex(backend.InstructionRefusal, 'conflict'):
            self.build()
        self.assertFalse((self.out / 'main.patched.bin').exists())

    def test_identity(self):
        for key, value in [('title_id', '0'*16), ('main_build_id', BID[:16]+'0'*16),
                           ('bindings', [dict(module='main', build_id='0'*32)]), ('bindings', None)]:
            with self.subTest(key=key), patch.dict(self.identity, {key: value}), self.assertRaisesRegex(
                    backend.InstructionRefusal, 'identity'):
                self.build()

    def test_static_gates(self):
        for fields, reason in [({'offset': 9}, 'alignment'), ({'offset': 0x2000}, 'text'),
                               ({'region': 'data'}, 'text'), ({'expected_words': [NOP]}, 'changed'),
                               ({'expected_words': []}, 'single'), ({'width': 8}, 'single'),
                               ({'replacement_words': [NOP, NOP]}, 'single'),
                               ({'dynamic': True}, 'static'), ({'conditions': ['x']}, 'static'),
                               ({'operation': 'branch'}, 'static'), ({'module': 'sdk'}, 'identity')]:
            with self.subTest(fields=fields), patch.dict(self.op, fields):
                ok, why = backend.validate_instruction_sites(self.row, self.module, set())
                self.assertFalse(ok)
                self.assertIn(reason, why)
        self.row['operations'].append(self.op)
        with self.assertRaisesRegex(backend.InstructionRefusal, 'single'):
            self.build()

    def test_unsafe_paths(self):
        for word in (0x14000001, 0x58000000, 0xd65f03c0, 0x110003ff, 0x11000412, 0x71000400):
            for field in ('expected_words', 'replacement_words'):
                with self.subTest(word=hex(word), field=field), patch.dict(self.op, {field: [word]}):
                    struct.pack_into('<I', self.module.image, 8, self.op['expected_words'][0])
                    ok, why = backend.validate_instruction_sites(self.row, self.module, set())
                    self.assertFalse(ok)
                    self.assertIn('preservation', why)

    def test_overlap_and_moved_words(self):
        with self.assertRaisesRegex(backend.InstructionRefusal, 'conflict'):
            self.build({('main', 8)})
        self.out.mkdir()
        changed = self.out / 'main.changed.tsv'
        changed.write_text(f'# BUILD_ID\t{BID}\n0x4\t0x8\n')
        with self.assertRaisesRegex(backend.InstructionRefusal, 'changed'):
            self.build()
        changed.write_text('# BUILD_ID\tbad\n')
        with self.assertRaisesRegex(backend.InstructionRefusal, 'metadata'):
            self.build()
        self.assertFalse((self.out / 'main.patched.bin').exists())
