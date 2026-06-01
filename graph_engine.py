#!/usr/bin/env python3
"""
Graph Engine — Persistent world model for OpenClaw agents.
SQLite-backed knowledge graph replacing flat markdown memory.

Nodes: people, projects, decisions, events, outcomes, infra, jobs
Edges: typed relationships with timestamps, weights, and decay
"""

import sqlite3
import json
import os
from datetime import datetime, timezone

DB_PATH = os.path.join(os.path.dirname(__file__), "graph.db")


class GraphEngine:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")   # concurrent reads
        self.conn.execute("PRAGMA synchronous=NORMAL") # faster writes, safe
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS nodes (
                id          TEXT PRIMARY KEY,
                type        TEXT NOT NULL,
                label       TEXT NOT NULL,
                meta        TEXT DEFAULT '{}',
                tags        TEXT DEFAULT '[]',
                importance  REAL DEFAULT 1.0,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS edges (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                source      TEXT NOT NULL,
                target      TEXT NOT NULL,
                relation    TEXT NOT NULL,
                weight      REAL DEFAULT 1.0,
                meta        TEXT DEFAULT '{}',
                created_at  TEXT NOT NULL,
                FOREIGN KEY(source) REFERENCES nodes(id),
                FOREIGN KEY(target) REFERENCES nodes(id)
            );
            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                type        TEXT NOT NULL,
                description TEXT NOT NULL,
                node_ids    TEXT DEFAULT '[]',
                outcome     TEXT,
                meta        TEXT DEFAULT '{}',
                created_at  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS recommendations (
                id          TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                context     TEXT DEFAULT '{}',
                outcome     TEXT,
                outcome_at  TEXT,
                created_at  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS synonyms (
                term        TEXT NOT NULL,
                maps_to     TEXT NOT NULL,
                PRIMARY KEY(term, maps_to)
            );
            CREATE INDEX IF NOT EXISTS idx_edges_source   ON edges(source);
            CREATE INDEX IF NOT EXISTS idx_edges_target   ON edges(target);
            CREATE INDEX IF NOT EXISTS idx_nodes_type     ON nodes(type);
            CREATE INDEX IF NOT EXISTS idx_nodes_updated  ON nodes(updated_at);
            CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
        """)
        # Seed synonym table for ambiguous NL queries
        self._seed_synonyms()
        self.conn.commit()

    def _seed_synonyms(self):
        """Map natural language intent terms to graph keywords."""
        pairs = [
            # Revenue / money intent
            ("money", "salary"), ("income", "salary"), ("revenue", "subscription"),
            ("earn", "salary"), ("paid", "salary"), ("compensation", "salary"),
            # Status intent
            ("blocked", "waiting"), ("blocking", "waiting"), ("pending", "waiting"),
            ("stuck", "waiting"), ("delayed", "waiting"),
            # Active work
            ("working", "active"), ("ongoing", "active"), ("current", "active"),
            ("building", "active"), ("focus", "active"),
            # Infrastructure
            ("server", "EC2"), ("hosting", "EC2"), ("deploy", "EC2"),
            ("api", "infra"), ("integration", "infra"),
            # Projects
            ("email", "outreach"), ("campaign", "outreach"), ("cold", "outreach"),
            ("shop", "AutoRev"), ("mechanic", "AutoRev"), ("repair", "AutoRev"),
            ("agency", "Clawdy"), ("client", "Clawdy"),
            ("trade", "trading"), ("bot", "trading"), ("crypto", "trading"),
        ]
        for term, maps_to in pairs:
            self.conn.execute(
                "INSERT OR IGNORE INTO synonyms (term, maps_to) VALUES (?,?)", (term, maps_to)
            )

    def _now(self):
        return datetime.now(timezone.utc).isoformat()

    def _expand_query(self, query: str) -> list:
        """Expand query terms using synonym table. Returns all search terms."""
        tokens = query.lower().split()
        expanded = set(tokens)
        for token in tokens:
            rows = self.conn.execute(
                "SELECT maps_to FROM synonyms WHERE term = ?", (token,)
            ).fetchall()
            for r in rows:
                expanded.add(r["maps_to"].lower())
        return list(expanded)

    # ── Node operations ────────────────────────────────────────────────────────

    def add_node(self, node_id: str, node_type: str, meta: dict = None,
                 label: str = None, tags: list = None, importance: float = 1.0) -> str:
        now = self._now()
        label = label or node_id
        existing = self.conn.execute("SELECT id FROM nodes WHERE id = ?", (node_id,)).fetchone()
        if existing:
            self.conn.execute(
                "UPDATE nodes SET type=?, label=?, meta=?, tags=?, importance=?, updated_at=? WHERE id=?",
                (node_type, label, json.dumps(meta or {}), json.dumps(tags or []),
                 importance, now, node_id)
            )
        else:
            self.conn.execute(
                "INSERT INTO nodes (id, type, label, meta, tags, importance, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (node_id, node_type, label, json.dumps(meta or {}),
                 json.dumps(tags or []), importance, now, now)
            )
        self.conn.commit()
        return node_id

    def add_edge(self, source: str, target: str, relation: str,
                 weight: float = 1.0, meta: dict = None):
        # Avoid duplicate edges for same source/target/relation
        existing = self.conn.execute(
            "SELECT id FROM edges WHERE source=? AND target=? AND relation=?",
            (source, target, relation)
        ).fetchone()
        if existing:
            self.conn.execute(
                "UPDATE edges SET weight=?, meta=? WHERE source=? AND target=? AND relation=?",
                (weight, json.dumps(meta or {}), source, target, relation)
            )
        else:
            self.conn.execute(
                "INSERT INTO edges (source, target, relation, weight, meta, created_at) VALUES (?,?,?,?,?,?)",
                (source, target, relation, weight, json.dumps(meta or {}), self._now())
            )
        self.conn.commit()

    # ── Query operations ───────────────────────────────────────────────────────

    def search(self, query: str, node_type: str = None) -> list:
        """Full-text + synonym-expanded search across nodes."""
        terms = self._expand_query(query)
        results = {}
        for term in terms:
            q = f"%{term}%"
            if node_type:
                rows = self.conn.execute(
                    "SELECT * FROM nodes WHERE type=? AND "
                    "(LOWER(id) LIKE ? OR LOWER(label) LIKE ? OR LOWER(meta) LIKE ? OR LOWER(tags) LIKE ?)",
                    (node_type, q, q, q, q)
                ).fetchall()
            else:
                rows = self.conn.execute(
                    "SELECT * FROM nodes WHERE "
                    "LOWER(id) LIKE ? OR LOWER(label) LIKE ? OR LOWER(meta) LIKE ? OR LOWER(tags) LIKE ?",
                    (q, q, q, q)
                ).fetchall()
            for r in rows:
                if r["id"] not in results:
                    results[r["id"]] = {
                        "id": r["id"], "type": r["type"], "label": r["label"],
                        "meta": json.loads(r["meta"]), "importance": r["importance"]
                    }
        # Sort by importance descending
        return sorted(results.values(), key=lambda x: x["importance"], reverse=True)

    def query_connected(self, node_id: str, depth: int = 2) -> dict:
        """Graph traversal: return all nodes connected to node_id up to depth hops."""
        visited = set()
        result = {"center": node_id, "nodes": {}, "edges": []}

        def traverse(nid, d):
            if nid in visited or d > depth:
                return
            visited.add(nid)
            row = self.conn.execute("SELECT * FROM nodes WHERE id=?", (nid,)).fetchone()
            if row:
                result["nodes"][nid] = {
                    "type": row["type"], "label": row["label"],
                    "meta": json.loads(row["meta"]), "updated_at": row["updated_at"]
                }
            edges = self.conn.execute(
                "SELECT * FROM edges WHERE source=? OR target=?", (nid, nid)
            ).fetchall()
            for e in edges:
                ed = {"source": e["source"], "target": e["target"],
                      "relation": e["relation"], "weight": e["weight"]}
                if ed not in result["edges"]:
                    result["edges"].append(ed)
                neighbor = e["target"] if e["source"] == nid else e["source"]
                traverse(neighbor, d + 1)

        traverse(node_id, 0)
        return result

    def find_path(self, source: str, target: str, max_depth: int = 4) -> list:
        """BFS shortest path between two nodes. Returns list of node ids."""
        from collections import deque
        queue = deque([[source]])
        visited = {source}
        while queue:
            path = queue.popleft()
            if len(path) > max_depth:
                return []
            node = path[-1]
            edges = self.conn.execute(
                "SELECT source, target FROM edges WHERE source=? OR target=?", (node, node)
            ).fetchall()
            for e in edges:
                neighbor = e["target"] if e["source"] == node else e["source"]
                if neighbor == target:
                    return path + [neighbor]
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])
        return []

    # ── Logging operations ─────────────────────────────────────────────────────

    def log_recommendation(self, rec_id: str, description: str, context: dict = None) -> str:
        self.conn.execute(
            "INSERT OR REPLACE INTO recommendations (id, description, context, created_at) VALUES (?,?,?,?)",
            (rec_id, description, json.dumps(context or {}), self._now())
        )
        self.conn.commit()
        return rec_id

    def record_outcome(self, rec_id: str, outcome: str):
        self.conn.execute(
            "UPDATE recommendations SET outcome=?, outcome_at=? WHERE id=?",
            (outcome, self._now(), rec_id)
        )
        self.conn.commit()

    def log_event(self, event_type: str, description: str, node_ids: list = None, meta: dict = None):
        self.conn.execute(
            "INSERT INTO events (type, description, node_ids, meta, created_at) VALUES (?,?,?,?,?)",
            (event_type, description, json.dumps(node_ids or []), json.dumps(meta or {}), self._now())
        )
        self.conn.commit()

    # ── Utility ────────────────────────────────────────────────────────────────

    def get_all_nodes(self, node_type: str = None) -> list:
        if node_type:
            rows = self.conn.execute(
                "SELECT * FROM nodes WHERE type=? ORDER BY importance DESC, updated_at DESC", (node_type,)
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM nodes ORDER BY importance DESC, updated_at DESC"
            ).fetchall()
        return [{"id": r["id"], "type": r["type"], "label": r["label"],
                 "meta": json.loads(r["meta"]), "updated_at": r["updated_at"],
                 "importance": r["importance"]} for r in rows]

    def get_recent_events(self, limit: int = 20) -> list:
        rows = self.conn.execute(
            "SELECT * FROM events ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [{"type": r["type"], "description": r["description"],
                 "created_at": r["created_at"], "outcome": r["outcome"]} for r in rows]

    def stats(self) -> dict:
        c = self.conn
        return {
            "nodes":            c.execute("SELECT COUNT(*) FROM nodes").fetchone()[0],
            "edges":            c.execute("SELECT COUNT(*) FROM edges").fetchone()[0],
            "events":           c.execute("SELECT COUNT(*) FROM events").fetchone()[0],
            "recommendations":  c.execute("SELECT COUNT(*) FROM recommendations").fetchone()[0],
            "outcomes_recorded":c.execute("SELECT COUNT(*) FROM recommendations WHERE outcome IS NOT NULL").fetchone()[0],
            "synonyms":         c.execute("SELECT COUNT(*) FROM synonyms").fetchone()[0],
        }

    def close(self):
        self.conn.close()
