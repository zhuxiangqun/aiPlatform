---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_EVAL_VIEW_SCENARIO_PROMPT_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: runs_eval/skill_eval/view/scenario/worksheet/ece/wake-stop/prompt upsert 登记 Session
scope_in: eval.runs.evaluate/evidence_diff；eval.wake_agent.stop；eval.skill_evals.suggest/compare；eval.store.migrate_code_review_gold/worksheet_pack_generate；ontology_editor.view/scenario.upsert；fde.confidence.ece_train_product；fde.slo.product.evaluate_alerts；prompt.templates.upsert；单测
scope_out: 不宣称 Q4 达标；跳过 jobs_api package、builder 薄代理、onboarding 纯配置、suite/gate、fde_ingest 纯映射、extraction（已有 _note_extract）
owner: 朱向群
version: 1.0
---

# Phase eval-view-scenario-prompt-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `eval.runs.evaluate` / `eval.runs.evidence_diff` | CoreFacade note |
| `eval.wake_agent.stop` | CoreFacade note |
| `eval.skill_evals.suggest` / `compare` | CoreFacade note |
| `eval.store.migrate_code_review_gold` / `worksheet_pack_generate` | CoreFacade note |
| `ontology_editor.view.upsert` / `scenario.upsert` | CoreFacade note |
| `fde.confidence.ece_train_product` / `fde.slo.product.evaluate_alerts` | CoreFacade note |
| `prompt.templates.upsert` | CoreFacade note |
| 单测 | `test_eval_view_scenario_prompt_session_note.py` |
| Q4 | **仍部分** |
