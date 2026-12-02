---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_GRAPH_GOV_PROMPT_EVAL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: create_graph_entity 三分支 + governance locate/fetch/write-preview + prompt.templates seed/release/auto-optimize/delete + eval.store create_set/task/bootstrap/calibrate + playbook.manifest Session notes
scope_in: fde.graph.entities.create（it-ops/data-gov/default）；fde.ontology.governance.locate|fetch|write_preview；prompt.templates.seed|release|auto_optimize|delete；eval.store.create_set|create_task|bootstrap_e3|calibrate_e4；misc.playbook.manifest；单测
scope_out: suite-gate；pipeline /run；prompts.run 主路径已剥；物理双机
owner: 朱向群
version: 1.0
---

# Phase graph-gov-prompt-eval-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.graph.entities.create`（三成功返回） | CoreFacade note |
| `fde.ontology.governance.locate` / `fetch` / `write_preview` | CoreFacade note |
| `prompt.templates.seed` / `release` / `auto_optimize` / `delete` | CoreFacade note |
| `eval.store.create_set` / `create_task` / `bootstrap_e3` / `calibrate_e4` | CoreFacade note |
| `misc.playbook.manifest` | CoreFacade note |
| 单测 | `test_graph_gov_prompt_eval_session_note.py` |
| Q4 | 已达标（物理双机非硬条件）；本切片继续 default-path peel |
