"""Every request is logged, and visitors only see their own."""
import sqlite3

from src import db


def test_history_is_private_to_each_visitor():
    a = db.start_request("visitor-a", "Topic A")
    db.finish_request(a, "success", 1.5, report="# Report")
    db.start_request("visitor-b", "Topic B")
    rows = db.get_history("visitor-a")
    assert [r["topic"] for r in rows] == ["Topic A"]
    assert rows[0]["status"] == "success"
    assert rows[0]["duration_sec"] == 1.5
    assert rows[0]["report"] == "# Report"
    assert rows[0]["created_at"]
    assert db.get_history("someone-else") == []


def test_visitor_id_is_not_stored_in_plain_text():
    db.start_request("visitor-a", "Topic")
    conn = sqlite3.connect(db.DB_PATH)
    stored = conn.execute("SELECT visitor FROM requests").fetchone()[0]
    conn.close()
    assert stored != "visitor-a"
