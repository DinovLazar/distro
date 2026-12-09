"""Tests for Wisp's installer (Phase 7.05, installer B, D-7.05-4).

Run: python3 -m unittest discover -s tests

The ISO itself is built and booted only in CI and the VM; these check that
the pieces agree with each other:
- the installer's kickstart installs the same Wisp build the workflow puts in
  the ISO, and does the same after-install steps as disk_config/iso.toml;
- the boot menu, Anaconda's Wisp profile and the screens' look are there and
  well formed;
- installer/Containerfile copies only files that exist, and setup.sh parses.
"""

import configparser
import re
import struct
import subprocess
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "installer"
FILES = INSTALLER / "files"
KICKSTART = FILES / "usr/share/anaconda/interactive-defaults.ks"
ISO_YAML = FILES / "usr/lib/image-builder/bootc/iso.yaml"
PROFILE = FILES / "etc/anaconda/profile.d/wisp.conf"
BRANDING = FILES / "usr/share/cockpit/branding/fedora-wisp"
WORKFLOW = ROOT / ".github/workflows/build-installer.yml"
OLD_ISO = ROOT / "disk_config/iso.toml"

IMAGE = "ghcr.io/dinovlazar/distro"


def post_sections(text):
    """The %post ... %end blocks of a kickstart, whitespace-trimmed, in order."""
    return [m.group(0).strip() for m in re.finditer(r"^%post\b.*?^%end$", text, re.S | re.M)]


class Kickstart(unittest.TestCase):
    def setUp(self):
        self.ks = KICKSTART.read_text(encoding="utf-8")

    def test_installs_the_stable_build_from_the_iso(self):
        lines = [l for l in self.ks.splitlines() if l.startswith("bootc --")]
        self.assertEqual(len(lines), 1, lines)
        self.assertEqual(
            lines[0],
            f"bootc --source-imgref containers-storage:{IMAGE}:stable --target-imgref {IMAGE}:stable",
        )

    def test_same_after_install_steps_as_the_old_iso(self):
        old = tomllib.loads(OLD_ISO.read_text(encoding="utf-8"))
        old_ks = old["customizations"]["installer"]["kickstart"]["contents"]
        new_posts = post_sections(self.ks)
        self.assertEqual(new_posts, post_sections(old_ks))
        self.assertEqual(len(new_posts), 2)
        self.assertIn("--enforce-container-sigpolicy", new_posts[0])
        self.assertIn(f"{IMAGE}:stable", new_posts[0])
        self.assertIn("/usr/libexec/wisp/wisp-flatpak-apps", new_posts[1])

    def test_workflow_stores_the_build_under_that_name(self):
        wf = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('ISO_TAG: "stable"', wf)
        self.assertIn('--bootc-installer-payload-ref "${IMAGE_REGISTRY}/${IMAGE_NAME}:${ISO_TAG}"', wf)
        self.assertIn('podman tag "${IMAGE_REGISTRY}/${IMAGE_NAME}@${PAYLOAD_DIGEST}" "${IMAGE_REGISTRY}/${IMAGE_NAME}:${ISO_TAG}"', wf)
        self.assertIn("cosign verify --key cosign.pub", wf)
        # The repository's owner and name, lowercased, are IMAGE.
        self.assertIn('IMAGE_REGISTRY: "ghcr.io/${{ github.repository_owner }}"', wf)

    def test_image_builder_is_pinned(self):
        wf = WORKFLOW.read_text(encoding="utf-8")
        self.assertRegex(wf, r'IMAGE_BUILDER: "ghcr\.io/osbuild/image-builder-cli:v\d+\.\d+\.\d+@sha256:[0-9a-f]{64}"')
        for line in wf.splitlines():
            if "uses:" in line:
                self.assertRegex(line, r"@[0-9a-f]{40}\b", line)


class BootMenu(unittest.TestCase):
    def setUp(self):
        self.text = ISO_YAML.read_text(encoding="utf-8")
        try:
            import yaml
        except ImportError:
            self.data = None
        else:
            self.data = yaml.safe_load(self.text)

    def test_label(self):
        m = re.search(r'^label: "([^"]+)"$', self.text, re.M)
        self.assertIsNotNone(m)
        label = m.group(1)
        # An ISO 9660 volume label: at most 32 characters, no spaces.
        self.assertLessEqual(len(label), 32)
        self.assertRegex(label, r"^[A-Za-z0-9_-]+$")
        if self.data is not None:
            self.assertEqual(self.data["label"], label)

    def test_entries(self):
        if self.data is None:
            self.skipTest("PyYAML is not installed")
        entries = self.data["grub2"]["entries"]
        self.assertGreaterEqual(len(entries), 1)
        self.assertEqual(entries[0]["name"], "Install Wisp 45")
        for entry in entries:
            self.assertTrue(entry["name"].startswith("Install Wisp"))
            self.assertTrue(entry["linux"].startswith("${kernelpath} ${root} "))
            self.assertIn("inst.webui", entry["linux"].split())
            self.assertEqual(entry["initrd"], "${initrdpath}")
        self.assertIn("rhgb", entries[0]["linux"].split())
        self.assertIn("quiet", entries[0]["linux"].split())


class Profile(unittest.TestCase):
    def test_profile(self):
        cp = configparser.ConfigParser()
        cp.read(PROFILE, encoding="utf-8")
        self.assertEqual(cp["Profile"]["profile_id"], "wisp")
        self.assertEqual(cp["Profile"]["base_profile"], "fedora")
        self.assertEqual(cp["Profile Detection"]["os_id"], "fedora")
        self.assertEqual(cp["Profile Detection"]["variant_id"], "wisp")
        self.assertEqual(cp["User Interface"]["webui_web_engine"], "firefox")
        hidden = cp["User Interface"]["hidden_webui_pages"].split()
        # The account step is in the mockup the user picked (D-7.05-4).
        self.assertEqual(hidden, ["anaconda-screen-date-time"])

    def test_setup_sets_the_variant_the_profile_matches(self):
        setup = (INSTALLER / "setup.sh").read_text(encoding="utf-8")
        self.assertIn('"VARIANT_ID": "wisp"', setup)
        self.assertIn("grep -qx 'VARIANT_ID=\"wisp\"' /usr/lib/os-release", setup)


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", data[16:24])


class Look(unittest.TestCase):
    def test_logos(self):
        for name in ("logo.png", "logo-dark.png"):
            self.assertEqual(png_size(BRANDING / name), (128, 128), name)

    def test_branding_css(self):
        css = (BRANDING / "branding.css").read_text(encoding="utf-8")
        self.assertEqual(css.count("{"), css.count("}"))
        self.assertIn('.anaconda .logo', css)
        self.assertIn('url("logo.png")', css)
        self.assertIn('url("logo-dark.png")', css)
        # Wisp's accent tokens (design/tokens/tokens.json).
        self.assertIn("#3D55E6", css)
        self.assertIn("#7D90FF", css)
        self.assertIn('"Inter"', css)


class Build(unittest.TestCase):
    def test_containerfile_copies_existing_files(self):
        text = (INSTALLER / "Containerfile").read_text(encoding="utf-8")
        copies = re.findall(r"^COPY\s+(\S+)\s+\S+$", text, re.M)
        self.assertGreaterEqual(len(copies), 3)
        for src in copies:
            self.assertTrue((ROOT / src).exists(), src)
        self.assertRegex(text, r"(?m)^FROM quay\.io/fedora/fedora-bootc:45$")

    def test_setup_parses(self):
        subprocess.run(["bash", "-n", str(INSTALLER / "setup.sh")], check=True)

    def test_setup_installs_the_bootc_wrapper(self):
        setup = (INSTALLER / "setup.sh").read_text(encoding="utf-8")
        self.assertIn("mv /usr/bin/bootc /usr/libexec/wisp-installer/bootc-real", setup)
        self.assertIn("install -m 0755 /usr/libexec/wisp-installer/bootc /usr/bin/bootc", setup)

    def test_workflow_watches_the_installer(self):
        wf = WORKFLOW.read_text(encoding="utf-8")
        for path in ("'installer/**'", "'system_files/usr/share/plymouth/themes/wisp/**'",
                     "'.github/workflows/build-installer.yml'"):
            self.assertIn(path, wf)


class BootcWrapper(unittest.TestCase):
    """installer/files/usr/libexec/wisp-installer/bootc (D-7.05-5).

    The mounts need root, so the VM install is the real test; these check
    that it parses, hands every other command to bootc unchanged, and keeps
    the pieces bootc's empty-root check and the cleanup rely on."""

    WRAPPER = FILES / "usr/libexec/wisp-installer/bootc"

    def setUp(self):
        self.text = self.WRAPPER.read_text(encoding="utf-8")

    def test_parses_and_is_executable(self):
        subprocess.run(["bash", "-n", str(self.WRAPPER)], check=True)
        self.assertTrue(self.WRAPPER.stat().st_mode & 0o111)

    def test_bind_mounts(self):
        self.assertIn("REAL=/usr/libexec/wisp-installer/bootc-real", self.text)
        # Not in a private namespace: bootc would mount PID 1's /var/tmp back.
        self.assertNotIn("unshare", self.text)
        # Onto itself, so bootc sees a mount point in the empty root.
        self.assertIn('mount --bind "$scratch" "$scratch"', self.text)
        self.assertIn('mount --bind "$scratch" /var/tmp', self.text)
        self.assertIn('scratch="${target%/}/.wisp-install-tmp"', self.text)
        self.assertIn("trap cleanup EXIT", self.text)

    def _run(self, args, tmp):
        fake = Path(tmp) / "bootc-real"
        fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 7\n', encoding="utf-8")
        fake.chmod(0o755)
        wrapper = Path(tmp) / "bootc"
        wrapper.write_text(self.text.replace(
            "REAL=/usr/libexec/wisp-installer/bootc-real", f"REAL={fake}"), encoding="utf-8")
        wrapper.chmod(0o755)
        return subprocess.run([str(wrapper), *args], capture_output=True, text=True)

    def test_other_commands_pass_through(self):
        import tempfile
        cases = [
            ["--version"],
            ["status", "--json"],
            ["install", "to-disk", "/dev/sda"],
            ["install", "to-filesystem"],
            # A target that is not a mount point: plain bootc, nothing made.
            ["install", "to-filesystem", "--stateroot=default", "relative/path"],
        ]
        for args in cases:
            with tempfile.TemporaryDirectory() as tmp:
                r = self._run(args, tmp)
                self.assertEqual(r.returncode, 7, (args, r.stderr))
                self.assertEqual(r.stdout.splitlines(), args)

    def test_not_a_mount_point_passes_through(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as target:
            args = ["install", "to-filesystem", "--stateroot=default", target]
            r = self._run(args, tmp)
            self.assertEqual(r.returncode, 7, r.stderr)
            self.assertEqual(r.stdout.splitlines(), args)
            self.assertFalse((Path(target) / ".wisp-install-tmp").exists())


if __name__ == "__main__":
    unittest.main()
