# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


preflight = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packaging/uconsole-suspend-preflight"))


class Gpio11Tests(unittest.TestCase):
    def test_ignores_sections_for_other_modules(self):
        self.assertEqual(preflight["gpio11_settings"]("[cm4s]\ngpio=11=op,dh\n[pi4]\ngpio=11=op\n"), [])

    def test_reports_sections_the_cm5_applies(self):
        config = "gpio=11=op,dh\n[cm5]\ngpio=10,11=ip # jack\n[all]\ngpio=111=op\n"
        self.assertEqual(preflight["gpio11_settings"](config), ["[all] gpio=11=op,dh", "[cm5] gpio=10,11=ip"])

    def test_reports_pin_inside_a_gpio_range(self):
        self.assertEqual(preflight["gpio11_settings"]("gpio=10-12=op,dh\n"), ["[all] gpio=10-12=op,dh"])


class RexUserspaceTests(unittest.TestCase):
    def test_accepts_older_systemd_on_arm64_regardless_of_distribution(self):
        check = preflight["check_host"]
        for name, version in (("Debian GNU/Linux 12", 252), ("Ubuntu 24.04 LTS", 255), ("Kali GNU/Linux Rolling", 257)):
            with self.subTest(name=name), patch.object(Path, "read_text", return_value=f'PRETTY_NAME="{name}"\n'), \
                    patch.dict(check.__globals__, {"run": lambda program, *args: "arm64" if program == "dpkg" else f"systemd {version}"}):
                self.assertEqual(check(), name)

    def test_rejects_non_arm64(self):
        check = preflight["check_host"]
        with patch.dict(check.__globals__, {"run": lambda *args: "armhf"}), self.assertRaisesRegex(ValueError, "ARM64"):
            check()


class ManagedFilesTests(unittest.TestCase):
    def test_config_digest_ignores_the_package_boot_block(self):
        import tempfile
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        plain, enabled = directory / "plain.txt", directory / "enabled.txt"
        plain.write_text("[all]\narm_freq=2400\n")
        enabled.write_text("[all]\narm_freq=2400\n\n" + preflight["boot_code"]["ENABLE"])
        self.assertEqual(preflight["managed_digest"](plain), preflight["managed_digest"](enabled))


if __name__ == "__main__":
    unittest.main()
