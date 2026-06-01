#!/usr/bin/env python3
"""
Daily Digest — synthesizes graph state into a 10-line morning brief.
Runs via cron at 8am UTC. Sends to Telegram via OpenClaw message tool.

Usage:
  python3 daily_digest.py          # print to stdout
  python3 daily_digest.py --send   # send via openclaw message tool
"""

import sys
import os
import json
import sqlite3
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import GraphEngine
from conversation_logger import get_conn as get_conv_conn


def build_digest() -> str:
    g = GraphEngine()
    now = datetime.now(timezone.utc)
    lines = [f"**☀️ Daily Digest — {now.strftime('%a %b %d')}**\n"]

    # 1. Active projects status
    projects = g.get_all_nodes("project")
    active = [p for p in projects if p["meta"].get("status") in ("active", "planning", "waiting")]
    if active:
        lines.append("**Projects**")
        for p in active:
            status = p["meta"].get("status", "?")
            emoji = {"active": "🟢", "planning": "🔵", "waiting": "🟡"}.get(status, "⚪")
            lines.append(f"{emoji} {p['id']}")

    # 2. Open recommendations
    open_recs = g.conn.execute(
        "SELECT * FROM recommendations WHERE outcome IS NULL ORDER BY created_at DESC LIMIT 3"
    ).fetchall()
    if open_recs:
        lines.append(f"\n**Open Recs** ({len(open_recs)} awaiting outcome)")
        for r in open_recs:
            age = (now - datetime.fromisoformat(r["created_at"])).days
            lines.append(f"• [{r['id']}] {r['description'][:70]} ({age}d ago)")

    # 3. Recent graph events (last 24h)
    since = (now - timedelta(hours=24)).isoformat()
    recent_events = g.conn.execute(
        "SELECT * FROM events WHERE created_at > ? ORDER BY created_at DESC LIMIT 5", (since,)
    ).fetchall()
    if recent_events:
        lines.append(f"\n**Last 24h** ({len(recent_events)} events)")
        for e in recent_events:
            lines.append(f"• {e['description'][:80]}")

    # 4. Conversation volume (last 7 days)
    try:
        conv_conn = get_conv_conn()
        since_7d = (now - timedelta(days=7)).isoformat()
        msg_count = conv_conn.execute(
            "SELECT COUNT(*) as c FROM conversations WHERE created_at > ?", (since_7d,)
        ).fetchone()["c"]
        override_count = conv_conn.execute(
            "SELECT COUNT(*) as c FROM overrides WHERE created_at > ?", (since_7d,)
        ).fetchone()["c"]
        conv_conn.close()
        lines.append(f"\n**7d Activity** {msg_count} messages | {override_count} overrides logged")
    except Exception:
        pass

    # 5. Jobs/calendar context
    jobs = g.get_all_nodes("job")
    for j in jobs:
        if "valsoft" in j["id"].lower():
            lines.append(f"\n**Work** {j['meta'].get('title','')} @ {j['id']}")

    # 6. Graph stats
    s = g.stats()
    lines.append(f"\n**Memory** {s['nodes']} nodes | {s['edges']} edges | {s['outcomes_recorded']}/{s['recommendations']} recs closed")

    g.close()
    return "\n".join(lines)


if __name__ == "__main__":
    digest = build_digest()
    
    if "--send" in sys.argv:
        # Write to a temp file for openclaw to pick up
        out_path = os.path.join(os.path.dirname(__file__), "digest_output.txt")
        with open(out_path, "w") as f:
            f.write(digest)
        print(f"Digest written to {out_path}")
        print("---")
    
    print(digest)
