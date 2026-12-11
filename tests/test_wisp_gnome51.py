"""Checks that Wisp's shell extensions avoid Clutter calls GNOME 51 removed.

Fedora 45 ships GNOME Shell 51, which dropped Clutter.get_default_backend()
and Clutter.Settings.get_default(). The first made the spotlight's enable()
throw, so Super opened GNOME's overview and the Extensions app showed an
error; the second threw on every Super tap. Both now come from the stage's
Clutter context (global.stage.get_context()), and the old calls may stay
only as the fallback after it, for the GNOME 46 shell the headless tests run.

The GNOME Shell code can't run here, so these read the files.

Run: python3 -m unittest discover -s tests
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSIONS = ROOT / "system_files/usr/share/gnome-shell/extensions"
REMOVED = re.compile(r"Clutter\.(get_default_backend|Settings\.get_default)\(")
CONTEXT = "global.stage.get_context?.()"


class RemovedClutterCalls(unittest.TestCase):
    def test_only_as_fallback_after_the_stage_context(self):
        sources = sorted(EXTENSIONS.glob("*/*.js"))
        self.assertTrue(sources)
        for path in sources:
            lines = path.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines):
                code = line.split("//", 1)[0]
                if not REMOVED.search(code):
                    continue
                before = "\n".join(lines[max(0, number - 2):number + 1])
                with self.subTest(file=path.name, line=number + 1):
                    self.assertIn(CONTEXT, before,
                                  "GNOME 51 has no such call: use the stage's Clutter context")
                    self.assertIn("??", before)

    def test_spotlight_metadata_targets_gnome_51(self):
        metadata = (EXTENSIONS / "wisp-spotlight@dinovlazar.github.io/metadata.json").read_text()
        self.assertIn('"51"', metadata)


if __name__ == "__main__":
    unittest.main()
