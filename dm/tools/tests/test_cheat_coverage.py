import unittest
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / "tests")]
from cheat_features import prepare, stage_features
from cheat_switch import digest as switch_digest
from test_exefs_patch import make_mod0_nso
from dm.tools.cheat_coverage import reconcile


TITLE = "01008F6008C5E000"
MAIN = "709bfd66115298640155fcc4979dba15"
MODULE = MAIN
DIGEST = "a" * 64


def rows(count=65):
    return [dict(ordinal=i, source_label=f"Source {i}", family="test",
                 role="global_restore" if i == 1 else "toggle", source_digest=DIGEST)
            for i in range(1, count + 1)]


MODULES = [dict(module="main", build_id=MAIN)]
GROUP_DIGEST = "c" * 64


def mapping(count=65, choices=False, reset=True):
    entries = []
    for ordinal in range(1, count + 1):
        if ordinal == 1:
            if count == 65 and reset:
                entries.append(dict(ordinal=ordinal, action="reset", evidence={
                    "kind": "verified_reset", "source_ordinal": ordinal,
                    "implementation_id": "reset-global-v1"}))
            continue
        if choices and ordinal == 2:
            entries.append(dict(ordinal=ordinal, feature_id="nature", choice_id="bold",
                                group_sha256=GROUP_DIGEST, binding=MODULES[0]))
        else:
            entries.append(dict(ordinal=ordinal, feature_id=f"feature-{ordinal}",
                                group_sha256=GROUP_DIGEST, binding=MODULES[0]))
    return dict(title_id=TITLE, main_build_id=MAIN, modules=MODULES,
                source_digest=DIGEST, entries=entries)


def manifest(count=65, choices=False):
    features = []
    for ordinal in range(1, count + 1):
        if count == 65 and ordinal == 1:
            continue
        payload = {}
        if choices and ordinal == 2:
            payload["choices"] = [dict(id="bold", value=1, label="Bold")]
        features.append(dict(
            id="nature" if choices and ordinal == 2 else f"feature-{ordinal}",
            bindings=[MODULES[0]], source_sha256=GROUP_DIGEST, payload=payload,
        ))
    return dict(title_id=TITLE, main_build_id=MAIN, modules=MODULES,
                features=features)


class TestCoverageReconciliation(unittest.TestCase):
    def test_actual_finalized_manifest_from_staged_fixture(self):
        import json
        import os
        import subprocess
        import tempfile
        from unittest.mock import patch

        title, bid = "0100000000001234", "ab" * 16
        identity = title, bid, bid
        nop, sub = 0xD503201F, 0x51000400
        group = ("speed", "Speed", ((8, sub, ((nop,), (sub,)), None),),
                 dict(choices=[dict(id="off", value=1, label="Off"),
                               dict(id="on", value=2, label="On")], default_choice=1))
        review = dict(id="speed-feature", executor=True, behavior="synthetic fixture",
                      source_sha256=switch_digest(group))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / title).mkdir()
            source = root / "main.nso"
            source.write_bytes(make_mod0_nso([nop, 0, sub, 0xD65F03C0], b"", bid))
            with patch.dict(os.environ, DM_GAME=title, DM_GAMES_DIR=tmp, DM_REWRITE_J="1"):
                program = dict(title_id=title, main_build_id=bid, platform="mac")
                profile = {"CHEAT_SWITCHES": {identity: [group]},
                           "CHEAT_SWITCH_REVIEWS": {identity: {"speed": review}}}
                draft, rejected = prepare(program, {"main": source}, profile, [])
                self.assertFalse(rejected)
                modules = root / "dm"
                modules.mkdir()
                plan = root / "plan.json"
                import tool_inputs
                plan.write_text(json.dumps(tool_inputs.switch_inputs(draft)))
                (root / title / "patches.py").write_text(
                    f"CHEAT_SWITCHES = {{{identity!r}: [{group!r}]}}\n")
                rewritten = subprocess.run([sys.executable, "-B", TOOLS / "patch_nso.py", source, modules,
                                            "main", bid, plan], capture_output=True, text=True)
                self.assertEqual(rewritten.returncode, 0, rewritten.stderr)
                staged = json.loads(stage_features(program, draft, modules, root).read_text())

        source_rows = [dict(ordinal=1, role="global_restore", source_digest=DIGEST),
                       dict(ordinal=2, role="toggle", source_digest=DIGEST,
                            required_axes=["species-form", "item", "level"])]
        actual_mapping = dict(
            title_id=title, main_build_id=bid,
            modules=[dict(module="main", build_id=bid)], source_digest=DIGEST,
            entries=[dict(ordinal=1, action="reset", evidence={
                "kind": "verified_reset", "source_ordinal": 1,
                "implementation_id": "fixture-reset-v1"}), dict(
                ordinal=2, feature_id="speed-feature", choice_id="off",
                group_sha256=review["source_sha256"],
                binding=dict(module="main", build_id=bid))],
        )
        report = reconcile(source_rows, actual_mapping, staged)
        self.assertEqual(report["covered_gameplay_ordinals"], [2])
        self.assertEqual(report["reset_ordinal"], 1)
        self.assertEqual(report["unresolved_ordinals"], [])


    def test_full_map_separates_gameplay_coverage_and_reset(self):
        report = reconcile(rows(), mapping(choices=True), manifest(choices=True))

        self.assertEqual(report["covered_gameplay_ordinals"], list(range(2, 66)))
        self.assertEqual(report["missing_gameplay_ordinals"], [])
        self.assertEqual(report["reset_ordinal"], 1)
        self.assertEqual(report["unresolved_ordinals"], [])
        self.assertFalse(report["release_authorized"])

    def test_partial_map_lists_all_unmapped_ordinals(self):
        report = reconcile(rows(), mapping(3, reset=False), manifest(3))

        self.assertEqual(report["covered_gameplay_ordinals"], [2, 3])
        self.assertEqual(report["missing_gameplay_ordinals"], list(range(4, 66)))
        self.assertIsNone(report["reset_ordinal"])
        self.assertEqual(report["unresolved_ordinals"], [1, *range(4, 66)])

    def test_choice_requires_matching_actual_manifest_payload_choices(self):
        bad = manifest(choices=True)
        nature = next(feature for feature in bad["features"] if feature["id"] == "nature")
        nature["payload"]["choices"][0]["id"] = "other"

        with self.assertRaisesRegex(ValueError, "choice"):
            reconcile(rows(2), mapping(2, choices=True), bad)

    def test_rejects_duplicate_targets_unknown_options_and_identity_digest_mismatch(self):
        duplicate = mapping(3)
        duplicate["entries"][1]["feature_id"] = "feature-2"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            reconcile(rows(3), duplicate, manifest(3))

        unknown = mapping(3)
        unknown["entries"][1]["feature_id"] = "absent"
        with self.assertRaisesRegex(ValueError, "unknown"):
            reconcile(rows(3), unknown, manifest(3))

        wrong_digest = mapping(3)
        wrong_digest["source_digest"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "digest"):
            reconcile(rows(3), wrong_digest, manifest(3))

        wrong_group = mapping(65)
        wrong_group["entries"] = [entry for entry in wrong_group["entries"] if entry["ordinal"] != 1]
        wrong_group["entries"][0]["group_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "group digest"):
            reconcile(rows(), wrong_group, manifest())

        wrong_binding = mapping(65)
        wrong_binding["entries"] = [entry for entry in wrong_binding["entries"] if entry["ordinal"] != 1]
        wrong_binding["entries"][0]["binding"] = dict(module="main", build_id="b" * 32)
        with self.assertRaisesRegex(ValueError, "binding"):
            reconcile(rows(), wrong_binding, manifest(choices=False))

        wrong_program = mapping(3)
        wrong_program["title_id"] = "0100000000000000"
        with self.assertRaisesRegex(ValueError, "program"):
            reconcile(rows(3), wrong_program, manifest(3))

    def test_all_required_choice_bindings_cover_one_source_ordinal(self):
        required = [
            dict(feature_id="mode", choice_id="full-ditto", axis="species-form", group_id="encounter-v1",
                 group_sha256=GROUP_DIGEST, binding=MODULES[0]),
            dict(feature_id="item", choice_id="master", axis="item", group_id="encounter-v1",
                 group_sha256=GROUP_DIGEST, binding=MODULES[0]),
            dict(feature_id="level", choice_id="100", axis="level", group_id="encounter-v1",
                 group_sha256=GROUP_DIGEST, binding=MODULES[0]),
        ]
        grouped = mapping(2, reset=False)
        grouped["entries"] = [dict(ordinal=2, required=required,
                                   required_axes=["species-form", "item", "level"])]
        actual = dict(title_id=TITLE, main_build_id=MAIN, modules=MODULES, features=[
            dict(id="mode", bindings=MODULES, source_sha256=GROUP_DIGEST,
                 payload={"choices": [{"id": "full-ditto"}]}),
            dict(id="item", bindings=MODULES, source_sha256=GROUP_DIGEST,
                 payload={"choices": [{"id": "master"}]}),
            dict(id="level", bindings=MODULES, source_sha256=GROUP_DIGEST,
                 payload={"choices": [{"id": "100"}]}),
        ])
        self.assertEqual(reconcile(rows(2), grouped, actual)["covered_gameplay_ordinals"], [2])

        grouped["entries"][0]["required"] = required[:-1]
        grouped["entries"][0]["required_axes"] = ["species-form", "item", "level"]
        with self.assertRaisesRegex(ValueError, "required.*binding"):
            reconcile(rows(2), grouped, actual)

    def test_same_combination_in_other_axes_needs_group_scope(self):
        item = dict(feature_id="encounter", choice_id="full-ditto", axis="item",
                    group_id="encounter-v1", group_sha256=GROUP_DIGEST, binding=MODULES[0])
        mode = dict(item, axis="species-form")
        del item["group_id"]
        del mode["group_id"]
        grouped = mapping(2, reset=False)
        grouped["entries"] = [dict(ordinal=2, required=[item, mode],
                                   required_axes=["species-form", "item"])]
        actual = dict(title_id=TITLE, main_build_id=MAIN, modules=MODULES, features=[
            dict(id="encounter", bindings=MODULES, source_sha256=GROUP_DIGEST,
                 payload={"choices": [{"id": "full-ditto"}]})])
        with self.assertRaisesRegex(ValueError, "group/axis"):
            reconcile(rows(2), grouped, actual)
        item["group_id"] = mode["group_id"] = "encounter-v1"
        self.assertEqual(reconcile(rows(2), grouped, actual)["covered_gameplay_ordinals"], [2])

    def test_violet_encounter_24_choice_group_maps_real_manifest_choices(self):
        sys.path.insert(0, str(TOOLS.parents[1] / "dm/games/01008F6008C5E000"))
        from encounter import encounter
        identity = ("01008F6008C5E000", "709bfd66115298640155fcc4979dba15",
                    "709bfd66115298640155fcc4979dba15")
        group, review = encounter(identity)
        self.assertEqual(len(group[3]["choices"]), 24)
        title, main = identity[:2]
        binding = dict(module="main", build_id=identity[2])
        selected = group[3]["choices"][0]
        src = [dict(ordinal=n, role="effect", source_digest=DIGEST) for n in range(1, 15)]
        src.append(dict(ordinal=15, role="effect", source_digest=DIGEST,
                        required_axes=["species-form", "item", "level"]))
        plan = dict(title_id=title, main_build_id=main, modules=[binding], source_digest=DIGEST,
                    entries=[dict(ordinal=15, required_axes=["species-form", "item", "level"], required=[dict(
                        feature_id="violet-400-encounter", choice_id=selected["id"],
                        axis=axis, group_id="encounter-v1", group_sha256=review["source_sha256"],
                        binding=binding) for axis in ("species-form", "item", "level")])])
        final = dict(title_id=title, main_build_id=main, modules=[binding], features=[dict(
            id="violet-400-encounter", bindings=[binding], source_sha256=review["source_sha256"],
            payload={"choices": group[3]["choices"]})])
        self.assertEqual(reconcile(src, plan, final)["covered_gameplay_ordinals"], [15])

    def test_scoped_reset_requires_matching_implementation_and_affected_choices(self):
        src = [dict(ordinal=1, role="global_restore", source_digest=DIGEST),
               dict(ordinal=2, role="effect", source_digest=DIGEST, reset_scope="encounter-v1")]
        plan = dict(title_id=TITLE, main_build_id=MAIN, modules=MODULES, source_digest=DIGEST,
                    entries=[dict(ordinal=1, action="reset", evidence={
                        "kind": "verified_reset", "source_ordinal": 1, "implementation_id": "r1",
                        "scope": "encounter-v1", "affected_choices": ["full-ditto"]}),
                        dict(ordinal=2, feature_id="feature-2", group_sha256=GROUP_DIGEST,
                             binding=MODULES[0], reset_scope="encounter-v1", implementation_id="wrong")])
        with self.assertRaisesRegex(ValueError, "reset evidence"):
            reconcile(src, plan, manifest(2))

    def test_disabled_or_absent_feature_is_not_a_reset(self):
        partial = manifest(2)
        partial["features"] = []
        report = reconcile(rows(), mapping(65), manifest())

        self.assertEqual(report["reset_ordinal"], 1)
        self.assertEqual(report["missing_gameplay_ordinals"], [])
        self.assertEqual(report["unresolved_ordinals"], [])

        partial["features"] = []
        no_reset_map = mapping(65)
        no_reset_map["entries"] = []
        report = reconcile(rows(), no_reset_map, partial)
        self.assertIsNone(report["reset_ordinal"])
        self.assertEqual(report["unresolved_ordinals"], [1, *range(2, 66)])
