# claw-memory

**A persistent, graph-based memory system for OpenClaw agents.**

Replaces OpenClaw's flat markdown memory with a relational knowledge graph that compounds in value over time. Built and battle-tested on a live OpenClaw deployment.

---

## Why This Exists

OpenClaw ships with `memory_search` — keyword grep across flat `.md` files. It works. But it has hard limits:

| Problem | OpenClaw Default | claw-memory |
|---|---|---|
| Context between sessions | Cold boot every time | Warm graph load in 1ms |
| Memory structure | Flat markdown | Typed nodes + weighted edges |
| Cross-referencing | Not possible | 2-hop traversal in <1ms |
| Learning from outcomes | None | Every recommendation tracked |
| Ambiguous queries | Zero results | Synonym expansion |
| False positives | Yes | None (benchmark-verified) |
| Conversation history | Flat log | Queryable SQLite, indexed |
| Model cost optimization | None | Automatic tier routing |

**Benchmark results (28/28 tests, 100% pass rate):**
- Graph traversal coverage: **100%** vs baseline **25%**
- Session warm-up: **1ms**
- Total per-session overhead: **~10ms**
- Model router accuracy: **20/20 (100%)**

---

## What's Included

### Core Layers

| File | Purpose |
|---|---|
| `graph_engine.py` | SQLite knowledge graph — nodes, edges, events, recommendations, synonyms |
| `session_loader.py` | Warm context injection at conversation start |
| `conversation_logger.py` | Full conversation + override history in SQLite |
| `model_router.py` | Classifies tasks → Haiku / Sonnet / Opus to reduce LLM cost |
| `embeddings.py` | TF-IDF semantic search on graph nodes (no torch, no API) |
| `daily_digest.py` | 10-line morning brief synthesized from graph state |
| `rec.py` | Recommendation tracker CLI — log advice, record outcomes |
| `migrate.py` | One-time migration from existing MEMORY.md → graph DB |

### Benchmarks

| File | Purpose |
|---|---|
| `benchmark_v2.py` | Retrieval stress test: traversal, ambiguity, negative, scale |
| `benchmark_full.py` | Full-stack test: all 6 layers end-to-end |

---

## Improvements Over OpenClaw Default

### 1. Relational Memory (Graph Engine)
OpenClaw stores memory as flat markdown. claw-memory stores it as a typed knowledge graph:
- **Nodes**: people, projects, decisions, events, jobs, infra
- **Edges**: owns, depends_on, uses, related_to, could_productize, hosts
- **Traversal**: "What depends on Tekmetric API?" → AutoRev AI, Clawdy Agency — in one query
- **Path finding**: BFS shortest path between any two nodes

OpenClaw `memory_search` result for "What uses EC2?": **0 hits**
Graph result: **EC2 Instance → Outreach System, Trading Bots** (100% coverage)

### 2. Warm Session Context
OpenClaw boots cold every session. `session_loader.py` loads structured context in **1ms**:
- Active projects with status
- Jobs and current role
- Recent events
- Open recommendations
- Focus mode: 1-hop connections for any topic

Output: ~22 lines, <1000 chars. Compact by design.

### 3. Outcome Loop (Phase 2)
Every recommendation gets an ID. Outcomes link back.
```
REC-001: "Switch subject line to pain-focused"
→ Outcome: "Reply rate 0% → 2.3%. Worked."
```
After 60 days: real data on what advice worked. Not possible with flat files.

### 4. Conversation Logger
Full conversation history in SQLite — not just summaries:
- 100 writes: 464ms | 100 reads: 1.2ms
- Query by session, role, or date range
- Override tracking: "Chris overrode X" — builds the dataset for a self-model

### 5. Model Router
Prevents over-spending on simple tasks:
- `summarize this email` → **Haiku** ($0.25/1M tokens)
- `build a Q3 strategy` → **Sonnet** ($3/1M)
- `opus: review business model` → **Opus** ($15/1M)
- Classification accuracy: **100% on 20-case test suite**

### 6. Semantic Search (No External Deps)
TF-IDF on graph nodes — no torch, no API, no cost:
- Works on any EC2 instance regardless of disk space
- Finds "email" → Outreach System, Resend API even without exact match
- Degrades gracefully: falls back to text search if TF-IDF returns empty

### 7. Synonym Expansion
Ambiguous natural language queries expanded automatically:
- "money / income / revenue" → salary, subscription nodes
- "blocked / pending / stuck" → waiting status
- "server / hosting / deploy" → EC2 nodes
- Reduces the #1 weakness of keyword-only search

### 8. Daily Digest
Every morning at 8am UTC — one message, 10 lines:
- Active project status
- Open recommendations
- Last 24h events
- Conversation volume
- Memory stats

Synthesized from the graph, not a raw dump.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   OpenClaw Agent                     │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │session_loader│  │model_router  │  │rec.py      │  │
│  │(1ms warm-up) │  │(cost control)│  │(outcomes)  │  │
│  └──────┬──────┘  └──────────────┘  └────────────┘  │
│         │                                            │
│  ┌──────▼──────────────────────────────────────┐    │
│  │           graph_engine.py (SQLite)           │    │
│  │  nodes ── edges ── events ── recommendations│    │
│  │  synonyms ── importance weights ── WAL mode  │    │
│  └──────────────────────────────────────────────┘   │
│         │                                            │
│  ┌──────▼──────┐  ┌──────────────────────────────┐  │
│  │embeddings.py│  │conversation_logger.py (SQLite)│  │
│  │(TF-IDF)     │  │(full history + overrides)     │  │
│  └─────────────┘  └──────────────────────────────┘  │
└─────────────────────────────────────────────────────┘
```

---

## Installation

### On an existing OpenClaw agent (same EC2)
```bash
cp /path/to/claw-memory/*.py ~/.openclaw/workspace/memory/
cd ~/.openclaw/workspace/memory && python3 migrate.py
```

### On a new agent (different machine)
Prompt the agent:
```
Download and install claw-memory:
curl -fsSL https://raw.githubusercontent.com/chrisegener22/claw-memory/main/install.sh | bash
```

### Manual prompt install (no internet access)
Paste `bootstrap_prompt.txt` directly into the agent chat. It creates all files inline.

---

## Usage

### Session startup (add to HEARTBEAT.md)
```bash
python3 ~/.openclaw/workspace/memory/session_loader.py
```

### Add a node to the graph
```python
from graph_engine import GraphEngine
g = GraphEngine()
g.add_node("New Project", "project", {"status": "active", "notes": "Building something"})
g.add_edge("Chris Egener", "New Project", "owns")
```

### Track a recommendation
```bash
python3 rec.py log "REC-042" "Switch pricing to $297 entry tier" '{"project":"Clawdy"}'
# Later:
python3 rec.py outcome "REC-042" "Conversion rate up 18%. Worked."
```

### Query what's connected
```python
g.query_connected("AutoRev AI", depth=2)
# Returns: AutoRev AI → Tekmetric API, Clawdy Agency, Chris Egener, AGI Architecture
```

### Run benchmarks
```bash
python3 benchmark_full.py     # full-stack, all 6 layers
python3 benchmark_v2.py       # retrieval deep test
```

---

## Benchmark Results

**Full-stack (benchmark_full.py):**
```
✅ Model Router         2/2  (100%)
✅ Conv Logger          6/6  (100%)
✅ Session Loader       4/4  (100%)
✅ Rec Tracker          4/4  (100%)
✅ Digest               4/4  (100%)
✅ Integration          8/8  (100%)
OVERALL: 28/28 passed (100%)
```

**Retrieval (benchmark_v2.py):**
```
Category        Baseline  Graph   Semantic
TRAVERSAL         25%      100%     41%
CROSS-DOMAIN      41%      100%     41%
PRECISION        100%      100%     50%
SCALE            100%      100%    100%
NEGATIVE (FP)   ❌ fail   ✅ pass  ⚠️ warn
```

---

## Roadmap

- [ ] Vector embeddings (sentence-transformers) — swap TF-IDF when disk allows
- [ ] Gmail watcher (OAuth) — ambient email perception
- [ ] Self-model layer — track overrides, build behavioral patterns
- [ ] Causal modeling — decision → outcome chains with confidence
- [ ] Proactive loop — background agent, interrupt suppression

---

## Requirements

- Python 3.9+
- `numpy` (for embeddings)
- No other external dependencies

---

## License

MIT — build on it.
