"""Checks for the shell's Answer Will shortcut and its safe focus (D-2.05-9),
and for the shell's text size, High Contrast and Super double tap
(A11Y-05, A11Y-24, D-2.02-3).

The GNOME Shell code can't run here, so these read the files: the settings
schema that holds the shortcut, that nothing else Wisp ships binds Super+Y,
that the allow/deny popup never puts the keyboard on Allow, that font sizes
follow Large Text, that the High Contrast sheet overrides, and that the
double tap follows the system's double-click time.

Run: python3 -m unittest discover -s tests
"""

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "system_files/usr/share/glib-2.0/schemas"
SCHEMA = SCHEMAS / "org.gnome.shell.extensions.wisp-spotlight.gschema.xml"
EXTENSION = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io"
APPROVALS = EXTENSION / "approvals.js"
TOPBAR = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-topbar@dinovlazar.github.io"
SHELL_STYLESHEETS = [
    EXTENSION / "stylesheet.css",
    EXTENSION / "stylesheet-high-contrast.css",
    TOPBAR / "stylesheet.css",
]

SCHEMA_ID = "org.gnome.shell.extensions.wisp-spotlight"
# <Super>y, written as is or escaped for XML, in any case.
SUPER_Y = re.compile(r"(<|&lt;)super(>|&gt;)y(?![a-z0-9_])", re.IGNORECASE)


class AnswerWillSchema(unittest.TestCase):
    def setUp(self):
        root = ET.parse(SCHEMA).getroot()
        self.schemas = root.findall("schema")

    def test_one_schema_with_id_and_path(self):
        self.assertEqual(len(self.schemas), 1)
        schema = self.schemas[0]
        self.assertEqual(schema.get("id"), SCHEMA_ID)
        self.assertEqual(schema.get("path"), "/org/gnome/shell/extensions/wisp-spotlight/")

    def test_answer_will_key(self):
        keys = {k.get("name"): k for k in self.schemas[0].findall("key")}
        self.assertIn("answer-will", keys)
        key = keys["answer-will"]
        # Mutter's keybindings read a list of accelerators.
        self.assertEqual(key.get("type"), "as")
        self.assertIn("'<Super>y'", key.findtext("default"))
        self.assertTrue((key.findtext("summary") or "").strip())


class NoWispSchemaBindsSuperY(unittest.TestCase):
    """Only Wisp's own schemas. GNOME 51's default bindings (mutter, the
    desktop schemas, media keys) are not here: the real proof is on the VM,
    `gsettings list-recursively | grep -i 'super>y'`."""

    def test_no_other_wisp_schema_binds_super_y(self):
        others = [p for p in SCHEMAS.iterdir() if p.is_file() and p != SCHEMA]
        self.assertTrue(others, "expected Wisp's other schema files next to it")
        for path in others:
            with self.subTest(path=path.name):
                self.assertIsNone(SUPER_Y.search(path.read_text(encoding="utf-8")))


class PopupFocus(unittest.TestCase):
    def setUp(self):
        self.js = APPROVALS.read_text(encoding="utf-8")

    def test_uses_the_schema_and_key(self):
        self.assertIn(f"'{SCHEMA_ID}'", self.js)
        self.assertIn("'answer-will'", self.js)

    def test_keyboard_never_lands_on_allow(self):
        # Deny first, so a stray Enter can't allow (D-2.05-9).
        self.assertNotIn("_allow.grab_key_focus", self.js)
        self.assertNotIn("_always.grab_key_focus", self.js)
        self.assertIn("_deny.grab_key_focus", self.js)


class ShellTextFollowsLargeText(unittest.TestCase):
    """St scales pt (and em) font sizes by GNOME's text size, px only by the
    display scale (A11Y-05, EXT-12)."""

    def test_no_px_font_sizes(self):
        for path in SHELL_STYLESHEETS:
            css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertEqual(re.findall(r"font-size\s*:\s*[0-9.]+px", css), [])


class HighContrastSheet(unittest.TestCase):
    """Loaded after stylesheet.css, so only !important rules win (A11Y-24)."""

    def test_every_declaration_is_important(self):
        path = EXTENSION / "stylesheet-high-contrast.css"
        css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        bodies = re.findall(r"\{([^}]*)\}", css)
        self.assertTrue(bodies, "the High Contrast sheet has no rules")
        for body in bodies:
            for declaration in filter(None, (d.strip() for d in body.split(";"))):
                with self.subTest(declaration=declaration):
                    self.assertTrue(declaration.endswith("!important"))


class SuperDoubleTap(unittest.TestCase):
    """The double tap follows the system's double-click time (D-2.02-3)."""

    def setUp(self):
        self.js = (EXTENSION / "extension.js").read_text(encoding="utf-8")

    def test_reads_the_double_click_time(self):
        self.assertIn("double_click_time", self.js)

    def test_no_fixed_double_tap_time(self):
        self.assertNotIn("DOUBLE_TAP_MS", self.js)
        self.assertIsNone(re.search(r"_lastTap\s*<\s*\d", self.js))


if __name__ == "__main__":
    unittest.main()
