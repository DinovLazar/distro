"""Reading and writing a recent-work file (Current.md), with no Hermes code.

Wisp keeps two kinds (D-6.03-1, D-6.03-3):
- ``~/Will/Current.md``: everything you and Will did lately, the last
  ``KEEP_DAYS`` days; older days move to ``~/Will/History/<year>-<month>.md``.
- ``<project folder>/.will/Current.md``: one project's own log, kept longer;
  older days move to ``.will/History.md``.

The file is plain Markdown you can read and change. Days are headings,
newest first, and each piece of work is one line under its day::

    ## Wednesday 9 December 2026

    - 14:10 · Cat website (~/Projects/Cat website): added a Contact tab; done. <!-- chat:20261209_141002_ab12cd -->

The comment at the end ties a line to the chat it came from, so the line is
rewritten (and moves to the top) as that chat goes on, instead of a new line
for every reply. Lines without one (yours) are kept where they are. Text
before the first day heading is the file's own header and is kept as it is.
"""

from __future__ import annotations

import fcntl
import os
import re
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

KEEP_DAYS = 14
PROJECT_KEEP_DAYS = 60
# The longest line Wisp writes, so the file stays short enough for every chat.
LINE_LIMIT = 280

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

DAY_RE = re.compile(r"^##\s+(?:[A-Za-z]+\s+)?(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s*$")
CHAT_RE = re.compile(r"\s*<!--\s*chat:([A-Za-z0-9_.:\-]{1,128})\s*-->\s*$")
CHAT_ID_RE = re.compile(r"^[A-Za-z0-9_.:\-]{1,128}$")

GLOBAL_HEADER = """\
# What you and Will did lately

<!--
Will's recent memory. Wisp adds a line here after each chat where Will did
something, saying what was done, where, and whether it is finished, and
every new chat starts by reading this file. So "what did we do this week?"
or "add a tab to my website" work without explaining again.

You can change or delete any line; a line you write yourself stays. Days
older than two weeks move to the History folder. While memory is off (Wisp
app > Memory), nothing is added and Will doesn't read this file.
-->
"""

PROJECT_HEADER = """\
# What was done in this project

<!--
This project's own recent work, for Will. Wisp adds a line after each chat
in the project; Will reads this file when he works on the project again.
You can change or delete any line. Older days move to History.md here.
-->
"""


def day_heading(d: date) -> str:
    return f"## {DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}"


def parse_day(line: str) -> date | None:
    m = DAY_RE.match(line.strip())
    if not m:
        return None
    try:
        month = [x.lower() for x in MONTHS].index(m.group(2).lower()) + 1
        return date(int(m.group(3)), month, int(m.group(1)))
    except ValueError:
        return None


def chat_of(line: str) -> str | None:
    m = CHAT_RE.search(line)
    return m.group(1) if m else None


def clean(text: str, limit: int = LINE_LIMIT) -> str:
    """One line of plain text: no line breaks, no comment marks or tags (a
    line can't hide a chat mark or instructions in a comment)."""
    text = " ".join(str(text or "").split())
    text = text.replace("<", "‹").replace(">", "›")
    text = text.lstrip("#").strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


class Doc:
    """A Current.md split into its header and its days (newest first)."""

    def __init__(self, header: str, days: list[tuple[date, list[str]]]):
        self.header = header
        self.days = days

    @classmethod
    def parse(cls, text: str) -> "Doc":
        header: list[str] = []
        # One section per day (a day written twice is merged), newest first.
        days: dict[date, list[str]] = {}
        current: list[str] | None = None
        for line in text.splitlines():
            d = parse_day(line) if line.startswith("##") else None
            if d is not None:
                current = days.setdefault(d, [])
            elif current is not None:
                current.append(line)
            else:
                header.append(line)
        out = [(d, _tidy(days[d])) for d in sorted(days, reverse=True)]
        return cls("\n".join(header).rstrip() + "\n" if header else "", out)

    def render(self) -> str:
        parts = [self.header.rstrip()] if self.header.strip() else []
        for d, lines in self.days:
            if not any(line.strip() for line in lines):
                continue
            parts.append(day_heading(d) + "\n\n" + "\n".join(lines).strip())
        return "\n\n".join(parts).rstrip() + "\n"

    def entries(self) -> list[tuple[date, str]]:
        """Every line that is a piece of work, newest first."""
        return [(d, line) for d, lines in self.days for line in lines if line.lstrip().startswith("- ")]

    def line_for(self, chat: str) -> str | None:
        for _d, line in self.entries():
            if chat_of(line) == chat:
                return line
        return None

    def put(self, chat: str, text: str, when: datetime) -> None:
        """This chat's line, at the top of the day it was last worked on."""
        for i, (d, lines) in enumerate(self.days):
            self.days[i] = (d, [line for line in lines if chat_of(line) != chat])
        line = f"- {when.strftime('%H:%M')} · {clean(text)}"
        if CHAT_ID_RE.match(chat or ""):
            line += f" <!-- chat:{chat} -->"
        today = when.date()
        for d, lines in self.days:
            if d == today:
                lines.insert(_first_entry(lines), line)
                break
        else:
            self.days.append((today, [line]))
            self.days.sort(key=lambda x: x[0], reverse=True)

    def split_old(self, keep_days: int, today: date) -> list[tuple[date, list[str]]]:
        """Take out the days older than keep_days; returns them, oldest first."""
        cutoff = today - timedelta(days=keep_days)
        old = [(d, lines) for d, lines in self.days if d < cutoff]
        self.days = [(d, lines) for d, lines in self.days if d >= cutoff]
        return sorted(old, key=lambda x: x[0])


def _first_entry(lines: list[str]) -> int:
    for i, line in enumerate(lines):
        if line.lstrip().startswith("- "):
            return i
    return 0


def _tidy(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


# ---------------------------------------------------------------------------
# Files


@contextmanager
def locked(path: Path):
    """One writer at a time: Wisp's lock beside the file, hidden in Files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path.with_name(f".{path.name}.lock"), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def write(path: Path, text: str) -> None:
    if path.is_symlink():
        raise OSError(f"{path} is a link; Wisp only writes a real file there")
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def append_history(path: Path, days: list[tuple[date, list[str]]], title: str) -> None:
    """Add days to a history file, newest on top like Current.md."""
    if not days:
        return
    doc = Doc.parse(read(path) or f"# {title}\n")
    have = {d: lines for d, lines in doc.days}
    for d, lines in days:
        if d in have:
            have[d].extend(line for line in lines if line not in have[d])
        else:
            doc.days.append((d, list(lines)))
    doc.days.sort(key=lambda x: x[0], reverse=True)
    write(path, doc.render())


def history_month(folder: Path, d: date) -> Path:
    return folder / f"{d.year}-{d.month:02d}.md"


def put_global(path: Path, history: Path, chat: str, text: str, when: datetime,
               keep_days: int = KEEP_DAYS) -> None:
    """Set a chat's line in ~/Will/Current.md and move old days to History/."""
    with locked(path):
        doc = Doc.parse(read(path) or GLOBAL_HEADER)
        doc.put(chat, text, when)
        old = doc.split_old(keep_days, when.date())
        if old:
            history.mkdir(parents=True, exist_ok=True)
            by_month: dict[Path, list] = {}
            for d, lines in old:
                by_month.setdefault(history_month(history, d), []).append((d, lines))
            for file, days in by_month.items():
                append_history(file, days, f"What you and Will did, {MONTHS[days[0][0].month - 1]} {days[0][0].year}")
        write(path, doc.render())


def put_project(path: Path, chat: str, text: str, when: datetime,
                keep_days: int = PROJECT_KEEP_DAYS) -> None:
    """Set a chat's line in a project's .will/Current.md."""
    with locked(path):
        doc = Doc.parse(read(path) or PROJECT_HEADER)
        doc.put(chat, text, when)
        old = doc.split_old(keep_days, when.date())
        if old:
            append_history(path.with_name("History.md"), old, "Earlier work in this project")
        write(path, doc.render())


def roll(path: Path, history: Path, today: date, keep_days: int = KEEP_DAYS) -> bool:
    """Move old days out without adding a line (when nothing was said for a while)."""
    if not path.is_file():
        return False
    with locked(path):
        doc = Doc.parse(read(path))
        old = doc.split_old(keep_days, today)
        if not old:
            return False
        history.mkdir(parents=True, exist_ok=True)
        for d, lines in old:
            append_history(history_month(history, d), [(d, lines)],
                           f"What you and Will did, {MONTHS[d.month - 1]} {d.year}")
        write(path, doc.render())
    return True


def chat_ref(line: str) -> str:
    """A line as Will reads it: its chat mark, if any, as a plain
    ``[chat: <id>]`` at the end, so he can open that chat to see the details
    (session_search, Phase 6.04, D-6.04-1)."""
    chat = chat_of(line)
    line = CHAT_RE.sub("", line).rstrip()
    return f"{line} [chat: {chat}]" if chat else line


def for_prompt(text: str, limit: int, chats: bool = False) -> str:
    """The days and lines without the header, newest first, cut at whole
    lines to fit limit. Chat marks go, or with ``chats`` become ``[chat: id]``."""
    doc = Doc.parse(text)
    out: list[str] = []
    size = 0
    for d, lines in doc.days:
        block = [day_heading(d).replace("## ", "", 1) + ":"]
        block += [chat_ref(line) if chats else CHAT_RE.sub("", line).rstrip() for line in lines
                  if line.strip() and not line.lstrip().startswith("<!--")]
        for line in block:
            if size + len(line) + 1 > limit:
                out.append("[… older lines cut; see the file]")
                return "\n".join(out).strip()
            out.append(line)
            size += len(line) + 1
    return "\n".join(out).strip()


def latest(text: str) -> tuple[date, str] | None:
    """The newest line of work, without its chat mark."""
    for d, line in Doc.parse(text).entries():
        return d, CHAT_RE.sub("", line).strip()[2:].strip()
    return None
