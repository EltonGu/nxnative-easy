import hashlib
import tempfile
import unittest
from pathlib import Path

from cheat_discovery import discover_sources, stage_matching_source


TITLE = "01008F6008C5E000"
BID = "709BFD6611529864"
OTHER = "AAAAAAAAAAAAAAAA"


class CheatDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Game"
        (self.root / TITLE / "cheats").mkdir(parents=True)
        self.work = Path(self.tmp.name) / "work"

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, data=b"payload"):
        path = self.root / TITLE / "cheats" / name
        path.write_bytes(data)
        return path

    def test_exact_layout_stages_matching_bid_and_records_metadata(self):
        path = self.put(BID.lower() + ".txt", b"exact")
        result = discover_sources(self.root, TITLE.lower(), self.work)
        self.assertTrue(result.source_present)
        self.assertEqual(len(result.selected), 1)
        row = result.selected[0]
        self.assertEqual(Path(row["path"]), path)
        self.assertEqual(row["relative_path"], f"{TITLE}/cheats/{BID.lower()}.txt")
        self.assertEqual(row["source_bid"], BID)
        self.assertEqual(row["sha256"], hashlib.sha256(b"exact").hexdigest())
        self.assertEqual(row["size"], 5)
        self.assertEqual(row["program_title_id"], TITLE)
        staged = stage_matching_source(result, BID, self.work)
        self.assertEqual(staged, self.work / "cheats" / f"{BID}.txt")
        self.assertEqual(result.staged_dir, self.work / "cheats")
        self.assertEqual(staged.read_bytes(), b"exact")

    def test_sibling_work_sources_share_inventory_and_duplicate_checks(self):
        folder = self.root / (TITLE + '-work') / 'cheats'
        folder.mkdir(parents=True)
        source = folder / (BID + '.txt')
        source.write_bytes(b'sibling')
        (folder / 'link.txt').symlink_to(source)
        self.put(OTHER + '.txt')
        result = discover_sources(self.root, TITLE, self.work)
        self.assertEqual([r['source_bid'] for r in result.selected], [BID, OTHER])
        self.assertEqual(result.selected[0]['relative_path'], f'{TITLE}-work/cheats/{BID}.txt')
        self.assertEqual(len(result.candidates), 2)
        self.assertEqual(stage_matching_source(result, BID, self.work).read_bytes(), b'sibling')
        self.put(BID + '.txt')
        conflict = discover_sources(self.root, TITLE, self.work)
        self.assertEqual([r['source_bid'] for r in conflict.conflicts], [BID])
        self.assertIsNone(stage_matching_source(conflict, BID, self.work))
        self.assertEqual(source.read_bytes(), b'sibling')

    def test_work_as_input_never_reimports_generated_copy_or_overwrites_original(self):
        work = self.root / (TITLE + '-work')
        self.put(BID + '.txt')
        stage_matching_source(discover_sources(self.root, TITLE, work), BID, work)
        original = work / 'cheats' / (OTHER + '.txt')
        original.write_bytes(b'original')
        result = discover_sources(self.root, TITLE, work)
        self.assertEqual([r['source_bid'] for r in result.selected], [BID, OTHER])
        self.assertEqual(stage_matching_source(result, OTHER, work), original)
        self.assertFalse((work / '.cheat-discovery-generated.json').exists())
        self.assertEqual(original.read_bytes(), b'original')

    def test_no_source_returns_empty_inventory(self):
        result = discover_sources(self.root, TITLE, self.work)
        self.assertFalse(result.source_present)
        self.assertEqual(result.candidates, [])
        self.assertEqual(result.selected, [])
        self.assertEqual(result.conflicts, [])
        self.assertFalse((self.work / "cheats").exists())

    def test_duplicate_same_bid_is_conflict_and_not_staged(self):
        first = self.put(BID + ".txt", b"one")
        second = self.put(BID.lower() + ".TXT", b"two")
        if first.samefile(second):
            self.skipTest("filesystem is case-insensitive")
        result = discover_sources(self.root, TITLE, self.work)
        self.assertEqual(result.selected, [])
        self.assertEqual(len(result.conflicts), 1)
        self.assertEqual(result.conflicts[0]["source_bid"], BID)
        self.assertFalse((self.work / "cheats").exists())

    def test_removed_source_cleans_only_generated_file(self):
        source = self.put(BID + ".txt", b"old")
        result = discover_sources(self.root, TITLE, self.work)
        stage_matching_source(result, BID, self.work)
        source.unlink()
        empty = discover_sources(self.root, TITLE, self.work)
        self.assertIsNone(stage_matching_source(empty, BID, self.work))
        self.assertFalse((self.work / "cheats" / f"{BID}.txt").exists())

    def test_mismatch_preserves_user_owned_file(self):
        user_file = self.work / "cheats" / f"{OTHER}.txt"
        user_file.parent.mkdir(parents=True)
        user_file.write_bytes(b"user")
        result = discover_sources(self.root, TITLE, self.work)
        self.assertIsNone(stage_matching_source(result, OTHER, self.work))
        self.assertEqual(user_file.read_bytes(), b"user")

    def test_nonstandard_filename_is_explicit_candidate(self):
        path = self.put("reviewed-cheats.txt")
        result = discover_sources(self.root, TITLE, self.work)
        self.assertEqual(result.selected, [])
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.candidates[0]["path"], str(path))
        self.assertIsNone(result.candidates[0]["source_bid"])
        self.assertEqual(result.candidates[0]["reason"], "non-standard filename")

    def test_symlink_escape_is_not_discovered(self):
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        (outside / f"{BID}.txt").write_bytes(b"outside")
        (self.root / TITLE / "cheats" / "escape.txt").symlink_to(outside / f"{BID}.txt")
        result = discover_sources(self.root, TITLE, self.work)
        self.assertFalse(result.source_present)
        self.assertEqual(result.candidates, [])
        self.assertEqual(result.selected, [])

    def test_deterministic_ordering(self):
        self.put("BBBBBBBBBBBBBBBB.txt", b"b")
        self.put("AAAAAAAAAAAAAAAA.txt", b"a")
        self.put("notes.txt", b"n")
        result = discover_sources(self.root, TITLE, self.work)
        self.assertEqual([r["source_bid"] for r in result.selected], ["AAAAAAAAAAAAAAAA", "BBBBBBBBBBBBBBBB"])
        self.assertEqual([r["relative_path"] for r in result.candidates if r["source_bid"] is None], [f"{TITLE}/cheats/notes.txt"])


if __name__ == "__main__":
    unittest.main()
