#!/usr/bin/env bash
# External Terminal: bump STATUS→320 after 319; last peel knife receipt.
# Prefer: after 319, if wiki already committed, this only bumps STATUS Q4 line.
# If 319 script already staged 320 files in one commit, this is a no-op STATUS bump commit.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_320.sh

python3 - <<'PY'
from pathlib import Path
p = Path("aiPlat-core/docs/ARCHITECTURE_STATUS.md")
t = p.read_text(encoding="utf-8")
t = t.replace("收据（319）", "收据（320）")
old = "kickoff **319**（wiki ontology generate/evolve/repair · rebuild · suggestions.generate）"
new = "kickoff **320**（wiki import/convert/batch/clean/seed/backfill/active-synthesis）"
if old not in t and "kickoff **320**" in t:
    print("STATUS already at 320")
else:
    if old not in t:
        raise SystemExit("STATUS 319 marker not found; abort")
    t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")
    print("STATUS bumped to 320")
PY

git add aiPlat-core/docs/ARCHITECTURE_STATUS.md
# 若 319 未带走这些文件则补收
git add -f \
  aiPlat-core/core/tests/unit/test_harness/test_wiki_import_convert_batch_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-wiki-import-convert-batch-session-note-kickoff.md \
  scripts/commit_session_peel_320.sh 2>/dev/null || true

if git diff --cached --quiet; then
  echo "nothing to commit for 320 (already in tree)"
  git log -1 --oneline
  exit 0
fi

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 320 wiki import/convert/batch notes

Session notes for import/convert/batch/clean/seed/backfill/
active-synthesis. Last wiki residual peel knife — stop.
EOF
)"
git status -sb
git log -1 --oneline
