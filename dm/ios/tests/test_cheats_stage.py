"""stage_resources.sh copies the compiled cheat files into <App>/cheats when
DM_RESOURCE_CHEATS is set and removes an old folder when it is empty. The whole
script needs a real RomFS, so this extracts only its cheat block from the script
text and runs that verbatim (sourced with APP set) against a stand-in sync_dir.
This guards the block's if/else wiring, NOT the real sync_dir in stage_resources.sh
(clone-vs-rsync, --delete, quoting); that copy path is covered by the block calling
the same sync_dir the rest of the script uses."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

STAGE = Path(__file__).resolve().parents[1] / "tools" / "stage_resources.sh"


def _cheat_block():
    """Extract the cheat block (from its comment line to its closing fi) verbatim."""
    text = STAGE.read_text()
    start = text.index("# A reviewed tree owns all cheat resources")
    block = text[start:]
    # the block ends at the first line that is exactly 'fi' after the if/else/rm
    lines = block.splitlines(keepends=True)
    out, depth = [], 0
    for line in lines:
        out.append(line)
        stripped = line.strip()
        if stripped.startswith("if ") or stripped == "if":
            depth += 1
        elif stripped == "fi":
            depth -= 1
            if depth == 0:
                break
    return "".join(out)


CALLER = """
set -eu
resource_dm="$1"
DM_RESOURCE_PROGRAMS=''
DM_RESOURCE_FEATURES=''
die() { echo "[RED] $*" >&2; exit 1; }
sync_dir() {   # source folder, destination folder — plain copy (no APFS clone needed for tiny test files)
    local source=$1 destination=$2; shift 2
    if [ ! -d "$destination" ] || [ -z "$(ls -A "$destination" 2>/dev/null)" ]; then
        mkdir -p "$destination"; /bin/cp -cRp -- "$source/." "$destination/" || die "copy"
    else
        /usr/bin/rsync -a --delete -- "$source/" "$destination/" || die "sync"
    fi
}
"""


def _run(cheats_dir):
    app = Path(tempfile.mkdtemp()) / "X.app"
    app.mkdir()
    script = CALLER + "\nAPP=" + repr(str(app)) + "\n" + _cheat_block() + "\n"
    env = {**os.environ, "DM_RESOURCE_CHEATS": str(cheats_dir) if cheats_dir else ""}
    r = subprocess.run(["bash", "-c", script, "stage", str(STAGE.parents[2])], env=env, capture_output=True, text=True)
    return app, r


class CheatsStage(unittest.TestCase):
    def test_cheats_copied_when_slot_set(self):
        cheats = Path(tempfile.mkdtemp())
        (cheats / "0100ABCDEF012345.txt").write_text("c")
        (cheats / "0100ABCDEF012345.meta.tsv").write_text("m")
        app, r = _run(cheats)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((app / "cheats" / "0100ABCDEF012345.txt").exists())
        self.assertTrue((app / "cheats" / "0100ABCDEF012345.meta.tsv").exists())

    def test_old_folder_removed_when_slot_empty(self):
        app, r = _run(None)
        # app created inside _run; but we need a pre-existing cheats folder to prove removal,
        # so re-run with a seeded folder
        app2 = Path(tempfile.mkdtemp()) / "Y.app"
        (app2 / "cheats").mkdir(parents=True)
        (app2 / "cheats" / "stale.txt").write_text("x")
        script = CALLER + "\nAPP=" + repr(str(app2)) + "\n" + _cheat_block() + "\n"
        r2 = subprocess.run(["bash", "-c", script, "stage", str(STAGE.parents[2])], env={**os.environ, "DM_RESOURCE_CHEATS": ""},
                            capture_output=True, text=True)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertFalse((app2 / "cheats").exists())


if __name__ == "__main__":
    unittest.main()
