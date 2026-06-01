#!/usr/bin/env python3
"""
Lightweight semantic search — TF-IDF + cosine similarity.
No torch, no external deps beyond numpy (already installed).
Good enough for <1000 nodes. Upgrade to sentence-transformers later if needed.
"""

import sys
import os
import json
import sqlite3
import numpy as np
import re
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from graph_engine import DB_PATH

def tokenize(text: str) -> list:
    return re.findall(r'\b[a-z]{2,}\b', text.lower())

def build_tfidf(docs: list) -> tuple:
    """Build TF-IDF matrix. Returns (matrix, vocab, doc_ids)."""
    tokenized = [tokenize(d) for d in docs]
    vocab = sorted(set(t for tokens in tokenized for t in tokens))
    vocab_idx = {w: i for i, w in enumerate(vocab)}
    N = len(docs)

    # TF
    tf = np.zeros((N, len(vocab)), dtype=np.float32)
    for i, tokens in enumerate(tokenized):
        counts = Counter(tokens)
        total = max(len(tokens), 1)
        for w, c in counts.items():
            if w in vocab_idx:
                tf[i, vocab_idx[w]] = c / total

    # IDF
    df = np.sum(tf > 0, axis=0)
    idf = np.log((N + 1) / (df + 1)) + 1

    matrix = tf * idf
    # Normalize
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1
    matrix = matrix / norms

    return matrix, vocab_idx, idf

def semantic_search(query: str, top_k: int = 5) -> list:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT id, type, label, meta FROM nodes").fetchall()
    conn.close()

    if not rows:
        return []

    docs = [f"{r[1]} {r[2]} {r[3]}" for r in rows]
    matrix, vocab_idx, idf = build_tfidf(docs)

    # Query vector
    qtokens = tokenize(query)
    qvec = np.zeros(len(vocab_idx), dtype=np.float32)
    qcounts = Counter(qtokens)
    for w, c in qcounts.items():
        if w in vocab_idx:
            qvec[vocab_idx[w]] = c / max(len(qtokens), 1) * idf[vocab_idx[w]]
    norm = np.linalg.norm(qvec)
    if norm > 0:
        qvec /= norm

    scores = matrix @ qvec
    top_idx = np.argsort(scores)[::-1][:top_k]

    return [
        {
            "id": rows[i][0],
            "type": rows[i][1],
            "label": rows[i][2],
            "meta": json.loads(rows[i][3]),
            "score": round(float(scores[i]), 3)
        }
        for i in top_idx if scores[i] > 0
    ]

if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "monetization revenue"
    results = semantic_search(query)
    for r in results:
        print(f"[{r['score']:.3f}] {r['id']} ({r['type']})")
