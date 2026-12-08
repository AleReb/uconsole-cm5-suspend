# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


boot = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packaging/uconsole-suspend-boot"))


class ResumeLogTests(unittest.TestCase):
    def test_ignores_errors_seen_on_every_boot(self):
        lines = ["Bluetooth: hci0: urb 00000000f48e6c94 failed to resubmit (2)",
                 "Bluetooth: hci0: Opcode 0x0c03 failed: -110",
                 "usb 1-1.4.3.3: device descriptor read/64, error -32", ""]
        self.assertEqual(boot["unexpected_errors"](lines, {"hci0"}, {"1-1.4.3.3"}), [])

    def test_keeps_similar_errors_from_other_adapters(self):
        lines = ["Bluetooth: hci1: Opcode 0x0c03 failed: -110", "usb 2-1: device descriptor read/64, error -32"]
        self.assertEqual(boot["unexpected_errors"](lines, {"hci0"}, {"1-1.4.3.3"}), lines)

    def test_reports_other_errors(self):
        self.assertEqual(boot["unexpected_errors"](["nvme nvme0: I/O timeout"]), ["nvme nvme0: I/O timeout"])


class FirmwareConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.partition = self.root / "boot"
        self.partition.mkdir()
        package = self.root / "package"
        package.mkdir()
        (package / "kernel-release").write_text("7.3.7-uconsole-cm5-suspend\n")
        self.installation = boot["BootInstallation"](self.partition, package)

    def test_finds_legacy_boot_mount(self):
        (self.partition / "config.txt").touch()
        modern = self.partition / "firmware"
        modern.mkdir()
        with patch.object(Path, "is_mount", lambda path: path == self.partition):
            self.assertEqual(boot["firmware_directory"]((modern, self.partition)), self.partition)

    def test_nested_include_selects_cm5_cmdline(self):
        (self.partition / "boards").mkdir()
        (self.partition / "config.txt").write_text("[all]\ninclude boards/rex.txt\n")
        (self.partition / "boards/rex.txt").write_text(
            "[pi4]\ncmdline=cm4.txt\n[cm5]\ndtoverlay=clockworkpi-uconsole-cm5\ncmdline=/rex-cm5.txt\n"
        )
        expected = self.partition / "rex-cm5.txt"
        expected.write_text("root=PARTUUID=abcd-02 rootwait\n")
        self.assertEqual(self.installation.test_config(), expected)

    def test_managed_include_preserves_original_cmdline(self):
        (self.partition / "config.txt").write_text("dtoverlay=clockworkpi-uconsole-cm5\n" + boot["ENABLE"])
        self.installation.slot.mkdir()
        (self.installation.slot / "boot.txt").write_text("cmdline=/uconsole-suspend/cmdline-test.txt\n")
        expected = self.partition / "cmdline.txt"
        expected.touch()
        self.assertEqual(self.installation.test_config(), expected)

    def test_detects_include_cycle(self):
        (self.partition / "config.txt").write_text("include extra.txt\n")
        (self.partition / "extra.txt").write_text("include config.txt\n")
        with self.assertRaisesRegex(ValueError, "Inclusión circular"):
            self.installation.test_config()

    def test_finds_cm5_rtc_when_an_external_rtc_is_first(self):
        for index, compatible in enumerate((b"nxp,pcf85063a\0", b"raspberrypi,rpi-rtc\0")):
            rtc = self.root / f"rtc{index}"
            (rtc / "device/of_node").mkdir(parents=True)
            (rtc / "wakealarm").touch()
            (rtc / "device/of_node/compatible").write_bytes(compatible)
        self.assertEqual(boot["firmware_rtc"](self.root), self.root / "rtc1")

    def test_dry_verification_does_not_approve_persistent_boot(self):
        self.installation.slot.mkdir()
        (self.installation.slot / ".kernel-release").write_text(self.installation.release)
        globals_ = self.installation.verify.__globals__
        with patch.dict(globals_, {"REPORT_DIRECTORY": self.root / "reports",
                                   "run_checks": lambda *args: [(True, "Firmware presente.")]}), \
                patch.object(globals_["os"], "uname", return_value=SimpleNamespace(release=self.installation.release)), \
                patch("builtins.print"):
            self.installation.verify(suspend=False)
        self.assertFalse((self.installation.slot / ".verified").exists())


if __name__ == "__main__":
    unittest.main()
