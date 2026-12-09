"""Tests for wisp-chat-undo (Try again and Edit in the Wisp app, D-3.01-8).

Run: python3 -m unittest discover -s tests

The script runs against a stand-in for Hermes's chat store (persistence_assembly)
that keeps a chat's rows in a JSON file, so no Hermes is needed.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "system_files/usr/libexec/wisp/wisp-chat-undo"

FAKE_STORE = '''
import enum, json, os
from dataclasses import dataclass

class RowVisibility(enum.Enum):
    ACTIVE = "active"
    REWOUND = "rewound"

@dataclass
class Row:
    id: int
    role: str
    content: object
    visibility: RowVisibility

FILE = os.environ["FAKE_ROWS"]

class Messages:
    def read_transcript(self, session_id):
        data = json.load(open(FILE))
        if session_id not in data:
            raise KeyError(session_id)
        return tuple(Row(r["id"], r["role"], r["content"], RowVisibility(r["vis"])) for r in data[session_id])

    def deactivate_message(self, session_id, message_id):
        data = json.load(open(FILE))
        if os.environ.get("FAKE_FAIL_AT") == str(message_id):
            raise RuntimeError("database is locked")
        for r in data[session_id]:
            if r["id"] == message_id:
                r["vis"] = "rewound"
        json.dump(data, open(FILE, "w"))
        return True

class Store:
    messages = Messages()
    def __enter__(self): return self
    def __exit__(self, *a): return False

def profile_scope():
    return "default"

def open_persistence(scope):
    return Store()
'''


def row(i, role, content, vis="active"):
    return {"id": i, "role": role, "content": content, "vis": vis}


class UndoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        (d / "persistence_assembly.py").write_text(FAKE_STORE)
        self.rows = d / "rows.json"
        self.env = {**os.environ, "PYTHONPATH": str(d), "FAKE_ROWS": str(self.rows)}

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, rows, session="s1"):
        self.rows.write_text(json.dumps({session: rows}))

    def run_undo(self, *args, **env):
        out = subprocess.run([sys.executable, str(BIN), *args], capture_output=True, text=True,
                             env={**self.env, **env}, timeout=30)
        return out.returncode, json.loads(out.stdout.strip().splitlines()[-1])

    def vis(self):
        return {r["id"]: r["vis"] for r in json.loads(self.rows.read_text())["s1"]}

    def test_takes_out_the_last_message_and_everything_after_it(self):
        self.save([
            row(1, "user", "first"), row(2, "assistant", "ok"), row(3, "session_meta", None),
            row(4, "user", "second\n\n[Attached file: /home/u/a.txt]"),
            row(5, "assistant", None), row(6, "tool", "{}"), row(7, "assistant", "done"),
        ])
        code, out = self.run_undo("s1")
        self.assertEqual(code, 0)
        self.assertEqual(out, {"ok": True, "text": "second\n\n[Attached file: /home/u/a.txt]", "undone": 1})
        self.assertEqual(self.vis(), {1: "active", 2: "active", 3: "active", 4: "rewound",
                                      5: "rewound", 6: "rewound", 7: "rewound"})

    def test_twice_goes_back_one_more_turn(self):
        self.save([row(1, "user", "first"), row(2, "assistant", "ok"),
                   row(3, "user", "second"), row(4, "assistant", "ok")])
        self.run_undo("s1")
        code, out = self.run_undo("s1")
        self.assertEqual((code, out["text"]), (0, "first"))
        self.assertTrue(all(v == "rewound" for v in self.vis().values()))

    def test_rows_already_undone_are_skipped(self):
        self.save([row(1, "user", "kept"), row(2, "assistant", "ok"),
                   row(3, "user", "gone", "rewound"), row(4, "assistant", "x", "rewound")])
        code, out = self.run_undo("s1")
        self.assertEqual((code, out["text"]), (0, "kept"))

    def test_a_message_with_pictures_gives_its_words(self):
        self.save([row(1, "user", [{"type": "text", "text": "what is this?"},
                                   {"type": "image_url", "image_url": {"url": "data:..."}}]),
                   row(2, "assistant", "a cat")])
        code, out = self.run_undo("s1")
        self.assertEqual((code, out["text"]), (0, "what is this?"))

    def test_nothing_to_undo(self):
        self.save([row(1, "session_meta", None)])
        code, out = self.run_undo("s1")
        self.assertEqual(code, 1)
        self.assertEqual(out["error"], "There is nothing to undo in this chat.")

    def test_a_missing_chat_says_so(self):
        self.save([], session="other")
        code, out = self.run_undo("s1")
        self.assertEqual(code, 1)
        self.assertIn("Couldn't undo", out["error"])

    def test_a_failure_half_way_keeps_the_message(self):
        # Newest rows go first, so the message that started the turn stays.
        self.save([row(1, "user", "q"), row(2, "assistant", None), row(3, "assistant", "a")])
        code, out = self.run_undo("s1", FAKE_FAIL_AT="2")
        self.assertEqual(code, 1)
        self.assertEqual(self.vis(), {1: "active", 2: "active", 3: "rewound"})

    def test_refuses_odd_chat_ids(self):
        for bad in ["", "../x", "a b", "x" * 201]:
            code, out = self.run_undo(bad)
            self.assertEqual(code, 1, bad)
            self.assertIn("usage", out["error"])
        code, out = self.run_undo()
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
