#!/usr/bin/python3
"""Adds Wisp's login screen rule to GNOME Shell's theme (D-7.05-2).

Runs in the Containerfile's login-theme stage, which is the Silverblue base
plus glib2-devel (for glib-compile-resources), so the theme it changes is the
exact one the image ships. GNOME Shell's look lives in one resource file,
/usr/share/gnome-shell/gnome-shell-theme.gresource, used by the login screen
and by everyone's session alike. This takes every file out of it, adds
login-screen.css to the end of the light and dark stylesheets (not the high
contrast one), and compiles it again.

    login-theme.py THEME.gresource LOGIN.css OUTDIR

OUTDIR gets gnome-shell-theme.gresource and original.sha256 (the sha256 of
the file it started from). build.sh checks that the image still has that
original before it puts the new one in place, so a GNOME Shell update in
between stops the build instead of mixing two versions.

It stops when the theme no longer looks as expected: the light and dark
stylesheets must exist and still style #lockDialogGroup, the login screen's
background (GNOME Shell 51: data/theme/gnome-shell-sass/widgets/_login-lock.scss).
"""

import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

PREFIX = "/org/gnome/shell/theme/"
STYLESHEETS = ("gnome-shell-dark.css", "gnome-shell-light.css")


def stop(msg: str) -> None:
    print(f"login-theme: {msg}", file=sys.stderr)
    sys.exit(1)


def main(theme: str, css: str, outdir: str) -> None:
    original = Path(theme).read_bytes()
    rule = Path(css).read_text(encoding="utf-8")
    if "#lockDialogGroup" not in rule:
        stop(f"{css} has no #lockDialogGroup rule")

    listed = subprocess.run(["gresource", "list", theme], check=True,
                            capture_output=True, text=True).stdout.split()
    if not listed or not all(p.startswith(PREFIX) for p in listed):
        stop(f"unexpected paths in {theme}: {listed[:5]}")
    names = [p[len(PREFIX):] for p in listed]
    for name in STYLESHEETS:
        if name not in names:
            stop(f"{name} is no longer in {theme}")

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "src")
        for path, name in zip(listed, names):
            data = subprocess.run(["gresource", "extract", theme, path],
                                  check=True, capture_output=True).stdout
            dest = src / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        for name in STYLESHEETS:
            sheet = src / name
            text = sheet.read_text(encoding="utf-8")
            if "#lockDialogGroup" not in text:
                stop(f"{name} no longer styles #lockDialogGroup; check login-screen.css against this GNOME")
            sheet.write_text(text.rstrip("\n") + "\n" + rule, encoding="utf-8")
        xml = Path(tmp, "theme.gresource.xml")
        files = "\n".join(f"    <file>{escape(n)}</file>" for n in names)
        xml.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<gresources>\n'
            f'  <gresource prefix="{PREFIX.rstrip("/")}">\n{files}\n  </gresource>\n</gresources>\n',
            encoding="utf-8")
        os.makedirs(outdir, exist_ok=True)
        out = Path(outdir, "gnome-shell-theme.gresource")
        subprocess.run(["glib-compile-resources", f"--sourcedir={src}", f"--target={out}", str(xml)], check=True)

    # The new file must hold the same files, with the rule in both stylesheets
    again = subprocess.run(["gresource", "list", str(out)], check=True,
                           capture_output=True, text=True).stdout.split()
    if sorted(again) != sorted(listed):
        stop("the rebuilt theme lists different files")
    for name in STYLESHEETS:
        text = subprocess.run(["gresource", "extract", str(out), PREFIX + name],
                              check=True, capture_output=True, text=True).stdout
        if "etc/wisp/login/background.jpg" not in text:
            stop(f"the rule is missing from the rebuilt {name}")
    Path(outdir, "original.sha256").write_text(hashlib.sha256(original).hexdigest() + "\n")
    print(f"login-theme: Wisp's login rule added to {', '.join(STYLESHEETS)} ({len(names)} files)")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        stop(__doc__)
    main(*sys.argv[1:])
