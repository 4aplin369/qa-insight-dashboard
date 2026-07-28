"""
Хранилище тех-долга и заметок в SQLite.
Это ваши данные, в TestIT их нет — поэтому держим локально и сохраняем по-настоящему.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from app.config import settings


def _ensure_dir():
    d = os.path.dirname(settings.db_path)
    if d:
        os.makedirs(d, exist_ok=True)


@contextmanager
def _conn():
    _ensure_dir()
    con = sqlite3.connect(settings.db_path)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db():
    with _conn() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS debt (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                title   TEXT NOT NULL,
                prio    TEXT NOT NULL DEFAULT 'med',
                effort  TEXT NOT NULL DEFAULT 'M',
                done    INTEGER NOT NULL DEFAULT 0,
                created TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS notes (
                id   INTEGER PRIMARY KEY CHECK (id = 1),
                text TEXT NOT NULL DEFAULT ''
            );
            INSERT OR IGNORE INTO notes (id, text) VALUES (1, '');
            """
        )
        # Миграция для баз, созданных до появления оценки сложности.
        columns = {row[1] for row in con.execute("PRAGMA table_info(debt)")}
        if "effort" not in columns:
            con.execute("ALTER TABLE debt ADD COLUMN effort TEXT NOT NULL DEFAULT 'M'")


# --- тех-долг ---
def list_debt() -> list[dict]:
    with _conn() as con:
        rows = con.execute("SELECT * FROM debt ORDER BY done ASC, id DESC").fetchall()
        return [dict(r) for r in rows]


def add_debt(title: str, prio: str = "med", effort: str = "M") -> dict:
    with _conn() as con:
        cur = con.execute(
            "INSERT INTO debt (title, prio, effort) VALUES (?, ?, ?)",
            (title, prio, effort),
        )
        row = con.execute("SELECT * FROM debt WHERE id=?", (cur.lastrowid,)).fetchone()
        return dict(row)


def update_debt(item_id: int, title=None, prio=None, effort=None, done=None) -> dict | None:
    with _conn() as con:
        cur = con.execute("SELECT * FROM debt WHERE id=?", (item_id,)).fetchone()
        if not cur:
            return None
        new_title = title if title is not None else cur["title"]
        new_prio = prio if prio is not None else cur["prio"]
        new_effort = effort if effort is not None else cur["effort"]
        new_done = int(done) if done is not None else cur["done"]
        con.execute(
            "UPDATE debt SET title=?, prio=?, effort=?, done=? WHERE id=?",
            (new_title, new_prio, new_effort, new_done, item_id),
        )
        row = con.execute("SELECT * FROM debt WHERE id=?", (item_id,)).fetchone()
        return dict(row)


def delete_debt(item_id: int) -> bool:
    with _conn() as con:
        cur = con.execute("DELETE FROM debt WHERE id=?", (item_id,))
        return cur.rowcount > 0


# --- заметки ---
def get_notes() -> str:
    with _conn() as con:
        row = con.execute("SELECT text FROM notes WHERE id=1").fetchone()
        return row["text"] if row else ""


def set_notes(text: str) -> str:
    with _conn() as con:
        con.execute("UPDATE notes SET text=? WHERE id=1", (text,))
        return text
