#!/usr/bin/env python3
"""Wisp's rule in the image's containers signature policy (D-1.02-1, BLD-06,
SEC-17). build.sh runs it; tests/test_signing_policy.py runs it on a
Fedora-shaped root.

    signing-policy.py [ROOT]        ROOT defaults to /

- It reads /etc/containers/policy.json, or Fedora's
  /usr/share/containers/policy.json when /etc has none (Fedora 45's
  containers-common ships it only there), and writes the result to
  /etc/containers/policy.json, the file bootc and containers/image read
  first.
- Every entry already in the policy stays as it is.
- ghcr.io/dinovlazar/distro must carry a sigstore signature by Wisp's key.
  matchRepository lets a promoted tag (:stable) keep the signature made for
  the digest. keyPaths is a list, so a new key can ship next to the old one
  while PCs move over to it.
- The default becomes reject, and every transport gets an
  insecureAcceptAnything catch-all (""), so every other image is accepted as
  before (podman, toolbox, distrobox). bootc refuses to update a PC switched
  with --enforce-container-sigpolicy while the default is a lone
  insecureAcceptAnything; this is what Universal Blue's images do too.

The build stops when the result is not what this says.
"""

import json
import os
import sys

REPO = "ghcr.io/dinovlazar/distro"
KEY = "/etc/pki/containers/wisp.pub"
POLICY = "etc/containers/policy.json"
FEDORA_POLICY = "usr/share/containers/policy.json"
REGISTRIES = "etc/containers/registries.d/wisp.yaml"
# Every transport containers/image knows, old ones included. A transport the
# policy doesn't name falls to the default, which is now reject.
TRANSPORTS = ("docker", "docker-daemon", "docker-archive", "oci", "oci-archive", "dir",
              "containers-storage", "tarball", "sif", "atomic")
ACCEPT = [{"type": "insecureAcceptAnything"}]
REJECT = [{"type": "reject"}]


def stop(message):
    sys.exit(f"signature policy: {message}")


def wisp_rule():
    return [{
        "type": "sigstoreSigned",
        "keyPaths": [KEY],
        "signedIdentity": {"type": "matchRepository"},
    }]


def merge(policy):
    """The policy with Wisp's rule, a reject default and catch-alls. The
    caller's object is changed and returned."""
    if not isinstance(policy, dict):
        stop("the policy is not a JSON object")
    if not isinstance(policy.get("default"), list) or not policy["default"]:
        stop("the policy has no default entry")
    transports = policy.setdefault("transports", {})
    if not isinstance(transports, dict):
        stop("the policy's transports are not an object")
    # Before, an image no scope matched got the default. Each transport
    # that had no "" scope gets the old default there, so that stays true.
    old_default = policy["default"]
    for name in sorted(set(TRANSPORTS) | set(transports)):
        scopes = transports.setdefault(name, {})
        if not isinstance(scopes, dict):
            stop(f"the policy's {name} transport is not an object")
        scopes.setdefault("", json.loads(json.dumps(old_default)))
    transports["docker"][REPO] = wisp_rule()
    policy["default"] = json.loads(json.dumps(REJECT))
    return policy


def check(before, after):
    """What bootc and the rest of the PC need from the written policy."""
    default = after.get("default")
    if default != REJECT:
        stop(f"the default is {default!r}, not reject")
    transports = after.get("transports") or {}
    if transports.get("docker", {}).get(REPO) != wisp_rule():
        stop(f"the rule for {REPO} did not land")
    for name in TRANSPORTS:
        if not transports.get(name, {}).get(""):
            stop(f"the {name} transport has no catch-all")
    # Images from any other registry are accepted as before. (Should Fedora
    # ever tighten its own default, this stops the build for a person to
    # look at, instead of copying that change in quietly.)
    if transports["docker"][""] != ACCEPT:
        stop("images from other registries would no longer be accepted")
    # Fedora's named entries (the Red Hat registries and any others) are kept.
    for name, scopes in (before.get("transports") or {}).items():
        for scope, rule in scopes.items():
            if (name, scope) == ("docker", REPO):
                continue
            if transports.get(name, {}).get(scope) != rule:
                stop(f"the base image's entry {name} {scope!r} changed")


def main(argv):
    root = argv[1] if len(argv) > 1 else "/"
    policy_path = os.path.join(root, POLICY)
    source = policy_path if os.path.isfile(policy_path) else os.path.join(root, FEDORA_POLICY)
    if not os.path.isfile(source):
        stop(f"neither /{POLICY} nor /{FEDORA_POLICY} is in the base image")
    key_path = os.path.join(root, KEY.lstrip("/"))
    if not os.path.isfile(key_path):
        stop(f"{KEY} is missing (the Containerfile copies cosign.pub there)")
    with open(key_path, encoding="utf-8") as f:
        if f.readline().strip() != "-----BEGIN PUBLIC KEY-----":
            stop(f"{KEY} is not a public key")
    if not os.path.isfile(os.path.join(root, REGISTRIES)):
        stop(f"/{REGISTRIES} is missing (it comes from system_files)")

    try:
        with open(source, encoding="utf-8") as f:
            before = json.load(f)
    except (OSError, ValueError) as e:
        stop(f"can't read {source}: {e}")
    after = merge(json.loads(json.dumps(before)))

    os.makedirs(os.path.dirname(policy_path), exist_ok=True)
    tmp = policy_path + ".wisp-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(after, f, indent=2)
        f.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, policy_path)

    with open(policy_path, encoding="utf-8") as f:
        check(before, json.load(f))
    print(f"signature policy: {REPO} must be signed with {KEY}; other images as before")


if __name__ == "__main__":
    main(sys.argv)
