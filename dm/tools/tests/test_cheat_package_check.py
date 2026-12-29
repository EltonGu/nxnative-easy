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


if __name__ == "__main__":
    unittest.main()
