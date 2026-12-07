"""Tests for build_files/shipped-paths.txt, the names Wisp ships that users'
settings and data point to (GAP1-09, GAP1-14), and for wisp.preinstall, whose
lines must never be deleted: `flatpak preinstall` uninstalls an app it put
there once its line is gone (GAP1-07).

build_files/build.sh checks the same list against the finished image.

Run: python3 -m unittest discover -s tests
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "build_files/shipped-paths.txt"
PREINSTALL_REL = "system_files/usr/share/flatpak/preinstall.d/wisp.preinstall"
PREINSTALL = ROOT / PREINSTALL_REL
SYSTEM_FILES = ROOT / "system_files"
WALLPAPERS = ROOT / "design/wallpapers"
OVERRIDE = SYSTEM_FILES / "usr/share/glib-2.0/schemas/zz0-wisp.gschema.override"
BACKGROUNDS = SYSTEM_FILES / "usr/share/gnome-background-properties/wisp.xml"

KINDS = {"path", "extension", "icon-theme", "user-unit", "system-unit", "flatpak"}
PREINSTALL_LINE = re.compile(r"^\[Flatpak Preinstall ([^\]]+)\]\s*$")


def shipped():
    entries = []
    for number, line in enumerate(SHIPPED.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        kind, _, value = line.partition(" ")
        entries.append((number, kind, value))
    return entries


def of_kind(kind):
    return [value for _n, k, value in shipped() if k == kind]


def preinstall_ids(text):
    return [m.group(1) for m in (PREINSTALL_LINE.match(line) for line in text.splitlines()) if m]


class ShippedPathsFormat(unittest.TestCase):
    def test_every_line_is_a_known_kind_and_value(self):
        seen = set()
        for number, kind, value in shipped():
            with self.subTest(line=number):
                self.assertIn(kind, KINDS, f"line {number}: unknown kind {kind!r}")
                self.assertTrue(value and value == value.strip(), f"line {number}: no value, or stray spaces")
                self.assertNotIn((kind, value), seen, f"line {number}: listed twice")
                seen.add((kind, value))


class PreinstallList(unittest.TestCase):
    def test_every_preinstalled_app_is_in_shipped_paths(self):
        listed = set(of_kind("flatpak"))
        for app in preinstall_ids(PREINSTALL.read_text(encoding="utf-8")):
            self.assertIn(app, listed, f"{app} is in wisp.preinstall but not in shipped-paths.txt")

    def test_every_shipped_app_is_still_in_wisp_preinstall(self):
        present = set(preinstall_ids(PREINSTALL.read_text(encoding="utf-8")))
        for app in of_kind("flatpak"):
            self.assertIn(app, present, f"{app} left wisp.preinstall: move it to Retired instead (GAP1-07)")

    def test_no_app_ever_added_to_wisp_preinstall_was_deleted(self):
        if not shutil.which("git"):
            self.skipTest("needs git")
        shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT,
                                 capture_output=True, text=True)
        if shallow.returncode != 0:
            self.skipTest("not a git checkout")
        if shallow.stdout.strip() == "true":
            self.skipTest("shallow clone (as in CI): the full history isn't here, so this part is skipped")
        log = subprocess.run(["git", "log", "-p", "--format=", "--", PREINSTALL_REL], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        ever = {m.group(1) for m in (PREINSTALL_LINE.match(line[1:]) for line in log.splitlines()
                                     if line.startswith("+") and not line.startswith("+++")) if m}
        self.assertTrue(ever, "git history shows no wisp.preinstall entries")
        present = set(preinstall_ids(PREINSTALL.read_text(encoding="utf-8")))
        gone = sorted(ever - present)
        self.assertEqual(gone, [], "deleted from wisp.preinstall; that uninstalls them on every PC (GAP1-07)")


class ShippedNamesInRepo(unittest.TestCase):
    def test_units_exist(self):
        for kind, folder in (("user-unit", "user"), ("system-unit", "system")):
            for unit in of_kind(kind):
                with self.subTest(unit=unit):
                    self.assertTrue((SYSTEM_FILES / "usr/lib/systemd" / folder / unit).is_file(),
                                    f"{kind} {unit} is not in system_files/usr/lib/systemd/{folder}")

    def test_every_wisp_unit_is_listed(self):
        listed = {("user", u) for u in of_kind("user-unit")} | {("system", u) for u in of_kind("system-unit")}
        for folder in ("user", "system"):
            for unit in sorted((SYSTEM_FILES / "usr/lib/systemd" / folder).glob("wisp-*")):
                if unit.is_file():
                    self.assertIn((folder, unit.name), listed, f"add {unit.name} to shipped-paths.txt")

    def test_paths_exist(self):
        for path in of_kind("path"):
            with self.subTest(path=path):
                if path.startswith("/usr/share/backgrounds/wisp/"):
                    # The Containerfile copies these from design/wallpapers.
                    source = WALLPAPERS / Path(path).name
                else:
                    source = SYSTEM_FILES / path.lstrip("/")
                self.assertTrue(source.is_file(), f"{path} has no source in the repo ({source})")

    def test_wallpapers_and_default_extensions_are_listed(self):
        paths = set(of_kind("path"))
        for wallpaper in re.findall(r"/usr/share/backgrounds/wisp/[^<]*", BACKGROUNDS.read_text(encoding="utf-8")):
            self.assertIn(wallpaper, paths, f"add {wallpaper} to shipped-paths.txt")
        override = OVERRIDE.read_text(encoding="utf-8")
        for wallpaper in re.findall(r"file://(/usr/share/backgrounds/wisp/[^']*)", override):
            self.assertIn(wallpaper, paths, f"add {wallpaper} to shipped-paths.txt")
        enabled = re.search(r"^enabled-extensions=(.*)$", override, re.M)
        self.assertIsNotNone(enabled)
        listed = set(of_kind("extension"))
        for uuid in re.findall(r"'([^']+)'", enabled.group(1)):
            self.assertIn(uuid, listed, f"add extension {uuid} to shipped-paths.txt")

    def test_wisp_extensions_and_icon_themes_exist(self):
        for uuid in of_kind("extension"):
            if uuid.endswith("@dinovlazar.github.io"):
                with self.subTest(uuid=uuid):
                    self.assertTrue((SYSTEM_FILES / "usr/share/gnome-shell/extensions" / uuid / "metadata.json").is_file())
        for theme in of_kind("icon-theme"):
            if theme.startswith("Wisp-"):
                with self.subTest(theme=theme):
                    self.assertTrue((SYSTEM_FILES / "usr/share/icons" / theme / "index.theme").is_file())


if __name__ == "__main__":
    unittest.main()
