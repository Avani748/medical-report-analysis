"""SQLite persistence for users, reports and results."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "medreport.db")


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                report_date TEXT NOT NULL,
                source TEXT NOT NULL,
                raw_text TEXT NOT NULL,
                overall TEXT NOT NULL,
                overall_note TEXT NOT NULL,
                parameter_count INTEGER NOT NULL,
                abnormal_count INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id INTEGER NOT NULL,
                parameter TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL,
                reference TEXT NOT NULL,
                status TEXT NOT NULL,
                severity INTEGER NOT NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL,
                FOREIGN KEY(report_id) REFERENCES reports(id)
            );
            """
        )


def _hash(password: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), b"medreport-ai-salt", 120_000).hex()


def add_user(username: str, password: str) -> tuple[bool, str]:
    username = username.strip()
    if not username or len(password) < 4:
        return False, "Username required and password must be at least 4 characters."
    try:
        with _conn() as c:
            c.execute("INSERT INTO users (username,password_hash,created_at) VALUES (?,?,?)",
                      (username, _hash(password), datetime.now().isoformat(timespec="seconds")))
        return True, "Account created."
    except sqlite3.IntegrityError:
        return False, "That username already exists."


def verify_user(username: str, password: str) -> bool:
    with _conn() as c:
        row = c.execute("SELECT password_hash FROM users WHERE username=?", (username.strip(),)).fetchone()
    return bool(row and row["password_hash"] == _hash(password))


def login_user(username: str, password: str):
    """Return the user row as a dict when credentials are valid, else None."""
    with _conn() as c:
        row = c.execute("SELECT * FROM users WHERE username=?", (username.strip(),)).fetchone()
    if row and row["password_hash"] == _hash(password):
        return dict(row)
    return None


def ensure_demo_user():
    with _conn() as c:
        if not c.execute("SELECT 1 FROM users WHERE username='demo'").fetchone():
            c.execute("INSERT INTO users (username,password_hash,created_at) VALUES (?,?,?)",
                      ("demo", _hash("demo1234"), datetime.now().isoformat(timespec="seconds")))


def save_analysis(user_id: int, filename: str, source: str, raw_text: str, result: dict) -> int:
    now = datetime.now().isoformat(timespec="seconds")
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO reports
               (user_id,filename,report_date,source,raw_text,overall,overall_note,parameter_count,abnormal_count,created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (user_id, filename, now[:10], source, raw_text, result["overall"], result["overall_note"],
             result["parameter_count"], result["abnormal_count"], now),
        )
        rid = cur.lastrowid
        for f in result["findings"]:
            c.execute(
                """INSERT INTO results
                   (report_id,parameter,value,unit,reference,status,severity,category,message)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (rid, f["parameter"], f["value"], f["unit"], f["reference"], f["status"],
                 f["severity"], f["category"], f["message"]),
            )
    return rid


def get_reports(user_id: int):
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM reports WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()]


def get_report(report_id: int, user_id: int):
    with _conn() as c:
        rep = c.execute("SELECT * FROM reports WHERE id=? AND user_id=?", (report_id, user_id)).fetchone()
        if not rep:
            return None, []
        rows = c.execute("SELECT * FROM results WHERE report_id=? ORDER BY category,parameter", (report_id,)).fetchall()
        return dict(rep), [dict(r) for r in rows]


def get_user(user_id: int):
    with _conn() as c:
        r = c.execute("SELECT id,username,created_at FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(r) if r else None
