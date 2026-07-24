from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path.home() / ".local" / "share" / "teleport" / "history.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS visits (
    id        INTEGER PRIMARY KEY,
    path      TEXT    NOT NULL,
    timestamp REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_visits_path ON visits(path);

CREATE TABLE IF NOT EXISTS projects (
    path         TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    parent       TEXT NOT NULL,
    pinned       INTEGER DEFAULT 0,
    last_scanned REAL    NOT NULL
);
"""


@dataclass
class ProjectRow:
    path: str
    name: str
    parent: str
    pinned: bool
    last_scanned: float


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript(_SCHEMA)
    return con


def record_visit(path: str) -> None:
    with _conn() as con:
        con.execute("INSERT INTO visits (path, timestamp) VALUES (?, ?)", (path, time.time()))


def get_visits_by_path() -> dict[str, list[float]]:
    with _conn() as con:
        rows = con.execute("SELECT path, timestamp FROM visits").fetchall()
    result: dict[str, list[float]] = {}
    for path, ts in rows:
        result.setdefault(path, []).append(ts)
    return result


def upsert_projects(projects: list[ProjectRow]) -> None:
    now = time.time()
    with _conn() as con:
        con.execute("DELETE FROM projects")
        con.executemany(
            "INSERT INTO projects (path, name, parent, pinned, last_scanned) VALUES (?,?,?,?,?)",
            [(p.path, p.name, p.parent, int(p.pinned), now) for p in projects],
        )


def get_projects() -> list[ProjectRow]:
    with _conn() as con:
        rows = con.execute(
            "SELECT path, name, parent, pinned, last_scanned FROM projects"
        ).fetchall()
    return [ProjectRow(*r[:3], bool(r[3]), r[4]) for r in rows]


def last_scan_time() -> float:
    """Return the most recent last_scanned value, or 0 if no projects cached."""
    with _conn() as con:
        row = con.execute("SELECT MAX(last_scanned) FROM projects").fetchone()
    return row[0] or 0.0


def get_all_visited_paths() -> list[str]:
    """Return every unique path ever recorded via chpwd hook or teleport jump."""
    with _conn() as con:
        rows = con.execute("SELECT DISTINCT path FROM visits").fetchall()
    return [r[0] for r in rows]


def pin(path: str) -> None:
    with _conn() as con:
        con.execute("UPDATE projects SET pinned = 1 WHERE path = ?", (path,))


def unpin(path: str) -> None:
    with _conn() as con:
        con.execute("UPDATE projects SET pinned = 0 WHERE path = ?", (path,))
