"""Exercise the real launcher seeding path without starting a game or touching user data."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


MAC = Path(__file__).resolve().parents[1]
BID = '1111111111111111'


@unittest.skipUnless(sys.platform == 'darwin', 'Mac launcher requires the macOS SDK')
class MacLauncherCheats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.runner = Path(tmp.name) / 'seed'
        # Discard the unused application entry point, including its Swift UI dependencies.
        subprocess.run(['clang', '-O2', '-Wl,-dead_strip', '-I', MAC, '-I', MAC.parent / 'host',
                        '-framework', 'CoreFoundation', '-x', 'c', '-', '-o', cls.runner],
                       check=True, text=True, input='''
#define main launcher_main
#include "launcher.c"
#undef main
int main(int argc, char **argv) {
    if (argc != 3) return 1;
    cheats_seed(argv[1], argv[2]);
    return 0;
}
''')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.resources = Path(tmp.name) / 'Resources'
        self.support = Path(tmp.name) / 'Application Support'
        self.source = self.resources / 'cheats'
        self.dest = self.support / 'cheats'
        self.source.mkdir(parents=True)
        (self.resources / 'dm').mkdir()
        (self.source / f'{BID}.txt').write_bytes(b'original\n')
        (self.source / f'{BID}.meta.tsv').write_bytes(b'metadata')
        (self.source / f'{BID}.enabled').write_bytes(b'not a definition')

    def seed(self):
        subprocess.run([self.runner, self.resources, self.support], check=True)

    def test_legacy_seeds_only_missing_txt(self):
        self.seed()
        self.assertEqual(list(self.dest.iterdir()), [self.dest / f'{BID}.txt'])
        self.assertEqual((self.dest / f'{BID}.txt').read_bytes(), b'original\n')
        self.check_existing_files(managed=False)

    def test_manifest_never_seeds_txt(self):
        (self.resources / 'dm/cheat_features.json').write_text('{"version":1,"features":[]}')
        self.seed()
        self.assertFalse((self.dest / f'{BID}.txt').exists())
        self.check_existing_files(managed=True)

    def check_existing_files(self, managed):
        self.dest.mkdir(parents=True, exist_ok=True)
        existing = {'txt': b'custom', 'meta.tsv': b'my metadata', 'enabled': b'Gold\n', 'values': b'Gold\t7\n'}
        for suffix, data in existing.items():
            (self.dest / f'{BID}.{suffix}').write_bytes(data)
        other = '2222222222222222.txt'
        (self.source / other).write_bytes(b'new')
        self.seed()
        self.assertEqual((self.dest / other).exists(), not managed)
        for suffix, data in existing.items():
            self.assertEqual((self.dest / f'{BID}.{suffix}').read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
