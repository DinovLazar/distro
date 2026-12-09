#!/bin/bash
# Builds Will's engine, Hermes Agent, into /usr/lib/wisp/hermes (D-7.01-13).
# Runs in its own Containerfile stage; only the finished tree is copied into
# the image. Follows Hermes's own Docker recipe (its Dockerfile, "runtime_base"
# and "python_deps" stages), with Wisp's install root instead of /opt/hermes:
# Hermes's package manager (pm) fetches its pinned, hash-checked tools (uv,
# Python 3.14, Node, ffmpeg, ripgrep), builds a sealed Python environment from
# uv.lock, and writes launchers. The tree is read-only on the installed system
# and Hermes is updated with the image, never by `hermes update`.
#
# Usage: hermes-build.sh <git tag> <install root> <commit>
# The commit is the full 40-character id the tag must point to (BLD-22,
# SEC-18): a tag can be moved upstream, so the build stops if it was.

set -euo pipefail

TAG="$1"
ROOT="$2"
EXPECTED="${3:-}"
if ! [[ "$EXPECTED" =~ ^[0-9a-f]{40}$ ]]; then
    echo "hermes-build.sh: the third argument must be the full 40-character commit of $TAG" >&2
    exit 1
fi

# Hermes's package manager wants Python 3.14 to start; Fedora 45's own python3
# is 3.15, so use its python3.14 package when there is one. (Hermes itself
# runs on the Python 3.14 that pm downloads, not on Fedora's.)
python3() { if command -v python3.14 >/dev/null; then command python3.14 "$@"; else command python3 "$@"; fi; }

# Extras baked in, because a sealed tree can't add Python packages later:
# all = everything Hermes needs in every session; anthropic = Claude by API key
# (D-2.01-1); voice = speech-to-text on the PC (D-3.01-2); messaging = phone
# chat through Telegram, Discord, Slack and the like (D-4.01-2); documents =
# reading Office files and PDFs; computer-use = the MCP client Hermes talks to
# cua-driver with (Will reading windows, D-2.06-3); wake-sherpa = the keyword
# spotter "Hey Will" listens with (D-2.02-4).
EXTRAS=(all anthropic voice messaging documents computer-use wake-sherpa)

# The keyword model "Hey Will" uses (sherpa-onnx KWS zipformer, gigaspeech
# 3.3M, the one Hermes itself downloads on first use). Baked in, pinned by
# hash, so the PC never downloads it.
WAKE_MODEL=sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01
WAKE_MODEL_URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/$WAKE_MODEL.tar.bz2"
WAKE_MODEL_SHA256=f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a

git clone --quiet --depth 1 --branch "$TAG" https://github.com/NousResearch/hermes-agent.git "$ROOT"
cd "$ROOT"
COMMIT="$(git rev-parse HEAD)"
if [ "$COMMIT" != "$EXPECTED" ]; then
    echo "Hermes $TAG is $COMMIT, expected $EXPECTED" >&2
    exit 1
fi
VERSION="${TAG#v}"

# Provenance: Hermes reads this to show its version and to know who updates it
python3 scripts/write_install_stamp.py --output install-stamp.json \
    --commit "$COMMIT" --base-version "$VERSION" --distance 0 \
    --source wisp-image --update-mechanism external
# Hermes's tests and website aren't needed to run it
rm -rf .git tests website

export HERMES_RUNTIME_DIR="$ROOT/tools"

# The tools Hermes expects in its store (same list as its Docker image), plus
# Will's hands (Phase 2.06): Chromium for his browser tool (D-2.06-2), baked
# in because the tree is read-only and Will should browse from the first boot,
# and cua-driver, which reads the buttons and text of windows through
# accessibility for Hermes's computer-use tool (D-2.06-3). Both are pinned and
# hash-checked by Hermes's pm/lock.json.
python3 -c 'from pm import ensure; [ensure(n, explicit=True) for n in ("uv", "python", "node", "npm", "pnpm", "ffmpeg", "ripgrep", "chromium", "cua-driver")]'
PYTHON="$(python3 -c 'from pm import installed_package; print(installed_package("python").binary)')"

# Hermes's own package manager runtime, sealed into the tree
python3 -c "from pathlib import Path; from pm import stage_manager_runtime; from scripts.bundles.payload import seal_pm_runtime; root = Path('$ROOT'); python = Path('$PYTHON').resolve(); stage_manager_runtime(python=python, destination=root / 'pm-runtime', project=root / 'pm'); seal_pm_runtime(root, python)"

# The Python environment, from Hermes's uv.lock (hash-checked)
extra_args=()
for e in "${EXTRAS[@]}"; do extra_args+=(--extra "$e"); done
python3 -m pm.build_env --source "$ROOT" --python "$PYTHON" \
    --cache /tmp/hermes-uv-cache --out "$ROOT/.venv" \
    --no-install-project --sealed --record-selection "${extra_args[@]}"

# Launchers (hermes, hermes-agent, hermes-acp) for a fixed install path,
# as Hermes's docker/build_agent.py does for /opt/hermes
"$ROOT/.venv/bin/python" - "$ROOT" <<'PY'
from pathlib import Path
import sys, sysconfig
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from scripts.build.agent import assemble
from scripts.build.inputs import AgentInputs, RESOURCE_ENV
from pm.store import current_target
environment = root / ".venv"
site = Path(sysconfig.get_path("purelib", vars={"base": str(environment), "platbase": str(environment)}))
manifest = assemble(AgentInputs(
    project=root / "pyproject.toml", code=root, repo=".", placement="fixed",
    target=current_target(), python=(environment / "bin/python").absolute(),
    site_packages=site, environment=environment, tools=root / "tools",
    pm_runtime=root / "pm-runtime", bin_dir="libexec",
    resources={name: root / name for name in RESOURCE_ENV},
    frontends={},
), root)
for name, command in manifest["runtime"]["commands"].items():
    link = environment / "bin" / name
    link.unlink(missing_ok=True)
    link.symlink_to(f"../../{command}")
PY

# Point the install stamp at the sealed pm runtime, like Hermes's Docker image
python3 - "$ROOT" <<'PY'
import json, sys
from pathlib import Path
path = Path(sys.argv[1]) / "install-stamp.json"
stamp = json.loads(path.read_text())
stamp["pmRuntime"] = str(Path(sys.argv[1]) / "pm-runtime")
path.write_text(json.dumps(stamp) + "\n")
PY

# "Hey Will"'s keyword model, next to the engine (wisp-wake reads it there)
mkdir -p "$ROOT/wake-models"
curl --fail --silent --show-error --location --retry 3 -o /tmp/wake-model.tar.bz2 "$WAKE_MODEL_URL"
echo "$WAKE_MODEL_SHA256  /tmp/wake-model.tar.bz2" | sha256sum --check --quiet
tar -xjf /tmp/wake-model.tar.bz2 -C "$ROOT/wake-models" --no-same-owner "$WAKE_MODEL"
rm -f /tmp/wake-model.tar.bz2
test -f "$ROOT/wake-models/$WAKE_MODEL/tokens.txt"

# Marker that this Hermes came from an immutable image: `hermes update` then
# refuses and says the image updates it. Copied into the image's /etc.
mkdir -p /out-etc/hermes
python3 - "$VERSION" "$COMMIT" <<'PY'
import json, sys
from pathlib import Path
version, commit = sys.argv[1], sys.argv[2]
marker = Path("/out-etc/hermes/image-provenance.json")
marker.write_text(json.dumps({"schema": 1, "deployment_kind": "image", "manager": "bootc",
    "image": "ghcr.io/dinovlazar/distro", "version": version, "revision": commit},
    sort_keys=True, separators=(",", ":")) + "\n")
marker.chmod(0o444)
PY

# Where Will's Chromium is, as Hermes's Docker image records it (the path
# differs per build); Hermes reads /etc/hermes/chromium-executable-path.
browser_bin="$(python3 -c 'from pm import installed_package; print(installed_package("chromium").binary)')"
test -x "$browser_bin"
printf '%s' "$browser_bin" > /out-etc/hermes/chromium-executable-path
chmod 0444 /out-etc/hermes/chromium-executable-path

# No build leftovers, locks or world-writable files in the image
rm -f "$ROOT/.venv/.lock" "$ROOT/pm-runtime/.lock"
chmod -R go-w "$ROOT"

# Smoke test
HOME=/tmp/hermes-smoke "$ROOT/libexec/hermes" --version
