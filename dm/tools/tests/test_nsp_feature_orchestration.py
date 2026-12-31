"""Release feature selection and package orchestration regression tests."""
import ast, contextlib, hashlib, io, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
import build_ipa_from_nsp as nsp
from cheat_orchestration import resolve_feature_txt

def nso(bid):
    image=bytearray(0x100); image[:4]=b'NSO0'; image[0x40:0x60]=bytes.fromhex(bid*16); return bytes(image)
class ReleaseFeatureOrchestrationTests(unittest.TestCase):
 def test_normal_cli_selects_candidate_mode_with_production_default(self):
  self.assertEqual(nsp.parse_args([]).cheat_package_mode, 'production')
  self.assertEqual(nsp.parse_args(['--cheat-package-mode', 'candidate']).cheat_package_mode, 'candidate')
  with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
   nsp.parse_args(['--cheat-package-mode', 'unknown'])

 def test_all_build_preparation_paths_pass_selected_package_mode(self):
  tree = ast.parse(Path(nsp.__file__).read_text())
  calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
           and isinstance(node.func, ast.Name) and node.func.id == 'prepare_release_features']
  self.assertCountEqual([ast.unparse(call.args[0]) for call in calls],
                        ['feature_program'] * 3 + ['tagged_program'] * 2)
  for call in calls:
   with self.subTest(line=call.lineno):
    keywords = {keyword.arg: keyword.value for keyword in call.keywords}
    self.assertEqual(ast.unparse(keywords['source_discovery']), 'source_discovery')
    self.assertIn('package_mode', keywords)
    self.assertEqual(ast.unparse(keywords['package_mode']), 'cheat_package_mode')

 def test_prepare_xcode_keeps_each_modes_feature_and_module_paths_separate(self):
  # Reuse the synthetic NSP fixture but stop at the Xcode packer boundary.
  from dm.tools.tests import test_nsp_multi_program as multi
  fixture = multi.EndToEndBuildOrder()
  self.addCleanup(fixture.doCleanups)
  fixture.setUp()
  main, parse_args = nsp.main, nsp.parse_args
  prepared, emitted, modules = {}, {}, {}

  def record_preparation(*args, **kwargs):
   program, resource, selection = args[0], args[5], args[6]
   prepared[kwargs['package_mode'], program.get('embed_tag', 'main')] = (
       resource, kwargs['expected_path'], selection)
   return prepare(*args, **kwargs)

  prepare = nsp.prepare_release_features
  for mode in ('production', 'candidate'):
   def record_xcode(cmd, log, *, env):
    self.assertEqual(cmd[-1], '--prepare-xcode')
    resource = Path(env['DM_RESOURCE_FEATURES'])
    expected = Path(env['DM_RESOURCE_FEATURES_EXPECTED'])
    self.assertEqual(env['DM_RESOURCE_FEATURES_MODE'], mode)
    policy = json.loads(Path(env['DM_RESOURCE_FEATURES_AUDIT']).read_text())
    self.assertEqual([r['program']['embed_tag'] for r in policy['programs']], ['p0', 'p6'])
    self.assertEqual([r['summary']['package_mode'] for r in policy['programs']], [mode, mode])
    emitted[mode] = resource, expected
    rows = [row.split('\t') for row in Path(env['PROGRAMS_TSV']).read_text().splitlines()
            if row and not row.startswith('#')]
    modules[mode] = {int(row[0]): Path(row[2]) for row in rows}
    self.assertEqual(Path(env['PATCHED']), modules[mode][0])

   def run_main(args):
    with mock.patch.object(nsp, 'run', side_effect=record_xcode):
     return main(args)

   mode_flags = [] if mode == 'production' else ['--cheat-package-mode', mode]
   with mock.patch.object(multi, 'nsp', nsp), mock.patch.dict(nsp.os.environ), \
        mock.patch.object(nsp, 'parse_args', side_effect=lambda argv: parse_args([
            *argv, '--prepare-xcode', '--keep-extracted', *mode_flags])), \
        mock.patch.object(nsp, 'main', side_effect=run_main), \
        mock.patch.object(nsp, 'prepare_release_features', side_effect=record_preparation), \
        mock.patch('dm.ios.tools.xcode_projects.register_project'), \
        mock.patch.dict(sys.modules, xcode_projects=sys.modules['dm.ios.tools.xcode_projects']):
    fixture.run_provisional_collection('ios')

  for tag in ('main', 'p0', 'p6'):
   for kind, prod, candidate in zip(('resources', 'expected', 'selection'),
                                    prepared['production', tag], prepared['candidate', tag]):
    with self.subTest(program=tag, path=kind):
     self.assertNotEqual(prod, candidate)
  for kind, prod, candidate in zip(('resources', 'expected'), emitted['production'], emitted['candidate']):
   with self.subTest(program='combined', path=kind):
    self.assertNotEqual(prod, candidate)
  for index in (0, 6):
   with self.subTest(program=index, path='rewritten modules'):
    self.assertNotEqual(modules['production'][index], modules['candidate'][index])
    for paths in modules.values():
     self.assertTrue((paths[index] / 'main.patched.bin').is_file())
  for mode, (resources, expected) in emitted.items():
   with self.subTest(mode=mode):
    for tag in ('p0', 'p6'):
     self.assertTrue((resources / 'dm' / tag / 'cheat_features.json').is_file())
    staged = [json.loads((resources / 'dm' / tag / 'cheat_features.json').read_text())
              for tag in ('p0', 'p6')]
    self.assertEqual(json.loads(expected.read_text()), {'programs': staged})

 def test_acnh_variants_keep_each_modes_rewritten_modules(self):
  def fake_payload(game, patched, speedfix, staged, env, *, selection_file):
   (staged / 'patched').mkdir(parents=True)
   (staged / 'patched/main.patched.bin').write_bytes(selection_file.read_bytes())

  with tempfile.TemporaryDirectory() as t, mock.patch('prepare_acnh_60.prepare_payload', side_effect=fake_payload), \
       mock.patch.object(nsp, 'PROG'):
   work = Path(t)
   selection = work / 'selection.json'
   selection.write_bytes(b'production')
   production = nsp.prepare_acnh_ios_variant(work, 'v1', None, None, None, {}, selection)
   selection.write_bytes(b'candidate')
   candidate = nsp.prepare_acnh_ios_variant(work, 'v1', None, None, None, {}, selection,
                                            package_mode='candidate')
   self.assertNotEqual(production, candidate)
   self.assertEqual((production / 'patched/main.patched.bin').read_bytes(), b'production')
   self.assertEqual((candidate / 'patched/main.patched.bin').read_bytes(), b'candidate')

 def test_normal_wrapper_forwards_explicit_package_mode(self):
  with mock.patch('cheat_orchestration.prepare_release_features', return_value='prepared') as prepare:
   result = nsp.prepare_release_features({}, {}, {}, None, 'modules', 'resources', 'selection',
       lambda *_: None, package_mode='candidate')
  self.assertEqual(result, 'prepared')
  self.assertEqual(prepare.call_args.kwargs['package_mode'], 'candidate')

 def test_production_source_map_uses_exefs_modules_and_nro_inputs(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t); exefs,patched,nro=root/'exefs',root/'patched',root/'nros'; exefs.mkdir();patched.mkdir();nro.mkdir();(exefs/'main').write_bytes(nso('1'));(exefs/'sdk').write_bytes(nso('2')); (nro/'nro484.nro').write_bytes(b'NRO0'+bytes(252)); p=mock.Mock();p.dir=root/'profile';p.id='0100ABCD';p.title_id=0x0100ABCD;p.modules_in.return_value=['main','sdk'];game=root/'game';(game/'ExeFS').mkdir(parents=True);(game/'ExeFS/main').write_bytes(nso('1'))
   with mock.patch.object(nsp,'collect_nros',return_value={'nro484':nro/'nro484.nro'}),mock.patch.object(nsp,'pg',mock.Mock(aarch64=lambda p:True),create=True):
    program,sources=nsp.release_feature_inputs('python',root,0x0100ABCD,game,p,patched,root/'work',{},root,'ios',[],mock.Mock(),nro_dir=nro)
   self.assertEqual(set(sources),{'main','sdk','nro484'});self.assertEqual(program['platform'],'ios')
 def test_prepare_program_writes_selection_before_rewrite_and_stages_manifest(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);source=root/'main';source.write_bytes(nso('1'));output=root/'patched';output.mkdir();(output/'main.fixups.tsv').write_text('# BUILD_ID '+'1'*16+'\n# CHEAT_PLAN '+'0'*64+'\n');(output/'main.patched.bin').write_bytes(b'patched');(output/'main.changed.tsv').write_text('');selection=root/'selection.json';destination=root/'resources';events=[]
   def rewrite(path,digest):events.append(('rewrite',json.loads(path.read_text()),digest))
   program={'title_id':'010000000000ABCD','main_build_id':'1'*16+'0'*16,'platform':'mac'}
   with mock.patch('cheat_features.stage_features') as stage,mock.patch('cheat_package_check.audit_program',return_value={'mode':'strict'}) as audit:
    def staged(program,draft,modules,resources): manifest=resources/'dm'/'cheat_features.json';manifest.parent.mkdir(parents=True);manifest.write_text(json.dumps({k:v for k,v in draft.items() if not k.startswith('_')}));return manifest
    stage.side_effect=staged;result=nsp.prepare_release_features(program,{'main':source},{},None,output,destination,selection,rewrite,audit_root=root/'packed',expected_path=root/'expected')
   self.assertEqual(events[0][2],hashlib.sha256(selection.read_bytes()).hexdigest());self.assertTrue((destination/'dm/cheat_features.json').is_file());audit.assert_called_once()
 def test_bad_utf8_txt_is_audited_and_excluded_before_selection(self):
  with tempfile.TemporaryDirectory() as t:
   root = Path(t)
   source = root/'main'
   source.write_bytes(nso('1'))
   txt = root/('1'*16+'.txt')
   txt.write_bytes(b'\xef\xbb\xbf[Good]\n04000000 00000004 00000001\n[Bad\xff]\n')
   program = dict(title_id='010000000000ABCD', main_build_id='1'*16+'0'*16, platform='mac')
   diagnostics = []
   with mock.patch('cheat_features.finalize', side_effect=lambda draft, *_: {
       k: v for k, v in draft.items() if not k.startswith('_')}):
    result = nsp.prepare_release_features(program, {'main':source}, {}, txt, root/'patched', root/'resources',
        root/'selection.json', lambda *_: None, diagnostic=diagnostics.append)
   self.assertTrue((root/'selection.json').exists())
   self.assertEqual(result['expected']['features'], [])
   self.assertEqual(result['expected']['files'], {})
   self.assertEqual(result['inventory']['source_count'], 1)
   self.assertEqual(result['audit']['disposition_counts'], {'unsupported': 1})
   report = json.loads((root/'resources.audit.json').read_text())
   self.assertEqual(report['program']['main_build_id'], program['main_build_id'])
   self.assertEqual(report['summary']['by_status'], {'unsupported-static': 1})
   self.assertEqual(report['summary']['retained'], 0)
   rejection, = report['records']
   self.assertFalse(rejection['retained'])
   self.assertEqual(rejection['source_sha256'], hashlib.sha256(txt.read_bytes()).hexdigest())
   self.assertIn(txt.name, rejection['reason'])
   self.assertIn('invalid UTF-8', rejection['reason'])
   self.assertIn(rejection['reason'], diagnostics[0])
   self.assertIn('No source effects were packaged', diagnostics[0])
 def test_exact_build_txt_resolution_is_case_insensitive_and_rejects_ambiguity(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t); bid='ABCDEF0123456789'; (root/(bid.lower()+'.TXT')).write_bytes(b'one')
   self.assertEqual(resolve_feature_txt(root,bid),root/(bid.lower()+'.TXT'))
   with mock.patch('cheat_orchestration.Path.iterdir',return_value=[root/(bid.lower()+'.TXT'),root/(bid.lower()+'.TXT')]):
    with self.assertRaisesRegex(ValueError,'ambiguous cheat TXT'): resolve_feature_txt(root,bid)
 def test_final_output_audit_runs_for_mac_cached_packager_return(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);resources=root/'Resources';resources.mkdir();calls=[]
   def auditor(path,expected):calls.append((path,expected));return {'mode':'strict'}
   result=nsp.audit_release_output(resources,{'programs':[]},auditor);self.assertEqual(calls,[(resources,{'programs':[]})]);self.assertEqual(result['mode'],'strict')
if __name__=='__main__': unittest.main()
