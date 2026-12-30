"""Pure schema and resolver tests for shared variant plans."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_variant_plan as vp

NOP = 0xD503201F
MOV = lambda n: 0x52800000 | (n << 5)


def program():
    return {"title_id": "01008F6008C5E000", "main_build_id": "709bfd66115298640155fcc4979dba15",
            "modules": [{"module": "main", "build_id": "709BFD66115298640155FCC4979DBA15"}]}


def groups():
    nature = {"id": "nature", "module": "main", "build_id": program()["main_build_id"], "default": 0,
              "sites": [{"offset": 0x100, "original": NOP, "variants": {str(i): [MOV(i)] for i in range(1, 26)}},
                        {"offset": 0x200, "original": NOP, "variants": {str(i): [MOV(i)] for i in range(1, 26)}}],
              "choices": []}
    candy = {"id": "candy", "module": "main", "build_id": program()["main_build_id"], "default": 0,
             "sites": [{"offset": 0x300, "original": NOP, "variants": {str(i): [MOV(i)] for i in range(1, 6)}}],
             "choices": []}
    return [nature, candy]


class TestVariantPlan(unittest.TestCase):
    def test_two_sites_and_nature25_candy5_resolve(self):
        features = ([{"id": f"nature-{i}", "choice": {"group": "nature", "value": i}} for i in range(1, 26)] +
                    [{"id": f"candy-{i}", "choice": {"group": "candy", "value": i}} for i in range(1, 6)])
        gs = groups()
        gs[0]["choices"] = [f"nature-{i}" for i in range(1, 26)]
        gs[1]["choices"] = [f"candy-{i}" for i in range(1, 6)]
        plan = vp.canonical_plan(program(), gs, features)
        by_id = {g["id"]: g for g in plan["groups"]}
        self.assertEqual(len(by_id["nature"]["sites"]), 2)
        self.assertEqual(len(by_id["nature"]["sites"][0]["variants"]), 25)
        self.assertEqual(len(by_id["candy"]["sites"][0]["variants"]), 5)
        state = vp.resolve(plan, {"nature-25": True, "candy-5": True})
        self.assertEqual(state["groups"], (("candy", 5), ("nature", 25)))
        self.assertEqual(len(state["enabled"]), 2)

    def test_duplicate_site_owner_and_capacity_rejected(self):
        duplicate = groups()
        duplicate[1] = dict(duplicate[1], sites=[{"offset": 0x100, "original": NOP, "variants": {"1": [MOV(1)]}}])
        with self.assertRaisesRegex(ValueError, "multiple owners"):
            vp.canonical_plan(program(), duplicate)
        too_many = [dict(groups()[0], id=f"g{i}") for i in range(33)]
        for i, g in enumerate(too_many):
            g["sites"] = [{"offset": 4 * (i + 1), "original": NOP, "variants": {"1": [MOV(1)]}}]
        with self.assertRaisesRegex(ValueError, "too many"):
            vp.canonical_plan(program(), too_many)

    def test_full_identity_and_malformed_inputs(self):
        with self.assertRaises(ValueError): vp.canonical_plan({**program(), "main_build_id": "bad"}, groups())
        with self.assertRaises(ValueError): vp.canonical_plan({**program(), "modules": []}, groups())
        bad = groups(); bad[0] = dict(bad[0], build_id="0" * 32)
        with self.assertRaisesRegex(ValueError, "identity"):
            vp.canonical_plan(program(), bad)
        bad = groups(); bad[0] = dict(bad[0], default=0)
        bad[0]["sites"] = [dict(bad[0]["sites"][0], variants={"2": [MOV(2)]}), bad[0]["sites"][1]]
        with self.assertRaisesRegex(ValueError, "different selector domains"):
            vp.canonical_plan(program(), bad)

    def test_strict_scalars_scoped_sites_and_choice_coverage(self):
        bad = groups(); bad[0] = dict(bad[0], choices=[])
        bad[0]["sites"] = [dict(bad[0]["sites"][0], variants={True: [MOV(1)]})]
        with self.assertRaises(ValueError): vp.canonical_plan(program(), bad, [])
        other = {"module": "other", "build_id": program()["main_build_id"]}
        p = {**program(), "modules": [program()["modules"][0], other]}
        cross = [dict(groups()[0], module="other", sites=[{"offset": 0x100, "original": NOP, "variants": {"1": [MOV(1)]}}])]
        self.assertEqual(len(vp.canonical_plan(p, cross)["groups"]), 1)

    def test_explicitly_disabled_dependency_rejected(self):
        fs = [{"id": "a", "choice": {"group": "nature", "value": 1}, "requires": ["b"]},
              {"id": "b", "choice": {"group": "nature", "value": 1}}]
        plan = vp.canonical_plan(program(), [dict(g, choices=["a", "b"] if g["id"] == "nature" else []) for g in groups()], fs)
        with self.assertRaisesRegex(ValueError, "disabled"):
            vp.resolve(plan, {"a": True, "b": False})

    def test_dependencies_exclusion_conflict_and_cycle(self):
        fs = [
            {"id": "a", "choice": {"group": "nature", "value": 1}, "requires": ["b"]},
            {"id": "b", "choice": {"group": "nature", "value": 1}},
            {"id": "c", "choice": {"group": "nature", "value": 2}, "excludes": ["b"]},
        ]
        dep_groups = [dict(g, choices=["a", "b", "c"] if g["id"] == "nature" else []) for g in groups()]
        plan = vp.canonical_plan(program(), dep_groups, fs)
        self.assertEqual(vp.resolve(plan, {"a": True})["enabled"], ("a", "b"))
        with self.assertRaisesRegex(ValueError, "exclusive"):
            vp.resolve(plan, {"a": True, "c": True})
        cycle = [{"id": "x", "choice": {"group": "nature", "value": 1}, "requires": ["y"]},
                 {"id": "y", "choice": {"group": "nature", "value": 1}, "requires": ["x"]}]
        with self.assertRaisesRegex(ValueError, "cyclic"):
            vp.canonical_plan(program(), groups(), cycle)

    def test_digest_stable_and_zero_default(self):
        plan = vp.canonical_plan(program(), groups(), [])
        self.assertEqual(vp.resolve(plan)["groups"], (("candy", 0), ("nature", 0)))
        self.assertEqual(vp.plan_digest(plan), vp.plan_digest(vp.canonical_plan(program(), groups(), [])))
        with self.assertRaisesRegex(ValueError, "unknown"):
            vp.resolve(plan, {"missing": True})

    def test_canonical_choices_digest_and_mutation_isolation(self):
        gs = groups(); gs[0]["choices"] = ("z", "a")
        features = [{"id": "a", "choice": {"group": "nature", "value": 1}},
                    {"id": "z", "choice": {"group": "nature", "value": 2}}]
        gs[0]["choices"] = ("z", "a")
        p1 = vp.canonical_plan(program(), gs, features)
        gs[0]["choices"] = ("a", "z"); features.reverse()
        p2 = vp.canonical_plan(program(), gs, features)
        self.assertEqual(vp.plan_digest(p1), vp.plan_digest(p2))
        self.assertIsNot(p1["groups"][1]["choices"], gs[0]["choices"])
        gs[0]["choices"] = ("z", "a")
        self.assertEqual(p1["groups"][1]["choices"], ["a", "z"])
        self.assertEqual(vp.resolve(p1, ["a"])["enabled"], ("a",))

    def test_rejects_forged_plan_and_bad_version_or_group(self):
        plan = vp.canonical_plan(program(), groups(), [])
        for forged in ({"version": True, "program": plan["program"], "groups": [], "features": []},
                       {"version": 1, "program": plan["program"], "groups": []},
                       {"version": 1.0, "program": plan["program"], "groups": [], "features": []}):
            with self.assertRaises(ValueError): vp.resolve(forged)
        bad = [{"id": "x", "choice": {"group": [], "value": 1}}]
        with self.assertRaises(ValueError): vp.canonical_plan(program(), groups(), bad)

    def test_rejects_sparse_domain_and_overlapping_dependencies(self):
        bad = groups(); bad[0]["sites"] = [dict(bad[0]["sites"][0], variants={"1": [MOV(1)], "3": [MOV(3)]}), dict(bad[0]["sites"][1], variants={"1": [MOV(1)], "3": [MOV(3)]})]
        with self.assertRaisesRegex(ValueError, "dense"):
            vp.canonical_plan(program(), bad)
        overlap = [{"id": "x", "choice": {"group": "nature", "value": 1}, "requires": ["y"], "excludes": ["y"]},
                   {"id": "y", "choice": {"group": "nature", "value": 2}}]
        with self.assertRaisesRegex(ValueError, "both required"):
            vp.canonical_plan(program(), [dict(g, choices=["x", "y"] if g["id"] == "nature" else []) for g in groups()], overlap)


if __name__ == "__main__":
    unittest.main()
