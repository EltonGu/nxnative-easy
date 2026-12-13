"""Compile and run the shared author sign-off's decode and tamper check (DmCredit.swift) on macOS; no simulator or UI."""
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


class DmCreditSourceTests(unittest.TestCase):
    """Checks that need no toolchain: the Swift constant, the Python source of truth, and that the packers stamp from it."""

    def setUp(self):
        self.credit = _load(REPO / 'dm/tools/dm_credit.py', 'dm_credit')
        self.swift = (REPO / 'dm/ios/Sources/DmCredit.swift').read_text(encoding='utf-8')

    def test_swift_digest_constant_equals_the_python_source_digest(self):
        # DmCredit.swift compares the decoded text against dmCreditDigestHex; dm_credit.py computes the same from CREDIT_FULL.
        # They must agree, or a freshly built app would fail its own check and log a false "reset".
        m = re.search(r'let dmCreditDigestHex = "([0-9a-f]{64})"', self.swift)
        self.assertIsNotNone(m, 'dmCreditDigestHex not found in DmCredit.swift')
        self.assertEqual(m.group(1), self.credit.sha256_of_full())
        self.assertEqual(self.credit.sha256_of_full(), '7d70c1de701823034e3836f68ddd240be13b16f8aea4fe167c8b984921cdf217')

    def test_the_swift_obfuscated_bytes_decode_to_the_python_full_line(self):
        # The byte arrays in DmCredit.swift, XORed with DM_CREDIT_KEY, must decode to CREDIT_FULL (the one plaintext source).
        # This is the cross-language guard: change one side and this fails, without a Swift toolchain.
        key = int(re.search(r'let DM_CREDIT_KEY: UInt8 = 0x([0-9A-Fa-f]{2})', self.swift).group(1), 16)
        block = re.search(r'let dmCreditObfuscatedFull: \[UInt8\] = \[(.*?)\]', self.swift, re.S).group(1)
        data = bytes(int(h, 16) for h in re.findall(r'0x([0-9A-Fa-f]{2})', block))
        self.assertEqual(bytes(b ^ key for b in data).decode('utf-8'), self.credit.CREDIT_FULL)

    def test_packers_stamp_from_the_one_source(self):
        # The three metadata copies come from dm_credit (no second literal): pack_app.py imports it; build_ipa.sh shells to it.
        pack = (REPO / 'dm/mac/pack_app.py').read_text(encoding='utf-8')
        self.assertIn('import dm_credit', pack)
        self.assertIn('dm_credit.CREDIT_FULL', pack)
        self.assertIn('dm_credit.sha256_of_full()', pack)
        ipa = (REPO / 'dm/ios/tools/build_ipa.sh').read_text(encoding='utf-8')
        self.assertIn('dm_credit.py" full', ipa)
        self.assertIn('dm_credit.py" sha256', ipa)


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('xcrun'), 'needs the macOS Swift toolchain')
class DmCreditTests(unittest.TestCase):
    def test_decode_exact_and_tamper_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            exe = tmp / 'dm_credit_check'
            compile_result = subprocess.run(
                ['xcrun', '-sdk', 'macosx', 'swiftc', '-swift-version', '5', '-parse-as-library',
                 '-module-cache-path', str(tmp / 'module-cache'), '-o', str(exe),
                 str(REPO / 'dm/ios/Sources/DmCredit.swift'),
                 str(Path(__file__).with_name('dm_credit_check.swift'))],
                capture_output=True, text=True, timeout=300)
            self.assertEqual(compile_result.returncode, 0, compile_result.stdout + compile_result.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('dm credit: 0 failed', r.stdout, r.stdout + r.stderr)
            self.assertNotIn('FAIL', r.stdout)


if __name__ == '__main__':
    unittest.main()
