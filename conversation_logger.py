#!/usr/bin/env python3
"""
Conversation Logger — logs every interaction to SQLite.
Captures: user messages, agent responses, overrides, timestamps.
This is the raw dataset for the self-model.

Usage:
  python3 conversation_logger.py log-user "what should I do about outreach?"
  python3 conversation_logger.py log-agent "I recommend switching subject lines" '{"confidence":"medium","topics":["outreach"]}'
  python3 conversation_logger.py log-override "Chris ignored subject line advice, kept original"
  python3 conversation_logger.py recent 10
  python3 conversation_logger.py stats
"""

import sys
import os
import json
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "conversations.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS conversations (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            role        TEXT NOT NULL,
            content     TEXT NOT NULL,
            meta        TEXT DEFAULT '{}',
            session_id  TEXT,
            created_at  TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS overrides (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            original    TEXT,
            replacement TEXT,
            meta        TEXT DEFAULT '{}',
            created_at  TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_conv_role ON conversations(role);
        CREATE INDEX IF NOT EXISTS idx_conv_time ON conversations(created_at);
        CREATE INDEX IF NOT EXISTS idx_override_time ON overrides(created_at);
    """)
    return conn


def now():
    return datetime.now(timezone.utc).isoformat()


def log_message(role: str, content: str, meta: dict = None, session_id: str = None):
    conn = get_conn()
    conn.execute(
        "INSERT INTO conversations (role, content, meta, session_id, created_at) VALUES (?,?,?,?,?)",
        (role, content, json.dumps(meta or {}), session_id, now())
    )
    conn.commit()
    conn.close()


def log_override(description: str, original: str = None, replacement: str = None, meta: dict = None):
    conn = get_conn()
    conn.execute(
        "INSERT INTO overrides (description, original, replacement, meta, created_at) VALUES (?,?,?,?,?)",
        (description, original, replacement, json.dumps(meta or {}), now())
    )
    conn.commit()
    conn.close()


def recent(limit: int = 10):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM conversations ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    for r in rows:
        ts = r["created_at"][:16]
        role = r["role"].upper()
        content = r["content"][:120]
        print(f"[{ts}] {role}: {content}")


def stats():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) as c FROM conversations").fetchone()["c"]
    user_msgs = conn.execute("SELECT COUNT(*) as c FROM conversations WHERE role='user'").fetchone()["c"]
    agent_msgs = conn.execute("SELECT COUNT(*) as c FROM conversations WHERE role='agent'").fetchone()["c"]
    overrides = conn.execute("SELECT COUNT(*) as c FROM overrides").fetchone()["c"]

    # Date range
    first = conn.execute("SELECT MIN(created_at) as d FROM conversations").fetchone()["d"]
    last = conn.execute("SELECT MAX(created_at) as d FROM conversations").fetchone()["d"]
    conn.close()

    print(f"Total messages: {total} (user: {user_msgs}, agent: {agent_msgs})")
    print(f"Overrides logged: {overrides}")
    if first:
        print(f"Range: {first[:10]} → {last[:10]}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "log-user":
        log_message("user", sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else None)
        print("Logged user message.")
    elif cmd == "log-agent":
        log_message("agent", sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else None)
        print("Logged agent response.")
    elif cmd == "log-override":
        log_override(sys.argv[2])
        print("Logged override.")
    elif cmd == "recent":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        recent(limit)
    elif cmd == "stats":
        stats()
