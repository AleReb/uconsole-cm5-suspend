# SPDX-License-Identifier: GPL-2.0-only
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


script = Path(__file__).resolve().parents[1] / "packaging/power-button"
loader = SourceFileLoader("power_button", str(script))
spec = spec_from_loader(loader.name, loader)
button = module_from_spec(spec)
loader.exec_module(button)


class ButtonTests(unittest.TestCase):
    def setUp(self):
        temporary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = temporary / "transition"
        self.modes = temporary / "mem_sleep"
        self.modes.write_text("[s2idle] deep\n")
        self.enterContext(patch.object(button, "TRANSITION", self.state))
        self.enterContext(patch.object(button, "MEM_SLEEP", self.modes))
        self.systemctl = self.enterContext(patch.object(button.subprocess, "run"))
        self.systemctl.return_value.returncode = 0

    def press(self, code, seconds=10, value=1):
        return button.handle_event((seconds, 0, button.EV_KEY, code, value))

    def test_short_press_requests_suspend_and_ignores_the_release(self):
        self.press(button.SHORT_PRESS)
        self.press(button.SHORT_PRESS, value=0)
        self.systemctl.assert_called_once_with(["/usr/bin/systemctl", "suspend"], check=False)

    def test_wakeup_short_press_cannot_suspend_the_machine_again(self):
        button.record_transition("pre")
        self.press(button.SHORT_PRESS, seconds=10)
        with patch.object(button.time, "monotonic_ns", return_value=11 * button.SECOND):
            button.record_transition("post")
        self.press(button.SHORT_PRESS, seconds=10)
        self.press(button.SHORT_PRESS, seconds=11)
        self.systemctl.assert_not_called()
        self.press(button.SHORT_PRESS, seconds=12)
        self.systemctl.assert_called_once_with(["/usr/bin/systemctl", "suspend"], check=False)

    def test_long_press_waits_for_resume_and_requests_orderly_shutdown(self):
        button.record_transition("pre")
        with patch.object(button.time, "sleep", side_effect=lambda _: button.record_transition("post")) as wait:
            self.assertTrue(self.press(button.LONG_PRESS))
        wait.assert_called_once()
        self.systemctl.assert_called_once_with(["/usr/bin/systemctl", "poweroff"], check=False)

    def test_short_press_requires_deep(self):
        self.modes.write_text("[s2idle]\n")
        with patch("sys.stderr"):
            self.press(button.SHORT_PRESS)
        self.systemctl.assert_not_called()
