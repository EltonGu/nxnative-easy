"""gen_resources.py ships a DM_RESOURCE_CHEATS slot: empty when the game has no cheats
folder (or no *.txt in it), else the resolved folder of the compiled <buildID>.txt
files a build may pack into <App>/cheats (stage_resources.sh)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GEN = Path(__file__).resolve().parents[1] / "tools" / "gen_resources.py"


def _run(ios_dir, cheats_dir):
    # positional contract: ios romfs marker shaders msldir aoc derived chain_h [pso] [programs...]
    argv = [sys.executable, str(GEN), str(ios_dir), "/tmp/romfs", "marker",
            "/tmp/shaders", "b-V", "", str(ios_dir / "dd"),
            "/tmp/chain.h"]
    env = {**os.environ, "GAME": "010015100B514000", "DM_CHEATS_DIR": cheats_dir}
    return subprocess.run(argv, env=env, capture_output=True, text=True)


def _ios_dir():
    ios = Path(tempfile.mkdtemp())
    (ios / "Gen").mkdir()
    (ios / "Gen/dm.xcconfig").write_text("")
    return ios


class CheatsResources(unittest.TestCase):
    def test_cheats_slot_empty_when_no_folder(self):
        ios = _ios_dir()
        r = _run(ios, "")
        self.assertEqual(r.returncode, 0, r.stderr)
        env = (ios / "Gen/resources.env").read_text()
        self.assertIn("DM_RESOURCE_CHEATS=", env)
        line = [l for l in env.splitlines() if l.startswith("DM_RESOURCE_CHEATS=")][0]
        value = line.split("=", 1)[1].strip("'\"")
        self.assertEqual(value, "", f"expected empty slot, got {line!r}")

    def test_cheats_slot_points_at_folder_with_txt(self):
        ios = _ios_dir()
        cheats = Path(tempfile.mkdtemp())
        (cheats / "010015100B514000ABCDEF.txt").write_text("x")
        r = _run(ios, str(cheats))
        self.assertEqual(r.returncode, 0, r.stderr)
        env = (ios / "Gen/resources.env").read_text()
        self.assertIn(f"DM_RESOURCE_CHEATS={cheats.resolve()}", env)


if __name__ == "__main__":
    unittest.main()
