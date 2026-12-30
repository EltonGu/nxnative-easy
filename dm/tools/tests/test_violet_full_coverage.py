import hashlib
import os
import unittest
from pathlib import Path

from dm.tools.violet_cheat_coverage import SOURCE_LABELS, coverage_rows

SOURCE = Path(os.environ.get(
    "VIOLET_CHEAT_SOURCE",
    "/Volumes/zt512/switch_workspace/宝可梦：紫 [版本4.0.0]/01008F6008C5E000/cheats/709BFD6611529864.txt",
))


EXPECTED_GAMEPLAY_LABELS = [
    "? 1. Inf. HP", "? 2 Inf. PP ★", "? 3. Enemy Cannot Act", "? 4. OHK",
    "Disable Exp Share v3.0.1", "2x candy EXP (v3.0.1)", "4x candy EXP (v3.0.1)",
    "8x candy EXP (v3.0.1)", "16x candy EXP (v3.0.1)", "32x candy EXP (v3.0.1)",
    "100% Fast capture on(v3.0.1)", "Encounter Mod On (v3.0.1)",
    "Encounter Mod Level/item only", "Default Encounter", "Encounter Ditto",
    "Encounter Default Form", "Encounter Master Ball", "Encounter Mythical Pecha Berry",
    "Default Item/Level", "Encounter Level 100", "Force Shiny On (v3.0.1)",
    "4x Shiny Chance", "Ability 1", "Ability 2", "Ability Hidden", "6IV On",
    "(None) Hardy (3.0.1)", "(+Atk, -Def) Lonely (3.0.1)",
    "(+Atk, -Spd) Brave (3.0.1)", "(+Atk, -SAtk) Adamant (3.0.1)",
    "(+Atk, -SDef) Naughty (3.0.1)", "(+Def, -Atk) Bold (3.0.1)",
    "(None) Docile (3.0.1)", "(+Def, -Spd) Relaxed (3.0.1)",
    "(+Def, -SAtk) Impish (3.0.1)", "(+Def, -SDef) Lax (3.0.1)",
    "(+Spd, -Atk) Timid (3.0.1)", "(+Spd, -Def) Hasty (3.0.1)",
    "(None) Serious (3.0.1)", "(+Spd, -SAtk) Jolly (3.0.1)",
    "(+Spd, -SDef) Naive (3.0.1)", "(+SAtk, -Atk) Modest (3.0.1)",
    "(+SAtk, -Def) Mild (3.0.1)", "(+SAtk, -Spd) Quiet (3.0.1)",
    "(None) Bashful (3.0.1)", "(+SAtk, -SDef) Rash (3.0.1)",
    "(+SDef, -Atk) Calm (3.0.1)", "(+SDef, -Def) Gentle (3.0.1)",
    "(+SDef, -Spd) Sassy (3.0.1)", "(+SDef, -SAtk) Careful (3.0.1)",
    "(None) Quirky (3.0.1)", "Ignore Evolve Condition (on) (v3.0.1)",
    "2nd split Ignore Evolve Condition  (on) (v3.0.1)", "Destiny Knot inherits 6 IVs",
    "Egg 16x Shiny Chance", "Egg 64K Shiny Rolls", "Egg 64K Masuda Rolls",
    "Items No decrease v3.0.1", "Items 990 When Use", "Enable IV Judge (on) (v3.0.1)",
    "60FPS v3.0.1", "60FPS EMU v3.0.1", "Improved-Camera v3.0.1",
    "Game Speed (L3+↑/↓ Speed Up/Down",
]


class TestVioletCoverage(unittest.TestCase):
    def test_coverage_has_65_unique_source_ordinals_and_all_labels(self):
        rows = coverage_rows()

        self.assertEqual(len(rows), 65)
        self.assertEqual([row["ordinal"] for row in rows], list(range(1, 66)))
        self.assertEqual(len({row["ordinal"] for row in rows}), 65)
        self.assertEqual(rows[0]["source_label"], "Restore code")
        self.assertEqual(tuple(row["source_label"] for row in rows), SOURCE_LABELS)
        self.assertEqual([row["source_label"] for row in rows[1:]], EXPECTED_GAMEPLAY_LABELS)
        self.assertTrue(all(row["implementation_status"] == "unimplemented" for row in rows))

    @unittest.skipUnless(SOURCE.is_file(), f"exact cheat source unavailable: {SOURCE}")
    def test_coverage_matches_exact_source_labels_digest_and_provenance(self):
        rows = coverage_rows()
        lines = SOURCE.read_text(encoding="utf-8").splitlines()
        parsed_labels = [
            line[1:-1]
            for line in lines
            if line.startswith("[") and line.endswith("]")
            and not line[1:-1].startswith("--Section")
        ]

        self.assertEqual(tuple(parsed_labels), SOURCE_LABELS)
        expected_digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        self.assertEqual({row["source_digest"] for row in rows}, {expected_digest})
        self.assertTrue(all(row["family"] and row["role"] for row in rows))
        self.assertTrue(all(isinstance(row["dependencies"], list) for row in rows))
        self.assertTrue(all(row["dependencies"] == [] for row in rows))
        self.assertTrue(all(row["dependencies_status"] == "unreviewed" for row in rows))
        self.assertEqual([rows[index - 1]["family"] for index in (56, 57, 58)], ["egg"] * 3)
        self.assertTrue(all(row["implementation_status"] != "ready" for row in rows))

    def test_nature_candy_and_ability_choices_are_exclusive_groups(self):
        rows = coverage_rows()
        nature = [row for row in rows if row["family"] == "nature"]
        candy = [row for row in rows if row["family"] == "candy_multiplier"]
        abilities = [row for row in rows if row["family"] == "encounter_ability"]

        self.assertEqual(len(nature), 25)
        self.assertEqual(len(candy), 5)
        self.assertEqual(len(abilities), 3)
        for group in (nature, candy, abilities):
            self.assertEqual(len({row["mutual_exclusion_group"] for row in group}), 1)
            self.assertTrue(group[0]["mutual_exclusion_group"])

    def test_source_ordinals_exclude_section_markers(self):
        labels = [row["source_label"] for row in coverage_rows()]

        self.assertFalse(any(label.startswith("--Section") for label in labels))
        self.assertEqual(len(labels), 65)
