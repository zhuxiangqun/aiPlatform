#!/usr/bin/env bash
# External Terminal: commit kickoff 312 (object-set/link/interface)
# chmod before git add. Do not stage unrelated core_facade.py dirty.
# Run AFTER kickoff 311 is committed.
set -euo pipefail
cd "$(dirname "$0")/.."

chmod +x scripts/commit_session_peel_312.sh

# Sync STATUS/plan/README for 312 (idempotent-ish via rewrite below if needed)
python3 - <<'PY'
from pathlib import Path

status = Path("aiPlat-core/docs/ARCHITECTURE_STATUS.md")
t = status.read_text(encoding="utf-8")
t2 = t.replace("已结 min/F2 kickoff 收据（311）", "已结 min/F2 kickoff 收据（312）")
old_q4 = (
    "default-path 至 kickoff **311**（query-abstain validate/enforce/wiki/kb/materials · "
    "record-semantics.validate · unified-audit append/materialize · confidence validate/resolve）"
)
new_q4 = (
    "default-path 至 kickoff **312**（object-sets.where_expr · links.traverse · "
    "interfaces.check_compatibility）"
)
if old_q4 in t2:
    t2 = t2.replace(old_q4, new_q4)
elif "kickoff **312**" not in t2 and "kickoff **311**" in t2:
    t2 = t2.replace("kickoff **311**", "kickoff **312**（object-sets.where_expr · links.traverse · interfaces.check_compatibility；前序含 311 qac/audit/confidence）")
status.write_text(t2, encoding="utf-8")

plan = Path("docs/architecture/plans/harness-os-infra-managed-agents.md")
pt = plan.read_text(encoding="utf-8")
line = (
    "| 2026-12-03 | 1.6+fde-obj-link | **object-sets.where_expr + links.traverse + "
    "interfaces.check_compatibility→Session**；kickoff "
    "`…-fde-object-link-iface-session-note-kickoff.md` |\n"
)
needle = "| 2026-12-03 | 1.6+fde-qac-aud |"
if "1.6+fde-obj-link" not in pt and needle in pt:
    pt = pt.replace(needle, line + needle, 1)
    plan.write_text(pt, encoding="utf-8")

readme = Path("docs/archive/harness-os-infra-kickoffs-2026-12/README.md")
rt = readme.read_text(encoding="utf-8")
entry = (
    "- [`harness-os-infra-phase-fde-object-link-iface-session-note-kickoff.md`]"
    "(./harness-os-infra-phase-fde-object-link-iface-session-note-kickoff.md)\n"
)
anchor = (
    "- [`harness-os-infra-phase-fde-qac-audit-confidence-session-note-kickoff.md`]"
    "(./harness-os-infra-phase-fde-qac-audit-confidence-session-note-kickoff.md)\n"
)
if "fde-object-link-iface-session-note-kickoff" not in rt and anchor in rt:
    rt = rt.replace(anchor, anchor + entry, 1)
    readme.write_text(rt, encoding="utf-8")
print("docs synced for 312")
PY

git add \
  aiPlat-platform/apps/fde/api/object_set_routes.py \
  aiPlat-platform/apps/fde/api/link_traverse_routes.py \
  aiPlat-platform/apps/fde/api/interface_routes.py \
  aiPlat-core/core/tests/unit/test_harness/test_fde_object_link_iface_session_note.py \
  docs/archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-fde-object-link-iface-session-note-kickoff.md \
  docs/archive/harness-os-infra-kickoffs-2026-12/README.md \
  aiPlat-core/docs/ARCHITECTURE_STATUS.md \
  docs/architecture/plans/harness-os-infra-managed-agents.md \
  scripts/commit_session_peel_312.sh

git status -sb
git commit -m "$(cat <<'EOF'
feat(session): kickoff 312 object-set/link/iface notes

Wire note_external_resume on object-sets where-expr product probe,
links.traverse, and interfaces.check-compatibility.
EOF
)"
git status -sb
git log -1 --oneline
