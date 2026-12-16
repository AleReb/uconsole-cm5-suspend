# SPDX-License-Identifier: GPL-2.0-only
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

online = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packaging/uconsole-suspend-online"))
boot = online["boot"]
OLD = "7.3.7-uconsole-cm5-suspend"
NEW = OLD + "-r10"
VERSION = "7.3.7+20261202-10+source"


class OnlineTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.partition = self.root / "boot"
        self.installed = self.root / "installed"
        self.backup = self.root / "backup"
        self.modules = self.root / "modules"
        self.state = self.root / "state"
        self.audio = self.root / "audio/trial.conf"
        self.trial = self.partition / "uconsole-next"
        self.normal = self.partition / "uconsole-suspend"
        self.kernel = OLD
        self.tryboot = self.partition / "tryboot.txt"
        self.config = self.partition / "config.txt"
        self.base = "[cm5]\ndtoverlay=clockworkpi-uconsole-cm5\n"
        self.commands = []
        for path in (self.normal, self.installed, self.backup, self.modules / OLD):
            path.mkdir(parents=True)
        (self.normal / ".kernel-release").write_text(OLD)
        (self.normal / "kernel_2712.img").write_bytes(b"old image")
        (self.normal / "boot.txt").write_text(boot["BOOT_SETTINGS"])
        (self.modules / OLD / "old.ko").write_bytes(b"old module")
        (self.installed / "kernel-release").write_text(OLD)
        self.config.write_text(self.base + "\n" + boot["ENABLE"])
        self.tryboot.write_text(boot["TRYBOOT"])
        (self.partition / "cmdline.txt").write_text("root=/dev/test")
        self.eeprom = self.root / "eeprom"
        self.eeprom.mkdir()
        (self.eeprom / "version").write_bytes(b"fixture")
        (self.eeprom / "tryboot").write_bytes((1).to_bytes(4, "big"))
        self.archive = self.root / "kernel.deb"
        self.make_deb()

        def run(*args, **kwargs):
            if args[0] == "dpkg-query":
                return "7.3.7+20261202-9+source"
            if args[0] == "sha256sum" and kwargs.get("cwd") == self.backup:
                return ""
            return online["pre"]["run"](*args, **kwargs)

        self.pre = dict(online["pre"], BOOT=self.partition, INSTALLED=self.installed,
                        check_boot=lambda _: None, EEPROM=self.eeprom, run=run, device_int=lambda _: 1)
        self.enterContext(patch.dict(self.pre["fingerprint"].__globals__, {
            "BOOT": self.partition, "EEPROM": self.eeprom,
        }))
        self.new_package = self.root / "deb/usr/lib/uconsole-cm5-suspend"
        self.fingerprint = self.pre["fingerprint"](self.new_package)
        (self.backup / "preflight.json").write_text(json.dumps(self.fingerprint))
        helpers = SimpleNamespace(run=self.run_command, check_output=lambda *a, **kw: "/verified\n")
        self.enterContext(patch.dict(online["stage"].__globals__, {
            "pre": self.pre, "STATE": self.state, "AUDIO": self.audio, "MODULES": self.modules,
            "LEGACY_MODULES": self.modules, "INPUT": self.root / "input", "LIVEPATCH": self.root,
            "subprocess": helpers,
        }))
        self.enterContext(patch.dict(boot["BootInstallation"].stage.__globals__, {
            "subprocess": helpers, "MODULE_DIRECTORY": self.modules, "PACKAGED_MODULE_DIRECTORY": self.modules,
        }))
        self.enterContext(patch.dict(boot, {"hardware_checks": lambda: [(True, "Hardware")]}))
        self.enterContext(patch("os.uname", side_effect=lambda: SimpleNamespace(release=self.kernel)))
        self.enterContext(patch("os.sync"))
        self.enterContext(patch("builtins.print"))

    def make_deb(self):
        staging = self.root / "deb"
        modules = staging / "usr/lib/modules" / NEW
        firmware = staging / "usr/lib/uconsole-cm5-suspend/firmware"
        for path in (modules, firmware / "overlays", staging / "DEBIAN"):
            path.mkdir(parents=True)
        (modules / "modules.builtin").touch()
        (modules / "mt7921u.ko").write_bytes(b"new module")
        (firmware / "kernel_2712.img").write_bytes(b"new image")
        (firmware / "overlays/clockworkpi-uconsole-cm5.dtbo").write_bytes(b"overlay")
        (firmware / "bl31-cm5.bin").write_bytes(b"firmware")
        (firmware.parent / "kernel-release").write_text(NEW)
        (staging / "DEBIAN/control").write_text(
            f"Package: uconsole-cm5-suspend\nVersion: {VERSION}\nArchitecture: arm64\n"
            "Description: Trial fixture\nMaintainer: Test <test@localhost>\n")
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(staging), str(self.archive)],
                       check=True, stdout=subprocess.DEVNULL)
        checksum = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.archive.with_suffix(".deb.sha256").write_text(f"{checksum}  kernel.deb\n")

    def run_command(self, args, **kwargs):
        self.commands.append(args)
        if args[0] == "mkinitramfs":
            Path(args[2]).write_bytes(b"initramfs")
        elif args[0] == "apt-get":
            self.assertEqual(self.kernel, NEW)
            boot["BootInstallation"](self.partition, self.installed).remove()
            (self.installed / "kernel-release").write_text(NEW)
        elif args[0] == "/usr/sbin/uconsole-suspend-boot":
            self.assertEqual(args[-1], "/verified")
            self.assertIn("--buttons", args)
            self.assertEqual(self.pre["fingerprint"](self.new_package), self.fingerprint)
            boot["BootInstallation"](self.partition, self.new_package).stage(buttons=True)
        elif args[0] not in ("systemctl", "depmod", "dpkg"):
            self.fail(args)

    def stage(self):
        online["stage"](self.archive, self.backup)

    def check_previous(self):
        self.assertEqual(self.config.read_text(), self.base + "\n" + boot["ENABLE"])
        self.assertEqual((self.normal / "kernel_2712.img").read_bytes(), b"old image")
        self.assertEqual((self.modules / OLD / "old.ko").read_bytes(), b"old module")

    def test_trial_and_cancel(self):
        self.stage()
        self.check_previous()
        self.assertNotIn("apt-get", [a[0] for a in self.commands])
        self.assertEqual(self.tryboot.read_text(), self.base + "[all]\ninclude uconsole-next/boot.txt\n")
        self.assertIn("armstub=uconsole-next/bl31-cm5.bin", (self.trial / "boot.txt").read_text())
        self.assertIn("os_prefix=uconsole-next/", (self.trial / "boot.txt").read_text())
        self.assertTrue((self.modules / NEW / "mt7921u.ko").exists())
        self.assertIn(NEW, self.audio.read_text())
        online["cancel"]()
        self.check_previous()
        self.assertEqual(self.tryboot.read_text(), boot["TRYBOOT"])
        for path in (self.state, self.trial, self.audio, self.modules / NEW):
            self.assertFalse(path.exists())

    def test_adopt_only_on_new_boot(self):
        self.stage()
        with self.assertRaisesRegex(ValueError, "trial boot"):
            online["finish"]()
        self.kernel = NEW
        with self.assertRaisesRegex(ValueError, "running"):
            online["cancel"]()
        self.pre["device_int"] = lambda _: 0
        with self.assertRaisesRegex(ValueError, "trial boot"):
            online["finish"]()
        self.pre["device_int"] = lambda _: 1
        online["finish"]()
        self.assertEqual((self.installed / "kernel-release").read_text(), NEW)
        self.assertTrue((self.modules / NEW / "mt7921u.ko").exists())
        self.assertFalse(self.state.exists())
        self.assertFalse(self.audio.exists())
        self.assertFalse(self.trial.exists())
        self.assertEqual((self.normal / "kernel_2712.img").read_bytes(), b"new image")
        self.assertEqual(self.config.read_text(), self.base)
        self.assertEqual(self.tryboot.read_text(), boot["TRYBOOT"])

    def test_button_release_is_scoped_to_trial_kernel(self):
        self.stage()
        paths = list(online["trial_button_files"]())
        self.assertEqual(len(paths), 2)
        for path in paths:
            self.assertIn(f"BindReadOnlyPaths=-{self.state}/%v:", path.read_text())
        self.assertEqual((self.state / NEW).read_text().strip(), NEW)
        self.assertFalse((self.state / OLD).exists())
        online["cancel"]()
        self.assertFalse(any(path.exists() for path in paths))

    def test_reject_legacy_or_duplicate_release(self):
        for release, running, installed in ((OLD, OLD, OLD), (NEW, NEW, NEW), (NEW, "rex", OLD)):
            with self.assertRaises(ValueError):
                online["validate_release"](release, running, installed, VERSION)

    def test_existing_modules_untouched(self):
        (self.modules / NEW).mkdir()
        with self.assertRaisesRegex(ValueError, "occupied"):
            self.stage()
        self.assertTrue((self.modules / NEW).is_dir())
        self.check_previous()

    def test_failure_before_activation_restores_state(self):
        with patch.object(boot["BootInstallation"], "build_slot", side_effect=OSError("no space")), \
                self.assertRaisesRegex(OSError, "no space"):
            self.stage()
        self.check_previous()
        self.assertEqual(self.tryboot.read_text(), boot["TRYBOOT"])
        for path in (self.state, self.trial, self.audio, self.modules / NEW):
            self.assertFalse(path.exists())

    def test_refuses_to_overwrite_edited_settings(self):
        self.stage()
        self.tryboot.write_text("custom")
        with self.assertRaisesRegex(ValueError, "changed"):
            online["cancel"]()
        self.assertEqual(self.tryboot.read_text(), "custom")

    def test_preflight_failure_allows_cancel(self):
        self.stage()
        self.kernel = NEW
        with patch.object(online["finish"].__globals__["subprocess"], "check_output",
                          side_effect=OSError("preflight failed")), self.assertRaises(OSError):
            online["finish"]()
        self.kernel = OLD
        online["cancel"]()
        self.check_previous()

    def test_corrupt_candidate_never_installed(self):
        self.stage()
        self.kernel = NEW
        (self.state / "candidate.deb").write_bytes(b"changed")
        with self.assertRaises(subprocess.CalledProcessError):
            online["finish"]()
        self.assertNotIn("apt-get", [a[0] for a in self.commands])
        self.check_previous()

    def test_bad_hardware_blocks_adoption(self):
        self.stage()
        self.kernel = NEW
        with patch.dict(boot, {"hardware_checks": lambda: [(False, "Wi-Fi")]}), \
                self.assertRaisesRegex(ValueError, "Wi-Fi"):
            online["finish"]()
        self.assertNotIn("apt-get", [a[0] for a in self.commands])
        self.check_previous()

    def test_reject_modified_boot_block(self):
        with self.assertRaisesRegex(ValueError, "edited"):
            online["trial_config"](self.base + boot["BEGIN"] + "\ninclude custom.txt\n")

    def test_missing_livepatch_blocks_adoption(self):
        self.stage()
        self.kernel = NEW
        with patch.dict(online["finish"].__globals__, {"LIVEPATCH": self.root / "missing"}), \
                self.assertRaisesRegex(ValueError, "live patching"):
            online["finish"]()
        self.check_previous()

    def test_unmanaged_config_change_invalidates_backup(self):
        self.config.write_text("[all]\narm_freq=1500\n" + self.config.read_text())
        with self.assertRaisesRegex(ValueError, "since backup"):
            self.stage()
        self.assertFalse(self.state.exists())
        self.assertEqual(self.tryboot.read_text(), boot["TRYBOOT"])

    def test_online_cli_does_not_accept_automatic_reboot(self):
        installer = Path(__file__).resolve().parents[1] / "install.sh"
        for options in (("--apply", "--online", "--tryboot"), ("--finish-online", "--tryboot"),
                        ("--apply", "--cancel-online"), ("--online", "--finalize")):
            with self.subTest(options=options):
                result = subprocess.run([installer, *options], capture_output=True)
                self.assertEqual(result.returncode, 2)
