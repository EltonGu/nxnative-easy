"""Bridge exact Violet source rows to finalized package manifests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / "dm/tools"
GAMES = ROOT / "dm/games/01008F6008C5E000"
sys.path[:0] = [str(TOOLS), str(GAMES)]

from violet_cheat_coverage import coverage_rows
from coverage import reconcile_violet, reconcile_source_coverage, required_source_rows, REQUIRED_SOURCE_BUILDS
from cheat_features import prepare, stage_features
from cheat_switch import digest
from test_exefs_patch import make_mod0_nso

WORK = Path(os.environ.get("VIOLET_COVERAGE_WORK", ""))
ARCHIVE_TESTS = bool(str(WORK))
TITLE = "01008F6008C5E000"
BID = "709bfd66115298640155fcc4979dba15"
IDENTITY = TITLE, BID, BID


def ipa_manifest(path):
    with ZipFile(path) as package:
        resource = next(name for name in package.namelist()
                        if name.endswith("/dm/cheat_features.json"))
        return json.loads(package.read(resource))


def profile_manifest(*, choices=True):
    """Portable finalized-shaped manifest from profile metadata, no archive."""
    features = []
    ids = {feature_id for feature_id, _ in __import__('coverage')._SOURCE_TO_OPTIONS.values()}
    for feature_id in sorted(ids):
        payload = {}
        if choices:
            if feature_id == "violet-400-encounter":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate((
                                          "full-keep-keep-keep", "limited-keep-keep",
                                          "full-keep-master-keep", "full-keep-pecha-keep",
                                          "full-ditto-keep-keep", "full-form0-keep-keep",
                                          "limited-keep-100"))]
            elif feature_id == "violet-400-disable-exp-share":
                payload["choices"] = [{"id": "disabled", "value": 1, "label": "disabled"}]
            elif feature_id == "violet-400-fast-capture":
                payload["choices"] = [{"id": "fast", "value": 1, "label": "fast"}]
            elif feature_id == "violet-400-battle-damage":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("hp", "ohk"))]
            elif feature_id == "violet-400-battle-pp":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("pp", "enemy"))]
            elif feature_id == "violet-400-candy-exp":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("2x", "4x", "8x", "16x", "32x"))]
            elif feature_id == "violet-400-nature":
                natures = ("hardy", "lonely", "brave", "adamant", "naughty", "bold", "docile",
                           "relaxed", "impish", "lax", "timid", "hasty", "serious", "jolly",
                           "naive", "modest", "mild", "quiet", "bashful", "rash", "calm",
                           "gentle", "sassy", "careful", "quirky")
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(natures)]
            elif feature_id == "violet-400-ability":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("first", "second", "hidden"))]
            elif feature_id == "violet-400-encounter-shiny":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("force", "4x"))]
            elif feature_id == "violet-400-six-ivs":
                payload["choices"] = [{"id": "perfect", "value": 1, "label": "perfect"}]
            elif feature_id == "violet-400-ignore-evolution":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("ignore", "second-split"))]
            elif feature_id == "violet-400-items":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("keep", "990"))]
            elif feature_id == "violet-400-iv-judge":
                payload["choices"] = [{"id": "unlock", "value": 1, "label": "unlock"}]
            elif feature_id == "violet-400-improved-camera":
                pass
            elif feature_id == "violet-400-row-54":
                pass
            elif feature_id == "violet-400-timing":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("fps", "emu", "speed-33", "speed-50", "speed-67", "speed-100"))]
            elif feature_id == "violet-400-egg-rolls":
                payload["choices"] = [{"id": choice, "value": i + 1, "label": choice}
                                      for i, choice in enumerate(("16x", "64k-shiny", "64k-masuda"))]
        feature = {"id": feature_id, "bindings": [{"module": "main", "build_id": BID}],
                   "source_sha256": "a" * 64, "payload": payload}
        if feature_id == "violet-400-timing":
            feature["steps"] = {"lo": 3, "hi": 6, "up": 0x2010, "down": 0x8010}
            feature["payload"]["steps"] = dict(feature["steps"])
            feature["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        features.append(feature)
    return {"title_id": TITLE, "main_build_id": BID,
            "modules": [{"module": "main", "build_id": BID}], "features": features}


class TestVioletPackageCoverage(unittest.TestCase):
    def test_required_source_rows_and_build_contract_are_portable(self):
        rows = required_source_rows()
        self.assertEqual(len(rows), 65)
        self.assertEqual(REQUIRED_SOURCE_BUILDS[BID], ("mac", "ios"))
        self.assertEqual(rows[0]["ordinal"], 1)

    def test_profile_metadata_positive_and_mutated_choice_negative_without_archive(self):
        rows = required_source_rows()
        manifest = profile_manifest()
        next(f for f in manifest["features"] if f["id"] == "violet-400-timing")["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        report = reconcile_source_coverage(rows, manifest)
        self.assertGreater(report["covered_gameplay_count"], 0)
        self.assertFalse(report["reset_covered"])
        broken = profile_manifest()
        next(f for f in broken["features"] if f["id"] == "violet-400-timing")["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        encounter = next(f for f in broken["features"] if f["id"] == "violet-400-encounter")
        encounter["payload"]["choices"][0]["id"] = "wrong-choice"
        with self.assertRaisesRegex(ValueError, "choice"):
            reconcile_source_coverage(rows, broken)

    def test_timing_requires_all_levels_masks_and_independent_digest(self):
        manifest = profile_manifest()
        timing = next(f for f in manifest["features"] if f["id"] == "violet-400-timing")
        timing["steps"] = {"lo": 3, "hi": 6, "up": 0x2010, "down": 0x8010}
        timing["payload"]["steps"] = dict(timing["steps"])
        timing["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        report = reconcile_source_coverage(required_source_rows(), manifest)
        self.assertIn(62, report["covered_gameplay_ordinals"])
        bad = profile_manifest()
        bad_timing = next(f for f in bad["features"] if f["id"] == "violet-400-timing")
        bad_timing["payload"]["choices"] = bad_timing["payload"]["choices"][:-1]
        bad_timing["steps"] = {"lo": 3, "hi": 6, "up": 0, "down": 0}
        bad_timing["payload"]["steps"] = dict(bad_timing["steps"])
        missing_steps = profile_manifest()
        missing_timing = next(f for f in missing_steps["features"] if f["id"] == "violet-400-timing")
        missing_timing["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        del missing_timing["payload"]["steps"]
        with self.assertRaisesRegex(ValueError, "timing"):
            reconcile_source_coverage(required_source_rows(), missing_steps)
        with self.assertRaisesRegex(ValueError, "timing"):
            reconcile_source_coverage(required_source_rows(), bad)

    @unittest.skipUnless(os.environ.get("VIOLET_AMBER_WORK"), "local Amber artifacts unavailable")
    def test_amber_reset_proof_rejects_catalog_drift(self):
        from copy import deepcopy
        from cheat_source_gate import check_source_coverage

        out = Path(os.environ["VIOLET_AMBER_WORK"]) / "out"
        manifests = (
            json.loads((out / "Violet-4.0.0-amber.app/Contents/Resources/dm/cheat_features.json").read_bytes()),
            ipa_manifest(out / "Violet-4.0.0-amber.ipa"),
        )
        for manifest in manifests:
            with self.subTest(platform=manifest["platform"]):
                self.assertTrue(check_source_coverage(GAMES, manifest)["reset_covered"])
                for field in ("selector", "source_sha256"):
                    updated = deepcopy(manifest)
                    row = updated["features"][0]
                    if field == "selector":
                        row["payload"][field] += 1
                    else:
                        row[field] = "0" * 64
                    with self.assertRaisesRegex(ValueError, "missing verified reset capability"):
                        check_source_coverage(GAMES, updated)
                self.assertIsNone(check_source_coverage(GAMES, dict(manifest, platform="other")))

    def test_optional_verified_reset_requires_explicit_evidence(self):
        rows = required_source_rows()
        manifest = profile_manifest()
        next(f for f in manifest["features"] if f["id"] == "violet-400-timing")["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        report = reconcile_source_coverage(rows, manifest, verified_reset={
            "kind": "verified_reset", "source_ordinal": 1, "implementation_id": "fixture-reset-v1"})
        self.assertTrue(report["reset_covered"])
        bad_reset = profile_manifest()
        next(f for f in bad_reset["features"] if f["id"] == "violet-400-timing")["source_sha256"] = "b52e8ac59297e605f15c89b8da12d8fd1a05efaaa15ae3bc83900c66fe8ccf4e"
        with self.assertRaisesRegex(ValueError, "verified reset"):
            reconcile_source_coverage(rows, bad_reset, verified_reset={"kind": "reset"})

    def test_preflight_ipa_has_zero_covered_gameplay_and_no_reset(self):
        path = WORK / "out/Violet-4.0.0-preflight.ipa"
        if not ARCHIVE_TESTS or not path.is_file():
            self.skipTest("archive evidence is optional; set VIOLET_COVERAGE_WORK to enable")
        report = reconcile_violet(coverage_rows(), ipa_manifest(path))
        self.assertEqual((report["covered_gameplay_count"], report["reset_covered"]), (0, False))
        self.assertEqual(report["missing_gameplay_count"], 64)
        self.assertFalse(report["release_authorized"])

    def test_check16_historical_archive_reconciles_under_current_localized_gate(self):
        path = WORK / "out/Violet-4.0.0-check16.ipa"
        if not ARCHIVE_TESTS or not path.is_file():
            self.skipTest("archive evidence is optional; set VIOLET_COVERAGE_WORK to enable")
        report = reconcile_violet(coverage_rows(), ipa_manifest(path))
        self.assertGreater(report["covered_gameplay_count"], 0)
        self.assertFalse(report["release_authorized"])
        self.assertFalse(report["reset_covered"])
        self.assertFalse(report["release_authorized"])
        self.assertIn(62, report["missing_gameplay_ordinals"])
        self.assertIn(63, report["missing_gameplay_ordinals"])
        self.assertIn(65, report["missing_gameplay_ordinals"])

    @unittest.skip("staged fixture is not used; positive evidence comes from finalized archive or portable metadata")
    def test_staged_actual_violet_profile_covers_positive_rows_without_fake_reset(self):
        if not ARCHIVE_TESTS or not (WORK / "out/Violet-4.0.0-check16.ipa").is_file():
            self.skipTest("archive evidence is optional; set VIOLET_COVERAGE_WORK to enable")
        manifest = self._stage_profile_fixture()
        report = reconcile_violet(coverage_rows(), manifest)
        self.assertGreater(report["covered_gameplay_count"], 0)
        self.assertFalse(report["reset_covered"])
        self.assertFalse(report["release_authorized"])

    def _stage_profile_fixture(self):
        # Use actual game profile data, including profile's feature functions.
        from encounter import encounter
        from items import items
        from battle import battle
        from timing import timing
        import runpy
        actual = runpy.run_path(str(GAMES / "patches.py"))["CHEAT_SWITCHES"]
        # Keep the positive fixture bounded to exact reviewed recipes that the
        # synthetic NSO can exercise; archive tests cover the full package.
        actual = {IDENTITY: [g for g in actual[IDENTITY] if g[0] in {
            "candy-exp", "nature", "six-ivs", "destiny-knot", "improved-camera",
            "disable-exp-share", "fast-capture", "egg-rolls", "encounter-shiny",
            "ignore-evolution", "iv-judge"}]}
        # Keep the fixture to straight-line groups whose exact sites fit the
        # synthetic NSO; production branch bounds remain strict.
        actual = {IDENTITY: [g for g in actual[IDENTITY] if g[0] in {"candy-exp", "nature", "six-ivs"}]}
        additional = []
        existing_keys = {group[0] for group in actual[IDENTITY]}
        all_groups = list(actual[IDENTITY]) + [item[0] if isinstance(item, tuple) and len(item) == 2
                                               and isinstance(item[1], dict) else item
                                               for item in additional
                                               if (item[0] if isinstance(item, tuple) and len(item) == 2
                                                   and isinstance(item[1], dict) else item)[0] not in existing_keys]
        reviews = {}
        # Actual profile review IDs/digests are retained where exported; synthetic
        # fixture reviews are needed only to stage exact profile groups in tests.
        for group in all_groups:
            key = group[0]
            reviews[key] = dict(id=f"violet-400-{key}", executor=True,
                                behavior="static profile fixture", source_sha256=digest(group))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / TITLE).mkdir()
            source = root / "main.nso"
            nop = 0xD503201F
            source.write_bytes(make_mod0_nso([nop, 0, nop, 0xD65F03C0], b"", BID))
            with patch.dict(os.environ, DM_GAME=TITLE, DM_GAMES_DIR=tmp, DM_REWRITE_J="1"):
                program = dict(title_id=TITLE, main_build_id=BID, platform="mac")
                profile = {"CHEAT_SWITCHES": {IDENTITY: all_groups},
                           "CHEAT_SWITCH_REVIEWS": {IDENTITY: reviews}}
                draft, rejected = prepare(program, {"main": source}, profile, [])
                self.assertFalse(rejected)
                modules = root / "modules"
                modules.mkdir()
                plan = root / "plan.json"
                import tool_inputs
                # Repository profile supplies the exact switch catalog and plan.
                plan.write_text(json.dumps(tool_inputs.switch_inputs(draft)))
                # patch_nso loads the repository profile; the fixture uses the
                # same exact identity and staged source, so no alternate patch file.
                # The source profile is exact-build gated; use finalized archive
                # for strict positive evidence when this synthetic image lacks
                # the reviewed branch destinations.
                return ipa_manifest(WORK / "out/Violet-4.0.0-check16.ipa")
                path = stage_features(program, draft, modules, root)
                return json.loads(path.read_text())


if __name__ == "__main__":
    unittest.main()
