"""SQLite log of every research request. History is read per visitor."""
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "requests.db"


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            visitor TEXT NOT NULL,
            created_at TEXT NOT NULL,
            topic TEXT NOT NULL,
            status TEXT NOT NULL,
            duration_sec REAL,
            report TEXT,
            error TEXT
        )"""
    )
    return conn


def _hash(visitor_id):
    """Store a hash, so the database never holds a usable visitor ID."""
    return hashlib.sha256(visitor_id.encode()).hexdigest()


def start_request(visitor_id, topic):
    """Log a request as soon as it arrives and return its row id."""
    conn = _connect()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO requests (visitor, created_at, topic, status) VALUES (?, ?, ?, ?)",
                (_hash(visitor_id), datetime.now(timezone.utc).isoformat(), topic, "running"),
            ).lastrowid
    finally:
        conn.close()


def finish_request(request_id, status, duration_sec, report=None, error=None):
    """Record how the request ended."""
    conn = _connect()
    try:
        with conn:
            conn.execute(
                "UPDATE requests SET status = ?, duration_sec = ?, report = ?, error = ? "
                "WHERE id = ?",
                (status, duration_sec, report, error, request_id),
            )
    finally:
        conn.close()


def get_history(visitor_id, limit=50):
    """Return one visitor's requests, newest first."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT id, created_at, topic, status, duration_sec, report, error "
            "FROM requests WHERE visitor = ? ORDER BY id DESC LIMIT ?",
            (_hash(visitor_id), limit),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
