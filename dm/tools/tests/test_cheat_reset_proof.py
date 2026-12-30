"""Static reset capability checks, using stripped fixture executables only."""
import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dm.tools.cheat_reset_proof import packaged_reset_available


class ResetProofTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / 'Example.app'
        self.app.mkdir()
        self.plist = self.app / 'Info.plist'
        self.plist.write_bytes(plistlib.dumps({'CFBundleExecutable': 'Example'}))
        self.host = self.app / 'Example'

    def test_missing_or_string_only(self):
        self.assertFalse(packaged_reset_available(self.app))
        self.host.write_bytes(b'__TEXT,__dm_reset_v1\0_dm_cheats_reset_all')
        self.assertFalse(packaged_reset_available(self.app))
        self.plist.write_bytes(b'invalid')
        self.assertFalse(packaged_reset_available(self.app))

    def build(self, path, platform, section='__dm_reset_v1'):
        if sys.platform != 'darwin':
            self.skipTest('requires Apple linker')
        target = 'arm64-apple-ios16.0' if platform == 'iphoneos' else 'arm64-apple-macos13.0'
        path.parent.mkdir(parents=True, exist_ok=True)
        source = f'''__attribute__((noinline,used,section("__TEXT,{section},regular,pure_instructions")))
                     int dm_cheats_reset_all(void) {{ return 1; }}
                     int main(void) {{ return 0; }}'''
        subprocess.run(['xcrun', '--sdk', platform, 'clang', '-target', target,
                        '-Wl,-dead_strip,-no_adhoc_codesign', '-x', 'c', '-', '-o', path],
                       input=source, text=True, check=True)
        subprocess.run(['xcrun', 'strip', path], check=True)
        self.assertNotIn(b'_dm_cheats_reset_all', path.read_bytes())

    def test_ios_stripped_and_stale(self):
        self.build(self.host, 'iphoneos')
        self.assertTrue(packaged_reset_available(self.app))
        data = self.host.read_bytes()
        self.host.write_bytes(data.replace(b'__dm_reset_v1', b'__dm_reset_v0'))
        self.assertFalse(packaged_reset_available(self.app))
        self.host.write_bytes(data[:128])
        self.assertFalse(packaged_reset_available(self.app))

    def test_wrong_module_or_platform(self):
        other = self.app / 'dm/p0/main'
        self.build(other, 'iphoneos')
        self.build(self.host, 'iphoneos', '__text')
        self.assertFalse(packaged_reset_available(self.app))
        self.host.write_bytes(other.read_bytes())
        self.plist.write_bytes(plistlib.dumps({'CFBundleExecutable': 'dm/p0/main'}))
        self.assertFalse(packaged_reset_available(self.app))
        self.plist.write_bytes(plistlib.dumps({'CFBundleExecutable': 'Example'}))
        self.host.unlink()
        self.host.symlink_to(other)
        self.assertFalse(packaged_reset_available(self.app))

    def test_mac_uses_dmhost_not_launcher_or_guest(self):
        mac = self.app / 'Contents/MacOS'
        self.plist.unlink()
        self.build(mac / 'nxnative', 'macosx')
        (mac.parent / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'nxnative'}))
        self.assertFalse(packaged_reset_available(self.app))
        self.build(mac / 'dmhost', 'iphoneos')
        self.assertFalse(packaged_reset_available(self.app))
        (mac / 'dmhost').write_bytes((mac / 'nxnative').read_bytes())
        self.assertTrue(packaged_reset_available(self.app))
