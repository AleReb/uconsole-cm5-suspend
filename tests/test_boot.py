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

    def test_reports_only_the_disabling_of_the_dwc2_irq_as_a_usb_host_failure(self):
        check = boot["run_checks"]
        files = {"/sys/power/state": "mem", "/sys/power/mem_sleep": "[deep]",
                 "/proc/interrupts": "  58: 123 0 GICv2 105 Level 1000480000.usb, dwc2_hsotg:usb1"}
        for irq in (58, 33, 580):
            log = ["PM: suspend entry (deep)", f"Disabling IRQ #{irq}", "PM: suspend exit"]
            with self.subTest(irq=irq), patch.dict(check.__globals__, {
                "read_text": lambda path: files.get(str(path), ""),
                "command": lambda *args: SimpleNamespace(returncode=0, stdout="active"),
                "rex_audio_unit": lambda: None,
                "hardware_checks": lambda: [(True, "Built-in uConsole keyboard detected.")],
                "firmware_rtc": lambda: Path("/sys/class/rtc/rtc0"),
                "journal_cursor": lambda: "cursor",
                "known_usb_devices": lambda: (set(), set()),
                "kernel_log": lambda cursor, priority=None: [] if priority else log,
            }):
                errors = [message for ok, message in check("7.3.7-uconsole-cm5-suspend", True, 20) if not ok]
                if irq == 58:
                    self.assertEqual(len(errors), 1)
                    self.assertIn("DWC2 USB host IRQ 58 was disabled", errors[0])
                else:
                    self.assertEqual(errors, [])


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

    def test_staged_cmdline_path_is_relative_to_os_prefix(self):
        (self.partition / "config.txt").write_text("dtoverlay=clockworkpi-uconsole-cm5\n")
        (self.partition / "cmdline.txt").write_text("root=PARTUUID=abcd-02 rootwait\n")
        (self.installation.package / "firmware" / "overlays").mkdir(parents=True)
        with patch.object(self.installation, "legacy_module_link", return_value=None), \
                patch("subprocess.run"), patch("os.sync"), patch("builtins.print"):
            self.installation.stage()

        config = dict(line.split("=", 1) for line in (self.installation.slot / "boot.txt").read_text().splitlines()
                      if "=" in line)
        cmdline = self.partition / (config["os_prefix"] + config["cmdline"])
        self.assertEqual(cmdline, self.installation.slot / "cmdline-test.txt")
        self.assertEqual(cmdline.read_text(), "root=PARTUUID=abcd-02 rootwait mem_sleep_default=deep uconsole_suspend.manual=1\n")
        self.assertEqual(config["armstub"], "uconsole-suspend/bl31-cm5.bin")

    def test_restaging_repairs_an_existing_cmdline_and_clears_verification(self):
        (self.partition / "config.txt").write_text("dtoverlay=clockworkpi-uconsole-cm5\n")
        (self.partition / "cmdline.txt").touch()
        slot = self.installation.slot
        slot.mkdir()
        (slot / ".kernel-release").write_text(self.installation.release)
        (slot / ".mode").write_text("buttons\n")
        (slot / ".verified").touch()
        config = slot / "boot.txt"
        config.write_text("os_prefix=uconsole-suspend/\ncmdline=/uconsole-suspend/cmdline-test.txt\n")
        with patch("subprocess.run") as run, patch("os.sync"), patch("builtins.print"):
            self.installation.stage(buttons=True)
        run.assert_not_called()
        self.assertEqual(config.read_text(), "os_prefix=uconsole-suspend/\ncmdline=cmdline-test.txt\n")
        self.assertFalse((slot / ".verified").exists())

    def test_detects_include_cycle(self):
        (self.partition / "config.txt").write_text("include extra.txt\n")
        (self.partition / "extra.txt").write_text("include config.txt\n")
        with self.assertRaisesRegex(ValueError, "Circular include"):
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
