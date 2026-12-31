---
name: defect-gate
description: >-
  Independent defect-first gate before claiming done, committing for merge,
  opening a PR, or pushing to a protected branch. Use when finishing
  implementation, creating a pull request, pushing feature work, or when the
  user asks for a zero-findings review receipt.
---

# Defect Gate (zero findings before PR)

Author-green tests and architecture health are not enough. Before claiming
done, opening a PR, or pushing merge-bound work, run an independent
defect-first review and write a machine-checkable **local** receipt.

Trust model:

- Local receipt unlocks Cursor `git push` / `gh pr create` only.
- CI **Zero-findings receipt**（G3）：有第二 human write collaborator →
  自动要求非作者 APPROVED；solo 仍允许自签（不算达标）。collaborator
  列表未知时可设 `AIPLAT_DEFECT_GATE_REQUIRE_NON_AUTHOR_APPROVE=1`
  （见 `scripts/defect_gate_independence.py`）。
- 作者自签 `receipt.json` 仍只服务本地 hook，不是「独立审查」证明。

## When this skill applies

- User asks to finish, ship, open a PR, create a PR, or push.
- Agent is about to say the change is complete.
- Hook or CI asks for a defect-gate receipt.

Do not skip because unit tests or `architecture_guard.sh` passed.

**架构守卫绿 ≠ 规范门通过。** Before or during the review, run the
touch_globs checklist tip (P2, non-blocking by default):

```bash
python3 scripts/norm_checklist_for_diff.py
# or machine-readable:
python3 scripts/norm_checklist_for_diff.py --json
```

Fill the three receipt fields after reading the checklist. Missing fields
fail validation by default; set `AIPLAT_NORM_CHECKLIST_STRICT=0` for warn-only.

## Review rules

Review the merge diff only (`git merge-base` → `HEAD`). Do not modify product
code during the review pass. Flag only defects introduced by the change.

Every finding needs a path and line. Severity: P0 / P1 / P2 / P3.

Answer all five checks with file:line evidence. Any "yes" is an open finding:

1. **old_fallback** — After the new branch, does older fallback / soft path still run and undo the rule?
2. **call_signatures** — Do all changed call sites still match callee signatures?
3. **failure_as_success** — Can a new failure / skip / deny status be treated as success by an older predicate?
4. **second_implementation** — Is there a second surface (other loop graph, Pi, duplicate API) that still lacks the same fix?
5. **self_certifying_health** — Would a new health / guard check still pass while the defect remains?

Findings cannot be closed by "my new tests cover it." Close only by fixing code
and re-reviewing to zero findings, or by adding a test that fails while the
defect remains and citing that test next to the finding.

## G3 modes & break-glass (quality-guarantee v1.1)

- **`independent_review_mode`**（有第二 write collaborator）：CI **自动**要求非作者 Approve 才算 G3 达标；自签合入 = 未保证。
- **`solo_maintainer_mode`**：允许自签，须在 note/posture 记 `solo_self_approved`；**不算** G3 达标。
- 敏感路径（`harness/**`、`policy_gate*`、`model_injection.py`、`api/routers/**`）审查须全覆盖，或显式 `scope: docs-only|non-sensitive`+理由；禁止「30% 文件」凑数。
- 紧急豁免见 `scripts/baselines/break_glass.schema.md`；禁止注释/删除守卫冒充豁免。
- 计划：`docs/architecture/plans/quality-guarantee-closed-loop.md`

## Receipt (required)

After a clean review, write:

`.aiplat/defect_gate/receipt.json`

Validate before PR / push:

```bash
python3 scripts/defect_gate_validate.py
```

Schema (must match exactly):

```json
{
  "schema": "aiplat.defect_gate.v1",
  "status": "pass",
  "findings_count": 0,
  "reviewed_at": "2026-10-18T00:00:00+08:00",
  "base_ref": "origin/main",
  "merge_base": "<git merge-base HEAD origin/main>",
  "diff_sha256": "<from --print-template; receipt file is excluded>",
  "head_sha": "<optional; informational only>",
  "checks": {
    "old_fallback": "pass",
    "call_signatures": "pass",
    "failure_as_success": "pass",
    "second_implementation": "pass",
    "self_certifying_health": "pass"
  },
  "findings": [],
  "reviewer": "agent",
  "note": "brief residual risk if any",
  "norm_checklist_pass": "not_applicable",
  "arch_guard_pass": false,
  "norm_ids_checked": [],
  "scope": "non-sensitive",
  "scope_reason": "why this PR is docs-only, non-sensitive, or fully reviewed"
}
```

Rules for the file:

- `status` must be `"pass"` and `findings_count` must be `0` to unlock PR/push.
- `diff_sha256` locks the merge diff **excluding** this receipt file. Fill it with
  `python3 scripts/defect_gate_validate.py --print-template` after the product
  commits exist and the worktree is clean aside from the receipt.
- Do not set `diff_sha256` equal to a commit SHA. A file inside a commit cannot
  contain that commit's SHA.
- Any later product commit changes the diff and invalidates the receipt.
- If findings remain, set `"status": "fail"`, list them under `findings`, and do not open a PR.
- **Norm gate (P2):** after `norm_checklist_for_diff.py`, set:
  - `norm_checklist_pass`: `true` | `false` | `not_applicable`
  - `arch_guard_pass`: `true` | `false` (true only after arch_guard green)
  - `norm_ids_checked`: matched `NORM-*` ids (may be `[]` when not_applicable)
  - STRICT by default; `AIPLAT_NORM_CHECKLIST_STRICT=0` makes missing fields WARNING only.
  - **Sensitive scope (Phase C / 修正 #4):** if the merge diff touches `harness/**`, `policy_gate*`, `model_injection.py`, or `api/routers/**`, set `scope=sensitive-full` and `scope_reason` (≥8 chars). Optional `sensitive_paths_reviewed` must list every sensitive path. Do not use `docs-only` / `non-sensitive` to skip those files. `AIPLAT_SENSITIVE_SCOPE_STRICT=0` is warn-only.

## Hard stops

- Do not claim the work is done while the receipt is missing, stale, or `fail`.
- Do not run `gh pr create` / push without a validated local pass receipt.
- Do not treat a local pass receipt as CI green — merge still needs non-author
  Approve when the repo has another write collaborator.
- Architecture guard green ≠ defect-gate pass.
- Architecture guard green ≠ norm checklist pass (`arch_guard_pass` vs `norm_checklist_pass`).
