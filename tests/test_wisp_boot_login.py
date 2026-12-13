"""Tests for Wisp's boot screen, login screen and name (Phase 7.05,
D-7.05-1 to 3).

Run: python3 -m unittest discover -s tests

- wisp-login-background: the root side (apply) takes only a real person's
  1920 x 1080 JPEG named after its owner, picks the newest and empties the
  drop folder; the darkening keeps white text readable; the wallpaper in use
  is found from GNOME's settings. Picture making needs GdkPixbuf and is
  tested only where it is installed (the image build runs it too).
- build_files/login-theme.py adds the login rule to the light and dark
  stylesheets only (needs gresource and glib-compile-resources).
- The Plymouth theme, the boot arguments, the units and tmpfiles.
"""

import importlib.machinery
import importlib.util
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_FILES = ROOT / "system_files"
HELPER = SYSTEM_FILES / "usr/libexec/wisp/wisp-login-background"
THEME_SCRIPT = ROOT / "build_files/login-theme.py"
LOGIN_CSS = SYSTEM_FILES / "usr/share/wisp/login/login-screen.css"
PLYMOUTH = SYSTEM_FILES / "usr/share/plymouth/themes/wisp"


def load_helper():
    loader = importlib.machinery.SourceFileLoader("wisp_login_background", str(HELPER))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def jpeg(width=1920, height=1080, extra=b""):
    """The start of a baseline JPEG with a frame header of this size."""
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + extra + sof + b"\xff\xda" + b"\x00" * 64 + b"\xff\xd9"


def png_size(path):
    data = Path(path).read_bytes()[:24]
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", data[16:24])


class JpegSize(unittest.TestCase):
    def setUp(self):
        self.m = load_helper()

    def test_reads_the_frame_header(self):
        self.assertEqual(self.m.jpeg_size(jpeg()), (1920, 1080))
        self.assertEqual(self.m.jpeg_size(jpeg(800, 600)), (800, 600))

    def test_skips_other_segments_and_tables(self):
        dht = b"\xff\xc4" + struct.pack(">H", 5) + b"\x00\x00\x00"
        self.assertEqual(self.m.jpeg_size(jpeg(extra=dht)), (1920, 1080))

    def test_refuses_what_is_not_a_jpeg(self):
        for data in (b"", b"\x89PNG\r\n\x1a\n" + b"\x00" * 40, b"\xff\xd8\xff", jpeg()[:30],
                     b"\xff\xd8\xff\xe0\x00\x01"):
            with self.subTest(data=data[:12]):
                self.assertIsNone(self.m.jpeg_size(data))


@unittest.skipUnless(1000 <= os.getuid() <= 59999, "apply only takes files of uid 1000 to 59999; run as a normal user")
class Apply(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.drop = self.tmp / "drop"
        self.drop.mkdir()
        self.target = self.tmp / "etc/background.jpg"
        os.environ["WISP_LOGIN_DROP"] = str(self.drop)
        os.environ["WISP_LOGIN_TARGET"] = str(self.target)
        self.m = load_helper()
        self.uid = os.getuid()

    def tearDown(self):
        shutil.rmtree(self.tmp)
        os.environ.pop("WISP_LOGIN_DROP", None)
        os.environ.pop("WISP_LOGIN_TARGET", None)

    def test_takes_the_owners_picture_and_empties_the_folder(self):
        data = jpeg(extra=b"\xff\xfe\x00\x05me!")
        (self.drop / f"{self.uid}.jpg").write_bytes(data)
        self.assertEqual(self.m.apply(), 0)
        self.assertEqual(self.target.read_bytes(), data)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o644)
        self.assertEqual(list(self.drop.iterdir()), [])

    def test_refuses_a_picture_named_after_someone_else(self):
        (self.drop / f"{self.uid + 1}.jpg").write_bytes(jpeg())
        self.m.apply()
        self.assertFalse(self.target.exists())
        self.assertEqual(list(self.drop.iterdir()), [])

    def test_refuses_wrong_sizes_kinds_and_links(self):
        cases = {
            "small": jpeg(800, 600),
            "png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 100,
            "big": jpeg() + b"\x00" * (3 * 1024 * 1024),
        }
        for label, data in cases.items():
            with self.subTest(label=label):
                (self.drop / f"{self.uid}.jpg").write_bytes(data)
                self.m.apply()
                self.assertFalse(self.target.exists())
        secret = self.tmp / "secret.jpg"
        secret.write_bytes(jpeg())
        (self.drop / f"{self.uid}.jpg").symlink_to(secret)
        self.m.apply()
        self.assertFalse(self.target.exists())
        self.assertTrue(secret.exists())

    def test_leaves_a_fresh_half_written_file_and_clears_old_ones(self):
        part = self.drop / f".{self.uid}.part"
        part.write_bytes(b"half")
        junk = self.drop / "junk"
        junk.write_bytes(b"x")
        old = time.time() - 600
        os.utime(junk, (old, old))
        self.m.apply()
        self.assertTrue(part.exists())
        self.assertFalse(junk.exists())

    def test_missing_folder_is_fine(self):
        shutil.rmtree(self.drop)
        self.assertEqual(self.m.apply(), 0)


class Darken(unittest.TestCase):
    def setUp(self):
        self.m = load_helper()

    def luminance(self, p):
        r, g, b = (self.m._linear(v / 255) for v in p)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    def test_white_text_stays_readable_on_any_picture(self):
        for pixels in ([(255, 255, 255)], [(250, 240, 200), (10, 10, 10)], [(79, 107, 255)] * 4):
            with self.subTest(pixels=pixels[:2]):
                out = self.m.darken(pixels)
                brightest = max(self.luminance(p) for p in out)
                self.assertGreaterEqual(1.05 / (brightest + 0.05), 4.5)

    def test_dark_pictures_stay_as_they_are(self):
        pixels = [(21, 23, 30), (40, 40, 60)]
        self.assertEqual(self.m.darken(pixels), pixels)

    def test_cover_crop_keeps_the_middle_16_by_9(self):
        self.assertEqual(self.m.cover_crop(3840, 2160), (0, 0, 3840, 2160))
        self.assertEqual(self.m.cover_crop(2000, 1000), (111, 0, 1778, 1000))
        self.assertEqual(self.m.cover_crop(1000, 1000), (0, 219, 1000, 562))


class Wallpaper(unittest.TestCase):
    def setUp(self):
        self.m = load_helper()
        self.tmp = Path(tempfile.mkdtemp())
        self.light = self.tmp / "my light.png"
        self.dark = self.tmp / "dark.png"
        self.light.write_bytes(b"x")
        self.dark.write_bytes(b"x")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def values(self, **kw):
        v = {"color-scheme": "default", "picture-uri": self.light.as_uri(),
             "picture-uri-dark": self.dark.as_uri(), "picture-options": "zoom", "primary-color": "#112233"}
        v.update(kw)
        return v

    def test_light_and_dark(self):
        self.assertEqual(self.m.wallpaper(self.values())[0], str(self.light))
        self.assertEqual(self.m.wallpaper(self.values(**{"color-scheme": "prefer-dark"}))[0], str(self.dark))

    def test_plain_colour_and_missing_files(self):
        self.assertEqual(self.m.wallpaper(self.values(**{"picture-options": "none"})), (None, "#112233"))
        self.assertEqual(self.m.wallpaper(self.values(**{"picture-uri": "file:///nope.png"}))[0], None)
        self.assertEqual(self.m.wallpaper(self.values(**{"picture-uri": "https://example.com/a.png"}))[0], None)

    def test_slideshow_uses_its_first_picture(self):
        xml = self.tmp / "show.xml"
        xml.write_text(f"<background><static><duration>60</duration><file>{self.dark}</file></static></background>")
        self.assertEqual(self.m.wallpaper(self.values(**{"picture-uri": xml.as_uri()}))[0], str(self.dark))
        sized = self.tmp / "sized.xml"
        sized.write_text(f'<background><static><file><size width="1920" height="1080">{self.light}</size></file></static></background>')
        self.assertEqual(self.m.wallpaper(self.values(**{"picture-uri": sized.as_uri()}))[0], str(self.light))


class Blur(unittest.TestCase):
    """The login picture is blurred smoothly, not grown back from a tiny
    picture, which showed as soft squares (the user, 13 Dec)."""

    def test_a_bright_spot_spreads_evenly_and_keeps_its_light(self):
        m = load_helper()
        w, h = 41, 41
        pixels = [(0, 0, 0)] * (w * h)
        pixels[20 * w + 20] = (255, 255, 255)
        out = m.blur(pixels, w, h, radius=3, passes=3)
        row = [p[0] for p in out[20 * w:21 * w]]
        # brightest in the middle, falling off the same way on both sides
        self.assertEqual(max(row), row[20])
        self.assertEqual(row[20 - 4], row[20 + 4])
        for i in range(20):
            self.assertLessEqual(row[i], row[i + 1])

    def test_ends_are_held_not_darkened(self):
        m = load_helper()
        pixels = [(200, 100, 50)] * (12 * 7)
        self.assertEqual(set(m.blur(pixels, 12, 7)), {(200, 100, 50)})


def has_pixbuf():
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf  # noqa: F401
        return True
    except (ImportError, ValueError):
        return False


@unittest.skipUnless(has_pixbuf(), "needs GdkPixbuf (python3-gi); the image build renders the default picture")
class Render(unittest.TestCase):
    def test_makes_a_1920_by_1080_jpeg(self):
        m = load_helper()
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out.jpg")
            m.render(None, out, "#ffffff")
            self.assertEqual(m.jpeg_size(Path(out).read_bytes()), (1920, 1080))


@unittest.skipUnless(shutil.which("gresource") and shutil.which("glib-compile-resources"),
                     "needs gresource and glib-compile-resources (glib2-devel)")
class LoginTheme(unittest.TestCase):
    def test_adds_the_rule_to_light_and_dark_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "src")
            src.mkdir()
            for name in ("gnome-shell-dark.css", "gnome-shell-light.css", "gnome-shell-high-contrast.css"):
                (src / name).write_text("#lockDialogGroup { background-color: #222; }\n")
            (src / "a.svg").write_text("<svg/>")
            xml = Path(tmp, "t.xml")
            xml.write_text('<?xml version="1.0"?><gresources><gresource prefix="/org/gnome/shell/theme">'
                           + "".join(f"<file>{p.name}</file>" for p in src.iterdir()) + "</gresource></gresources>")
            theme = Path(tmp, "in.gresource")
            subprocess.run(["glib-compile-resources", f"--sourcedir={src}", f"--target={theme}", str(xml)], check=True)
            out = Path(tmp, "out")
            subprocess.run([sys.executable, "-I", str(THEME_SCRIPT), str(theme), str(LOGIN_CSS), str(out)],
                           check=True, capture_output=True)

            def sheet(name):
                return subprocess.run(["gresource", "extract", str(out / "gnome-shell-theme.gresource"),
                                       f"/org/gnome/shell/theme/{name}"], check=True, capture_output=True, text=True).stdout
            self.assertIn("file:///etc/wisp/login/background.jpg", sheet("gnome-shell-dark.css"))
            self.assertIn("file:///etc/wisp/login/background.jpg", sheet("gnome-shell-light.css"))
            self.assertNotIn("wisp", sheet("gnome-shell-high-contrast.css"))
            self.assertTrue((out / "original.sha256").read_text().strip())

    def test_stops_when_the_login_rule_is_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "src")
            src.mkdir()
            for name in ("gnome-shell-dark.css", "gnome-shell-light.css"):
                (src / name).write_text(".something-else {}\n")
            xml = Path(tmp, "t.xml")
            xml.write_text('<?xml version="1.0"?><gresources><gresource prefix="/org/gnome/shell/theme">'
                           "<file>gnome-shell-dark.css</file><file>gnome-shell-light.css</file></gresource></gresources>")
            theme = Path(tmp, "in.gresource")
            subprocess.run(["glib-compile-resources", f"--sourcedir={src}", f"--target={theme}", str(xml)], check=True)
            r = subprocess.run([sys.executable, "-I", str(THEME_SCRIPT), str(theme), str(LOGIN_CSS), str(Path(tmp, "out"))],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("#lockDialogGroup", r.stderr)


class BootScreen(unittest.TestCase):
    def test_theme_file(self):
        text = (PLYMOUTH / "wisp.plymouth").read_text()
        self.assertIn("ModuleName=two-step", text)
        self.assertIn("ImageDir=/usr/share/plymouth/themes/wisp", text)
        self.assertIn("BackgroundStartColor=0x000000", text)
        self.assertNotIn("UseFirmwareBackground=true", text)

    def test_frames_are_numbered_and_the_same_size(self):
        frames = sorted(PLYMOUTH.glob("throbber-*.png"))
        self.assertGreaterEqual(len(frames), 24)
        self.assertEqual([f.name for f in frames], [f"throbber-{i:04d}.png" for i in range(1, len(frames) + 1)])
        self.assertEqual({png_size(f) for f in frames}, {(128, 128)})

    def test_splash_boot_arguments(self):
        text = (SYSTEM_FILES / "usr/lib/bootc/kargs.d/10-wisp-boot-screen.toml").read_text()
        self.assertIn('kargs = ["rhgb", "quiet"]', text)


class Units(unittest.TestCase):
    def test_root_side_is_locked_down_and_watches_the_drop_folder(self):
        path = (SYSTEM_FILES / "usr/lib/systemd/system/wisp-login-background.path").read_text()
        self.assertIn("PathChanged=/var/lib/wisp/login-drop", path)
        svc = (SYSTEM_FILES / "usr/lib/systemd/system/wisp-login-background.service").read_text()
        for line in ("ExecStart=/usr/libexec/wisp/wisp-login-background apply", "ProtectSystem=strict",
                     "ReadWritePaths=/etc/wisp/login /var/lib/wisp/login-drop", "PrivateNetwork=yes",
                     "CapabilityBoundingSet=\n", "NoNewPrivileges=yes"):
            self.assertIn(line, svc)

    def test_user_side_skips_system_users(self):
        svc = (SYSTEM_FILES / "usr/lib/systemd/user/wisp-login-background.service").read_text()
        self.assertIn("ConditionUser=!@system", svc)
        self.assertIn("ExecCondition=/usr/bin/test %U -ge 1000 -a %U -lt 60000", svc)
        self.assertIn("ExecStart=/usr/libexec/wisp/wisp-login-background watch", svc)

    def test_drop_folder_is_like_tmp(self):
        text = (SYSTEM_FILES / "usr/lib/tmpfiles.d/wisp-login.conf").read_text()
        self.assertIn("d /var/lib/wisp/login-drop 1733 root root -", text)
        self.assertIn("C /etc/wisp/login/background.jpg 0644 root root - /usr/share/wisp/login/background-default.jpg", text)

    def test_login_logo_setting(self):
        text = (SYSTEM_FILES / "etc/dconf/db/gdm.d/01-wisp-login").read_text()
        self.assertIn("logo='/usr/share/wisp/login/wisp-login-logo.png'", text)
        self.assertTrue((SYSTEM_FILES / "usr/share/wisp/login/wisp-login-logo.png").is_file())


if __name__ == "__main__":
    unittest.main()
