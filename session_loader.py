#!/usr/bin/env python3
"""
Session Loader — warm context injection at conversation start.
Replaces cold-boot flat-file grep with a structured, relationship-aware summary.
Outputs compact markdown consumed by the agent's system context.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import GraphEngine


def load_context(focus: str = None, max_events: int = 5, max_lines: int = 40) -> str:
    g = GraphEngine()
    lines = ["## Graph Context"]

    s = g.stats()
    lines.append(
        f"_{s['nodes']} nodes | {s['edges']} edges | "
        f"{s['recommendations']} recs | {s['outcomes_recorded']} outcomes closed_"
    )

    # Active projects (sorted by importance)
    projects = g.get_all_nodes("project")
    active = [p for p in projects if p["meta"].get("status") in ("active", "planning", "waiting")]
    if active:
        lines.append("\n**Projects**")
        for p in active:
            status = p["meta"].get("status", "?")
            emoji = {"active": "🟢", "planning": "🔵", "waiting": "🟡"}.get(status, "⚪")
            notes = p["meta"].get("notes", "")
            suffix = f" — {notes[:60]}" if notes else ""
            lines.append(f"{emoji} **{p['id']}**{suffix}")

    # Jobs
    jobs = g.get_all_nodes("job")
    if jobs:
        lines.append("\n**Work**")
        for j in jobs:
            lines.append(f"- {j['id']}: {j['meta'].get('title','')} (since {j['meta'].get('start','?')})")

    # Focus mode: 1-hop connections for a specific topic
    if focus:
        result = g.query_connected(focus, depth=1)
        neighbors = {nid: n for nid, n in result["nodes"].items() if nid != focus}
        if neighbors:
            lines.append(f"\n**Connected to '{focus}'**")
            for nid, n in neighbors.items():
                lines.append(f"- {nid} [{n['type']}]")
        edges = result["edges"]
        if edges:
            for e in edges[:5]:
                lines.append(f"  `{e['source']} →[{e['relation']}]→ {e['target']}`")

    # Recent events
    events = g.get_recent_events(max_events)
    if events:
        lines.append("\n**Recent**")
        for e in events:
            lines.append(f"- [{e['created_at'][:10]}] {e['description'][:100]}")

    # Open recommendations
    open_recs = g.conn.execute(
        "SELECT * FROM recommendations WHERE outcome IS NULL ORDER BY created_at DESC LIMIT 3"
    ).fetchall()
    if open_recs:
        lines.append(f"\n**Open Recs** ({len(open_recs)})")
        for r in open_recs:
            lines.append(f"- `{r['id']}` {r['description'][:80]}")

    g.close()

    # Enforce max_lines
    output = "\n".join(lines)
    if len(output.split("\n")) > max_lines:
        output = "\n".join(output.split("\n")[:max_lines]) + "\n_(truncated)_"
    return output


if __name__ == "__main__":
    focus = sys.argv[1] if len(sys.argv) > 1 else None
    print(load_context(focus))
