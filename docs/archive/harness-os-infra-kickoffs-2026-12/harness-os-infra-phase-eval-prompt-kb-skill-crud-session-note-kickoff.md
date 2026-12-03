---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_EVAL_PROMPT_KB_SKILL_CRUD_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: prompt_eval test-case CRUD + kb_eval sample CRUD + skill_evals suite/job Session notes
scope_in: eval.prompt_eval.test_case.create|update|delete；eval.kb_eval.sample.create|delete；eval.skill_evals.suite.upsert|ensure_builtin|delete；eval.skill_evals.job.create；单测
scope_out: jobs_api thin package /run；suite-gate；pipeline /run；prompts.run；物理双机
owner: 朱向群
version: 1.0
---

# Phase eval-prompt-kb-skill-crud-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `eval.prompt_eval.test_case.*` | CoreFacade note |
| `eval.kb_eval.sample.create` / `delete` | CoreFacade note |
| `eval.skill_evals.suite.upsert` / `ensure_builtin` / `delete` | CoreFacade note |
| `eval.skill_evals.job.create` | CoreFacade note |
| 单测 | `test_eval_prompt_kb_skill_crud_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
