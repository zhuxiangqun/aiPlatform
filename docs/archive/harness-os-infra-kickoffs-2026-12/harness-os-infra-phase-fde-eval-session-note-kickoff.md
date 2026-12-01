---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_FDE_EVAL_SESSION_NOTE_KICKOFF
last_reviewed: 2026-12-02
status: archived
authority: supporting
purpose: FDE actions/package/sim/e2e + arena/wake + kb_eval 登记 Session
scope_in: fde.actions.execute；fde.package.start；fde.simulation.run；fde.e2e_verification；eval.arena.run；eval.wake_agent.start；eval.kb_eval.run；单测
scope_out: 不宣称 Q4 达标；禁 platform→harness 直 import
owner: 朱向群
version: 1.0
---

# Phase fde-eval-session-note 启动纪要

| 项 | 决议 |
|----|------|
| `fde.actions.execute` | `note_external_resume` via CoreFacade |
| `fde.package.start` / `fde.simulation.run` / `fde.e2e_verification` | `note_external_resume` |
| `eval.arena.run` / `eval.wake_agent.start` | `note_external_resume` |
| `eval.kb_eval.run` | `note_external_resume` |
| 单测 | `test_fde_eval_session_note.py` |
| Q4 | **仍部分** |
