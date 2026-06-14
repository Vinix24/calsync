"""Mapping-state: koppelt bron-event aan doel-clone per pipe.

SQLite, lokaal in data/calsync.db. Bewust een dunne laag, zodat ik er later een
Supabase-adapter achter kan zetten voor Mission Control zonder de engine te raken.
"""
from __future__ import annotations

import sqlite3

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS mapping (
  pipe         TEXT NOT NULL,
  src_id       TEXT NOT NULL,
  dst_id       TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  src_start    TEXT NOT NULL,
  updated_at   TEXT NOT NULL,
  PRIMARY KEY (pipe, src_id)
);
"""


class State:
    def __init__(self, path=None):
        self.path = str(path or config.STATE_DB)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def get(self, pipe, src_id):
        cur = self._conn.execute(
            "SELECT * FROM mapping WHERE pipe=? AND src_id=?", (pipe, src_id)
        )
        return cur.fetchone()

    def put(self, pipe, src_id, dst_id, content_hash, src_start, now):
        self._conn.execute(
            "INSERT OR REPLACE INTO mapping"
            "(pipe, src_id, dst_id, content_hash, src_start, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (pipe, src_id, dst_id, content_hash, src_start, now),
        )
        self._conn.commit()

    def update_hash(self, pipe, src_id, content_hash, src_start, now):
        self._conn.execute(
            "UPDATE mapping SET content_hash=?, src_start=?, updated_at=? "
            "WHERE pipe=? AND src_id=?",
            (content_hash, src_start, now, pipe, src_id),
        )
        self._conn.commit()

    def remove(self, pipe, src_id):
        self._conn.execute(
            "DELETE FROM mapping WHERE pipe=? AND src_id=?", (pipe, src_id)
        )
        self._conn.commit()

    def active_in_window(self, pipe, win_start_iso, win_end_iso):
        cur = self._conn.execute(
            "SELECT * FROM mapping WHERE pipe=? AND src_start>=? AND src_start<=?",
            (pipe, win_start_iso, win_end_iso),
        )
        return cur.fetchall()

    def close(self):
        self._conn.close()
