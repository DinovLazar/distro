"""Wisp's themes (D-7.04-7 to 9): the Wisp app's and the shell's Wisp Paper,
Wisp Night, Forest and Dusk, the terminal's palettes and prompt, and the
colours and shapes for GNOME's apps.

Run: python3 -m unittest discover -s tests

Checks that every file written from design/tokens/tokens.json is up to
date, that every theme keeps the contrast promises the light one does
(D-7.02-9), that the apps, the shell and the setup agree on the theme
names, and that wisp-look-setup and the prompt behave. Standard library only.
"""

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
from test_wisp_contrast import contrast_ratio  # noqa: E402

TOKENS = ROOT / "design/tokens/tokens.json"
EXT = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io"
SETUP = ROOT / "system_files/usr/libexec/wisp/wisp-look-setup"
PROMPT = ROOT / "system_files/etc/profile.d/wisp-prompt.sh"
SHARE = ROOT / "system_files/usr/share/wisp"


def tokens() -> dict:
    return json.loads(TOKENS.read_text(encoding="utf-8"))


def all_themes() -> dict:
    d = tokens()
    themes = {"paper": {"color": d["color"], "scheme": d["theme"]["scheme"]}}
    themes.update(d["themes"])
    return themes


class GeneratedFilesTest(unittest.TestCase):
    def test_generated_files_are_up_to_date(self):
        out = subprocess.run([sys.executable, str(ROOT / "design/tokens/build_tokens.py"), "--check"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_every_theme_has_every_colour(self):
        base = set(tokens()["color"])
        for name, t in tokens()["themes"].items():
            with self.subTest(theme=name):
                self.assertEqual(set(t["color"]), base)
                self.assertEqual(set(t["rgb"]), set(tokens()["rgb"]))
                self.assertIn(t["scheme"], ("light", "dark"))


class ThemeContrastTest(unittest.TestCase):
    """The pairs D-7.02-9 promises, in every theme."""

    def check(self, name, c, fg, bg, minimum):
        ratio = contrast_ratio(c[fg], c[bg])
        self.assertGreaterEqual(ratio, minimum, f"{name}: {fg} {c[fg]} on {bg} {c[bg]} is {ratio:.2f}:1, needs {minimum}:1")

    def test_pairs(self):
        for name, t in all_themes().items():
            c = t["color"]
            with self.subTest(theme=name):
                for fg in ("text", "text-secondary", "text-tertiary", "accent-text"):
                    for bg in ("surface", "canvas", "surface-sunken"):
                        self.check(name, c, fg, bg, 4.5)
                for fg in ("success-text", "warning-text", "danger-text"):
                    for bg in ("surface", "canvas"):
                        self.check(name, c, fg, bg, 4.5)
                for bg in ("accent-strong", "accent-strong-hover", "accent-strong-pressed"):
                    self.check(name, c, "on-accent", bg, 4.5)
                for bg in ("primary-button", "primary-button-hover"):
                    self.check(name, c, "on-primary", bg, 4.5)
                for fg in ("control-edge", "focus-ring"):
                    for bg in ("surface", "canvas"):
                        self.check(name, c, fg, bg, 3.0)


class ThemeNamesTest(unittest.TestCase):
    """The apps, the shell and tokens.json name the same themes."""

    def names(self):
        return ["paper", *tokens()["themes"]]

    def test_apps_share_one_appearance_module(self):
        chat = (ROOT / "apps/wisp-chat/src-tauri/src/appearance.rs").read_text(encoding="utf-8")
        store = (ROOT / "apps/wisp-store/src-tauri/src/appearance.rs").read_text(encoding="utf-8")
        self.assertEqual(chat, store)
        listed = re.search(r"THEMES: \[&str; \d+\] = \[(.*?)\]", chat).group(1)
        self.assertEqual(re.findall(r'"(\w+)"', listed), self.names())

    def test_apps_share_one_theme_helper(self):
        chat = (ROOT / "apps/wisp-chat/src/lib/theme.svelte.ts").read_text(encoding="utf-8")
        store = (ROOT / "apps/wisp-store/src/lib/theme.svelte.ts").read_text(encoding="utf-8")
        self.assertEqual(chat, store)

    def test_shell_knows_every_theme_and_has_its_sheet(self):
        js = (EXT / "extension.js").read_text(encoding="utf-8")
        listed = re.search(r"const WISP_THEMES = \[(.*?)\];", js).group(1)
        self.assertEqual(re.findall(r"'(\w+)'", listed), self.names())
        for name in tokens()["themes"]:
            self.assertTrue((EXT / f"stylesheet-theme-{name}.css").is_file(), name)

    def test_settings_picker_offers_every_theme(self):
        page = (ROOT / "apps/wisp-chat/src/components/SettingsPage.svelte").read_text(encoding="utf-8")
        for name in ["follow", *self.names()]:
            self.assertIn(f'id: "{name}"', page)


class ShellThemeSheetsTest(unittest.TestCase):
    def test_overrides_only_and_dots_untouched(self):
        for name in tokens()["themes"]:
            css = (EXT / f"stylesheet-theme-{name}.css").read_text(encoding="utf-8")
            body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
            for selectors, decls in re.findall(r"([^{}]+)\{([^{}]*)\}", body):
                with self.subTest(theme=name, selector=selectors.strip()):
                    self.assertNotRegex(selectors, r"\.wisp-(dot|rec|desktop)\b|\.wisp-widget-dot-")
                    for d in filter(str.strip, decls.split(";")):
                        self.assertIn("!important", d)


class AppColoursTest(unittest.TestCase):
    """Light-only colours that the themes replaced stay out of the apps."""

    RETIRED = ("#e9e8e3", "#deddd7", "#fbfbfa", "#2a2c31", "#d6d5cf", "#d3d2cc", "#d9d9d6",
               "#e2e1dc", "#eef1ff", "#f7f6f3", "#1e7a4c", "#8a5a00", "#7a4b00", "rgba(17, 18, 20")

    def test_no_light_only_colours(self):
        for app in ("wisp-chat", "wisp-store"):
            for path in sorted((ROOT / "apps" / app / "src").rglob("*")):
                if path.suffix not in (".svelte", ".css"):
                    continue
                text = path.read_text(encoding="utf-8").lower()
                for colour in self.RETIRED:
                    if colour == "rgba(17, 18, 20" and path.name == "RecordingPage.svelte":
                        continue  # dark scrims over screenshots, the same in every theme
                    with self.subTest(file=path.relative_to(ROOT).as_posix(), colour=colour):
                        self.assertNotIn(colour, text)

    def test_white_text_only_on_fixed_fills(self):
        """White text on the primary button or the blue fill turns dark in
        some themes: those use --wisp-on-primary and --wisp-on-accent."""
        for app in ("wisp-chat", "wisp-store"):
            for path in sorted((ROOT / "apps" / app / "src").rglob("*")):
                if path.suffix not in (".svelte", ".css"):
                    continue
                for block in re.findall(r"\{[^{}]*\}", path.read_text(encoding="utf-8")):
                    if re.search(r"background:\s*var\(--wisp-(text|primary-button|accent-strong)\)", block):
                        with self.subTest(file=path.name, block=block[:60]):
                            self.assertNotRegex(block, r"(?<![-\w])color:\s*#fff")


class PaletteTest(unittest.TestCase):
    def read(self, name):
        sections, current = {}, None
        for line in (SHARE / "ptyxis" / name).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("["):
                current = sections.setdefault(line.strip("[]"), {})
            else:
                k, v = line.split("=", 1)
                current[k] = v
        return sections

    def test_wisp_palette_has_light_and_dark(self):
        p = self.read("wisp.palette")
        self.assertEqual(p["Palette"]["Name"], "Wisp")
        for mode in ("Light", "Dark"):
            with self.subTest(mode=mode):
                self.check_colours(p[mode])

    def test_night_palette_is_dark_only(self):
        p = self.read("wisp-night.palette")
        self.assertNotIn("Light", p)
        self.check_colours(p["Palette"])

    def check_colours(self, s):
        for i in range(16):
            self.assertRegex(s[f"Color{i}"], r"^#[0-9A-F]{6}$")
        self.assertGreaterEqual(contrast_ratio(s["Foreground"], s["Background"]), 7)
        # The everyday colours (red, green, yellow, blue, magenta, cyan and
        # the gray the prompt uses) are readable as small text.
        for i in (1, 2, 3, 4, 5, 6, 8):
            self.assertGreaterEqual(contrast_ratio(s[f"Color{i}"], s["Background"]), 4.5, f"Color{i}")


class PromptTest(unittest.TestCase):
    def render(self, extra=""):
        script = f"""
PS1='[\\u@\\h \\W]\\$ '
TERM=xterm
LANG=en_US.UTF-8
{extra}
. {PROMPT}
printf '%s\\n' "$PS1"
false; __wisp_status; __wisp_mark; echo
true; __wisp_status; __wisp_mark; echo
"""
        return subprocess.run(["bash", "--norc", "--noprofile", "-c", script],
                              capture_output=True, text=True, check=True).stdout.splitlines()

    def test_wisp_prompt(self):
        ps1, failed, ok = self.render()
        self.assertIn("__wisp_mark", ps1)
        self.assertIn("\\w", ps1)
        self.assertIn("31m", failed)  # red after a failed command
        self.assertNotIn("31m", ok)
        self.assertIn("›", ok)

    def test_off_keeps_fedoras_prompt(self):
        out = subprocess.run(["bash", "--norc", "--noprofile", "-c",
                              f"PS1='[\\u@\\h \\W]\\$ '; TERM=xterm; WISP_PROMPT=off; . {PROMPT}; printf '%s' \"$PS1\""],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, "[\\u@\\h \\W]\\$ ")

    def test_not_interactive_does_nothing(self):
        out = subprocess.run(["bash", "--norc", "--noprofile", "-c",
                              f"unset PS1; . {PROMPT}; echo \"${{PS1-unset}}\""],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "unset")


class LookSetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        self.bin = Path(self.tmp.name) / "bin"
        self.bin.mkdir()
        self.calls = Path(self.tmp.name) / "calls.log"
        for tool in ("gsettings", "flatpak"):
            fake = self.bin / tool
            fake.write_text(
                "#!/bin/sh\n"
                f'echo "{tool} $*" >> "{self.calls}"\n'
                'case "$*" in\n'
                '  "get org.gnome.Ptyxis profile-uuids") echo "[\'mine\']" ;;\n'
                '  "list-keys org.gnome.Ptyxis") echo default-profile-uuid ;;\n'
                "esac\n",
                encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IXUSR)

    def tearDown(self):
        self.tmp.cleanup()

    def run_setup(self):
        env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}",
               "WISP_SHARE": str(SHARE)}
        env.pop("XDG_CONFIG_HOME", None)
        env.pop("XDG_DATA_HOME", None)
        subprocess.run([sys.executable, str(SETUP)], env=env, check=True, capture_output=True)

    def calls_text(self):
        return self.calls.read_text(encoding="utf-8") if self.calls.exists() else ""

    def test_first_login(self):
        self.run_setup()
        palettes = self.home / ".local/share/org.gnome.Ptyxis/palettes"
        self.assertTrue((palettes / "wisp.palette").is_file())
        self.assertTrue((palettes / "wisp-night.palette").is_file())
        calls = self.calls_text()
        self.assertIn("palette 'wisp'", calls)
        self.assertIn("palette 'wisp-night'", calls)
        self.assertIn("opacity 0.85", calls)
        # The user's own profile stays, Wisp's come after it, Wisp's is the default.
        self.assertIn("profile-uuids ['mine', '5769737000000000000000000000000a', '5769737000000000000000000000000b']", calls)
        self.assertIn("default-profile-uuid 5769737000000000000000000000000a", calls)
        self.assertIn("font-name JetBrains Mono 11", calls)
        self.assertIn("flatpak override --user --filesystem=xdg-config/gtk-4.0:ro", calls)
        gtk = (self.home / ".config/gtk-4.0/gtk.css").read_text(encoding="utf-8")
        self.assertIn('@import url("wisp.css");', gtk)
        self.assertEqual((self.home / ".config/gtk-4.0/wisp.css").read_bytes(), (SHARE / "gtk-4.0/wisp.css").read_bytes())

    def test_later_logins_leave_the_users_choices(self):
        self.run_setup()
        self.calls.unlink()
        gtk = self.home / ".config/gtk-4.0/gtk.css"
        gtk.write_text("/* mine */\n", encoding="utf-8")  # the user took Wisp's line out
        self.run_setup()
        self.assertEqual(gtk.read_text(encoding="utf-8"), "/* mine */\n")
        self.assertNotIn("profile-uuids", self.calls_text())
        self.assertNotIn("flatpak", self.calls_text())

    def test_keeps_wisps_files_current_but_not_the_users(self):
        self.run_setup()
        palette = self.home / ".local/share/org.gnome.Ptyxis/palettes/wisp.palette"
        palette.write_text("old\n", encoding="utf-8")
        ours = self.home / ".config/gtk-4.0/wisp.css"
        ours.write_text("/* Written by design/tokens/build_tokens.py from an older Wisp */\n", encoding="utf-8")
        self.run_setup()
        self.assertEqual(palette.read_bytes(), (SHARE / "ptyxis/wisp.palette").read_bytes())
        self.assertEqual(ours.read_bytes(), (SHARE / "gtk-4.0/wisp.css").read_bytes())
        ours.write_text("/* my own wisp.css */\n", encoding="utf-8")
        self.run_setup()
        self.assertEqual(ours.read_text(encoding="utf-8"), "/* my own wisp.css */\n")

    def test_existing_gtk_css_is_kept(self):
        gtk = self.home / ".config/gtk-4.0/gtk.css"
        gtk.parent.mkdir(parents=True)
        gtk.write_text("window { color: red; }\n", encoding="utf-8")
        self.run_setup()
        text = gtk.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("window { color: red; }\n"))
        self.assertEqual(text.count('@import url("wisp.css");'), 1)


if __name__ == "__main__":
    unittest.main()
