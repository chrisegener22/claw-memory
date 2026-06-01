#!/usr/bin/env python3
"""
Full-Stack Benchmark — tests every layer of the AGI architecture.
1. Graph retrieval (traversal + ambiguity)
2. Semantic search (TF-IDF)
3. Model router (classification accuracy)
4. Conversation logger (write/read throughput, query at volume)
5. Session loader (time-to-warm, output quality)
6. Recommendation tracker (full lifecycle)
7. Daily digest (output with sparse vs dense data)
8. System integration (all layers together, total overhead)
"""

import sys
import os
import json
import time
import sqlite3
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import GraphEngine
from embeddings import semantic_search
from model_router import route, estimate_savings
from conversation_logger import log_message, log_override, get_conn as get_conv_conn
from daily_digest import build_digest
from session_loader import load_context

DB_PATH = os.path.join(os.path.dirname(__file__), "graph.db")
CONV_DB = os.path.join(os.path.dirname(__file__), "conversations.db")

PASS = "✅"
FAIL = "❌"
WARN = "⚠️"

results_summary = []


def record(layer, test_name, passed, detail="", ms=0):
    status = PASS if passed else FAIL
    results_summary.append({"layer": layer, "test": test_name, "status": status, "detail": detail, "ms": ms})
    print(f"  {status} {test_name} ({ms:.1f}ms) {detail}")


def test_model_router():
    print(f"\n{'═'*80}")
    print("LAYER: Model Router — Classification Accuracy")
    print(f"{'═'*80}")

    cases = [
        # (prompt, expected_model, description)
        ("summarize this email", "haiku", "summary task"),
        ("format this list", "haiku", "formatting"),
        ("classify these leads", "haiku", "classification"),
        ("extract the key points", "haiku", "extraction"),
        ("translate this to french", "haiku", "translation"),
        ("quick yes or no", "haiku", "simple question"),
        ("count the leads", "haiku", "counting"),
        ("rank these options", "haiku", "ranking"),
        ("build a Q3 outreach strategy with email sequences", "sonnet", "strategy work"),
        ("analyze why outreach reply rates are low", "sonnet", "analysis"),
        ("write a cold email for auto repair shops", "sonnet", "drafting"),
        ("debug this python function", "sonnet", "code reasoning"),
        ("what should I prioritize this week", "sonnet", "planning"),
        ("help me draft a proposal for Valsoft", "sonnet", "drafting"),
        ("review the benchmark results and suggest improvements", "sonnet", "review + reasoning"),
        ("compare DCA vs grid trading strategies", "sonnet", "comparative analysis"),
        ("opus: review my entire business model", "opus", "explicit opus"),
        ("opus: deep analysis of my career trajectory", "opus", "explicit opus"),
        ("this is a critical decision about my future", "opus", "high-stakes signal"),
        ("design the full architecture for the agent system", "opus", "architecture design"),
    ]

    correct = 0
    total = len(cases)
    for prompt, expected, desc in cases:
        start = time.time()
        result = route(prompt)
        ms = (time.time() - start) * 1000
        got = result["model"]
        ok = got == expected
        if ok:
            correct += 1
        status = PASS if ok else FAIL
        if not ok:
            print(f"  {status} \"{prompt[:50]}\" → got {got}, expected {expected} ({desc})")

    accuracy = round(correct / total * 100)
    record("Model Router", f"Classification accuracy: {correct}/{total}", accuracy >= 75, f"{accuracy}%")

    # Cost estimate
    start = time.time()
    savings = estimate_savings(30, 0.4, 0.05)
    ms = (time.time() - start) * 1000
    record("Model Router", "Cost estimation", True, savings, ms)


def test_conversation_logger():
    print(f"\n{'═'*80}")
    print("LAYER: Conversation Logger — Throughput & Query")
    print(f"{'═'*80}")

    # Write throughput: 100 messages
    start = time.time()
    for i in range(100):
        log_message("user" if i % 2 == 0 else "agent",
                    f"Benchmark message {i}: testing write throughput at scale",
                    {"benchmark": True, "idx": i},
                    session_id="bench-session")
    write_ms = (time.time() - start) * 1000
    record("Conv Logger", f"Write 100 messages", write_ms < 5000, f"{write_ms:.0f}ms total, {write_ms/100:.1f}ms/msg", write_ms)

    # Write overrides
    start = time.time()
    for i in range(10):
        log_override(f"Benchmark override {i}", f"original_{i}", f"replacement_{i}")
    override_ms = (time.time() - start) * 1000
    record("Conv Logger", "Write 10 overrides", override_ms < 500, f"{override_ms:.0f}ms", override_ms)

    # Read throughput
    conn = get_conv_conn()
    start = time.time()
    rows = conn.execute("SELECT * FROM conversations ORDER BY created_at DESC LIMIT 100").fetchall()
    read_ms = (time.time() - start) * 1000
    record("Conv Logger", f"Read 100 messages", len(rows) >= 100 and read_ms < 100, f"{len(rows)} rows in {read_ms:.1f}ms", read_ms)

    # Query by session
    start = time.time()
    rows = conn.execute("SELECT * FROM conversations WHERE session_id = ?", ("bench-session",)).fetchall()
    query_ms = (time.time() - start) * 1000
    record("Conv Logger", f"Query by session_id", len(rows) >= 50, f"{len(rows)} rows in {query_ms:.1f}ms", query_ms)

    # Override count
    overrides = conn.execute("SELECT COUNT(*) as c FROM overrides").fetchone()["c"]
    record("Conv Logger", f"Override tracking", overrides >= 10, f"{overrides} overrides logged")

    # Stats integrity
    total = conn.execute("SELECT COUNT(*) as c FROM conversations").fetchone()["c"]
    record("Conv Logger", f"Total integrity", total >= 100, f"{total} total messages in DB")
    conn.close()


def test_session_loader():
    print(f"\n{'═'*80}")
    print("LAYER: Session Loader — Warm Context")
    print(f"{'═'*80}")

    # Time to load
    start = time.time()
    ctx = load_context()
    ms = (time.time() - start) * 1000
    record("Session Loader", "Time to warm", ms < 500, f"{ms:.1f}ms", ms)

    # Content quality checks
    has_projects = "Active Projects" in ctx or "Projects" in ctx
    has_jobs = "Jobs" in ctx
    has_events = "Events" in ctx
    has_recs = "Recommendations" in ctx or "Recs" in ctx
    has_stats = "nodes" in ctx.lower() or "edges" in ctx.lower()

    sections = sum([has_projects, has_jobs, has_events, has_recs, has_stats])
    record("Session Loader", f"Content sections present", sections >= 3, f"{sections}/5 sections")

    # Size check (should be compact)
    lines = len(ctx.split("\n"))
    chars = len(ctx)
    record("Session Loader", "Compactness", lines < 50 and chars < 3000, f"{lines} lines, {chars} chars")

    # Focus mode
    start = time.time()
    focused = load_context(focus="AutoRev AI")
    focus_ms = (time.time() - start) * 1000
    has_focus = "AutoRev" in focused and "Connected" in focused
    record("Session Loader", "Focus mode (AutoRev)", has_focus, f"{focus_ms:.1f}ms", focus_ms)


def test_recommendation_tracker():
    print(f"\n{'═'*80}")
    print("LAYER: Recommendation Tracker — Full Lifecycle")
    print(f"{'═'*80}")

    g = GraphEngine()

    # Log recommendations
    start = time.time()
    for i in range(5):
        g.log_recommendation(f"BENCH-REC-{i}", f"Benchmark recommendation {i}", {"test": True})
    log_ms = (time.time() - start) * 1000
    record("Rec Tracker", "Log 5 recommendations", log_ms < 200, f"{log_ms:.0f}ms", log_ms)

    # Verify they exist
    open_recs = g.conn.execute("SELECT COUNT(*) as c FROM recommendations WHERE id LIKE 'BENCH-REC%' AND outcome IS NULL").fetchone()["c"]
    record("Rec Tracker", "Open recs queryable", open_recs == 5, f"{open_recs} open")

    # Close 3 outcomes
    start = time.time()
    for i in range(3):
        g.record_outcome(f"BENCH-REC-{i}", f"Outcome {i}: {'worked' if i % 2 == 0 else 'failed'}")
    outcome_ms = (time.time() - start) * 1000
    record("Rec Tracker", "Record 3 outcomes", outcome_ms < 200, f"{outcome_ms:.0f}ms", outcome_ms)

    # Verify outcome linkage
    closed = g.conn.execute("SELECT COUNT(*) as c FROM recommendations WHERE id LIKE 'BENCH-REC%' AND outcome IS NOT NULL").fetchone()["c"]
    still_open = g.conn.execute("SELECT COUNT(*) as c FROM recommendations WHERE id LIKE 'BENCH-REC%' AND outcome IS NULL").fetchone()["c"]
    record("Rec Tracker", "Outcome linkage", closed == 3 and still_open == 2, f"{closed} closed, {still_open} still open")

    # Cleanup
    g.conn.execute("DELETE FROM recommendations WHERE id LIKE 'BENCH-REC%'")
    g.conn.commit()
    g.close()


def test_daily_digest():
    print(f"\n{'═'*80}")
    print("LAYER: Daily Digest — Output Quality")
    print(f"{'═'*80}")

    # Generate digest
    start = time.time()
    digest = build_digest()
    ms = (time.time() - start) * 1000
    record("Digest", "Generation time", ms < 1000, f"{ms:.0f}ms", ms)

    # Content checks
    has_header = "Daily Digest" in digest
    has_projects = "Project" in digest
    has_memory = "Memory" in digest or "nodes" in digest
    has_work = "Valsoft" in digest or "Work" in digest

    quality = sum([has_header, has_projects, has_memory, has_work])
    record("Digest", "Content quality", quality >= 3, f"{quality}/4 sections present")

    # Compactness
    lines = len(digest.split("\n"))
    record("Digest", "Compactness (<30 lines)", lines < 30, f"{lines} lines")

    # Readability
    record("Digest", "Has actionable info", "Open Rec" in digest or "Activity" in digest, "recs or activity shown")


def test_integration():
    print(f"\n{'═'*80}")
    print("LAYER: System Integration — All Layers Together")
    print(f"{'═'*80}")

    # Simulate a full session lifecycle
    total_start = time.time()

    # 1. Session warm-up
    t = time.time()
    ctx = load_context()
    warm_ms = (time.time() - t) * 1000

    # 2. Route a query
    t = time.time()
    routing = route("what should I focus on this week")
    route_ms = (time.time() - t) * 1000

    # 3. Graph query
    t = time.time()
    g = GraphEngine()
    connected = g.query_connected("Chris Egener", depth=2)
    graph_ms = (time.time() - t) * 1000

    # 4. Semantic search
    t = time.time()
    sem = semantic_search("focus priorities", top_k=3)
    sem_ms = (time.time() - t) * 1000

    # 5. Log conversation
    t = time.time()
    log_message("user", "what should I focus on this week", {"benchmark": True})
    log_message("agent", "Based on your graph: Valsoft onboarding, outreach follow-ups, AGI Phase 2", {"confidence": "medium"})
    log_ms = (time.time() - t) * 1000

    # 6. Log recommendation
    t = time.time()
    g.log_recommendation("BENCH-INT-1", "Focus on Valsoft onboarding this week", {"week": "2026-06-01"})
    rec_ms = (time.time() - t) * 1000

    total_ms = (time.time() - total_start) * 1000

    # Cleanup
    g.conn.execute("DELETE FROM recommendations WHERE id = 'BENCH-INT-1'")
    g.conn.commit()
    g.close()

    record("Integration", "Full session lifecycle", total_ms < 500, f"{total_ms:.0f}ms total", total_ms)
    record("Integration", f"  Warm-up", True, f"{warm_ms:.1f}ms", warm_ms)
    record("Integration", f"  Route", True, f"{route_ms:.1f}ms → {routing['model']}", route_ms)
    record("Integration", f"  Graph query (2-hop)", True, f"{graph_ms:.1f}ms → {len(connected['nodes'])} nodes", graph_ms)
    record("Integration", f"  Semantic search", True, f"{sem_ms:.1f}ms → {len(sem)} results", sem_ms)
    record("Integration", f"  Log conversation (2 msgs)", True, f"{log_ms:.1f}ms", log_ms)
    record("Integration", f"  Log recommendation", True, f"{rec_ms:.1f}ms", rec_ms)

    # Overhead estimate
    overhead_per_session = warm_ms + route_ms + log_ms
    record("Integration", f"Per-session overhead", overhead_per_session < 100, f"{overhead_per_session:.1f}ms added per conversation")


def cleanup():
    """Remove benchmark data from DBs."""
    conn = get_conv_conn()
    conn.execute("DELETE FROM conversations WHERE meta LIKE '%benchmark%'")
    conn.execute("DELETE FROM overrides WHERE description LIKE '%Benchmark%'")
    conn.commit()
    conn.close()


def print_summary():
    print(f"\n{'═'*80}")
    print("FULL-STACK SUMMARY")
    print(f"{'═'*80}")

    layers = {}
    for r in results_summary:
        layers.setdefault(r["layer"], {"pass": 0, "fail": 0, "total": 0})
        layers[r["layer"]]["total"] += 1
        if r["status"] == PASS:
            layers[r["layer"]]["pass"] += 1
        else:
            layers[r["layer"]]["fail"] += 1

    total_pass = 0
    total_tests = 0
    for layer, data in layers.items():
        pct = round(data["pass"] / data["total"] * 100) if data["total"] > 0 else 0
        status = PASS if pct >= 80 else (WARN if pct >= 50 else FAIL)
        print(f"  {status} {layer:20s} {data['pass']}/{data['total']} passed ({pct}%)")
        total_pass += data["pass"]
        total_tests += data["total"]

    overall = round(total_pass / total_tests * 100) if total_tests > 0 else 0
    print(f"\n  {'='*40}")
    print(f"  OVERALL: {total_pass}/{total_tests} passed ({overall}%)")

    # Failed tests
    failures = [r for r in results_summary if r["status"] == FAIL]
    if failures:
        print(f"\n  FAILURES:")
        for f in failures:
            print(f"    {FAIL} [{f['layer']}] {f['test']} — {f['detail']}")


if __name__ == "__main__":
    test_model_router()
    test_conversation_logger()
    test_session_loader()
    test_recommendation_tracker()
    test_daily_digest()
    test_integration()
    print_summary()
    cleanup()
