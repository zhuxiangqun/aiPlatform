---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_FDE_DIAG_SLICE_APPROVE_SCORE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: FDE 四问/slice/sandbox + approvals + ontology score + record/workbench feedback 登记 Session
scope_in: fde.diagnostics.four_questions；fde.slice.offline_evaluate；fde.training.sandbox_create；platform.approvals.approve；ontology_editor.scoring.evaluate_batch；fde.record_semantics.validate_transition；workbench.feedback.submit；单测
scope_out: 不宣称 Q4 达标；跳过 jobs_api package 代理与纯 suite/gate
owner: 朱向群
version: 1.0
---

# Phase fde-diag-slice-approve-score-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.diagnostics.four_questions` | `note_external_resume` via CoreFacade |
| `fde.slice.offline_evaluate` | `note_external_resume` |
| `fde.training.sandbox_create` | `note_external_resume` |
| `platform.approvals.approve` | `note_external_resume` |
| `ontology_editor.scoring.evaluate_batch` | `note_external_resume` |
| `fde.record_semantics.validate_transition` | `note_external_resume` |
| `workbench.feedback.submit` | `note_external_resume` |
| 单测 | `test_fde_diag_slice_approve_score_session_note.py` |
| Q4 | **仍部分** |
