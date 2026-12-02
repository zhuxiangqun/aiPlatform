---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_EXTRACT_CONF_RFI_GATE_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: extraction apply / ECE train / raw-fact reconcile / gate-policy apply 登记 Session
scope_in: fde.extraction.arbitration/ontology.apply；fde.confidence.ece_train；fde.raw_fact_index.reconcile；governance.gate_policies.apply；单测
scope_out: 不宣称 Q4 达标
owner: 朱向群
version: 1.0
---

# Phase extract-conf-rfi-gate-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.extraction.arbitration.apply` / `ontology.apply` | `note_external_resume` via CoreFacade |
| `fde.confidence.ece_train` | `note_external_resume` |
| `fde.raw_fact_index.reconcile` | `note_external_resume` |
| `governance.gate_policies.apply` | `note_external_resume` |
| 单测 | `test_extract_conf_rfi_gate_session_note.py` |
| Q4 | **仍部分** |
