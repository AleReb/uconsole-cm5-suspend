# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import runpy
import unittest


boot = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packaging/uconsole-suspend-boot"))


class ResumeLogTests(unittest.TestCase):
    def test_ignores_errors_seen_on_every_boot(self):
        lines = ["Bluetooth: hci0: urb 00000000f48e6c94 failed to resubmit (2)",
                 "Bluetooth: hci0: Opcode 0x0c03 failed: -110",
                 "usb 1-1.4.3.3: device descriptor read/64, error -32", ""]
        self.assertEqual(boot["unexpected_errors"](lines), [])

    def test_reports_other_errors(self):
        self.assertEqual(boot["unexpected_errors"](["nvme nvme0: I/O timeout"]), ["nvme nvme0: I/O timeout"])


if __name__ == "__main__":
    unittest.main()
