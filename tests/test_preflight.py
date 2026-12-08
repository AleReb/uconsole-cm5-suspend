# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import runpy
import unittest


preflight = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packaging/uconsole-suspend-preflight"))


class Gpio11Tests(unittest.TestCase):
    def test_ignores_sections_for_other_modules(self):
        self.assertEqual(preflight["gpio11_settings"]("[cm4s]\ngpio=11=op,dh\n[pi4]\ngpio=11=op\n"), [])

    def test_reports_sections_the_cm5_applies(self):
        config = "gpio=11=op,dh\n[cm5]\ngpio=10,11=ip # jack\n[all]\ngpio=111=op\n"
        self.assertEqual(preflight["gpio11_settings"](config), ["[all] gpio=11=op,dh", "[cm5] gpio=10,11=ip"])


if __name__ == "__main__":
    unittest.main()
