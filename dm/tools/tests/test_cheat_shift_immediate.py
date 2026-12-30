"""Portable instruction allow-list coverage for 32-bit immediate LSL aliases."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cheat_switch


class TestShiftImmediatePortable(unittest.TestCase):
    def setUp(self):
        import capstone
        self.md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)

    def test_accepts_w_register_immediate_lsl_alias(self):
        self.assertTrue(cheat_switch._portable(self.md, 0x531E7515))  # lsl w21, w8, #2
        self.assertTrue(cheat_switch._portable(self.md, 0x531E7517))  # lsl w23, w8, #2

    def test_rejects_register_and_x_register_shifts(self):
        # lsl w21, w8, w9 (register shift), and lsl x21, x8, #2.
        self.assertFalse(cheat_switch._portable(self.md, 0x1AC92015))
        self.assertFalse(cheat_switch._portable(self.md, 0xD37E7500))

    def test_rejects_lsl_using_x18_or_w18(self):
        self.assertFalse(cheat_switch._portable(self.md, 0x531E7512))
        self.assertFalse(cheat_switch._portable(self.md, 0x531E7512))  # w18 destination


if __name__ == "__main__":
    unittest.main()
