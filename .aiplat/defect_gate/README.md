# Defect gate

Two unlock surfaces — do not conflate them:

| Surface | Artifact | Unlocks |
|---------|----------|---------|
| Local (Cursor hook / agents) | `receipt.json` after five-check review | `git push` / `gh pr create` |
| CI (required check **Zero-findings receipt**) | Non-author GitHub `APPROVED` review | Merge to `main` |

An author-signed `receipt.json` **does not** unlock CI. Forging five `pass` checks cannot satisfy the required status check.

## Local

```bash
# Touch-glob norm tips (P2; non-blocking)
python3 scripts/norm_checklist_for_diff.py

# After product commits; worktree clean aside from receipt
python3 scripts/defect_gate_validate.py --print-template > .aiplat/defect_gate/receipt.json
# Fill reviewed_at + norm_checklist_pass / arch_guard_pass / norm_ids_checked
# Keep status=pass and findings_count=0 only after a real review
python3 scripts/defect_gate_validate.py
```

- Dirty paths outside the receipt fail validation unless `--allow-dirty`.
- Emergency local bypass only: `AIPLAT_DEFECT_GATE=0` (ignored as unlock in CI independence).
- Norm fields STRICT by default. Soften with `AIPLAT_NORM_CHECKLIST_STRICT=0`.
- 架构守卫绿 ≠ 规范门通过。

## CI

```bash
python3 scripts/defect_gate_independence.py
```

With ≥2 human write collaborators, CI **automatically** requires an `APPROVED`
review from someone other than the PR author (`independent_review_mode`). Solo
maintainers pass without that Approve (not G3-guaranteed). If the collaborator
list is unknown, set `AIPLAT_DEFECT_GATE_REQUIRE_NON_AUTHOR_APPROVE=1` to force.
Workflow: `.github/workflows/defect-gate.yml` (also runs on `pull_request_review`).
