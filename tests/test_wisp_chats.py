"""Tests for Will reading every old chat (Phase 6.04, D-6.04-1, D-6.04-2):
the wisp-chats Hermes plugin's wisp_chats tool, with a stand-in for
Hermes's chat store (the image build's contract check runs it against the
real one, build_files/hermes-contract.py (k)).
"""

import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-chats"
sys.path.insert(0, str(ROOT / "system_files/usr/share/wisp/hermes-plugins/wisp-autonomy"))
import policy  # noqa: E402


# A stand-in for persistence.conversation.sessions, as Hermes v0.23.6 has it.
class SessionOrder(Enum):
    STARTED_AT = "started_at"
    LAST_ACTIVE = "last_active"


@dataclass(frozen=True)
class SessionQuery:
    order: SessionOrder = SessionOrder.STARTED_AT
    exclude_sources: tuple = ()
    include_archived: bool = False


@dataclass(frozen=True)
class SessionWindow:
    limit: Optional[int]
    offset: int = 0


@dataclass
class Record:
    session_id: str
    source: str
    title: Optional[str]
    started_at: float
    message_count: int = 2
    ended_at: Optional[float] = None


@dataclass
class Entry:
    session: Record
    preview: str
    last_active: Optional[float]
    lineage_root_id: Optional[str] = None
    lineage_ids: tuple = ()


class Sessions:
    def __init__(self, entries):
        self.entries = entries
        self.calls = []

    def list_sessions(self, query, window, *, compact_rows=False):
        self.calls.append((query, window))
        rows = [e for e in self.entries if e.session.source not in query.exclude_sources]
        rows.sort(key=lambda e: e.last_active or 0, reverse=True)
        end = None if window.limit is None else window.offset + window.limit
        return tuple(rows[window.offset:end])


class Store:
    def __init__(self, entries):
        self.sessions = Sessions(entries)


def load_plugin():
    fake = types.ModuleType("persistence.conversation.sessions")
    fake.SessionOrder, fake.SessionQuery, fake.SessionWindow = SessionOrder, SessionQuery, SessionWindow
    for name in ("persistence", "persistence.conversation"):
        sys.modules.setdefault(name, types.ModuleType(name))
    sys.modules["persistence.conversation.sessions"] = fake
    spec = importlib.util.spec_from_file_location("wisp_chats_under_test", PLUGIN / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


plugin = load_plugin()
DAY = 86_400
NOW = datetime(2026, 12, 9, 12, 0).timestamp()


def chat(i, source="api_server", days_ago=0, title=None, preview=None, **kw):
    t = NOW - days_ago * DAY - i
    return Entry(Record(f"c{i:03d}", source, title if title is not None else f"Chat {i}", t - 60),
                 preview if preview is not None else f"First message {i}", t, **kw)


class Tool(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name)
        (self.config / "wisp").mkdir()
        self.env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.config)})
        self.env.start()
        self.entries = [chat(i) for i in range(260)]
        self.entries += [chat(300, "telegram", 3), chat(301, "cron", 40), chat(302, "cli", 70),
                         chat(303, "subagent"), chat(304, "kanban")]
        self.store = Store(self.entries)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def call(self, args=None, session_id=""):
        @contextmanager
        def opened():
            yield self.store
        with mock.patch.object(plugin, "_open_store", opened):
            return json.loads(plugin.wisp_chats(args or {}, session_id=session_id))

    def projects(self, *items):
        (self.config / "wisp/projects.json").write_text(json.dumps({"version": 1, "projects": list(items)}))

    def test_every_chat_a_page_at_a_time(self):
        first = self.call()
        self.assertTrue(first["ok"])
        self.assertEqual(first["total"], 263, "sub-agents and kanban workers stay out, as in session_search")
        self.assertEqual(first["showing"], "1-20")
        self.assertEqual(first["chats"][0]["session_id"], "c000")
        self.assertEqual(first["next_offset"], 20)
        # Past Hermes's own ten, and past one page of the store.
        last = self.call({"offset": 260, "limit": 50})
        self.assertEqual([c["session_id"] for c in last["chats"]], ["c300", "c301", "c302"])
        self.assertIsNone(last["next_offset"])
        self.assertGreater(len(self.store.sessions.calls), 1, "read in pages")
        query = self.store.sessions.calls[0][0]
        self.assertEqual(query.order, SessionOrder.LAST_ACTIVE)
        self.assertTrue(query.include_archived)
        self.assertIn("how_to_read", first)
        self.assertIn("session_search", first["how_to_read"])

    def test_what_each_chat_says(self):
        c = self.call({"limit": 1})["chats"][0]
        self.assertEqual(c["link"], "@session:c000", "Hermes's own link when it can't be asked")
        self.assertEqual(c["title"], "Chat 0")
        self.assertEqual(c["from"], "Wisp")
        self.assertEqual(c["messages"], 2)
        self.assertEqual(c["first_message"], "First message 0")
        self.assertTrue(c["started"].startswith("Wed 9 Dec 2026"))
        self.entries.append(chat(400, preview="[Attached file: /home/x/a.txt]\nWhat is in this " + "long " * 60,
                                 title=""))
        c = self.call({"words": "what is in"})["chats"][0]
        self.assertNotIn("Attached", c["first_message"])
        self.assertLessEqual(len(c["first_message"]), plugin.PREVIEW)
        self.assertTrue(c["title"].startswith("What is in this"), "no title yet: the first words")

    def test_where_from_and_when(self):
        self.assertEqual([c["session_id"] for c in self.call({"source": "phone"})["chats"]], ["c300"])
        self.assertEqual([c["from"] for c in self.call({"source": "phone"})["chats"]], ["Telegram"])
        self.assertEqual([c["session_id"] for c in self.call({"source": "scheduled"})["chats"]], ["c301"])
        self.assertEqual([c["session_id"] for c in self.call({"source": "terminal"})["chats"]], ["c302"])
        self.assertFalse(self.call({"source": "fax"})["ok"])
        with mock.patch.object(plugin, "datetime", wraps=datetime) as dt:
            dt.now.return_value = datetime(2026, 12, 9, 12, 30)
            month = self.call({"after": "60d", "before": "30d"})
        self.assertEqual([c["session_id"] for c in month["chats"]], ["c301"])
        old = self.call({"before": "2026-10-15"})
        self.assertEqual([c["session_id"] for c in old["chats"]], ["c302"])
        self.assertFalse(self.call({"after": "last tuesday-ish"})["ok"])

    def test_oldest_first(self):
        out = self.call({"sort": "oldest", "limit": 2})
        self.assertEqual([c["session_id"] for c in out["chats"]], ["c302", "c301"])

    def test_projects(self):
        self.projects({"id": "p1", "name": "Cat website", "folder": "/home/u/Projects/Cat website",
                       "chats": ["c005", "c100"]}, {"id": "p2", "name": "Garden", "folder": "/x", "chats": []})
        this = self.call({"project": "this"}, session_id="c100")
        self.assertEqual([c["session_id"] for c in this["chats"]], ["c005", "c100"])
        self.assertTrue(this["chats"][1]["this_chat"])
        self.assertEqual(this["project"]["name"], "Cat website")
        self.assertEqual([c["session_id"] for c in self.call({"project": "cat website"})["chats"]], ["c005", "c100"])
        self.assertEqual(self.call({"limit": 6})["chats"][5]["project"], "Cat website", "every chat names its project")
        self.assertEqual(self.call({"project": "Garden"})["total"], 0)
        nowhere = self.call({"project": "this"}, session_id="c001")
        self.assertFalse(nowhere["ok"])
        self.assertIn("Cat website", nowhere["error"])
        self.assertFalse(self.call({"project": "Moon base"})["ok"])

    def test_a_compressed_chat_counts_once_and_keeps_its_project(self):
        self.projects({"id": "p1", "name": "Site", "folder": "/x", "chats": ["root-1"]})
        self.entries.append(chat(500, lineage_root_id="root-1", lineage_ids=("root-1", "c500")))
        out = self.call({"project": "Site"})
        self.assertEqual([c["session_id"] for c in out["chats"]], ["c500"])

    def test_a_busy_store_says_so(self):
        @contextmanager
        def broken():
            raise RuntimeError("locked")
            yield
        with mock.patch.object(plugin, "_open_store", broken):
            out = json.loads(plugin.wisp_chats({}))
        self.assertFalse(out["ok"])
        self.assertIn("session_search", out["error"])

    def test_reading_the_list_never_asks(self):
        for level in ("careful", "balanced", "free"):
            s = policy.Settings(level=level, free_folders=("~/Projects",))
            self.assertIsNone(policy.decide("wisp_chats", {"project": "this"}, s))
            self.assertIsNone(policy.decide("session_search", {"session_id": "c1"}, s))


class Manifest(unittest.TestCase):
    def test_the_tool_is_declared(self):
        text = (PLUGIN / "plugin.yaml").read_text()
        self.assertIn("name: wisp-chats", text)
        self.assertIn("- wisp_chats", text)
        self.assertEqual(plugin.SCHEMA["name"], "wisp_chats")


if __name__ == "__main__":
    unittest.main()
