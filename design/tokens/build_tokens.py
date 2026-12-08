#!/usr/bin/env python3
"""Writes Wisp's theme files from design/tokens/tokens.json (D-7.04-7).

    python3 design/tokens/build_tokens.py          # write the files
    python3 design/tokens/build_tokens.py --check  # fail if any is out of date

tokens.json is the only place a theme colour is typed. This writes:

- design/tokens/tokens.css: the Wisp app's and Wisp Store's CSS variables,
  Wisp Paper on :root and every other theme on :root[data-wisp-theme="…"].
- the Wisp shell extension's stylesheet-theme-<name>.css, one per theme
  other than Paper: the Super bar, the chat widget and Will's questions.
- /usr/share/wisp/gtk-4.0/wisp.css: Wisp's colours and soft shapes for
  GNOME's own apps (Files, Settings, …), Paper in Light and Night in Dark.

Standard library only. tests/test_wisp_themes.py runs --check.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOKENS = ROOT / "design/tokens/tokens.json"
TOKENS_CSS = ROOT / "design/tokens/tokens.css"
EXT = ROOT / "system_files/usr/share/gnome-shell/extensions/wisp-spotlight@dinovlazar.github.io"
GTK_CSS = ROOT / "system_files/usr/share/wisp/gtk-4.0/wisp.css"
HEADER = "/* Written by design/tokens/build_tokens.py from tokens.json. Don't edit by hand. */\n"


def load():
    return json.loads(TOKENS.read_text(encoding="utf-8"))


def theme_vars(colors: dict, rgb: dict, shadow: dict | None, scheme: str) -> list:
    lines = [f"  --wisp-{k}: {v};" for k, v in colors.items()]
    lines += [f"  --wisp-{k}: {v};" for k, v in rgb.items()]
    if shadow:
        lines.append(f"  --wisp-shadow-raised: {shadow['raised']};")
        lines.append(f"  --wisp-shadow-window: {shadow['window']};")
    lines.append(f"  color-scheme: {scheme};")
    return lines


def tokens_css(d: dict) -> str:
    out = [
        "/* Wisp design tokens v0.3 (2026-12-08; themes, D-7.04-7). Written by\n"
        "   design/tokens/build_tokens.py from tokens.json: edit that file, then run the\n"
        "   script. Wisp Paper is :root; the app sets data-wisp-theme on <html> for the\n"
        "   others (tests/test_wisp_contrast.py and test_wisp_themes.py check both).\n"
        "   data-wisp-theme-preview on any element shows that theme inside it (the\n"
        "   theme picker's tiles). */",
        ':root,\n[data-wisp-theme-preview="paper"] {',
    ]
    out += theme_vars(d["color"], d["rgb"], None, d["theme"]["scheme"])
    out += [
        "",
        '  --wisp-font-ui: "Inter", system-ui, sans-serif;',
        '  --wisp-font-mono: "JetBrains Mono", ui-monospace, monospace;',
        "",
    ]
    out += [f"  --wisp-radius-{k}: {v}px;" for k, v in d["radius-px"].items()]
    out += [
        "",
        f"  --wisp-shadow-raised: {d['shadow']['raised']};",
        f"  --wisp-shadow-window: {d['shadow']['window']};",
        "}",
    ]
    for name, t in d["themes"].items():
        out += ["", f"/* {t['label']} ({t['scheme']}) */", f':root[data-wisp-theme="{name}"],\n[data-wisp-theme-preview="{name}"] {{']
        out += theme_vars(t["color"], t["rgb"], t.get("shadow"), t["scheme"])
        out.append("}")
    return "\n".join(out) + "\n"


def outputs() -> dict:
    d = load()
    files = {TOKENS_CSS: tokens_css(d)}
    try:
        import shell_themes  # noqa: E402  (next to this file)
    except ImportError:
        sys.path.insert(0, str(Path(__file__).parent))
        import shell_themes
    for name, text in shell_themes.build(d, EXT / "stylesheet.css").items():
        files[EXT / f"stylesheet-theme-{name}.css"] = HEADER + text
    import gtk_theme
    files[GTK_CSS] = HEADER + gtk_theme.build(d)
    return files


def main() -> int:
    check = "--check" in sys.argv[1:]
    stale = []
    for path, text in outputs().items():
        old = path.read_text(encoding="utf-8") if path.exists() else None
        if old == text:
            continue
        if check:
            stale.append(path.relative_to(ROOT).as_posix())
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print("wrote", path.relative_to(ROOT))
    if stale:
        print("out of date, run design/tokens/build_tokens.py:", *stale, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
