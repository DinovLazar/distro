"""Tests for apt and pacman on Wisp (Phase 1.05): wisp-box, its in-box
script, the terminal names in /etc/profile.d/wisp-boxes.sh and what the
autonomy rules make of them.

podman and distrobox are replaced by small fakes: a "box" is a folder with
a state.txt that a fake box-state script prints, and a log of the commands
that ran inside it.

Run with: python3 -m unittest tests/test_wisp_box.py
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "system_files/usr/libexec/wisp/wisp-box"
STATE_SH = ROOT / "system_files/usr/share/wisp/boxes/box-state.sh"
PROFILE = ROOT / "system_files/etc/profile.d/wisp-boxes.sh"
POLICY = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy/policy.py"
REAL_HOME = os.path.expanduser("~")


def load_box():
    loader = importlib.machinery.SourceFileLoader("wisp_box", str(BIN))
    spec = importlib.util.spec_from_loader("wisp_box", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


box = load_box()


class Parsing(unittest.TestCase):
    def test_which_commands_change_packages(self):
        yes = [("apt", ["install", "vlc"]), ("apt", ["-y", "remove", "vlc"]), ("apt-get", ["upgrade"]),
               ("apt", ["-o", "Debug=1", "purge", "x"]), ("dpkg", ["-i", "x.deb"]), ("pacman", ["-S", "btop"]),
               ("pacman", ["-Syu"]), ("pacman", ["-Rns", "btop"]), ("pacman", ["-U", "x.pkg.tar.zst"]),
               ("pacman", ["--sync", "btop"]), ("yay", []), ("yay", ["spotify"]), ("yay", ["-S", "x"]),
               ("paru", ["-Sua"]), ("makepkg", ["-si"])]
        no = [("apt", ["search", "vlc"]), ("apt", ["show", "vlc"]), ("apt", ["update"]), ("apt-cache", ["policy"]),
              ("dpkg", ["-L", "vlc"]), ("pacman", ["-Ss", "btop"]), ("pacman", ["-Qi", "btop"]),
              ("pacman", ["-Si", "btop"]), ("pacman", ["-Sc"]), ("yay", ["-Ss", "x"]), ("makepkg", ["-s"])]
        for tool, args in yes:
            self.assertTrue(box.changes_packages(tool, args), (tool, args))
        for tool, args in no:
            self.assertFalse(box.changes_packages(tool, args), (tool, args))

    def test_inner_commands(self):
        inner = box.inner_command("ubuntu", "apt", ["install", "vlc"])
        self.assertEqual(inner[:2], ["sh", "-c"])
        self.assertIn("apt-get update", inner[2])
        self.assertEqual(inner[3:], ["sh", "apt", "install", "vlc"])
        self.assertEqual(box.inner_command("ubuntu", "apt", ["remove", "vlc"]), ["sudo", "apt", "remove", "vlc"])
        self.assertEqual(box.inner_command("ubuntu", "apt-cache", ["policy"]), ["apt-cache", "policy"])
        self.assertEqual(box.inner_command("arch", "pacman", ["-S", "btop"]), ["sudo", "pacman", "-S", "btop"])
        yay = box.inner_command("arch", "yay", ["-S", "x"])
        self.assertIn("aur.archlinux.org/yay-bin.git", yay[2])
        self.assertEqual(yay[3:], ["yay", "-S", "x"])
        self.assertNotIn("sudo yay", yay[2])
        self.assertEqual(box.inner_command("arch", "makepkg", ["-si"]), ["makepkg", "-si"])

    def test_the_inner_shell_lines_parse(self):
        for inner in (box.inner_command("ubuntu", "apt", ["install", "vlc"]),
                      box.inner_command("arch", "yay", []), box.inner_command("arch", "paru", [])):
            r = subprocess.run(["sh", "-n", "-c", inner[2]], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_parse_state(self):
        snap = box.parse_state("P vlc\nP yay-bin\nB vlc /usr/bin/vlc\nB yay-bin /usr/bin/yay\n"
                               "A /usr/share/applications/vlc.desktop\nA relative.desktop\nX junk\n")
        self.assertEqual(snap["packages"], {"vlc", "yay-bin"})
        self.assertEqual(snap["bins"], {"vlc": "/usr/bin/vlc"})
        self.assertEqual(snap["apps"], {"/usr/share/applications/vlc.desktop"})


class Sandbox(unittest.TestCase):
    """A home folder, a fake podman and distrobox, and one fake box per test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=REAL_HOME, prefix=".wisp-box-test-")
        t = Path(self.tmp.name)
        self.home = t / "home"
        self.home.mkdir()
        self.boxes = t / "boxes"          # <name>/ exists = the box exists
        self.boxes.mkdir()
        self.fakes = t / "bin"
        self.fakes.mkdir()
        self.log = t / "log"
        self.write_fakes()
        self.env = {
            "HOME": str(self.home), "XDG_DATA_HOME": str(self.home / ".local/share"),
            "PATH": f"{self.fakes}:/usr/bin:/bin",
            "WISP_BOX_PODMAN": str(self.fakes / "podman"), "WISP_BOX_DISTROBOX": str(self.fakes / "distrobox"),
            "WISP_BOX_STATE_SCRIPT": str(self.fakes / "fake-box-state"),
            "FAKE_BOXES": str(self.boxes), "FAKE_LOG": str(self.log),
            "LANG": "C.UTF-8",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name: str, text: str):
        path = self.fakes / name
        path.write_text(textwrap.dedent(text).lstrip())
        path.chmod(0o755)

    def write_fakes(self):
        self.write("podman", """
            #!/bin/sh
            [ -n "$FAKE_PODMAN_GONE" ] && exit 127
            case "$1 $2" in
                "container exists") [ -d "$FAKE_BOXES/$3" ] ;;
                "container inspect") cat "$FAKE_BOXES/$5/id" 2>/dev/null || exit 1 ;;
                "pull "*) [ -z "$FAKE_OFFLINE" ] ;;
                "--version "*) echo podman 5 ;;
                *) exit 0 ;;
            esac
            """)
        # distrobox create/enter/rm. Inside a box, FAKE_BOX names it, and
        # distrobox-export writes what the real one would.
        self.write("distrobox", """
            #!/bin/sh
            cmd="$1"; shift
            case "$cmd" in
                create)
                    name=""
                    while [ $# -gt 0 ]; do [ "$1" = --name ] && name="$2"; shift; done
                    mkdir -p "$FAKE_BOXES/$name" && echo "id-$name-$(date +%s%N)" > "$FAKE_BOXES/$name/id"
                    : > "$FAKE_BOXES/$name/state.txt"
                    echo "create $name" >> "$FAKE_LOG" ;;
                enter)
                    [ "$1" = --name ] && name="$2" && shift 2
                    [ "$1" = -- ] && shift
                    [ -d "$FAKE_BOXES/$name" ] || exit 1
                    echo "enter $name: $*" >> "$FAKE_LOG"
                    case "$1 ${2:-}" in
                        "true ") exit 0 ;;
                        "sh "*box-state) FAKE_BOX="$name" exec "$@" ;;
                        "sh -c") case "$3" in *distrobox-export*) FAKE_BOX="$name" exec "$@" ;; esac ;;
                    esac
                    exit "${FAKE_EXIT:-0}" ;;
                rm) echo "rm $*" >> "$FAKE_LOG"
                    for a in "$@"; do case "$a" in -*) ;; *) rm -rf "$FAKE_BOXES/$a" ;; esac; done ;;
            esac
            """)
        self.write("fake-box-state", """
            #!/bin/sh
            # Lines of state.txt; B lines only for packages not in the leave-out file.
            leave="$2"
            while IFS= read -r line; do
                case "$line" in
                    "B "*)
                        [ "$leave" = - ] && continue
                        pkg=$(echo "$line" | cut -d' ' -f2)
                        grep -qxF "$pkg" "$leave" 2>/dev/null && continue
                        echo "$line" ;;
                    *) echo "$line" ;;
                esac
            done < "$FAKE_BOXES/$FAKE_BOX/state.txt"
            """)
        self.write("distrobox-export", """
            #!/bin/sh
            app=""; bin=""; path=""; label=""
            while [ $# -gt 0 ]; do
                case "$1" in
                    --app) app="$2"; shift ;; --bin) bin="$2"; shift ;;
                    --export-path) path="$2"; shift ;; --export-label) label="$2"; shift ;;
                esac; shift
            done
            if [ -n "$app" ]; then
                mkdir -p "$XDG_DATA_HOME/applications"
                printf '[Desktop Entry]\\nName=%s %s\\nExec=distrobox-enter -n %s -- x\\n' \\
                    "$(basename "$app" .desktop)" "$label" "$FAKE_BOX" \\
                    > "$XDG_DATA_HOME/applications/$FAKE_BOX-$(basename "$app")"
            else
                mkdir -p "$path"
                printf '#!/bin/sh\\n# distrobox_binary\\n# name: %s\\nexec %s "$@"\\n' "$FAKE_BOX" "$bin" \\
                    > "$path/$(basename "$bin")"
                chmod +x "$path/$(basename "$bin")"
            fi
            """)

    def set_box(self, name: str, lines: list[str]):
        (self.boxes / name).mkdir(exist_ok=True)
        (self.boxes / name / "state.txt").write_text("".join(f"{l}\n" for l in lines))

    def wisp_box(self, *args, **env):
        e = dict(self.env, **env)
        return subprocess.run([sys.executable, str(BIN), *args], env=e, capture_output=True, text=True)

    def state(self, name: str) -> dict:
        return json.loads((self.home / f".local/share/wisp/boxes/{name}/state.json").read_text())

    def apps(self) -> list[str]:
        d = self.home / ".local/share/applications"
        return sorted(p.name for p in d.iterdir() if p.suffix == ".desktop") if d.is_dir() else []

    def bins(self) -> list[str]:
        d = self.home / ".local/share/wisp/boxes/bin"
        return sorted(p.name for p in d.iterdir()) if d.is_dir() else []

    def logged(self) -> str:
        return self.log.read_text() if self.log.exists() else ""


class FirstUse(Sandbox):
    def test_first_apt_makes_the_box_and_runs_the_command(self):
        r = self.wisp_box("apt", "install", "-y", "vlc")
        self.assertEqual(r.returncode, 0, r.stderr)
        log = self.logged()
        self.assertIn("create ubuntu", log)
        self.assertIn("enter ubuntu: true", log)
        self.assertIn("sh apt install -y vlc", log)
        self.assertIn("Step 1 of 3", r.stderr)
        self.assertIn("Ubuntu 26.04 LTS is ready", r.stderr)
        self.assertIn("baseline", self.state("ubuntu"))

    def test_offline_first_use_says_so_and_leaves_no_box(self):
        r = self.wisp_box("pacman", "-S", "btop", FAKE_OFFLINE="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Check that you're online", r.stderr)
        self.assertFalse((self.boxes / "arch").exists())
        self.assertNotIn("create arch", self.logged())

    def test_what_the_box_had_at_first_stays_out_of_the_app_grid(self):
        # The image's own launcher (say debian-xterm) and packages are the baseline.
        self.wisp_box("apt", "update")
        self.set_box("ubuntu", ["P base-files", "A /usr/share/applications/debian-xterm.desktop"])
        r = self.wisp_box("sync", "ubuntu")
        self.assertEqual(r.returncode, 0, r.stderr)
        # The box was empty when made: debian-xterm arrived later, so it shows.
        self.assertEqual(self.apps(), ["ubuntu-debian-xterm.desktop"])

    def test_existing_box_is_adopted_without_making_a_new_one(self):
        self.set_box("ubuntu", ["P base-files", "A /usr/share/applications/old.desktop"])
        (self.boxes / "ubuntu/id").write_text("old-id\n")
        r = self.wisp_box("apt", "show", "vlc")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("create ubuntu", self.logged())
        self.assertEqual(self.state("ubuntu")["baseline"]["apps"], ["/usr/share/applications/old.desktop"])
        self.assertEqual(self.apps(), [])


class Exports(Sandbox):
    def setUp(self):
        super().setUp()
        self.set_box("ubuntu", ["P base-files"])
        (self.boxes / "ubuntu/id").write_text("id-1\n")
        self.assertEqual(self.wisp_box("apt", "update").returncode, 0)

    def test_install_puts_app_and_new_commands_in_place_and_remove_takes_them_away(self):
        self.set_box("ubuntu", ["P base-files", "P vlc", "B vlc /usr/bin/vlc", "B vlc /usr/bin/cvlc",
                                "B vlc /usr/bin/python3", "A /usr/share/applications/vlc.desktop"])
        r = self.wisp_box("apt", "install", "-y", "vlc")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.apps(), ["ubuntu-vlc.desktop"])
        self.assertIn("(Ubuntu)", (self.home / ".local/share/applications/ubuntu-vlc.desktop").read_text())
        # python3 is Wisp's own command: never hidden or doubled
        self.assertEqual(self.bins(), ["cvlc", "vlc"])
        self.assertIn("In the app grid now: vlc (Ubuntu)", r.stderr)
        self.set_box("ubuntu", ["P base-files"])
        r = self.wisp_box("apt", "remove", "-y", "vlc")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.apps(), [])
        self.assertEqual(self.bins(), [])
        self.assertEqual(self.state("ubuntu")["apps"], {})

    def test_a_failing_command_keeps_its_exit_code_and_still_syncs(self):
        self.set_box("ubuntu", ["P base-files", "P gimp", "A /usr/share/applications/gimp.desktop"])
        r = self.wisp_box("apt", "install", "gimp", FAKE_EXIT="100")
        self.assertEqual(r.returncode, 100)
        self.assertEqual(self.apps(), ["ubuntu-gimp.desktop"])

    def test_looking_does_not_sync(self):
        before = self.logged().count("box-state")
        self.wisp_box("apt", "search", "vlc")
        self.assertEqual(self.logged().count("box-state"), before)

    def test_a_command_another_box_owns_is_left_alone(self):
        bindir = self.home / ".local/share/wisp/boxes/bin"
        bindir.mkdir(parents=True, exist_ok=True)
        (bindir / "btop").write_text("#!/bin/sh\n# distrobox_binary\n# name: arch\n")
        self.set_box("ubuntu", ["P base-files", "P btop", "B btop /usr/bin/btop"])
        self.wisp_box("apt", "install", "btop")
        self.assertIn("name: arch", (bindir / "btop").read_text())
        self.assertNotIn("btop", self.state("ubuntu")["bins"])

    def test_a_remade_box_starts_over(self):
        self.set_box("ubuntu", ["P base-files", "P vlc", "A /usr/share/applications/vlc.desktop"])
        self.wisp_box("apt", "install", "vlc")
        self.assertEqual(self.apps(), ["ubuntu-vlc.desktop"])
        # Deleted and made again in BoxBuddy, with vlc already inside
        (self.boxes / "ubuntu/id").write_text("id-2\n")
        r = self.wisp_box("sync")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.apps(), [])
        self.assertEqual(self.state("ubuntu")["id"], "id-2")

    def test_tidy_takes_away_what_a_deleted_box_left(self):
        self.set_box("ubuntu", ["P base-files", "P vlc", "B vlc /usr/bin/vlc", "A /usr/share/applications/vlc.desktop"])
        self.wisp_box("apt", "install", "vlc")
        self.assertEqual(self.bins(), ["vlc"])
        # podman can't answer: nothing is touched
        self.assertEqual(self.wisp_box("tidy", FAKE_PODMAN_GONE="1").returncode, 0)
        self.assertEqual(self.bins(), ["vlc"])
        shutil.rmtree(self.boxes / "ubuntu")
        self.assertEqual(self.wisp_box("tidy").returncode, 0)
        self.assertEqual(self.apps(), [])
        self.assertEqual(self.bins(), [])
        self.assertFalse((self.home / ".local/share/wisp/boxes/ubuntu/state.json").exists())

    def test_status(self):
        self.set_box("ubuntu", ["P base-files", "P vlc", "B vlc /usr/bin/vlc", "A /usr/share/applications/vlc.desktop"])
        self.wisp_box("apt", "install", "vlc")
        out = self.wisp_box("status").stdout
        self.assertIn("apps in the app grid: vlc", out)
        self.assertIn("Arch: not made yet", out)


class InBoxScript(unittest.TestCase):
    """box-state.sh against a fake apt-mark, dpkg and launchers folder."""

    def test_lists_packages_new_commands_and_visible_apps(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            fakes = t / "bin"
            fakes.mkdir()
            (fakes / "apt-mark").write_text("#!/bin/sh\nprintf 'vlc\\nbase-files\\n'\n")
            (fakes / "dpkg").write_text(f"#!/bin/sh\n[ \"$2\" = vlc ] && printf '/usr/bin\\n{t}/usr/bin/vlc\\n'\n")
            for f in fakes.iterdir():
                f.chmod(0o755)
            (t / "usr/bin").mkdir(parents=True)
            (t / "usr/bin/vlc").write_text("")
            (t / "usr/bin/vlc").chmod(0o755)
            leave = t / "leave"
            leave.write_text("base-files\n")
            script = STATE_SH.read_text().replace("/usr/share/applications", str(t / "apps"))
            # the B rule matches /usr/bin/... paths; map the temp tree onto it
            script = script.replace("/usr/bin/?* | /bin/?*", f"{t}/usr/bin/?* | /usr/bin/?* | /bin/?*")
            (t / "apps").mkdir()
            (t / "apps/vlc.desktop").write_text("[Desktop Entry]\nType=Application\nExec=vlc\n")
            (t / "apps/hidden.desktop").write_text("[Desktop Entry]\nType=Application\nExec=x\nNoDisplay=true\n")
            (t / "s.sh").write_text(script)
            env = dict(os.environ, PATH=f"{fakes}:/usr/bin:/bin")
            out = subprocess.run(["sh", str(t / "s.sh"), "ubuntu", str(leave)], env=env,
                                 capture_output=True, text=True).stdout.splitlines()
            self.assertIn("P vlc", out)
            self.assertIn("P base-files", out)
            self.assertIn(f"B vlc {t}/usr/bin/vlc", out)
            self.assertIn(f"A {t}/apps/vlc.desktop", out)
            self.assertFalse(any("hidden" in l for l in out))
            # With - in place of the file: no commands at all
            out = subprocess.run(["sh", str(t / "s.sh"), "ubuntu", "-"], env=env,
                                 capture_output=True, text=True).stdout
            self.assertNotIn("B ", out)
            self.assertEqual(subprocess.run(["sh", "-n", str(STATE_SH)]).returncode, 0)


class Terminal(unittest.TestCase):
    """The names in interactive bash, and none in scripts."""

    def run_bash(self, script: str, interactive: bool) -> str:
        with tempfile.TemporaryDirectory() as t:
            fake = Path(t) / "wisp-box"
            fake.write_text('#!/bin/sh\necho "WB: $*"\n')
            fake.chmod(0o755)
            profile = Path(t) / "p.sh"
            text = PROFILE.read_text().replace("/usr/libexec/wisp/wisp-box", str(fake))
            # This test machine may have a real apt; pretend it doesn't.
            text = text.replace('[ ! -e "/usr/bin/${__wisp_tool}" ] && [ ! -e "/usr/sbin/${__wisp_tool}" ]', "true")
            text = text.replace('[ ! -e "/usr/bin/$1" ] && [ ! -e "/usr/sbin/$1" ]', "true")
            profile.write_text(text)
            cmd = ["bash", "--norc", "--noprofile"] + (["-i"] if interactive else []) + \
                  ["-c", f"source {profile}; {script}"]
            return subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, HOME=t)).stdout

    def test_interactive_shell_sends_apt_and_sudo_apt_to_the_box(self):
        out = self.run_bash("apt install 'a b'; sudo pacman -Syu; sudo yay; echo $PATH", True)
        self.assertIn("WB: apt install a b", out)
        self.assertIn("WB: pacman -Syu", out)
        self.assertIn("WB: yay", out)
        self.assertIn(".local/share/wisp/boxes/bin", out.splitlines()[-1].split(":")[-1])

    def test_scripts_do_not_see_the_names(self):
        out = self.run_bash("type pacman >/dev/null 2>&1 && echo has-pacman; type sudo", False)
        self.assertNotIn("has-pacman", out)
        self.assertNotIn("function", out)


class Autonomy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("wisp_policy_box", POLICY)
        cls.policy = importlib.util.module_from_spec(spec)
        sys.modules["wisp_policy_box"] = cls.policy
        spec.loader.exec_module(cls.policy)

    def key(self, command, level):
        p = self.policy
        v = p.decide("terminal", {"command": command, "workdir": "~"},
                     p.Settings(level=level, free_folders=("~/Projects",)))
        return v.rule_key if v else None

    def test_installing_asks_like_any_install_and_looking_is_free(self):
        wb = "/usr/libexec/wisp/wisp-box"
        for level in ("careful", "balanced"):
            self.assertEqual(self.key(f"{wb} apt install -y vlc", level), "wisp-ask:install:box-apt-install")
            self.assertEqual(self.key(f"{wb} sudo apt remove vlc", level), "wisp-ask:install:box-apt-remove")
            self.assertEqual(self.key(f"{wb} pacman -Syu --noconfirm", level), "wisp-ask:install:box-pacman-sync")
            self.assertEqual(self.key(f"{wb} yay -S --noconfirm spotify", level), "wisp-ask:install:box-yay-sync")
            self.assertEqual(self.key(f"{wb} dpkg -i ~/Downloads/x.deb", level), "wisp-ask:install:box-dpkg")
            self.assertEqual(self.key("apt install vlc", level), "wisp-ask:install:box-apt-install")
        self.assertIsNone(self.key(f"{wb} apt install -y vlc", "free"))
        for cmd in ("apt search vlc", "apt-cache policy vlc", "pacman -Ss btop", "pacman -Qi btop", "dpkg -L vlc",
                    "status", "sync", "tidy", "yay -Ss x"):
            for level in ("careful", "balanced", "free"):
                self.assertIsNone(self.key(f"{wb} {cmd}", level), (cmd, level))

    def test_the_rest_of_the_line_is_still_checked(self):
        wb = "/usr/libexec/wisp/wisp-box"
        self.assertEqual(self.key(f"{wb} apt install x && rm -rf ~/Documents", "free"), "wisp-always:delete")
        self.assertEqual(self.key("sudo apt install x", "free").split(":")[:2], ["wisp-always", "admin"])


if __name__ == "__main__":
    unittest.main()
