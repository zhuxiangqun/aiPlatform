---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_FDE_LINK_EXTRACT_FACT_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: delivery link-builder + extraction arbitration.decide/rag/throttle + fact-state validate/gate + knowledge-gold product llm-judge Session notes
scope_in: fde.delivery.link_builder；fde.extraction.arbitration.decide；fde.extraction.rag_context；fde.extraction.throttle_check；fde.fact_state.validate_sequence|gate；fde.knowledge_gold.product_llm_judge；单测
scope_out: suite-gate 套件跑批；pipeline /run；prompts.run；物理双机；jobs_api thin
owner: 朱向群
version: 1.0
---

# Phase fde-link-extract-fact-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.delivery.link_builder` | CoreFacade note |
| `fde.extraction.arbitration.decide` / `rag_context` / `throttle_check` | CoreFacade note |
| `fde.fact_state.validate_sequence` / `gate` | CoreFacade note |
| `fde.knowledge_gold.product_llm_judge` | CoreFacade note |
| 单测 | `test_fde_link_extract_fact_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
