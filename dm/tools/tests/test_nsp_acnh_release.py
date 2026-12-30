"""Synthetic SpeedFix release through the NSP driver, including the final archive check."""
from hashlib import sha256
import json
from pathlib import Path
import plistlib
import shutil
import sys
import types
import unittest
from unittest import mock
import zipfile

import test_nsp_multi_program as fixture
from cheat_switch import digest

sys.path.insert(0, str(fixture.REPO / 'scripts'))
import prepare_acnh_60 as acnh

nsp = fixture.nsp


class SpeedFixRelease(unittest.TestCase):
    def run_variant(self, corrupt=False):
        harness = fixture.EndToEndBuildOrder()
        harness.setUp()
        self.addCleanup(harness.doCleanups)
        bid = '11' * 16
        variant_image = b'FAST'.ljust(0xc000, b'\0')
        calls = []
        driver = nsp.main
        inputs = nsp.release_feature_inputs

        def acnh_inputs(*args, **kwargs):
            program, sources = inputs(*args, **kwargs)
            sources['subsdk0'] = sources['sdk'].with_name('subsdk0')
            shutil.copy(sources['sdk'], sources['subsdk0'])
            return program, sources

        def rewrite(cmd, **kwargs):
            out = Path(cmd[3])
            calls.append(cmd[4:])
            plan = digest(json.loads(Path(cmd[6]).read_bytes())) if len(cmd) > 6 else 'unstamped'
            (out / 'main.patched.bin').write_bytes(variant_image)
            (out / 'main.fixups.tsv').write_text(
                f'# BUILD_ID\t{bid}\n# CHEAT_PLAN\t{plan}\n# CHEAT_IMAGE\t{sha256(variant_image).hexdigest()}\n'
                '# TEXT_END\t0x4000\n# PATCH_OFF\t0x8000\n')

        def pack(cmd, log, env, **kwargs):
            modules = Path(env['PATCHED'])
            self.assertEqual(modules, Path(env['DM_IOS_VARIANT']) / 'patched')
            app = harness.tmp / 'Payload/Game.app'
            shutil.copytree(env['DM_RESOURCE_FEATURES'], app)
            sections = {b'__TEXT': []}
            for name in ('main', 'sdk', 'subsdk0'):
                shutil.copy(modules / f'{name}.fixups.tsv', app / 'dm')
                image = (modules / f'{name}.patched.bin').read_bytes()
                if name == 'main':
                    self.assertEqual(image, variant_image)
                    if corrupt:
                        image = b'SLOW' + image[4:]
                sections[b'__TEXT'].extend([(f'__dm{name}x0'.encode(), image[:0x4000]),
                                            (f'__dm{name}x1'.encode(), image[0x8000:])])
                sections[f'__DM{name}W'.encode()] = [(b'__img', image[0x4000:0x8000])]
            (app / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'Game'}))
            (app / 'Game').write_bytes(fixture.embedded_host(sections))
            with zipfile.ZipFile(cmd[-1], 'w') as archive:
                for path in app.rglob('*'):
                    if path.is_file():
                        archive.write(path, path.relative_to(harness.tmp))
            return 0

        def run(args):
            args.acnh_speedfix = harness.tmp
            stock_rewrite = nsp.rewrite

            def stock(*args, **kwargs):
                result = stock_rewrite(*args, **kwargs)
                modules = args[3]
                for suffix in ('fixups.tsv', 'patched.bin'):
                    shutil.copy(modules / ('sdk.' + suffix), modules / ('subsdk0.' + suffix))
                return result

            with mock.patch.object(nsp, 'release_feature_inputs', side_effect=acnh_inputs), \
                 mock.patch.object(nsp, 'rewrite', side_effect=stock), \
                 mock.patch.object(nsp, 'discover_sibling_programs', return_value={}), \
                 mock.patch.object(nsp, 'run', side_effect=pack):
                driver(args)

        module = types.SimpleNamespace(build_id=bytes.fromhex(bid), segments=[(0, 4)], image=bytearray(4))
        patches = {'.ips': b'IPS32\0\0\1\0\0\4FASTEEOF', '.pack': b'data'}

        def checked(path, _digest):
            return b'PATCHEOF' if path.name == 'StaticParam.pack.ips' else patches[path.suffix]

        with mock.patch.object(nsp, 'main', side_effect=run), \
             mock.patch.multiple(acnh, GAME=f'{fixture.APP:016X}', MAIN_PATCHES={bid: ''}, BCSV={},
                                 PACK_60=sha256(b'data').hexdigest(), checked=checked,
                                 subprocess=types.SimpleNamespace(run=rewrite), romfs=types.SimpleNamespace(Path=Path),
                                 nso=types.SimpleNamespace(load=lambda *_: module, NSO_ZSTD=0)):
            harness.run_provisional_collection('ios')
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:2], ['main', bid])
        self.assertEqual(len(calls[0]), 3)

    def test_speedfix_uses_release_plan_and_variant_expectation(self):
        self.run_variant()

    def test_speedfix_rejects_changed_embedded_code(self):
        with self.assertRaisesRegex(ValueError, 'section'):
            self.run_variant(corrupt=True)
