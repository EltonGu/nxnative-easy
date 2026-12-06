"""iOS start-up loads the cheats a build shipped: boot_env copies <App>/cheats
into Documents/cheats (so a player's edited copy is never overwritten and the
Files app can edit them) and sets DM_CHEATS, before dm_host_preload_start reads
it. This guards the wiring by reading the source, and compiles the extracted
cheats_boot helper on its own (its real proof is the device launch log)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "Sources" / "main.m"


def _helper_body(text):
    """Return cheats_boot(...) through its closing brace."""
    start = text.index("static void cheats_boot(")
    depth = 0
    begin = False
    for i in range(start, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
            begin = True
        elif c == "}":
            depth -= 1
            if begin and depth == 0:
                return text[start:i + 1]
    raise AssertionError("unterminated cheats_boot")


class CheatsBoot(unittest.TestCase):
    def setUp(self):
        self.s = SRC.read_text()

    def test_boot_sets_dm_cheats_from_documents(self):
        self.assertIn("DM_CHEATS", self.s)
        self.assertIn("cheats_boot", self.s)
        self.assertIn("cheats_boot(res, doc);", self.s)

    def test_call_before_chdir_and_before_host_start(self):
        # DM_CHEATS must be set before the host reads it (dm_host_preload_start)
        call = self.s.index("cheats_boot(res, doc);")
        chdir = self.s.index("chdir(doc.fileSystemRepresentation);")
        host = self.s.index("dm_host_preload_start(g_argc")
        self.assertLess(call, chdir, "cheats_boot must run before chdir")
        self.assertLess(call, host, "DM_CHEATS must be set before dm_host_preload_start")

    def test_helper_copies_only_missing_and_points_at_documents(self):
        body = _helper_body(self.s)
        self.assertIn("cheats", body)
        self.assertIn("Documents", self.s)  # doc comes from NSDocumentDirectory
        # never overwrite an edited copy
        self.assertIn("fileExistsAtPath:to", body)
        # DM_CHEATS is set when the bundle shipped files OR Documents/cheats already exists (a build
        # that ships none must not disable a player's own files, review finding #1)
        self.assertIn("if (files.count || [fm fileExistsAtPath:dest])", body)
        self.assertIn("setenv(\"DM_CHEATS\", dest.fileSystemRepresentation, 1);", body)

    def test_helper_compiles_standalone(self):
        body = _helper_body(self.s)
        prog = "#import <Foundation/Foundation.h>\n" + body + "\n"
        p = Path(tempfile.mkdtemp()) / "cb.m"
        p.write_text(prog)
        r = subprocess.run(["clang", "-fsyntax-only", "-fobjc-arc", str(p)],
                           capture_output=True, text=True)
        # Foundation headers may be unavailable in CI; a missing module is not a source error
        if r.returncode != 0 and "Foundation" in r.stderr and "not found" in r.stderr:
            self.skipTest("Foundation headers unavailable here")
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
