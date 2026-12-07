"""Tests for skill recording (Phase 4.07): the wisp-recording helper.

Run: python3 -m unittest discover -s tests

Uses a made-up recording in a temporary folder and a stand-in for Hermes's
speech-to-text, so no model is downloaded and nothing leaves the computer.
"""

import importlib.machinery
import importlib.util
import json
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "system_files/usr/libexec/wisp/wisp-recording"


def load_helper():
    loader = importlib.machinery.SourceFileLoader("wisp_recording", str(HELPER))
    spec = importlib.util.spec_from_loader("wisp_recording", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


rec_mod = load_helper()

try:
    import PIL  # noqa: F401
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False


def write_wav(path: Path, seconds: float, loud_from: float = 0.0, loud_to: float = math.inf, rate=16000):
    """A WAV that is a 440 Hz tone between loud_from and loud_to, silent elsewhere."""
    frames = bytearray()
    for i in range(int(seconds * rate)):
        t = i / rate
        v = int(8000 * math.sin(2 * math.pi * 440 * t)) if loud_from <= t < loud_to else 0
        frames += struct.pack("<h", v)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))


class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "rec-1"
        (self.dir / "shots").mkdir(parents=True)
        self.rec = {
            "version": 1,
            "id": "rec-1",
            "screen": {"width": 1280, "height": 800, "scale": 1},
            "voice": [],
            "steps": [
                {"n": 1, "t": 2.0, "kind": "click", "x": 640, "y": 400, "app": "Files", "window": "Home",
                 "shot": "shots/0001.png"},
                {"n": 2, "t": 4.0, "kind": "type", "text": "report", "app": "Files", "window": "Home"},
                {"n": 3, "t": 6.0, "kind": "click", "x": 100, "y": 50, "app": "Files", "window": "Home",
                 "shot": "shots/0003.png"},
            ],
        }
        self.save()

    def tearDown(self):
        self.tmp.cleanup()

    def save(self):
        (self.dir / "recording.json").write_text(json.dumps(self.rec))

    def test_windows_split_the_recording_between_steps(self):
        w = rec_mod.windows(self.rec)
        self.assertEqual([k for k, _, _ in w], ["1", "2", "3", "end"])
        # Words before a click, and the second after it, belong to it.
        self.assertEqual(w[0][1:], (0.0, 3.0))
        self.assertEqual(w[1][1:], (3.0, 5.0))
        self.assertEqual(w[2][1:], (5.0, 7.0))
        self.assertEqual(w[3][1], 7.0)

    def test_transcribe_gives_each_step_its_words_and_skips_silence(self):
        # Talking from 0.5 s to 2.5 s (step 1) and 6.5 s on (step 3, then the end).
        write_wav(self.dir / "voice-1.wav", 4.0, loud_from=0.5, loud_to=2.5)
        write_wav(self.dir / "voice-2.wav", 3.0)  # starts at 5.5 s on the recording clock
        self.rec["voice"] = [{"file": "voice-1.wav", "start": 0.0, "end": 4.0},
                             {"file": "voice-2.wav", "start": 5.5, "end": 8.5}]
        self.save()
        heard = []

        def fake(path):
            heard.append(Path(path).stem)
            return {"success": True, "transcript": f"words for {Path(path).stem}"}

        out = rec_mod.transcribe(self.dir, transcriber=fake)
        self.assertTrue(out["ok"])
        said = json.loads((self.dir / "said.json").read_text())
        self.assertTrue(said["done"])
        # Step 2's stretch (3-5 s) is silent in piece 1 and before piece 2: skipped.
        self.assertEqual(sorted(heard), ["1", "3", "end"])
        self.assertEqual(said["steps"]["1"], "words for 1")
        self.assertNotIn("2", said["steps"])
        self.assertFalse((self.dir / ".slices").exists())

    def test_transcribe_without_voice_is_done_at_once(self):
        out = rec_mod.transcribe(self.dir, transcriber=lambda p: self.fail("no sound to hear"))
        self.assertTrue(out["ok"])
        self.assertEqual(json.loads((self.dir / "said.json").read_text())["steps"], {})

    def test_missing_voice_file_is_ignored(self):
        self.rec["voice"] = [{"file": "voice-1.wav", "start": 0.0, "end": 4.0}]
        self.save()
        out = rec_mod.transcribe(self.dir, transcriber=lambda p: self.fail("nothing to hear"))
        self.assertTrue(out["ok"])

    @unittest.skipUnless(HAVE_PIL, "needs Pillow (Hermes ships it)")
    def test_thumbs_and_teach_pictures(self):
        from PIL import Image

        for n in (1, 3):
            Image.new("RGB", (2560, 1600), (240, 240, 240)).save(self.dir / f"shots/{n:04d}.png")
        out = rec_mod.thumbs(self.dir)
        self.assertEqual(out["made"], 2)
        with Image.open(self.dir / "thumbs/0001.jpg") as im:
            self.assertEqual(im.width, 480)
        # Only the steps asked for go to Will, scaled down, the click ringed.
        out = rec_mod.teach(self.dir, [1])
        self.assertEqual([i["n"] for i in out["images"]], [1])
        with Image.open(out["images"][0]["path"]) as im:
            self.assertEqual(im.size, (1280, 800))
            # The click at (640, 400) in points is (1280, 800) in pixels on
            # this 2x screenshot, then halved: the red ring runs 14 to 18 px from (640, 400).
            r, g, b = im.convert("RGB").getpixel((640 + 16, 400))
            self.assertGreater(r, 200)
            self.assertLess(g, 140)
            # ...and the middle of the ring stays as it was (JPEG is close, not exact).
            for c in im.convert("RGB").getpixel((640, 400)):
                self.assertLess(abs(c - 240), 16)
        # Teaching again replaces the old pictures.
        out = rec_mod.teach(self.dir, [3])
        self.assertEqual(sorted(p.name for p in (self.dir / "teach").iterdir()), ["step-003.jpg"])

    @unittest.skipUnless(HAVE_PIL, "needs Pillow (Hermes ships it): thumbs imports it first")
    def test_command_line_reports_a_missing_recording(self):
        import io
        import contextlib

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rec_mod.main(["wisp-recording", "thumbs", str(self.dir.parent / "gone")])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(buf.getvalue())["error"], "This recording is gone.")


if __name__ == "__main__":
    unittest.main()
