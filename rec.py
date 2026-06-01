#!/usr/bin/env python3
"""
Recommendation tracker — Phase 2.
Log recommendations with IDs, record outcomes later.

Usage:
  python3 rec.py log "REC-001" "Switch outreach subject line to pain-focused" '{"project":"Outreach System"}'
  python3 rec.py outcome "REC-001" "Reply rate went from 0% to 2.3% — worked"
  python3 rec.py list
  python3 rec.py open
"""

import sys
import os
import json
sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import GraphEngine

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    g = GraphEngine()
    cmd = sys.argv[1]

    if cmd == "log":
        rec_id, desc = sys.argv[2], sys.argv[3]
        ctx = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
        g.log_recommendation(rec_id, desc, ctx)
        print(f"Logged: {rec_id}")

    elif cmd == "outcome":
        rec_id, outcome = sys.argv[2], sys.argv[3]
        g.record_outcome(rec_id, outcome)
        print(f"Outcome recorded for {rec_id}")

    elif cmd == "list":
        rows = g.conn.execute("SELECT * FROM recommendations ORDER BY created_at DESC").fetchall()
        for r in rows:
            status = "✅" if r["outcome"] else "⏳"
            print(f"{status} [{r['id']}] {r['description'][:80]}")
            if r["outcome"]:
                print(f"   → {r['outcome'][:80]}")

    elif cmd == "open":
        rows = g.conn.execute("SELECT * FROM recommendations WHERE outcome IS NULL ORDER BY created_at DESC").fetchall()
        print(f"{len(rows)} open recommendations:")
        for r in rows:
            print(f"  [{r['id']}] {r['description'][:100]}")

    g.close()

if __name__ == "__main__":
    main()
