"""Exercise the normal NSP rewrite cache, not just the import walker."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
import build_ipa_from_nsp as build


class ProfileInputs(unittest.TestCase):
    def test_repository_and_external_sibling_changes(self):
        for external in (False, True):
            with self.subTest(external=external), tempfile.TemporaryDirectory() as tmp:
                self.exercise(Path(tmp).resolve(), external)

    def exercise(self, root, external):
        repo = root / 'repo'
        games = repo / 'dm/games'
        extra = root / 'external profiles'
        title = '0100000000000000'
        profile = (extra if external else games) / title
        source = root / 'source'
        source.mkdir()
        (source / 'patches.py').write_text('from pathlib import Path\nimport runpy\n'
                                          'runpy.run_path(str(Path(__file__).with_name("recipe.py")))\n')
        (source / 'recipe.py').write_text('VALUE = 1\n')
        shutil.copytree(source, profile)
        other = games / 'unselected'
        shutil.copytree(source, other)
        exe = root / 'ExeFS'
        exe.mkdir()
        (exe / 'main').write_bytes(b'NSO0' + bytes(60) + bytes(range(32)))
        tools = repo / 'dm/tools'
        tools.mkdir(parents=True)
        # Use a tiny worker so the script still writes and reuses its real
        # completion stamp without requiring a game or an actual NSO rewrite.
        (tools / 'patch_nso.py').write_text('''
from pathlib import Path
import sys
out = Path(sys.argv[2])
for suffix in ('patched.bin', 'fixups.tsv', 'gates.tsv'):
    (out / ('main.' + suffix)).touch()
with (out.parent / 'runs').open('a') as log:
    log.write('x')
''')
        game = SimpleNamespace(modules_in=lambda _: ['main'])
        env = dict(os.environ, DM_GAME=str(profile) if external else title,
                   DM_GAMES_DIR=str(extra), DM_EXEFS_PATCHES='')

        def check(expected):
            build.rewrite(sys.executable, repo, exe, root / 'patched', env, root / 'logs', game, romfs=root)
            self.assertEqual((root / 'runs').stat().st_size, expected)

        with patch.dict(os.environ, env), patch.object(build, 'PROG', create=True), \
                patch.object(build, 'collect_nros', return_value={}):
            check(1)
            check(1)
            (other / 'recipe.py').write_text('VALUE = 2\n')
            check(1)
            (profile / 'recipe.py').write_text('VALUE = 2\n')
            check(2)
            with tempfile.NamedTemporaryFile(dir=profile, suffix='.py'):
                check(3)
            check(4)
            check(4)
