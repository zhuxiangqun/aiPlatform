---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_EVAL_STORE_GATES_ACL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: eval.store gate-e5/preannotate/adjudicate/lock-v0/gate-g2a/g2c-retest/g2c-report/reports.compare + graph ACL preview Session notes
scope_in: eval.store.gate_e5|preannotate|adjudicate|lock_v0|gate_g2a|g2c_retest|g2c_report|reports_compare；fde.graph.acl.preview；单测
scope_out: suite-gate；pipeline /run；prompts.run；物理双机；jobs_api thin
owner: 朱向群
version: 1.0
---

# Phase eval-store-gates-acl-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `eval.store.gate_e5` / `preannotate` / `adjudicate` | CoreFacade note |
| `eval.store.lock_v0` / `gate_g2a` | CoreFacade note |
| `eval.store.g2c_retest` / `g2c_report` / `reports_compare` | CoreFacade note |
| `fde.graph.acl.preview` | CoreFacade note |
| 单测 | `test_eval_store_gates_acl_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
