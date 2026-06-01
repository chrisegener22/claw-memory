#!/bin/bash
# claw-memory installer
# Usage: curl -fsSL https://raw.githubusercontent.com/chrisegener22/claw-memory/main/install.sh | bash

set -e
DEST="$HOME/.openclaw/workspace/memory"
BASE="https://raw.githubusercontent.com/chrisegener22/claw-memory/main"

echo "Installing claw-memory to $DEST..."
mkdir -p "$DEST"

for f in graph_engine.py embeddings.py session_loader.py conversation_logger.py model_router.py daily_digest.py rec.py migrate.py; do
  curl -fsSL "$BASE/$f" -o "$DEST/$f"
  echo "  ✓ $f"
done

cd "$DEST" && python3 migrate.py
echo ""
echo "Done. Run: python3 $DEST/benchmark_full.py"
