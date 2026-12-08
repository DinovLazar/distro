"""Contrast guard for Wisp's design tokens (D-7.02-9, proposal A11Y-P3).

Run: python3 -m unittest discover -s tests

Small text and white-on-colour text must reach 4.5:1 and UI edges 3:1
(WCAG 2.1 AA, 1.4.3 and 1.4.11). This checks the colour pairs the design
language promises, straight from design/tokens/tokens.json, that
tokens.css carries the same colours, that the shell's white text sits on
fills dark enough for it, and that the Wisp app's harness pages don't fade
text with opacity again. Standard library only.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS_JSON = ROOT / "design/tokens/tokens.json"
TOKENS_CSS = ROOT / "design/tokens/tokens.css"
SHELL_CSS = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io/stylesheet.css"
CHAT_SRC = ROOT / "apps/wisp-chat/src"


def parse_hex(value: str) -> tuple:
    """'#RRGGBB' or '#RGB' to (r, g, b) in 0-255."""
    h = value.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError(f"not a #RRGGBB colour: {value!r}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def relative_luminance(value: str) -> float:
    """WCAG 2.x relative luminance of an sRGB colour."""
    def channel(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in parse_hex(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    """WCAG contrast ratio between two colours, from 1 to 21."""
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def load_colors() -> dict:
    return json.loads(TOKENS_JSON.read_text(encoding="utf-8"))["color"]


def css_rules(text: str):
    """(selectors, body) for each rule, comments dropped. Flat CSS only:
    a rule inside @media comes out with the @media line glued to its first
    selector, which is fine for these checks."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        yield [sel.strip() for sel in selectors.split(",")], body


class ContrastMathTest(unittest.TestCase):
    """The formula itself, against values everyone agrees on."""

    def test_black_on_white_is_21(self):
        self.assertAlmostEqual(contrast_ratio("#000000", "#FFFFFF"), 21.0, places=2)

    def test_same_colour_is_1(self):
        self.assertAlmostEqual(contrast_ratio("#4F6BFF", "#4F6BFF"), 1.0, places=6)

    def test_order_does_not_matter(self):
        self.assertEqual(contrast_ratio("#5C5E66", "#FFFFFF"), contrast_ratio("#FFFFFF", "#5C5E66"))

    def test_known_values_from_the_audit(self):
        # The old --t3 and the old white-on-accent, measured in the audit.
        self.assertAlmostEqual(contrast_ratio("#8B8D94", "#FFFFFF"), 3.31, places=2)
        self.assertAlmostEqual(contrast_ratio("#FFFFFF", "#4F6BFF"), 4.30, places=2)

    def test_short_hex(self):
        self.assertEqual(parse_hex("#fff"), (255, 255, 255))


class TokenContrastTest(unittest.TestCase):
    """Every pair D-7.02-9 promises, read from tokens.json."""

    @classmethod
    def setUpClass(cls):
        cls.c = load_colors()

    def token(self, key: str) -> str:
        if key not in self.c:
            self.fail(f"colour token {key!r} is missing from tokens.json")
        return self.c[key]

    def assert_at_least(self, fg_key: str, bg: str, minimum: float, bg_name: str = ""):
        fg = self.token(fg_key)
        bg_value = bg if bg.startswith("#") else self.token(bg)
        ratio = contrast_ratio(fg, bg_value)
        self.assertGreaterEqual(
            ratio, minimum,
            f"{fg_key} {fg} on {bg_name or bg} {bg_value} is {ratio:.2f}:1, needs {minimum}:1",
        )

    def test_small_text_grays_on_every_surface(self):
        for key in ("text-secondary", "text-tertiary"):
            for bg in ("surface", "canvas", "surface-sunken"):
                with self.subTest(text=key, background=bg):
                    self.assert_at_least(key, bg, 4.5)

    def test_white_text_on_strong_accent_states(self):
        for bg in ("accent-strong", "accent-strong-hover", "accent-strong-pressed"):
            with self.subTest(background=bg):
                self.assert_at_least("on-accent", bg, 4.5)

    def test_status_text_colours(self):
        for key in ("success-text", "warning-text", "danger-text"):
            for bg in ("surface", "canvas"):
                with self.subTest(text=key, background=bg):
                    self.assert_at_least(key, bg, 4.5)

    def test_control_edge_is_a_visible_ui_edge(self):
        for bg in ("surface", "canvas"):
            with self.subTest(background=bg):
                self.assert_at_least("control-edge", bg, 3.0)

    def test_failed_dot_shows_on_the_black_top_bar(self):
        self.assert_at_least("dot-red", "#000000", 3.0, "the top bar")


class ShellWhiteTextTest(unittest.TestCase):
    """White text on a solid fill in the shell, hover and pressed fills
    included, reaches 4.5:1 (D-7.02-9): the Allow button, the Stop pill,
    the flying prompt. Muted (:insensitive) buttons are exempt, as in WCAG."""

    def test_white_text_fills(self):
        rules = list(css_rules(SHELL_CSS.read_text(encoding="utf-8")))
        colour = re.compile(r"(?<![-\w])color\s*:\s*(#[0-9A-Fa-f]{6})\b")
        white = {sel for sels, body in rules
                 if (m := colour.search(body)) and m.group(1).upper() == "#FFFFFF" for sel in sels}
        checked = 0
        for sels, body in rules:
            fill = re.search(r"background-color\s*:\s*(#[0-9A-Fa-f]{6})\b", body)
            if not fill:
                continue
            own = colour.search(body)
            for sel in sels:
                if ":insensitive" in sel:
                    continue
                base = re.sub(r":(hover|focus|active|checked)\b", "", sel)
                text = own.group(1) if own else ("#FFFFFF" if base in white else None)
                if not text or text.upper() != "#FFFFFF":
                    continue
                checked += 1
                ratio = contrast_ratio(text, fill.group(1))
                with self.subTest(selector=sel):
                    self.assertGreaterEqual(
                        ratio, 4.5, f"white on {fill.group(1)} in {sel} is {ratio:.2f}:1, needs 4.5:1")
        self.assertGreaterEqual(checked, 4, "expected the shell's white-text fills to be found")


class NoFadedTextTest(unittest.TestCase):
    """Faint text is a gray token, not a fade: opacity took names and titles
    under 4.5:1 (A11Y-07). Checks the harness pages and their shared CSS."""

    TEXT = re.compile(r"\.(title|hp-name|hp-desc|hp-sub|full|name)\b")

    def test_no_opacity_on_text(self):
        files = [CHAT_SRC / "harness.css", *sorted((CHAT_SRC / "components").glob("*Page.svelte"))]
        for path in files:
            for sels, body in css_rules(path.read_text(encoding="utf-8")):
                fade = re.search(r"(?<![-\w])opacity\s*:\s*(0?\.\d+)", body)
                if not fade or float(fade.group(1)) >= 1:
                    continue
                for sel in sels:
                    if "@keyframes" in sel or not self.TEXT.search(sel.split()[-1] if sel.split() else sel):
                        continue
                    with self.subTest(file=path.name, selector=sel):
                        self.fail(f"{sel} fades text with opacity {fade.group(1)}; use --wisp-text-tertiary")

    def test_retired_light_gray_is_gone(self):
        # #8A8B91 was a text gray at 3.4:1; --wisp-text-tertiary replaced it.
        for app in ("wisp-chat", "wisp-store"):
            for path in sorted((ROOT / "apps" / app / "src").rglob("*")):
                if path.suffix in (".svelte", ".css", ".ts"):
                    with self.subTest(file=path.relative_to(ROOT).as_posix()):
                        self.assertNotIn("8a8b91", path.read_text(encoding="utf-8").lower())


class TokensCssInStepTest(unittest.TestCase):
    """tokens.css is written by hand from tokens.json; the two must agree."""

    def test_every_json_colour_is_in_tokens_css(self):
        css = TOKENS_CSS.read_text(encoding="utf-8")
        # Only the first :root block: the base light values the JSON holds,
        # not any later override (a high-contrast block, say).
        root = re.search(r":root\s*(?:,[^{]*)?\{(.*?)\}", css, re.S)
        self.assertIsNotNone(root, "tokens.css has no :root block")
        declared = dict(
            re.findall(r"--wisp-([a-z0-9-]+)\s*:\s*(#[0-9A-Fa-f]{3,8})\s*;", root.group(1))
        )
        for key, value in load_colors().items():
            with self.subTest(token=key):
                if key not in declared:
                    self.fail(f"--wisp-{key} is missing from tokens.css")
                self.assertEqual(
                    declared[key].lower(), value.lower(),
                    f"--wisp-{key} is {declared[key]} in tokens.css but {value} in tokens.json",
                )


if __name__ == "__main__":
    unittest.main()
