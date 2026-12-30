"""The iOS packager's production table-copy step, with synthetic files and no game or SDK."""
import os
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]


class IpaTables(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin', 'stage_resources.sh uses Apple cp -c and rsync')
    def test_filtered_resources_preserve_cached_app(self):
        import json
        from hashlib import sha256
        tools = REPO / 'dm/ios/tools'
        app = self.root / 'DmIOS.app'
        raw = self.root / 'raw'
        raw.mkdir()
        (raw / 'raw.txt').write_text('unreviewed')
        (self.root / 'Gen').mkdir()
        rom = self.root / 'rom'
        rom.mkdir()
        (rom / 'marker').touch()
        (self.tables / 'shader').write_text('shader')
        sentinels = ['Info.plist', 'DmIOS', 'dm/main.fixups.tsv', 'dm/p6/main.fixups.tsv', 'dm/programs.txt']
        for name in sentinels + ['cheats/stale.txt', 'dm/p3/cheat_features.json']:
            (app / name).parent.mkdir(parents=True, exist_ok=True)
            (app / name).write_text(name)
        for step, tags in enumerate([[''], [''], ['p0', 'p6'], ['p0', 'p6']]):
            features = self.root / f'features {step}'
            table = self.root / 'programs.tsv'
            table.write_text(''.join(f'{t[1:]}\t{rom}\tmarker\t{self.tables}\tgl\n' for t in tags if t))
            for tag in tags:
                manifest = features / 'dm' / tag / 'cheat_features.json'
                manifest.parent.mkdir(parents=True)
                files = {}
                if step in (0, 2) and tag != 'p0':
                    payload = features / tag / 'cheats/0123456789ABCDEF.txt'
                    payload.parent.mkdir(parents=True)
                    payload.write_text('filtered')
                    files['cheats/' + payload.name] = sha256(payload.read_bytes()).hexdigest()
                manifest.write_text(json.dumps(dict(embed_tag=tag, files=files, platform='ios', features=[])))
            env = dict(os.environ, PLATFORM_NAME='iphoneos', SRCROOT=str(self.root), TARGET_BUILD_DIR=str(self.root),
                       UNLOCALIZED_RESOURCES_FOLDER_PATH=app.name, DM_COPY_GAME_RESOURCES='YES', DM_COPY_ROMFS='YES')
            (self.root / 'Gen/resources.env').write_text(
                f'DM_RESOURCE_ROMFS="{rom}"\nDM_RESOURCE_MARKER=marker\nDM_RESOURCE_SHADERS="{self.tables}"\n'
                f'DM_RESOURCE_MSLDIR=gl\nDM_RESOURCE_AOC=\nDM_RESOURCE_PROGRAMS="{table if tags[0] else ""}"\n'
                f'DM_RESOURCE_CHEATS="{raw}"\nDM_RESOURCE_FEATURES="{features}"\n')
            result = subprocess.run(['bash', tools / 'stage_resources.sh'], cwd=self.root, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in sentinels:
                self.assertTrue((app / name).is_file(), name)
                self.assertEqual((app / name).read_text(), name)
            for tag in tags:
                self.assertEqual((app / 'msl' / tag / 'gl/shader').read_text(), 'shader')
            def owned(folder):
                return {p.relative_to(folder): p.read_bytes() for p in folder.rglob('*') if p.is_file()
                        and (p.name == 'cheat_features.json' or p.parent.name == 'cheats')}
            self.assertEqual(owned(app), owned(features))
        stale = features / 'p6/cheats/raw.txt'
        stale.parent.mkdir(parents=True)
        stale.write_text('raw')
        result = subprocess.run(['bash', tools / 'stage_resources.sh'], cwd=self.root, env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((app / 'p6/cheats/raw.txt').exists())

    @unittest.skipUnless(sys.platform == 'darwin', 'stage_resources.sh uses Apple cp -c and rsync')
    def test_prepared_xcode_certifies_linked_programs_after_copy(self):
        import json
        import plistlib
        from dm.tools.tests.test_nsp_multi_program import embedded_host

        tools = REPO / 'dm/ios/tools'
        ios = self.root / 'ios'
        (ios / 'Gen').mkdir(parents=True)
        rom = self.root / 'rom'
        rom.mkdir()
        (rom / 'marker').touch()
        app = self.root / 'Game.app'
        app.mkdir()
        features = self.root / 'features'
        expected = self.root / 'expected.json'
        audit = self.root / 'policy.json'
        programs = self.root / 'programs.tsv'
        programs.write_text(f'0\t{rom}\tmarker\t{rom}\tnone\n6\t{rom}\tmarker\t{rom}\tnone\n')
        manifests, records = [], []
        sections = {b'__TEXT': []}
        (app / 'dm').mkdir()
        (app / 'dm/programs.txt').write_text('0\n6\n')
        (app / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'Game'}))
        for tag in ('p0', 'p6'):
            manifest = json.loads(self.finalized_empty(features, tag).read_text())
            manifests.append(manifest)
            from cheat_ir import audit_summary
            report = dict(version=1, program=manifest, records=[], candidate_notes=[],
                          summary=dict(audit_summary([]), package_mode='candidate'))
            records.append(report)
            output = app / 'dm' / tag
            output.mkdir()
            (output / 'main.fixups.tsv').write_bytes((self.patched / 'main.fixups.tsv').read_bytes())
            sections[b'__TEXT'].append((f'__dm{tag}mainx0'.encode(), bytes(0x4000)))
            sections[f'__DM{tag}mainW'.encode()] = [(b'__img', bytes(0x4000))]
        (app / 'Game').write_bytes(embedded_host(sections))
        expected.write_text(json.dumps({'programs': manifests}))
        audit.write_text(json.dumps({'programs': records}))
        env = dict(os.environ, PLATFORM_NAME='iphoneos', SRCROOT=str(ios), TARGET_BUILD_DIR=str(self.root),
                   UNLOCALIZED_RESOURCES_FOLDER_PATH=app.name, DM_COPY_GAME_RESOURCES='YES', DM_COPY_ROMFS='YES',
                   DM_RESOURCE_FEATURES=str(features), DM_RESOURCE_FEATURES_EXPECTED=str(expected),
                   DM_RESOURCE_FEATURES_AUDIT=str(audit), DM_RESOURCE_FEATURES_MODE='candidate')
        subprocess.run(['python3', tools / 'gen_resources.py', ios, rom, 'marker', rom, 'none', '',
                        self.root / 'derived', rom / 'chain.h', '', programs], env=env, check=True)
        paths = (ios / 'Gen/resources.env').read_text()
        # The later Xcode build has only the generated configuration, not the NSP caller's environment.
        for name in tuple(env):
            if name.startswith('DM_RESOURCE_FEATURES'):
                env.pop(name)
        def stage():
            return subprocess.run(['bash', tools / 'stage_resources.sh'], env=env, capture_output=True, text=True)
        result = stage()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((app / 'dm/p6/cheat_features.json').is_file())
        (ios / 'Gen/resources.env').write_text(paths + 'DM_RESOURCE_FEATURES_MODE=production\n')
        self.assertIn('wrong cheat audit mode', stage().stderr)
        (ios / 'Gen/resources.env').write_text(paths)
        audit.unlink()
        self.assertIn('policy.json', stage().stderr)
        audit.write_text(json.dumps({'programs': records}))
        expected.unlink()
        self.assertIn('Missing expected cheat manifest', stage().stderr)
        expected.write_text(json.dumps({'programs': manifests}))
        fixups = app / 'dm/p6/main.fixups.tsv'
        original_fixups = fixups.read_bytes()
        fixups.write_text('changed after preparation')
        self.assertIn('changed fixups main', stage().stderr)
        fixups.write_bytes(original_fixups)
        sections[b'__DMp6mainW'] = [(b'__img', b'X' + bytes(0x3fff))]
        (app / 'Game').write_bytes(embedded_host(sections))
        self.assertIn('changed embedded section __DMp6mainW,__img', stage().stderr)

    def finalized_empty(self, features, tag):
        from unittest.mock import patch
        from hashlib import sha256
        with patch.object(sys, 'path', [str(REPO / 'dm/tools'), *sys.path]):
            import cheat_features, cheat_switch, tool_inputs
            bid = '0123456789abcdef' * 2
            program = dict(title_id='0100000000000000', main_build_id=bid, platform='ios', embed_tag=tag)
            main = self.root / 'main'
            main.write_bytes(b'NSO0' + bytes(60) + bytes.fromhex(bid) + bytes(16))
            draft, _ = cheat_features.prepare(program, {'main': main}, {}, [])
            plan = cheat_switch.digest(tool_inputs.switch_inputs(draft))
            image = bytes(0x8000)
            (self.patched / 'main.patched.bin').write_bytes(image)
            (self.patched / 'main.fixups.tsv').write_text(
                f'# BUILD_ID\t{bid}\n# CHEAT_PLAN\t{plan}\n# CHEAT_IMAGE\t{sha256(image).hexdigest()}\n'
                '# TEXT_END\t0x4000\n# PATCH_OFF\t-1\n# FILE_IMAGE_LEN\t0x8000\n')
            return cheat_features.stage_features(program, draft, self.patched, features)

    def test_unsigned_maps_exclude_raw_and_cached_txt(self):
        script = (REPO / 'dm/ios/tools/build_ipa.sh').read_text()
        block = script[script.index('# Ship the compiled cheats'):script.index('MOD_LINES=$(mod_maps)')]
        raw = self.root / 'raw'
        raw.mkdir()
        (raw / 'stale.txt').touch()
        features = self.root / 'features'
        self.finalized_empty(features, '')
        app = self.root / 'Game.app'
        (app / 'cheats').mkdir(parents=True)
        (app / 'cheats/cached.txt').touch()
        env = dict(os.environ, APP=str(app), P='Payload/Game.app', DM_CHEATS_DIR=str(raw),
                   DM_RESOURCE_FEATURES=str(features), RP='')
        result = subprocess.run(['bash', '-c', 'set -eu\nt() { :; }\ndie() { exit 1; }\nMAPS=("$P=$APP")\n' + block
                                 + 'printf "%s\\n" "${MAPS[@]}"'], cwd=REPO/'dm/ios', env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f'Payload/Game.app={app}'])
        self.assertFalse((app / 'cheats').exists())
        self.assertTrue((app / 'dm/cheat_features.json').exists())

    def test_unsigned_tagged_payload_survives_skipped_program_directory(self):
        import json
        import zipfile
        from hashlib import sha256
        script = (REPO / 'dm/ios/tools/build_ipa.sh').read_text()
        block = script[script.index('# Ship the compiled cheats'):script.index('MOD_LINES=$(mod_maps)')]
        table = self.root / 'programs.tsv'
        table.write_text('# program\n0\trom\tmarker\tshader\tgl\n6\trom\tmarker\tshader\tgl\n')
        app = self.root / 'Game.app'
        (app / 'p0/cheats').mkdir(parents=True)
        (app / 'p0/cheats/raw.txt').touch()
        features = self.root / 'features'
        payload = features / 'p6/cheats/0123456789ABCDEF.txt'
        payload.parent.mkdir(parents=True)
        payload.write_bytes(b'filtered')
        for tag in ('p0', 'p6'):
            if tag == 'p0':
                self.finalized_empty(features, tag)
                continue
            files = {'cheats/' + payload.name: sha256(payload.read_bytes()).hexdigest()}
            manifest = features / 'dm' / tag / 'cheat_features.json'
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps(dict(platform='ios', embed_tag=tag, files=files)))
        out = self.root / 'out.ipa'
        env = dict(os.environ, APP=str(app), P='Payload/Game.app', RP=str(table), OUT=str(out),
                   DM_RESOURCE_FEATURES=str(features), DM_CHEATS_DIR=str(app / 'p0/cheats'))
        result = subprocess.run(['bash', '-c', 'set -eu\ndie() { exit 1; }\nMAPS=("$P=$APP")\n' + block +
                                 'python3 tools/pack_ipa.py "$OUT" --skip "$P/p0" --skip "$P/p6" "${MAPS[@]}"'],
                                cwd=REPO/'dm/ios', env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(out) as archive:
            self.assertEqual({p: archive.read(p) for p in archive.namelist() if not p.endswith('/')},
                             {'Payload/Game.app/' + str(p.relative_to(features)): p.read_bytes()
                              for p in features.rglob('*') if p.is_file()})

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.profile, self.patched, self.tables = [self.root / n for n in ('profile', 'patched', 'tables')]
        for p in (self.profile, self.patched, self.tables): p.mkdir()
        for name in ('shader_map.tsv', 'c1_full.tsv'):
            (self.profile / name).write_text(name + '\n')
        for suffix in ('fixups', 'gates', 'cuts', 'obs'):
            (self.patched / f'main.{suffix}.tsv').write_text(suffix + '\n')

    def stage(self, api, setup=''):
        script = (REPO / 'dm/ios/tools/build_ipa.sh').read_text()
        start = script.index('program_tables() {')
        end = script.index('\n}', start) + 2
        env = {k: v for k, v in os.environ.items() if k != 'DM_PYTHON'}
        env.update(GD=str(self.profile), PATCHED=str(self.patched), TD=str(self.tables),
                   GFXAPI=api, DM=str(REPO / 'dm'), GAME='test', VNACP='absent')
        # Settings generation is outside this test. All table copies use the real cp.
        helpers = 'set -u\ndie() { echo "FAIL: $*"; exit 1; }\nt() { echo "$*"; }\npython3() { :; }\n'
        return subprocess.run(['bash', '-c', helpers + setup + script[start:end] + '\nprogram_tables\n'],
                              env=env, capture_output=True, text=True)

    def test_generated_resource_env_keeps_empty_feature_stage_independent_of_txt(self):
        ios = self.root/'ios'
        (ios/'Gen').mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            features = Path(tmp)/'features'
            features.mkdir()
            (self.profile/'raw.txt').touch()
            env = dict(os.environ, DM_RESOURCE_FEATURES=str(features), DM_CHEATS_DIR=str(self.profile),
                       USER='test', GAME='0100000000000000')
            subprocess.run(['python3', str(REPO/'dm/ios/tools/gen_resources.py'), str(ios),
                            str(self.root/'romfs'), 'marker', str(self.root/'msl'), 'b-test', '',
                            str(self.root/'derived'), str(REPO/'dm/gfx/nvn/dmsh_chain.h')],
                           env=env, check=True, capture_output=True)
            resources = (ios/'Gen/resources.env').read_text()
            self.assertIn(f'DM_RESOURCE_FEATURES={features}', resources)
            self.assertIn("DM_RESOURCE_CHEATS=''", resources)

    def test_no_recorded_seed_is_optional_for_every_api(self):
        for api in ('nvn', 'vulkan', 'gl'):
            with self.subTest(api=api):
                result = self.stage(api)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual((self.tables / 'shader_map.tsv').read_bytes(), b'shader_map.tsv\n')
                self.assertFalse((self.tables / 'pso_manifest.tsv').exists())
                self.assertIn('pso_manifest.tsv', result.stdout)

    def test_recorded_seed_is_preserved_for_every_api(self):
        seed = b'# recorded list\nS\t1234567890abcdef\tvertex\nC\tabcdef1234567890\n'
        (self.profile / 'pso_manifest.tsv').write_bytes(seed)
        for api in ('nvn', 'vulkan', 'gl'):
            with self.subTest(api=api):
                result = self.stage(api)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual((self.tables / 'pso_manifest.tsv').read_bytes(), seed)

    def test_gzipped_seed_is_preferred_over_plain_for_every_api(self):
        import gzip
        (self.profile / 'pso_manifest.tsv').write_bytes(b'C\tplain\n')
        gz = gzip.compress(b'C\tgzipped\n', compresslevel=6, mtime=0)
        (self.profile / 'pso_manifest.tsv.gz').write_bytes(gz)
        for api in ('nvn', 'vulkan', 'gl'):
            with self.subTest(api=api):
                (self.tables / 'pso_manifest.tsv').unlink(missing_ok=True)
                (self.tables / 'pso_manifest.tsv.gz').unlink(missing_ok=True)
                result = self.stage(api)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual((self.tables / 'pso_manifest.tsv.gz').read_bytes(), gz)
                self.assertFalse((self.tables / 'pso_manifest.tsv').exists())

    def test_missing_required_shader_map_fails_for_nvn_only(self):
        (self.profile / 'shader_map.tsv').unlink()
        self.assertNotEqual(self.stage('nvn').returncode, 0)
        for api in ('vulkan', 'gl'):
            with self.subTest(api=api):
                result = self.stage(api)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertFalse((self.tables / 'shader_map.tsv').exists())

    def test_missing_required_nvn_constants_still_fails(self):
        (self.profile / 'c1_full.tsv').unlink()
        self.assertNotEqual(self.stage('nvn').returncode, 0)

    def test_shaderless_program_does_not_stage_shader_tables(self):
        result = self.stage('none')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.tables / 'main.fixups.tsv').is_file())
        self.assertFalse((self.tables / 'shader_map.tsv').exists())
        self.assertFalse((self.tables / 'c1_full.tsv').exists())

    def test_seed_copy_failure_still_fails(self):
        (self.profile / 'pso_manifest.tsv').write_text('C\t1234567890abcdef\n')
        # A present seed must not silently disappear when the destination refuses writes.
        result = self.stage('nvn', 'cp() { for arg in "$@"; do case "$arg" in */pso_manifest.tsv) return 1;; esac; done; command cp "$@"; }\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FAIL:', result.stdout)

    def test_c1_header_check_accepts_clean_and_legacy_headers_only(self):
        script = (REPO / 'dm/ios/tools/build_ipa.sh').read_text()
        line = next(ln.strip().removesuffix('; fi') for ln in script.splitlines() if 'c1_full.tsv' in ln and 'grep' in ln)
        env = dict(os.environ, GD=str(self.profile), V='0123456789ab', IN='aaaaaaaaaaaa')
        def check(header):
            (self.profile / 'c1_full.tsv').write_text(header)
            return subprocess.run(['bash', '-c', f'die() {{ exit 1; }}\n{line}\n'], env=env, capture_output=True, text=True).returncode
        self.assertEqual(check('# chain b-0123456789ab inputs aaaaaaaaaaaa\n'), 0)
        self.assertEqual(check('# chain b-0123456789ab inputs aaaaaaaaaaaa 2026-11-01T21:36:26+00:00\n'), 0)
        self.assertNotEqual(check('# chain b-0123456789ab inputs aaaaaaaaaaaa0\n'), 0)
        self.assertNotEqual(check('# chain b-0123456789ab inputs bbbbbbbbbbbb\n'), 0)

    def test_arm32_tables_stage_without_gates_including_bracketed_paths(self):
        patched = self.root / 'Game [0100EA80032EA000]' / 'patched'
        patched.mkdir(parents=True)
        for mod in ('main', 'sdk'):
            (patched / f'{mod}.fixups.tsv').write_text('# ARCH\t32\n# TEXT_END\t4000\n')
        self.patched = patched
        result = self.stage('nvn')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for mod in ('main', 'sdk'):
            self.assertEqual((self.tables / f'{mod}.fixups.tsv').read_text(), '# ARCH\t32\n# TEXT_END\t4000\n')
        self.assertFalse((self.tables / 'main.gates.tsv').exists())
        # Optional extra tables are still copied when present on an ARM32 folder.
        (patched / 'main.cuts.tsv').write_text('cuts\n')
        result = self.stage('nvn')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.tables / 'main.cuts.tsv').read_text(), 'cuts\n')

    def test_64bit_tables_still_require_gates(self):
        (self.patched / 'main.gates.tsv').unlink()
        result = self.stage('nvn')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('copy rewriter tables', result.stdout)

    def test_check_program_validates_arm32_and_arm64_module_sets(self):
        script = (REPO / 'dm/ios/tools/build_ipa.sh').read_text()
        start = script.index('check_program() {')
        end = script.index('\n}', start) + 2
        helpers = (
            'set -u\n'
            'die() { echo "FAIL: $*"; exit 1; }\n'
            't() { :; }\n'
            'python3() {\n'
            '  if [ "${2:-}" = modules ]; then echo "main sdk"; return 0; fi\n'
            '  return 0\n'
            '}\n'
        )
        def run_check(patched):
            env = {k: v for k, v in os.environ.items() if k != 'DM_PYTHON'}
            env.update(PATCHED=str(patched), ROMFS='unused', MARKER='unused',
                       GFXAPI='none', DM=str(REPO / 'dm'), GAME='test', GD=str(self.profile))
            return subprocess.run(['bash', '-c', helpers + script[start:end] + '\ncheck_program\n'],
                                  env=env, capture_output=True, text=True)

        arm32 = self.root / 'arm32 [0100EA80032EA000]'
        arm32.mkdir()
        for mod in ('main', 'sdk'):
            (arm32 / f'{mod}.fixups.tsv').write_text('# ARCH\t32\n')
            for ext in ('bin', 'tr.bin', 'tr.idx'):
                (arm32 / f'{mod}.{ext}').write_bytes(b'x')
        res = run_check(arm32)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        for ext in ('bin', 'tr.bin', 'tr.idx', 'fixups.tsv'):
            with self.subTest(missing=f'sdk.{ext}'):
                p = arm32 / f'sdk.{ext}'
                saved = p.read_bytes()
                p.unlink()
                try:
                    self.assertNotEqual(run_check(arm32).returncode, 0)
                finally:
                    p.write_bytes(saved)

        # ARCH 32 fixups must not pass on a stale 64-bit .patched.bin alone.
        for ext in ('bin', 'tr.bin', 'tr.idx'): (arm32 / f'sdk.{ext}').unlink()
        (arm32 / 'sdk.patched.bin').write_bytes(b'x')
        self.assertNotEqual(run_check(arm32).returncode, 0)

        # 64-bit fixups must require .patched.bin and reject ARM32 files alone.
        arm64 = self.root / 'arm64'
        arm64.mkdir()
        for mod in ('main', 'sdk'):
            (arm64 / f'{mod}.fixups.tsv').write_text('# TEXT_END\t4000\n')
            (arm64 / f'{mod}.patched.bin').write_bytes(b'x')
        res = run_check(arm64)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        (arm64 / 'sdk.patched.bin').unlink()
        for ext in ('bin', 'tr.bin', 'tr.idx'): (arm64 / f'sdk.{ext}').write_bytes(b'x')
        self.assertNotEqual(run_check(arm64).returncode, 0)


if __name__ == '__main__': unittest.main()
