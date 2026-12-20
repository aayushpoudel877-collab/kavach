"""SQLite store for community reports, feedback votes, consented examples and daily counts.

Submitted messages are never stored unless the user ticks consent on feedback (FR-007).
Reporters are kept only as SHA-256(salt + client address + day) so one person counts once a day.
"""
import csv
import datetime as dt
import hashlib
import os
import secrets
import sqlite3
import sys
import threading
from pathlib import Path

DB_PATH = Path(os.getenv("KAVACH_DB", Path(__file__).resolve().parents[1] / "kavach.db"))
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, value TEXT NOT NULL, scam_type TEXT,
  reporter TEXT NOT NULL, day TEXT NOT NULL, UNIQUE (kind, value, reporter, day));
CREATE INDEX IF NOT EXISTS reports_value ON reports (value);
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY, predicted TEXT NOT NULL, correct INTEGER NOT NULL, label TEXT,
  text TEXT, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS checks (day TEXT NOT NULL, verdict TEXT NOT NULL, n INTEGER NOT NULL,
  PRIMARY KEY (day, verdict));
"""


def _today() -> str:
    return dt.date.today().isoformat()


def connect(path=None) -> sqlite3.Connection:
    con = sqlite3.connect(path or DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    if not con.execute("SELECT 1 FROM meta WHERE key='salt'").fetchone():
        con.execute("INSERT INTO meta VALUES ('salt', ?)", (secrets.token_hex(16),))
        con.commit()
    return con


class Store:
    def __init__(self, path=None):
        self.con = connect(path)
        self.salt = self.con.execute("SELECT value FROM meta WHERE key='salt'").fetchone()[0]

    def reporter_id(self, client: str) -> str:
        return hashlib.sha256(f"{self.salt}|{client}|{_today()}".encode()).hexdigest()

    def report(self, indicators: list[dict], scam_type: str | None, client: str) -> int:
        rid, day = self.reporter_id(client), _today()
        with _lock:
            cur = self.con.executemany(
                "INSERT OR IGNORE INTO reports (kind, value, scam_type, reporter, day) VALUES (?, ?, ?, ?, ?)",
                [(i["kind"], i["value"], scam_type, rid, day) for i in indicators])
            self.con.commit()
        return cur.rowcount

    def counts(self, values: list[str]) -> dict:
        if not values:
            return {}
        q = f"SELECT value, COUNT(*) n FROM reports WHERE value IN ({','.join('?' * len(values))}) GROUP BY value"
        return {r["value"]: r["n"] for r in self.con.execute(q, values)}

    def lookup(self, value: str) -> dict:
        rows = self.con.execute("SELECT scam_type, COUNT(*) n, MAX(day) last FROM reports WHERE value=? GROUP BY scam_type",
                                (value,)).fetchall()
        return {"reports": sum(r["n"] for r in rows), "types": {r["scam_type"] or "unknown": r["n"] for r in rows},
                "last_reported": max((r["last"] for r in rows), default=None)}

    def feedback(self, predicted: str, correct: bool, label: str | None, text: str | None) -> None:
        with _lock:
            self.con.execute("INSERT INTO feedback (predicted, correct, label, text, day) VALUES (?, ?, ?, ?, ?)",
                             (predicted, int(correct), label, text, _today()))
            self.con.commit()

    def count_check(self, verdict: str) -> None:
        with _lock:
            self.con.execute("INSERT INTO checks VALUES (?, ?, 1) ON CONFLICT (day, verdict) DO UPDATE SET n = n + 1",
                             (_today(), verdict))
            self.con.commit()

    def stats(self) -> dict:
        since = (dt.date.today() - dt.timedelta(days=29)).isoformat()
        by_type = {r["scam_type"] or "unknown": r["n"] for r in self.con.execute(
            "SELECT scam_type, COUNT(*) n FROM reports GROUP BY scam_type ORDER BY n DESC")}
        days = {r["day"]: r["n"] for r in self.con.execute(
            "SELECT day, COUNT(*) n FROM reports WHERE day >= ? GROUP BY day", (since,))}
        series = [{"day": d, "count": days.get(d, 0)} for d in
                  ((dt.date.today() - dt.timedelta(days=29 - i)).isoformat() for i in range(30))]
        top = [dict(r) for r in self.con.execute(
            "SELECT kind, value, COUNT(*) reports FROM reports GROUP BY kind, value ORDER BY reports DESC LIMIT 10")]
        checks = {r["verdict"]: r["n"] for r in self.con.execute(
            "SELECT verdict, SUM(n) n FROM checks WHERE day >= ? GROUP BY verdict", (since,))}
        fb = self.con.execute("SELECT COUNT(*) n, COALESCE(SUM(correct), 0) ok FROM feedback").fetchone()
        return {"by_type": by_type, "last_30_days": series, "top": top, "checks_30_days": checks,
                "feedback": {"votes": fb["n"], "correct": fb["ok"]}}

    def export_community(self, path: Path) -> int:
        """Write consented, labelled examples for the next training run."""
        rows = self.con.execute("SELECT text, label FROM feedback WHERE text IS NOT NULL AND label IS NOT NULL").fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["text", "label"])
            w.writerows((r["text"], r["label"]) for r in rows)
        return len(rows)


if __name__ == "__main__" and sys.argv[1:] == ["export"]:
    out = Path(__file__).resolve().parents[1] / "data" / "community.csv"
    print(f"exported {Store().export_community(out)} examples to {out}")
