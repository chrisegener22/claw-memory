#!/usr/bin/env python3
"""
Benchmark V2 — Deep stress test: graph vs baseline vs semantic.
Tests: traversal, multi-hop, ambiguity, temporal, missing data, scale.
"""

import sys
import os
import json
import time
sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import GraphEngine
from embeddings import semantic_search

MEMORY_MD = os.path.join(os.path.dirname(__file__), "..", "MEMORY.md")


def baseline_search(query: str) -> dict:
    start = time.time()
    with open(MEMORY_MD) as f:
        lines = f.read().split("\n")
    tokens = query.lower().split()
    hits = [{"line": i+1, "text": l.strip()[:120]} for i, l in enumerate(lines) if any(t in l.lower() for t in tokens)]
    return {"method": "baseline", "hits": len(hits), "results": hits[:10], "ms": round((time.time()-start)*1000, 2)}


def graph_search(query: str) -> dict:
    start = time.time()
    g = GraphEngine()
    text_hits = g.search(query)
    connected = {}
    all_connected_ids = set()
    for hit in text_hits[:3]:
        conn = g.query_connected(hit["id"], depth=2)
        connected[hit["id"]] = list(conn["nodes"].keys())
        all_connected_ids.update(conn["nodes"].keys())
        for edge in conn["edges"]:
            connected.setdefault(hit["id"]+"_edges", [])
            connected[hit["id"]+"_edges"].append(f"{edge['source']}→{edge['relation']}→{edge['target']}")
    g.close()
    return {
        "method": "graph", "hits": len(text_hits),
        "results": [{"id": h["id"], "type": h["type"]} for h in text_hits[:10]],
        "connected_ids": list(all_connected_ids),
        "connection_count": len(all_connected_ids),
        "edges_traced": connected,
        "ms": round((time.time()-start)*1000, 2)
    }


def semantic_bench(query: str) -> dict:
    start = time.time()
    results = semantic_search(query, top_k=5)
    return {
        "method": "semantic", "hits": len(results),
        "results": [{"id": r["id"], "score": r["score"]} for r in results],
        "ms": round((time.time()-start)*1000, 2)
    }


# ── TEST BATTERY ──────────────────────────────────────────────────────────────

TESTS = [
    # Category 1: Traversal — graph should win
    {"cat": "TRAVERSAL", "name": "2-hop: What does Chris's outreach depend on?",
     "query": "Chris", "expected": ["Chris Egener", "Outreach System", "Resend API", "EC2 Instance"],
     "test": "Can it reach Resend API from Chris in 2 hops?"},

    {"cat": "TRAVERSAL", "name": "Reverse: What uses EC2?",
     "query": "EC2", "expected": ["EC2 Instance", "Outreach System", "Trading Bots"],
     "test": "Can it find all things hosted on EC2?"},

    {"cat": "TRAVERSAL", "name": "Dependency chain: AutoRev → Tekmetric → ?",
     "query": "Tekmetric", "expected": ["Tekmetric API", "AutoRev AI"],
     "test": "Can it trace what depends on Tekmetric?"},

    # Category 2: Ambiguous natural language
    {"cat": "AMBIGUOUS", "name": "What am I working on?",
     "query": "active working",
     "expected": ["Outreach System", "Clawdy AI Agency", "AGI Architecture"],
     "test": "Finds active projects without exact keyword match?"},

    {"cat": "AMBIGUOUS", "name": "How do I make money?",
     "query": "income money salary",
     "expected": ["Valsoft/Jazzware", "LOCAL Public Eatery", "Clawdy AI Agency"],
     "test": "Connects jobs + business to revenue question?"},

    {"cat": "AMBIGUOUS", "name": "What APIs am I waiting on?",
     "query": "waiting pending approval",
     "expected": ["Tekmetric API", "AutoRev AI"],
     "test": "Finds blocked items by status?"},

    # Category 3: Cross-domain reasoning
    {"cat": "CROSS-DOMAIN", "name": "Clawdy ↔ AutoRev ↔ AGI connection",
     "query": "AGI Architecture",
     "expected": ["AGI Architecture", "Clawdy AI Agency", "AutoRev AI"],
     "test": "Can it surface could_productize edges?"},

    {"cat": "CROSS-DOMAIN", "name": "Trading + Kraken connection",
     "query": "trading",
     "expected": ["Trading Bots", "Kraken API"],
     "test": "Finds infra dependency for trading?"},

    # Category 4: Negative tests — things that DON'T exist
    {"cat": "NEGATIVE", "name": "Search for nonexistent: 'Stripe payments'",
     "query": "Stripe payments",
     "expected": [],
     "test": "Returns empty, not hallucinated results?"},

    {"cat": "NEGATIVE", "name": "Search for nonexistent: 'mobile app iOS'",
     "query": "mobile app iOS",
     "expected": [],
     "test": "No false positives?"},

    # Category 5: Precision — exact vs fuzzy
    {"cat": "PRECISION", "name": "Exact: Resend",
     "query": "Resend",
     "expected": ["Resend API"],
     "test": "Exact match, no noise?"},

    {"cat": "PRECISION", "name": "Fuzzy: paper trading",
     "query": "paper",
     "expected": ["Trading Bots"],
     "test": "Finds paper mode in meta?"},

    # Category 6: Scale simulation — add 50 temp nodes, re-query
    {"cat": "SCALE", "name": "After 50 extra nodes: still fast?",
     "query": "outreach",
     "expected": ["Outreach System", "Resend API"],
     "test": "Performance with larger graph?"},
]


def score(results, expected, method):
    result_ids = set()
    for r in results:
        if isinstance(r, dict):
            rid = r.get("id", r.get("text", ""))
            result_ids.add(rid)

    if not expected:
        # Negative test — success if no results
        false_pos = len(result_ids)
        return {"expected": 0, "found": 0, "false_positives": false_pos, "pass": false_pos == 0}

    found = sum(1 for e in expected if any(e.lower() in rid.lower() for rid in result_ids))
    return {"expected": len(expected), "found": found, "pct": round(found/len(expected)*100)}


def run():
    g = GraphEngine()

    # Scale test: add 50 temp nodes
    for i in range(50):
        g.add_node(f"_bench_node_{i}", "benchmark", {"idx": i, "data": f"benchmark test node {i}"})
    g.close()

    print("=" * 80)
    print("BENCHMARK V2: Comprehensive Stress Test")
    print("=" * 80)

    totals = {"baseline": {"score": 0, "ms": 0}, "graph": {"score": 0, "ms": 0, "connections": 0}, "semantic": {"score": 0, "ms": 0}}
    categories = {}
    n = 0

    for test in TESTS:
        cat = test["cat"]
        categories.setdefault(cat, {"baseline": 0, "graph": 0, "semantic": 0, "count": 0})
        categories[cat]["count"] += 1

        print(f"\n{'─'*80}")
        print(f"[{cat}] {test['name']}")
        print(f"Query: \"{test['query']}\" | Test: {test['test']}")
        print(f"Expected: {test['expected']}")

        b = baseline_search(test["query"])
        gr = graph_search(test["query"])
        sem = semantic_bench(test["query"])

        b_score = score(b["results"], test["expected"], "baseline")
        gr_score = score(gr["results"] + [{"id": cid} for cid in gr.get("connected_ids", [])], test["expected"], "graph")
        sem_score = score(sem["results"], test["expected"], "semantic")

        if test["expected"]:
            print(f"  BASELINE:  {b_score['pct']}% ({b_score['found']}/{b_score['expected']}) | {b['hits']} raw hits | {b['ms']}ms")
            print(f"  GRAPH:     {gr_score['pct']}% ({gr_score['found']}/{gr_score['expected']}) | {gr['hits']} direct + {gr['connection_count']} connected | {gr['ms']}ms")
            print(f"  SEMANTIC:  {sem_score['pct']}% ({sem_score['found']}/{sem_score['expected']}) | {sem['hits']} hits | {sem['ms']}ms")
            categories[cat]["baseline"] += b_score["pct"]
            categories[cat]["graph"] += gr_score["pct"]
            categories[cat]["semantic"] += sem_score["pct"]
            totals["baseline"]["score"] += b_score["pct"]
            totals["graph"]["score"] += gr_score["pct"]
            totals["semantic"]["score"] += sem_score["pct"]
        else:
            b_fp = len(b["results"])
            gr_fp = gr["connection_count"]
            sem_fp = len([r for r in sem["results"] if r["score"] > 0.1])
            b_status = "✅ PASS" if b_fp == 0 else f"❌ FAIL — {b_fp} false positives"
            gr_status = "✅ PASS" if gr["hits"] == 0 else f"❌ FAIL — {gr['hits']} false positives"
            sem_status = "✅ PASS" if sem_fp == 0 else f"⚠️  {sem_fp} low-confidence hits"
            print(f"  BASELINE:  {b_status} | {b['ms']}ms")
            print(f"  GRAPH:     {gr_status} | {gr['ms']}ms")
            print(f"  SEMANTIC:  {sem_status} | {sem['ms']}ms")

        # Show graph edges if any (the unique value)
        if gr.get("edges_traced"):
            for node, edges in gr["edges_traced"].items():
                if "_edges" in str(node):
                    print(f"  📊 Edges: {', '.join(edges[:5])}")

        totals["baseline"]["ms"] += b["ms"]
        totals["graph"]["ms"] += gr["ms"]
        totals["graph"]["connections"] += gr.get("connection_count", 0)
        totals["semantic"]["ms"] += sem["ms"]
        n += 1

    # Cleanup bench nodes
    g2 = GraphEngine()
    g2.conn.execute("DELETE FROM nodes WHERE type = 'benchmark'")
    g2.conn.commit()
    g2.close()

    # Category summaries
    print(f"\n{'=' * 80}")
    print("CATEGORY BREAKDOWN")
    print(f"{'=' * 80}")
    for cat, data in categories.items():
        c = max(data["count"], 1)
        print(f"  {cat:15s} | Baseline: {data['baseline']//c}% | Graph: {data['graph']//c}% | Semantic: {data['semantic']//c}%")

    print(f"\n{'=' * 80}")
    print("OVERALL")
    print(f"{'=' * 80}")
    tests_with_expected = sum(1 for t in TESTS if t["expected"])
    te = max(tests_with_expected, 1)
    print(f"  BASELINE:  Avg coverage: {totals['baseline']['score']//te}% | Avg speed: {totals['baseline']['ms']/n:.1f}ms")
    print(f"  GRAPH:     Avg coverage: {totals['graph']['score']//te}% | Avg speed: {totals['graph']['ms']/n:.1f}ms | Total connections: {totals['graph']['connections']}")
    print(f"  SEMANTIC:  Avg coverage: {totals['semantic']['score']//te}% | Avg speed: {totals['semantic']['ms']/n:.1f}ms")
    print(f"\n  🏆 Graph unique value: {totals['graph']['connections']} cross-references that baseline/semantic CANNOT produce")


if __name__ == "__main__":
    run()
