import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = os.getenv("DATABASE_PATH", "./data/nexusai.db")


def _connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, objective TEXT NOT NULL, status TEXT NOT NULL,
            state_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
            timestamp TEXT NOT NULL, level TEXT NOT NULL, agent TEXT NOT NULL,
            event TEXT NOT NULL, details TEXT,
            FOREIGN KEY(task_id) REFERENCES tasks(id)
        );
        CREATE TABLE IF NOT EXISTS findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
            source TEXT, title TEXT, content TEXT, published_date TEXT DEFAULT '',
            FOREIGN KEY(task_id) REFERENCES tasks(id)
        );
        """)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(findings)").fetchall()}
        if "published_date" not in columns:
            conn.execute("ALTER TABLE findings ADD COLUMN published_date TEXT DEFAULT ''")


def now():
    return datetime.now(timezone.utc).isoformat()


def create_task(task_id, objective, state):
    with _connect() as conn:
        stamp = now()
        conn.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?)",
                     (task_id, objective, "running", json.dumps(state), stamp, stamp))


def update_task(task_id, status, state):
    with _connect() as conn:
        conn.execute("UPDATE tasks SET status=?, state_json=?, updated_at=? WHERE id=?",
                     (status, json.dumps(state), now(), task_id))


def get_task(task_id):
    with _connect() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["state"] = json.loads(item.pop("state_json"))
    return item


def list_tasks(limit=30):
    with _connect() as conn:
        rows = conn.execute("SELECT id, objective, status, created_at, updated_at FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def log(task_id, level, agent, event, details=""):
    with _connect() as conn:
        conn.execute("INSERT INTO logs(task_id,timestamp,level,agent,event,details) VALUES(?,?,?,?,?,?)",
                     (task_id, now(), level, agent, event, details))


def get_logs(task_id):
    with _connect() as conn:
        rows = conn.execute("SELECT timestamp,level,agent,event,details FROM logs WHERE task_id=? ORDER BY id", (task_id,)).fetchall()
    return [dict(r) for r in rows]


def clear_findings(task_id):
    with _connect() as conn:
        conn.execute("DELETE FROM findings WHERE task_id=?", (task_id,))


def save_finding(task_id, source, title, content, published_date=""):
    with _connect() as conn:
        conn.execute("INSERT INTO findings(task_id,source,title,content,published_date) VALUES(?,?,?,?,?)",
                     (task_id, source, title, content, published_date))


def get_findings(task_id):
    with _connect() as conn:
        rows = conn.execute("SELECT source,title,content,published_date FROM findings WHERE task_id=? ORDER BY id", (task_id,)).fetchall()
    return [dict(r) for r in rows]
