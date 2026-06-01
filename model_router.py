#!/usr/bin/env python3
"""
Model Router — classifies tasks and recommends model tier.
Prevents over-spending on simple tasks.

Tiers:
  haiku   — summaries, formatting, classification, short replies ($0.25/1M in)
  sonnet  — default reasoning, drafting, analysis ($3/1M in)
  opus    — high-stakes decisions, architecture, Chris explicitly requests ($15/1M in)
"""

import sys
import re

HAIKU_SIGNALS = [
    r'\bsummar\w+\b', r'\bformat\w*\b', r'\bclassif\w+\b', r'\blist\b',
    r'\bextract\b', r'\bshort\b', r'\bquick\b', r'\bsimple\b',
    r'\byes or no\b', r'\btrue or false\b', r'\bcount\b', r'\brank\b',
    r'\btranslat\w+\b', r'\bspell\b', r'\bgrammar\b', r'\bfix this\b',
    r'\bwhat is\b', r'\bwho is\b', r'\bwhen is\b', r'\bwhere is\b',
]

OPUS_SIGNALS = [
    r'^opus:',
    r'\bopus\b',
    r'\bbusiness model\b',
    r'\bfull strategy\b',
    r'\blong.term\b',
    r'\bhigh.stakes\b',
    r'\bcritical decision\b',
    r'\blife.changing\b',
    r'\bcareer\b.*\bdecision\b',
    r'\barchitect\w*\b.*\bdesign\b',
    r'\bdesign\b.*\barchitect\w*\b',
    r'\bfull.stack\b',
    r'\bcomprehensive\b.*\breview\b',
    r'\bdeep.anal\w+\b',
]


def route(prompt: str) -> dict:
    p = prompt.lower().strip()

    if p.startswith("opus:"):
        return {"model": "opus", "reason": "explicit opus: prefix", "cost_tier": "high"}

    for pattern in OPUS_SIGNALS:
        if re.search(pattern, p):
            return {"model": "opus", "reason": f"matched: {pattern}", "cost_tier": "high"}

    haiku_hits = [pat for pat in HAIKU_SIGNALS if re.search(pat, p)]
    if haiku_hits and len(p) < 200:
        return {"model": "haiku", "reason": f"matched: {haiku_hits[0]}", "cost_tier": "low"}

    return {"model": "sonnet", "reason": "default reasoning tier", "cost_tier": "medium"}


def estimate_savings(messages_per_day: int = 30, haiku_pct: float = 0.4, opus_pct: float = 0.05) -> str:
    sonnet_pct = 1 - haiku_pct - opus_pct
    monthly_m = messages_per_day * 30 * 500 / 1_000_000  # millions of tokens
    without = monthly_m * 3.0
    with_r = monthly_m * haiku_pct * 0.25 + monthly_m * sonnet_pct * 3.0 + monthly_m * opus_pct * 15.0
    return f"Without routing: ${without:.2f}/mo | With routing: ${with_r:.2f}/mo | Savings: ${without - with_r:.2f}/mo"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    if sys.argv[1] == "--estimate":
        print(estimate_savings())
    else:
        result = route(" ".join(sys.argv[1:]))
        print(f"Model: {result['model']} | Tier: {result['cost_tier']} | Reason: {result['reason']}")
