"""Crash-resilient recording with an atomic Markdown export."""
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .settings import write_text_atomic


def clock(seconds):
    minutes, remainder = divmod(max(0, int(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{remainder:02d}"


def markdown_text(text):
    flattened = " ".join(text.split())
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", flattened)


class Archive:
    def __init__(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "sessions.db"
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, created TEXT NOT NULL, source TEXT NOT NULL,
                    export_dir TEXT NOT NULL, exported TEXT
                );
                CREATE TABLE IF NOT EXISTS lines (
                    session TEXT NOT NULL REFERENCES sessions(id),
                    number INTEGER NOT NULL, start REAL NOT NULL, end REAL NOT NULL,
                    russian TEXT NOT NULL, chinese TEXT NOT NULL,
                    PRIMARY KEY (session, number)
                );
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as database, database:
            yield database

    def start(self, source, directory):
        uid = uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?, NULL)",
                       (uid, datetime.now().astimezone().isoformat(timespec="seconds"), source, directory))
        return uid

    def save(self, uid, entry):
        with self.connect() as db:
            db.execute("""
                INSERT INTO lines VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session, number) DO UPDATE SET chinese=excluded.chinese
            """, (uid, entry.number, entry.start, entry.end, entry.russian, entry.chinese))

    def build_markdown(self, db, uid):
        created, source, directory = db.execute(
            "SELECT created, source, export_dir FROM sessions WHERE id=?", (uid,),
        ).fetchone()
        rows = db.execute("""
            SELECT start, end, russian, chinese FROM lines WHERE session=? ORDER BY number
        """, (uid,)).fetchall()
        if not rows:
            return None, ""
        destination = Path(directory) / f"纸音_{datetime.fromisoformat(created):%Y%m%d_%H%M%S}_{uid[:8]}.md"
        body = [
            "# 纸音 · 双语文稿", "", f"- 录制时间 {created.replace('T', ' ')}",
            f"- 音源 {markdown_text(source)}", "",
        ]
        for start, end, ru, zh in rows:
            body.extend((f"### {clock(start)} – {clock(end)}", "", f"> {markdown_text(ru)}",
                         "", markdown_text(zh) or "（暂无译文）", ""))
        return destination, "\n".join(body)

    def finish(self, uid):
        with self.connect() as db:
            path, body = self.build_markdown(db, uid)
            if path:
                write_text_atomic(path, body)
                db.execute("UPDATE sessions SET exported=? WHERE id=?", (str(path), uid))
            else:
                db.execute("DELETE FROM sessions WHERE id=?", (uid,))
            return path

    def recover(self):
        with self.connect() as db:
            pending = db.execute("SELECT id FROM sessions WHERE exported IS NULL").fetchall()
        for (uid,) in pending:
            try:
                self.finish(uid)
            except OSError:
                continue

    def list(self, directories):
        with self.connect() as db:
            metadata = db.execute("""
                SELECT id, created, source, exported FROM sessions
                WHERE EXISTS (SELECT 1 FROM lines WHERE session=sessions.id)
                ORDER BY created DESC
            """).fetchall()
        result = []
        known_paths = set()
        for uid, created, source, exported in metadata:
            if exported:
                known_paths.add(Path(exported).resolve())
            result.append({
                "key": "db:" + uid, "date": created[:16].replace("T", " "),
                "title": source, "location": exported or "",
            })
        for directory in directories:
            if not directory or not Path(directory).is_dir():
                continue
            for path in Path(directory).glob("*.md"):
                try:
                    resolved = path.resolve()
                    if resolved in known_paths:
                        continue
                    known_paths.add(resolved)
                    date = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                except OSError:
                    continue
                result.append({"key": "file:" + str(resolved), "date": date,
                               "title": path.stem, "location": str(resolved)})
        return sorted(result, key=lambda item: item["date"], reverse=True)

    def read(self, key):
        if key.startswith("db:"):
            with self.connect() as db:
                return self.build_markdown(db, key[3:])[1]
        with Path(key.removeprefix("file:")).open(encoding="utf-8-sig", errors="replace") as document:
            return document.read()
