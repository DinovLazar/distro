"""Tests for build_files/signing-policy.py, the containers signature policy
the image ships (D-1.02-1, BLD-06, SEC-17).

bootc refuses to update a PC switched with --enforce-container-sigpolicy
while the policy's default is a lone insecureAcceptAnything, and Fedora 45
keeps its policy only in /usr/share/containers. These run the script on a
root shaped like Fedora's and check what it writes.

Run: python3 -m unittest discover -s tests
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "build_files/signing-policy.py"
REPO = "ghcr.io/dinovlazar/distro"

# Fedora's containers-common policy.json (default plus the Red Hat entries).
FEDORA = {
    "default": [{"type": "insecureAcceptAnything"}],
    "transports": {
        "docker": {
            "registry.access.redhat.com": [{
                "type": "signedBy", "keyType": "GPGKeys",
                "keyPath": "/etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release",
            }],
            "registry.redhat.io": [{
                "type": "signedBy", "keyType": "GPGKeys",
                "keyPath": "/etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release",
            }],
        },
        "docker-daemon": {"": [{"type": "insecureAcceptAnything"}]},
    },
}


def default_is_insecure(policy):
    """ostree-ext's own test (skopeo.rs, is_default_insecure)."""
    default = policy.get("default") or []
    return len(default) == 1 and default[0].get("type") == "insecureAcceptAnything"


def scope_for(policy, transport, image):
    """The scope containers/image picks for a docker image: the longest
    matching registry/repository prefix, then "", then the default."""
    scopes = policy.get("transports", {}).get(transport)
    if scopes is None:
        return policy["default"]
    if transport == "docker":
        parts = image.split("@")[0].split("/")
        parts[-1] = parts[-1].split(":")[0]  # the tag
        for n in range(len(parts), 0, -1):
            scope = "/".join(parts[:n])
            if scope in scopes:
                return scopes[scope]
    return scopes.get("", policy["default"])


class SigningPolicy(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="wisp-policy-"))
        self.addCleanup(shutil.rmtree, str(self.root), True)
        key = self.root / "etc/pki/containers/wisp.pub"
        key.parent.mkdir(parents=True)
        key.write_text("-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----\n")
        reg = self.root / "etc/containers/registries.d/wisp.yaml"
        reg.parent.mkdir(parents=True)
        reg.write_text("docker:\n  ghcr.io/dinovlazar/distro:\n    use-sigstore-attachments: true\n")

    def put(self, where, policy):
        path = self.root / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(policy))

    def run_script(self):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), str(self.root)],
                              capture_output=True, text=True, timeout=60)

    def written(self):
        return json.loads((self.root / "etc/containers/policy.json").read_text())

    def test_fedora_45_layout_only_usr_share(self):
        self.put("usr/share/containers/policy.json", FEDORA)
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        policy = self.written()
        # bootc's check passes: the default is reject, not insecure.
        self.assertFalse(default_is_insecure(policy))
        self.assertEqual(policy["default"], [{"type": "reject"}])
        # Fedora's own file is left alone.
        self.assertEqual(json.loads((self.root / "usr/share/containers/policy.json").read_text()), FEDORA)

    def test_wisp_needs_its_signature(self):
        self.put("usr/share/containers/policy.json", FEDORA)
        self.assertEqual(self.run_script().returncode, 0)
        policy = self.written()
        rule = scope_for(policy, "docker", f"{REPO}:stable")
        self.assertEqual(rule, [{
            "type": "sigstoreSigned",
            "keyPaths": ["/etc/pki/containers/wisp.pub"],
            "signedIdentity": {"type": "matchRepository"},
        }])

    def test_every_other_image_works_as_before(self):
        self.put("usr/share/containers/policy.json", FEDORA)
        self.assertEqual(self.run_script().returncode, 0)
        policy = self.written()
        accept = [{"type": "insecureAcceptAnything"}]
        for image in ("registry.fedoraproject.org/fedora-toolbox:45", "docker.io/library/alpine:latest",
                      "ghcr.io/someone/else:1", "quay.io/fedora/fedora-silverblue:45"):
            self.assertEqual(scope_for(policy, "docker", image), accept, image)
        for transport in ("containers-storage", "oci", "oci-archive", "docker-archive", "dir",
                          "docker-daemon", "tarball", "sif"):
            self.assertEqual(scope_for(policy, transport, "anything"), accept, transport)
        # The Red Hat entries are kept as they were.
        for registry in ("registry.access.redhat.com", "registry.redhat.io"):
            self.assertEqual(policy["transports"]["docker"][registry], FEDORA["transports"]["docker"][registry])

    def test_etc_wins_when_both_exist(self):
        etc = json.loads(json.dumps(FEDORA))
        etc["transports"]["docker"]["example.com/mine"] = [{"type": "reject"}]
        self.put("etc/containers/policy.json", etc)
        self.put("usr/share/containers/policy.json", FEDORA)
        self.assertEqual(self.run_script().returncode, 0)
        self.assertEqual(self.written()["transports"]["docker"]["example.com/mine"], [{"type": "reject"}])

    def test_stops_without_any_policy(self):
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("signature policy:", r.stderr)

    def test_stops_without_the_key(self):
        self.put("usr/share/containers/policy.json", FEDORA)
        (self.root / "etc/pki/containers/wisp.pub").unlink()
        self.assertNotEqual(self.run_script().returncode, 0)

    def test_stops_if_fedora_tightens_its_default(self):
        # Copying a reject default into every catch-all would quietly stop
        # podman and toolbox; the build stops for a person to look instead.
        strict = json.loads(json.dumps(FEDORA))
        strict["default"] = [{"type": "reject"}]
        self.put("usr/share/containers/policy.json", strict)
        r = self.run_script()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("other registries", r.stderr)


if __name__ == "__main__":
    unittest.main()
