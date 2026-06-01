#!/usr/bin/env python3
"""
Migrate all existing flat memory files → graph DB.
Run once, safe to re-run (nodes are upserted).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import GraphEngine

g = GraphEngine()

# ── PEOPLE ────────────────────────────────────────────────────────────────────
people = [
    ("Chris Egener", {"role": "user", "github": "chrisegener22", "city": "Ottawa"}),
]
for name, meta in people:
    g.add_node(name, "person", meta)

# ── PROJECTS ──────────────────────────────────────────────────────────────────
projects = [
    ("Clawdy AI Agency", {"url": "clawdy-ai.com", "model": "subscription", "pricing": "$597-$1197/mo", "status": "active", "notes": "Needs founder story, testimonials, video demo"}),
    ("AutoRev AI", {"url": "autorev-ai.vercel.app", "status": "waiting", "notes": "Tekmetric API application submitted Mar 26, awaiting approval"}),
    ("Trading Bots", {"path": "~/workspace/trading/", "status": "paper_only", "bots": ["master_bot.py","grid_bot.py","strategy_dca.py"]}),
    ("Wendover Woodworking", {"backend": "Supabase", "admin": "/admin", "status": "active"}),
    ("Outreach System", {"api": "Resend", "sequences": 3, "cron": True, "status": "active"}),
    ("AGI Architecture", {"status": "planning", "phases": 7, "timeline_weeks": 12, "cost_mo": 20}),
]
for name, meta in projects:
    g.add_node(name, "project", meta)

# ── JOBS ──────────────────────────────────────────────────────────────────────
g.add_node("Valsoft/Jazzware", "job", {"title": "AI Automation Lead", "salary": 110000, "bonus": "10%", "start": "2026-05-04"})
g.add_node("LOCAL Public Eatery", "job", {"title": "Bartender", "city": "Ottawa", "start": "2026-03-01"})

# ── TECH / INFRA ──────────────────────────────────────────────────────────────
infra = [
    ("EC2 Instance", {"host": "ip-172-31-0-74", "region": "us-east-2", "role": "primary server"}),
    ("Resend API", {"secret_path": "~/.openclaw/secrets/outreach.env", "use": "cold email"}),
    ("Kraken API", {"secret_path": "~/.openclaw/secrets/kraken.env", "mode": "paper"}),
    ("Cloudflared", {"port": 3333, "use": "dashboard tunnel"}),
    ("Tekmetric API", {"status": "pending_approval", "submitted": "2026-03-26"}),
]
for name, meta in infra:
    g.add_node(name, "infra", meta)

# ── EDGES ─────────────────────────────────────────────────────────────────────
edges = [
    ("Chris Egener", "Clawdy AI Agency", "owns"),
    ("Chris Egener", "AutoRev AI", "owns"),
    ("Chris Egener", "Trading Bots", "owns"),
    ("Chris Egener", "Wendover Woodworking", "owns"),
    ("Chris Egener", "Outreach System", "owns"),
    ("Chris Egener", "AGI Architecture", "designing"),
    ("Chris Egener", "Valsoft/Jazzware", "employed_by"),
    ("Chris Egener", "LOCAL Public Eatery", "employed_by"),
    ("AutoRev AI", "Tekmetric API", "depends_on"),
    ("Clawdy AI Agency", "AutoRev AI", "related_to"),
    ("Outreach System", "Resend API", "uses"),
    ("Trading Bots", "Kraken API", "uses"),
    ("EC2 Instance", "Outreach System", "hosts"),
    ("EC2 Instance", "Trading Bots", "hosts"),
    ("AGI Architecture", "Clawdy AI Agency", "could_productize"),
    ("AGI Architecture", "AutoRev AI", "could_productize"),
]
for src, tgt, rel in edges:
    g.add_edge(src, tgt, rel)

# ── DECISIONS / EVENTS ────────────────────────────────────────────────────────
g.log_event("architecture_decision", "Decided to implement AGI Architecture phases 1-6 on main Claw agent. Phase 1: SQLite graph replacing flat MEMORY.md", ["Chris Egener", "AGI Architecture"])
g.log_event("conversation", "5/31 deep dive on AGI architecture with Oppy. Full 12-layer breakdown, 7-phase rollout plan agreed.", ["Chris Egener", "AGI Architecture"])
g.log_event("outreach_batch", "May 26: 15 new leads sent (Montreal + Ottawa). Total leads: 110.", ["Chris Egener", "Outreach System"])

print("Migration complete.")
print(g.stats())
g.close()
