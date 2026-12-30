import tempfile
import unittest
from pathlib import Path

from cheat_package_check import audit


BID = "C581C65CD5743ADF"


class TestCheatPackageCheck(unittest.TestCase):
    def make(self, files):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    def test_external_txt_only(self):
        root = self.make({f"cheats/{BID}.txt": "[HP]\n04000000 00000000\n"})
        result = audit(root, BID)
        self.assertEqual(result["mode"], "external TXT")
        self.assertEqual(result["txt_count"], 1)

    def test_builtin_switch_only(self):
        root = self.make({"dm/nro.fixups.tsv": f"# CHEAT_SWITCH\t0x100\t0100FE500D0CA000\t{BID}0000000000000000\t{BID}0000000000000000\thp\tInfinite HP\n"})
        result = audit(root, BID)
        self.assertEqual(result["mode"], "built-in CHEAT_SWITCH")
        self.assertEqual(result["switch_count"], 1)

    def test_empty_package(self):
        result = audit(self.make({}), BID)
        self.assertEqual(result["mode"], "none")

    def test_other_build_txt_fails(self):
        root = self.make({"cheats/AAAAAAAAAAAAAAAA.txt": "[HP]\n"})
        with self.assertRaisesRegex(ValueError, "another build"):
            audit(root, BID)

    def test_switch_build_mismatch_fails(self):
        root = self.make({"dm/main.fixups.tsv": "# CHEAT_SWITCH\t0x100\t0100FE500D0CA000\tAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\tBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB\thp\tHP\n"})
        with self.assertRaisesRegex(ValueError, "main build mismatch"):
            audit(root, BID)

    def test_corrupt_binding(self):
        import json, os, struct, subprocess, sys
        from unittest.mock import patch
        import cheat_features as cf, cheat_package_check as check, tool_inputs
        from test_exefs_patch import make_mod0_nso
        from test_nso import make_nro
        from test_cheat_switch import MAIN, MODULE, TITLE, IMAGE
        from hashlib import sha256
        root = self.make({'cheats/' + MAIN[:16] + '.txt': '[Coins]\n04000000 00005000 00000064\n',
                          'cheats/' + MAIN[:16] + '.meta.tsv': 'name\tsection\nCoins\tMoney\n'})
        txt = root / 'cheats' / (MAIN[:16]+'.txt')
        rows = cf.read_txt(txt)
        dm = root / 'dm'
        dm.mkdir()
        (root / TITLE).mkdir()
        (root / 'main').write_bytes(make_mod0_nso([0xd503201f, 0, 0xd4000021, 0xd65f03c0], b'', MAIN,
                                                 ro_off=0x4000, data_off=0x5000))
        ro = bytearray(0x80)
        struct.pack_into('<4si', ro, 0, b'MOD0', 0x20)
        struct.pack_into('<qQqQ', ro, 0x20, 6, 0x1060, 5, 0x1060)
        image, _ = make_nro((bytes(256) + IMAGE, ro, bytes(32)))
        struct.pack_into('<I', image, 4, 0x1000)
        image[0x40:0x50] = bytes.fromhex(MODULE)
        (root / 'late.nro').write_bytes(image)
        sources = {'main': root/'main', 'late': root/'late.nro'}
        (dm/'nro.tsv').write_text(f'late\t{sha256(image).hexdigest()}\t{len(image)}\tnrr\there\n')
        group = ('gil', 'Gil', ((256, 0x51000400, (0xd503201f,)),))
        profile = {(TITLE, MAIN, MODULE): [group]}
        (root/TITLE/'patches.py').write_text(f'CHEAT_SWITCHES = {profile!r}\n')
        program = dict(title_id=TITLE, main_build_id=MAIN, platform='mac')
        review = dict(id='late-gil', executor=True, behavior='off decrements, on leaves gil unchanged',
                      source_sha256=sha256(json.dumps(group, separators=(',', ':')).encode()).hexdigest())
        config = dict(CHEAT_SWITCHES=profile, CHEAT_SWITCH_REVIEWS={(TITLE, MAIN, MODULE): {'gil':review}})
        draft, rejected = cf.prepare(program, sources, config, rows)
        self.assertFalse(rejected)
        self.assertEqual({f['id'] for f in draft['features'] if f['backend']=='precompiled_switch'}, {'late-gil'})
        selection = root/'selection.json'
        selection.write_text(json.dumps(tool_inputs.switch_inputs(draft)))
        for path, data in cf.filtered_files(draft, rows).items():
            (root/path).write_bytes(data)
        for name, src in sources.items():
            subprocess.run([sys.executable, '-B', Path(cf.__file__).with_name('patch_nso.py'), src, dm,
                            name, MAIN, selection], check=True, stdout=subprocess.PIPE,
                           env=dict(os.environ, DM_GAME=TITLE, DM_GAMES_DIR=str(root), DM_REWRITE_J='1'))
        # Unreal's console variable keys contain both a colon and a dot.
        with (dm/'main.fixups.tsv').open('a') as table:
            table.write('# UE_CVAR:r.VSync\t0x1000\n')
        expected = cf.finalize(draft, dm, root)
        manifest = dm/'cheat_features.json'
        manifest.write_text(json.dumps(expected))
        self.assertEqual(check.audit_program(root, expected)['switch_count'], 1)
        with tempfile.TemporaryDirectory() as tmp:
            trusted = Path(tmp)/'expected.json'
            trusted.write_bytes(manifest.read_bytes())
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(check.main([str(root),'--expected-manifest',str(trusted)]),0)
                self.assertEqual(check.main([str(root),'--expected-manifest',str(manifest)]),2)
        changed_table = dm/'main.changed.tsv'
        original_table = changed_table.read_bytes()
        for mutation in ('stripped', 'missing', 'symlink'):
            with self.subTest(mutation=mutation):
                changed_table.unlink()
                if mutation == 'stripped':
                    changed_table.write_text(f'# BUILD_ID\t{MAIN}\n')
                if mutation == 'symlink':
                    (root/'table').write_bytes(original_table)
                    changed_table.symlink_to(root/'table')
                with self.assertRaises(ValueError): check.audit_program(root,expected)
            changed_table.unlink(missing_ok=True)
            changed_table.write_bytes(original_table)
        stale = dm/'extra.tr.bin'
        stale.write_bytes(b'bad')
        with self.assertRaises(ValueError): check.audit_program(root,expected)
        stale.unlink()
        for filename in ('late.fixups.tsv','main.fixups.tsv'):
            table = dm/filename
            original = table.read_text()
            table.write_text(original.replace('# BUILD_ID\t', '# BUILD_ID\t0'))
            with self.assertRaises(ValueError): cf.finalize(draft,dm,root)
            table.write_text(original)
        fix = dm/'late.fixups.tsv'
        text = fix.read_text()
        row = next(line for line in text.splitlines(True) if line.startswith('# CHEAT_SWITCH'))
        for bad in (row.replace(TITLE, '0'*16), row.replace(MAIN, MAIN[:16]+'0'*16),
                    row.replace(MODULE, 'f'*32), row*2, row+row.replace('# ', '#  '), '', row.replace(row.split('\t')[1], '0x100')):
            with self.subTest(bad=bad):
                fix.write_text(text.replace(row,bad))
                with self.assertRaises(ValueError): cf.finalize(draft, dm, root)
                with self.assertRaises(ValueError): check.audit_program(root, expected)
                fix.write_text(text)
        for path in (txt, txt.with_suffix('.meta.tsv'), dm/'late.patched.bin', dm/'nro.tsv', manifest):
            with self.subTest(path=path):
                data = path.read_bytes()
                path.write_bytes(data+b'!')
                with self.assertRaises(ValueError): check.audit_program(root, expected)
                path.write_bytes(data)
        binary = dm/'late.patched.bin'
        data = binary.read_bytes()
        binary.write_bytes(data[:-1]+bytes([data[-1]^1]))
        with self.assertRaises(ValueError): cf.finalize(draft,dm,root)
        binary.write_bytes(data)
        # Corrupt only on-path code, replacing even the cache hash to exercise
        # verification independent of that stamp.
        start = int(next(line.split()[2] for line in text.splitlines() if line.startswith('# PATCH_OFF')),16)
        changed = bytearray(data)
        changed[start+20] ^= 1
        binary.write_bytes(changed)
        fix.write_text(text.replace(sha256(data).hexdigest(),sha256(changed).hexdigest()))
        with self.assertRaises(ValueError): cf.finalize(draft,dm,root)
        binary.write_bytes(data)
        fix.write_text(text)
        with patch.dict(os.environ, DM_CHEATS_ANY_BUILD='1'):
            with self.assertRaises(ValueError): check.audit_program(root, expected)
        txt.rename(root/'outside')
        txt.symlink_to(root/'outside')
        with self.assertRaises(ValueError): check.audit_program(root,expected)

    @unittest.skipUnless(__import__('sys').platform == 'darwin', 'requires the Apple linker')
    def test_tagged_ios_sections(self):
        import json, plistlib, subprocess, sys
        import cheat_package_check as check, cheat_features as cf, tool_inputs, cheat_switch
        from test_cheat_switch import MAIN, MODULE, TITLE
        from hashlib import sha256
        root = self.make({'dm/programs.txt':'0\n','Info.plist':'', 'dm/p0/nro.tsv':'late\t'+'a'*64+'\t1\ttest\ttest\n'})
        (root/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='host')))
        dm = root/'dm/p0'
        modules = root/'build'
        modules.mkdir()
        (modules/'nro.tsv').write_bytes((dm/'nro.tsv').read_bytes())
        draft = dict(title_id=TITLE, main_build_id=MAIN, platform='ios', embed_tag='p0',
                     version=1, features=[], files={}, _late={'late':'a'*64},
                     modules=[dict(module='main',build_id=MAIN),dict(module='late',build_id=MODULE)])
        for name, bid in [('main', MAIN),('late', MODULE)]:
            data = bytes.fromhex(bid)*4096 + b'PATCH-'+name.encode()
            (modules/f'{name}.patched.bin').write_bytes(data)
            text = (f'# BUILD_ID\t{bid}\n# CHEAT_PLAN\t{cheat_switch.digest(tool_inputs.switch_inputs(draft))}\n'
                    f'# CHEAT_IMAGE\t{sha256(data).hexdigest()}\n# PATCH_OFF\t0x10000\n# TEXT_END\t0x1000\n'
                    '# KEY_PAGE_OFF\t0x8000\n# KEY_PAGE_SIZE\t0x4000\n')
            for folder in (modules,dm):
                (folder/f'{name}.fixups.tsv').write_text(text)
        expected = cf.finalize(draft,modules,root)
        (dm/'cheat_features.json').write_text(json.dumps(expected))
        with self.assertRaises(ValueError): check.audit_program(root,expected)
        asm = root/'embed.s'
        flags = subprocess.check_output([sys.executable,Path(cf.__file__).parents[1]/'ios/tools/gen_embed.py',
                                         '--tag','p0',modules,asm,'main'],text=True).split()
        with asm.open('a') as f: f.write('.text\n.globl _main\n_main: ret\n')
        host = root/'host'
        subprocess.run(['clang','-arch','arm64','-Wl,-no_adhoc_codesign',asm,'-o',host,*flags],check=True)
        self.assertEqual(check.audit_program(root,expected)['switch_count'],0)
        # Extra executable module sections are not an alternate source of game code.
        stale = root/'stale.s'
        stale.write_text('.section __TEXT,__dmp0strayx1\n.long 42\n')
        subprocess.run(['clang','-arch','arm64','-Wl,-no_adhoc_codesign',asm,stale,'-o',root/'other',*flags],check=True)
        data = host.read_bytes()
        host.write_bytes((root/'other').read_bytes())
        with self.assertRaises(ValueError): check.audit_program(root,expected)
        host.write_bytes(data)
        import struct
        at = data.index(b'__dmp0mainx0'+bytes(4)+b'__TEXT')
        for delta in (1, 16384):
            with self.subTest(addr_delta=delta):
                altered = bytearray(data)
                struct.pack_into('<Q',altered,at+32,struct.unpack_from('<Q',data,at+32)[0]+delta)
                host.write_bytes(altered)
                with self.assertRaises(ValueError): check.audit_program(root,expected)
        host.write_bytes(data)
        for name in ('main.fixups.tsv','main.patched.bin','main.tr.idx','main.bin','nro.tsv'):
            with self.subTest(stray=name):
                (root/'dm'/name).write_bytes(b'# CHEAT_SWITCH\tbad\n')
                with self.assertRaises(ValueError): check.audit_program(root,expected)
            (root/'dm'/name).unlink()
        for marker in (b'PATCH-main',b'PATCH-late',b'late'+bytes(28)):
            self.assertIn(marker,data)
            host.write_bytes(data.replace(marker,b'!'+marker[1:]))
            with self.assertRaises(ValueError): check.audit_program(root,expected)
        host.write_bytes(data)
        # A second tag cannot be smuggled into a single-program audit.
        (root/'dm/programs.txt').write_text('0\n2\n')
        with self.assertRaises(ValueError): check.audit_program(root,expected)

    def test_platform_program_lists(self):
        import json, plistlib, struct
        from cheat_package_check import audit_program

        for platform, main, listing, other in [('mac', '', 'programs.tsv', 'programs.txt'),
                                               ('ios', 'p0', 'programs.txt', 'programs.tsv')]:
            rows = {'programs.tsv': '0\tmain\n6\tchild\n', 'programs.txt': '0\n6\n'}
            for case in ('valid', 'swapped', 'both', 'conflict', 'mixed', 'reversed', 'duplicate'):
                with self.subTest(platform=platform, case=case):
                    root = self.make({})
                    (root/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='host')))
                    (root/'host').write_bytes(struct.pack('<8I', 0xfeedfacf, 0x100000c, 0, 2, 0, 0, 0, 0))
                    programs = []
                    for tag in (main, 'p6'):
                        target = platform
                        if case == 'mixed' and tag == 'p6':
                            target = 'mac' if platform == 'ios' else 'ios'
                        manifest = dict(platform=target, embed_tag=tag, version=1, files={}, outputs={},
                                        features=[], sections={}, nro_sha256=None, main_build_id=BID*2)
                        folder = root/'dm'/tag
                        folder.mkdir(parents=True)
                        (folder/'cheat_features.json').write_text(json.dumps(manifest))
                        programs.append(manifest)
                    lines = rows[listing].splitlines(keepends=True)
                    if case == 'reversed': lines.reverse()
                    if case == 'duplicate': lines.append(lines[-1])
                    if case != 'swapped': (root/'dm'/listing).write_text(''.join(lines))
                    if case in ('swapped', 'both', 'conflict'):
                        (root/'dm'/other).write_text('0\n7\n' if case == 'conflict' else rows[other])
                    if case == 'valid':
                        self.assertEqual(audit_program(root, {'programs': programs})['mode'], 'strict')
                    else:
                        with self.assertRaisesRegex(ValueError, 'program list|platform'):
                            audit_program(root, {'programs': programs})

    def test_translated_arm32_empty_only(self):
        import json, cheat_features as cf, cheat_package_check as check
        from test_cheat_switch import MAIN, TITLE
        from test_exefs_patch import make_mod0_nso
        text = f'# ARCH\t32\n# BUILD_ID\t{MAIN}\n'
        root = self.make({'dm/main.fixups.tsv':text, 'dm/main.bin':'guest',
                          'dm/main.tr.bin':'code', 'dm/main.tr.idx':'index'})
        dm = root/'dm'
        (root/'main').write_bytes(make_mod0_nso([0xd503201f,0,0x51000400,0xd65f03c0], b'', MAIN))
        program = dict(title_id=TITLE, main_build_id=MAIN, platform='mac', arch='arm32')
        draft, _ = cf.prepare(program, {'main':root/'main'}, {}, [])
        manifest = cf.finalize(draft,dm,root)
        (dm/'cheat_features.json').write_text(json.dumps(manifest))
        self.assertEqual(check.audit_program(root,manifest)['switch_count'],0)
        ios = cf.finalize(dict(draft,platform='ios'),dm,root)
        self.assertEqual(ios['sections']['__TEXT,__dmmaintr']['size'],16384)
        self.assertEqual(ios['sections']['__DATA,__dmmainix']['size'],5)
        with self.assertRaises(ValueError): cf.finalize(dict(draft,features=[{}]),dm,root)
        with self.assertRaises(ValueError): cf.finalize(dict(draft,arch='arm64'),dm,root)
        for changed in (text.replace(MAIN,MAIN[:16]+'0'*16),text+'# CHEAT_SWITCH\tbad\n',text+'#  CHEAT_SWITCH\tbad\n',text[10:]):
            (dm/'main.fixups.tsv').write_text(changed)
            with self.assertRaises(ValueError): cf.finalize(draft,dm,root)
        (dm/'main.fixups.tsv').write_text(text)
        (dm/'main.tr.bin').write_bytes(b'bad')
        with self.assertRaises(ValueError): check.audit_program(root,manifest)

    def test_unbound_switch_rejected_before_rewrite(self):
        import cheat_features as cf
        from test_cheat_switch import MODULE, MAIN, TITLE
        program = dict(title_id=TITLE, main_build_id=MAIN, platform='ios', modules=[])
        binding = dict(module='late', build_id=MODULE)
        row = dict(key='switch:hp', id='hp', label='HP', category='', backend='precompiled_switch',
                   title_id=TITLE, main_build_id=MAIN, bindings=[binding], source_sha256='a'*64,
                   resource='dm/fixups.tsv')
        review = dict(row, executor=True, behavior='off/on/off')
        features, rejected = cf.resolve(program,[row],{'records':{'switch:hp':review}})
        self.assertFalse(features['features'])
        self.assertTrue(rejected)

    def test_explicit_reviews_only(self):
        import runpy, cheat_features as cf, tool_inputs
        profile = runpy.run_path(str(Path(cf.__file__).parents[1]/'games/0100FE500D0CA000/patches.py'))
        import cheat_switch
        modules = [{'module':f'nro{i}', 'build_id':bid} for i, (_,_,bid) in enumerate(profile['CHEAT_SWITCHES'])]
        program = dict(title_id='0100FE500D0CA000', main_build_id='c581c65cd5743adf00063b815daafeb9',
                       platform='ios', modules=modules)
        candidates, reviews = cheat_switch.catalog(program, profile)
        draft, rejected = cf.resolve(program, candidates, reviews)
        self.assertFalse(rejected)
        self.assertEqual(len(draft['features']),27)
        self.assertNotEqual(tool_inputs.switch_inputs(draft),tool_inputs.switch_inputs(dict(draft,platform='mac')))
        first = next(iter(profile['CHEAT_SWITCHES'].values()))
        first.append(('unknown','Unknown',first[0][2]))
        first[0] = ('hp','Changed',first[0][2])
        candidates, reviews = cheat_switch.catalog(program, profile)
        self.assertEqual(len(cf.resolve(program,candidates,reviews)[0]['features']),26)


if __name__ == "__main__":
    unittest.main()
