"""Tests for wisp-go-back, Settings > Updates' "Go back to the previous Wisp"
(D-1.02-4; GAP1-05, GAP1-12, GAP1-07).

`info` runs on a fake rpm-ostree status and fake deployment folders whose
times are set by hand; `apply` is checked for who may run it, and with
`bootc rollback` and rpm-ostree stood in.

Run: python3 -m unittest discover -s tests
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "system_files/usr/libexec/wisp/wisp-go-back"

loader = importlib.machinery.SourceFileLoader("wisp_go_back_bin", str(BIN))
spec = importlib.util.spec_from_loader("wisp_go_back_bin", loader)
go_back = importlib.util.module_from_spec(spec)
loader.exec_module(go_back)

BOOTED = "b" * 64
OLDER = "a" * 64
STAGED = "c" * 64
T = 1_780_000_000  # when the booted deployment was made
NOW = T + 10 * 86400


def dep(checksum, serial=0, booted=False, staged=False, timestamp=0, version="45.1"):
    return {"osname": "default", "checksum": checksum, "serial": serial, "booted": booted,
            "staged": staged, "timestamp": timestamp, "version": version}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.ostree = base / "ostree"
        self.etc = base / "etc"
        self.status = base / "status.json"
        self.make_etc()

    def deploy(self, checksum, serial=0, info=None, apps=None, made=T):
        root = self.ostree / "deploy/default/deploy" / f"{checksum}.{serial}"
        root.mkdir(parents=True)
        if info is not None:
            (root / "usr/lib/wisp").mkdir(parents=True)
            (root / "usr/lib/wisp/image-info.json").write_text(json.dumps(info))
        if apps is not None:
            pre = root / "usr/share/flatpak/preinstall.d"
            pre.mkdir(parents=True)
            text = "# Wisp's apps\n" + "".join(f"[Flatpak Preinstall {a}]\n# Name\nBranch=stable\n\n" for a in apps)
            text += "# Retired\n# [Flatpak Preinstall org.example.Gone]\n"
            (pre / "wisp.preinstall").write_text(text)
        origin = Path(f"{root}.origin")
        origin.write_text("[origin]\n")
        os.utime(origin, (made, made))
        os.utime(root, (made - 600, made - 600))  # staged earlier, finalised at T
        return root

    def make_etc(self):
        old = T - 5000
        for rel in ("NetworkManager/system-connections", "cups/ppd", "sudoers.d", "systemd/system/multi-user.target.wants"):
            (self.etc / rel).mkdir(parents=True, exist_ok=True)
        for rel in ("shadow", "passwd", "group", "hostname", "locale.conf", "sudoers", "cups/printers.conf",
                    "cups/subscriptions.conf", "os-release", "foo.conf", "systemd/system/wisp.service"):
            (self.etc / rel).write_text("x\n")
        (self.etc / "localtime").symlink_to("../usr/share/zoneinfo/Europe/Skopje")
        for dirpath, dirnames, filenames in os.walk(self.etc):
            for name in dirnames + filenames:
                os.utime(os.path.join(dirpath, name), (old, old), follow_symlinks=False)

    def touch(self, rel, t=T + 3600):
        os.utime(self.etc / rel, (t, t), follow_symlinks=False)

    def info(self, deployments, *extra):
        self.status.write_text(json.dumps({"deployments": deployments}))
        r = subprocess.run([sys.executable, str(BIN), "info", "--status-json", str(self.status),
                            "--ostree-root", str(self.ostree), "--etc", str(self.etc), "--now", str(NOW), *extra],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(r.stdout)


class Info(Fixture):
    def test_no_target_means_no_going_back(self):
        self.deploy(BOOTED, info={"build_date": "2026-12-06", "commit": "1234567890abcdef"})
        out = self.info([dep(BOOTED, booted=True, timestamp=200)])
        self.assertEqual(out["version"], 1)
        self.assertFalse(out["can_go_back"])
        self.assertIsNone(out["previous"])
        self.assertEqual(out["current"]["build_date"], "2026-12-06")
        self.assertEqual(out["forgets"], [])

    def test_staged_update_and_target_is_the_one_not_staged(self):
        self.deploy(BOOTED, info={"version": 1, "build_date": "2026-12-06", "commit": "beef"})
        self.deploy(OLDER, info={"version": 1, "build_date": "2026-11-29", "commit": "cafe"})
        out = self.info([dep(STAGED, staged=True, timestamp=300), dep(BOOTED, booted=True, timestamp=200),
                         dep(OLDER, timestamp=100, version="45.20261129")])
        self.assertTrue(out["staged_update"])
        self.assertTrue(out["can_go_back"])
        self.assertFalse(out["going_back"])
        self.assertEqual(out["previous"]["commit"], "cafe")
        self.assertEqual(out["previous"]["build_date"], "2026-11-29")
        self.assertEqual(out["previous"]["version"], "45.20261129", "image-info's version is its format")
        self.assertFalse(out["previous_is_newer"])

    def test_a_queued_rollback_is_already_going_back(self):
        self.deploy(BOOTED)
        self.deploy(OLDER)
        out = self.info([dep(OLDER, timestamp=100), dep(BOOTED, booted=True, timestamp=200)])
        self.assertTrue(out["going_back"])
        self.assertFalse(out["can_go_back"])

    def test_previous_is_newer_after_going_back(self):
        self.deploy(OLDER)
        self.deploy(BOOTED)
        out = self.info([dep(OLDER, booted=True, timestamp=100), dep(BOOTED, timestamp=200)])
        self.assertTrue(out["can_go_back"])
        self.assertTrue(out["previous_is_newer"])

    def test_an_older_build_without_image_info_uses_rpm_ostree(self):
        self.deploy(BOOTED, info={"build_date": "2026-12-06", "commit": "unknown"})
        self.deploy(OLDER)
        out = self.info([dep(BOOTED, booted=True, timestamp=200), dep(OLDER, timestamp=100, version="45.20261101")])
        self.assertIsNone(out["current"]["commit"], "unknown is no commit")
        self.assertEqual(out["previous"], {"build_date": None, "commit": None, "version": "45.20261101",
                                           "timestamp": 100})

    def test_forgets_only_what_changed_after_the_update(self):
        self.deploy(BOOTED)
        self.deploy(OLDER)
        self.touch("NetworkManager/system-connections")
        self.touch("shadow")
        self.touch("cups/subscriptions.conf")  # cups rewrites this on its own
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        when = go_back.day(T)
        self.assertEqual(out["forgets"], [
            f"Wi-Fi networks and network settings added or changed since {when}",
            f"A password changed since {when} goes back to the old one",
        ])

    def test_nothing_changed_forgets_nothing(self):
        self.deploy(BOOTED)
        self.deploy(OLDER)
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        self.assertEqual(out["forgets"], [])

    def test_other_changes_and_services(self):
        self.deploy(BOOTED)
        self.deploy(OLDER)
        self.touch("foo.conf")
        self.touch("localtime")
        self.touch("systemd/system/multi-user.target.wants")
        (self.etc / ".updated").write_text("")  # written at the first start after every update
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        self.assertEqual(out["forgets"], [
            "Time zone or language changes",
            "System settings and services changed",
            f"Other system settings changed since {go_back.day(T)}",
        ])

    def test_unknown_time_gives_the_general_line(self):
        self.deploy(OLDER)  # the booted deployment's folder isn't there
        self.touch("shadow")
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        self.assertEqual(out["forgets"], [go_back.GENERAL])

    def test_apps_removed(self):
        self.deploy(BOOTED, apps=["org.gnome.Calculator", "org.gnome.Maps", "com.obsproject.Studio"])
        self.deploy(OLDER, apps=["org.gnome.Calculator", "org.gnome.Maps"])
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        self.assertEqual(out["apps_removed"], ["com.obsproject.Studio"])

    def test_apps_removed_by_name(self):
        # The names come from this Wisp's own list, as people know the apps.
        root = self.deploy(BOOTED, apps=[])
        (root / "usr/share/flatpak/preinstall.d/wisp.preinstall").write_text(
            "[Flatpak Preinstall org.gnome.FileRoller]\n# Archive Manager: opens and makes zip files\nBranch=stable\n\n"
            "[Flatpak Preinstall com.obsproject.Studio]\n# OBS Studio\nBranch=stable\n\n"
            "[Flatpak Preinstall org.example.NoName]\nBranch=stable\n# not its name\n")
        self.deploy(OLDER, apps=[])
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        self.assertEqual(out["apps_removed"], ["com.obsproject.Studio", "org.example.NoName", "org.gnome.FileRoller"])
        self.assertEqual(out["apps_removed_names"], ["OBS Studio", "org.example.NoName", "Archive Manager"])

    def test_no_list_on_the_previous_one_claims_nothing(self):
        self.deploy(BOOTED, apps=["org.gnome.Calculator"])
        self.deploy(OLDER)
        out = self.info([dep(BOOTED, booted=True), dep(OLDER)])
        self.assertEqual(out["apps_removed"], [])

    def test_unreadable_status_is_an_error(self):
        self.status.write_text("not json")
        r = subprocess.run([sys.executable, str(BIN), "info", "--status-json", str(self.status)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("error", json.loads(r.stdout))


class Apply(unittest.TestCase):
    @unittest.skipIf(os.geteuid() == 0, "runs as root")
    def test_refuses_a_user_who_is_not_root(self):
        r = subprocess.run([sys.executable, str(BIN), "apply"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["ok"])

    def test_refuses_extra_arguments_even_as_root(self):
        with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                mock.patch.object(go_back, "run_rollback", side_effect=AssertionError("must not run")), \
                mock.patch.object(go_back, "read_status", side_effect=AssertionError("must not read")), \
                mock.patch("builtins.print") as said:
            self.assertEqual(go_back.main(["apply", "--status-json", "/tmp/x"]), 1)
            self.assertEqual(go_back.apply(["apply", "apply"]), 1)
        for call in said.call_args_list:
            self.assertFalse(json.loads(call.args[0])["ok"])

    def statuses(self, *lists):
        return [{"deployments": d} for d in lists]

    def test_rolls_back_once(self):
        before = [dep(BOOTED, booted=True, timestamp=200), dep(OLDER, timestamp=100, version="45.0")]
        after = [dep(OLDER, timestamp=100), dep(BOOTED, booted=True, timestamp=200)]
        done = subprocess.CompletedProcess(["bootc"], 0, "Next boot: rollback deployment\n", "")
        with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                mock.patch.object(go_back, "read_status", side_effect=self.statuses(before, after)), \
                mock.patch.object(go_back, "run_rollback", return_value=done) as rollback, \
                mock.patch("builtins.print") as said:
            self.assertEqual(go_back.main(["apply"]), 0)
        self.assertEqual(rollback.call_count, 1)
        out = json.loads(said.call_args.args[0])
        self.assertTrue(out["ok"])
        self.assertEqual(out["to"]["version"], "45.0")

    def test_no_target_is_refused(self):
        with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                mock.patch.object(go_back, "read_status", return_value={"deployments": [dep(BOOTED, booted=True)]}), \
                mock.patch.object(go_back, "run_rollback", side_effect=AssertionError("must not run")), \
                mock.patch("builtins.print") as said:
            self.assertEqual(go_back.main(["apply"]), 1)
        self.assertEqual(json.loads(said.call_args.args[0])["message"], "There is no previous Wisp on this PC.")

    def test_a_failed_rollback_says_why(self):
        before = [dep(BOOTED, booted=True), dep(OLDER)]
        failed = subprocess.CompletedProcess(["bootc"], 1, "", "error: No rollback available\n")
        with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                mock.patch.object(go_back, "read_status", return_value={"deployments": before}), \
                mock.patch.object(go_back, "run_rollback", return_value=failed), \
                mock.patch("builtins.print") as said:
            self.assertEqual(go_back.main(["apply"]), 1)
        self.assertIn("No rollback available", json.loads(said.call_args.args[0])["message"])

    def local_change(self, ostree, checksum, serial=0):
        """A deployment with a package added by `rpm-ostree install`."""
        root = Path(ostree) / "deploy/default/deploy" / f"{checksum}.{serial}"
        root.mkdir(parents=True)
        Path(f"{root}.origin").write_text("[origin]\ncontainer-image-reference=ostree-image-signed:x\n\n"
                                          "[packages]\nrequested=htop;\n")

    def test_a_deployment_rpm_ostree_changed_goes_back_with_rpm_ostree(self):
        before = [dep(BOOTED, booted=True), dep(OLDER)]
        after = [dep(OLDER), dep(BOOTED, booted=True)]
        done = subprocess.CompletedProcess(["rpm-ostree"], 0, "", "")
        with tempfile.TemporaryDirectory() as ostree:
            self.local_change(ostree, BOOTED)
            with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                    mock.patch.object(go_back, "OSTREE_ROOT", ostree), \
                    mock.patch.object(go_back, "read_status", side_effect=self.statuses(before, after)), \
                    mock.patch.object(go_back, "run_rollback", return_value=done) as rollback, \
                    mock.patch("builtins.print"):
                self.assertEqual(go_back.main(["apply"]), 0)
        self.assertEqual([c.args for c in rollback.call_args_list], [("rpm-ostree",)])

    def test_bootcs_refusal_falls_back_to_rpm_ostree(self):
        before = [dep(BOOTED, booted=True), dep(OLDER)]
        after = [dep(OLDER), dep(BOOTED, booted=True)]
        refused = subprocess.CompletedProcess(["bootc"], 1, "", "error: Rollback is not container image based\n")
        done = subprocess.CompletedProcess(["rpm-ostree"], 0, "", "")
        with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                mock.patch.object(go_back, "read_status", side_effect=self.statuses(before, after)), \
                mock.patch.object(go_back, "run_rollback", side_effect=[refused, done]) as rollback, \
                mock.patch("builtins.print") as said:
            self.assertEqual(go_back.main(["apply"]), 0)
        self.assertEqual([c.args for c in rollback.call_args_list], [("bootc",), ("rpm-ostree",)])
        self.assertTrue(json.loads(said.call_args.args[0])["ok"])

    def test_a_queued_rollback_with_a_staged_update_is_queued_again(self):
        before = [dep(STAGED, staged=True), dep(OLDER), dep(BOOTED, booted=True)]
        reverted = [dep(BOOTED, booted=True), dep(OLDER)]
        queued = [dep(OLDER), dep(BOOTED, booted=True)]
        done = subprocess.CompletedProcess(["bootc"], 0, "", "")
        with mock.patch.object(go_back.os, "geteuid", return_value=0), \
                mock.patch.object(go_back, "read_status", side_effect=self.statuses(before, reverted, queued)), \
                mock.patch.object(go_back, "run_rollback", return_value=done) as rollback, \
                mock.patch("builtins.print"):
            self.assertEqual(go_back.main(["apply"]), 0)
        self.assertEqual(rollback.call_count, 2)


if __name__ == "__main__":
    unittest.main()
