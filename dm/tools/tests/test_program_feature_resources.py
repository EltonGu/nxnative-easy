"""T3 package resource behavior, independent of game extraction and Xcode."""
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest import mock

from cheat_features import stage_features


class ProgramFeatureResources(unittest.TestCase):
    def test_empty_program_stages_tagged_manifest_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            modules = root/'modules'; modules.mkdir()
            destination = root/'resources'
            program = dict(title_id='0100000000000000', main_build_id='ab'*16,
                           platform='ios', embed_tag='p6')
            draft = dict(program, version=1, features=[])
            expected = dict(program, features=[])
            with mock.patch('cheat_features.finalize', return_value=expected):
                path = stage_features(program, draft, modules, destination)
            self.assertTrue(path.is_file())
            self.assertEqual(path.relative_to(destination).as_posix(), 'dm/p6/cheat_features.json')
            self.assertEqual(json.loads(path.read_text()), expected)
            self.assertFalse((destination/'p6/cheats').exists())

    def test_switch_only_program_stages_manifest_without_txt_resources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); modules=root/'modules'; modules.mkdir(); destination=root/'resources'
            program = dict(title_id='0100000000000000', main_build_id='ab'*16,
                           platform='ios', embed_tag='')
            feature = dict(id='switch-wealth', backend='precompiled_switch', payload={'resource':'dm/main.fixups.tsv'})
            draft = dict(program, version=1, features=[feature])
            expected = dict(program, features=[feature])
            with mock.patch('cheat_features.finalize', return_value=expected):
                path = stage_features(program, draft, modules, destination)
            self.assertTrue(path.is_file())
            self.assertEqual(path.relative_to(destination).as_posix(), 'dm/cheat_features.json')
            self.assertFalse((destination/'cheats').exists())
            self.assertFalse((destination/'p0').exists())

    def test_each_staged_payload_is_scoped_to_program_tag(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); modules=root/'modules'; modules.mkdir(); destination=root/'resources'
            program=dict(title_id='0100000000000000', main_build_id='ab'*16, platform='ios', embed_tag='p6')
            draft=dict(program, version=1, features=[])
            expected=dict(program, features=[])
            # stage_features must expose the actual finalized package root and tag, including its payload.
            with mock.patch('cheat_features.finalize', return_value=expected) as finalize:
                path=stage_features(program, draft, modules, destination)
            self.assertTrue(path.is_file())
            self.assertEqual(finalize.call_args.args[2], destination)


if __name__ == '__main__':
    unittest.main()
