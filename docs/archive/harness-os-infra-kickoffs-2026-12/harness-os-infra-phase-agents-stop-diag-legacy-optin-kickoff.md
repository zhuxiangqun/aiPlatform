---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_AGENTS_STOP_DIAG_LEGACY_OPTIN_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: agents.stop Session note；诊断 legacy exec 需 AIPLAT_DIAG_LEGACY_EXEC；§91g registry import ratchet
scope_in: agents.stop；diagnostics.exec/backends；check_legacy_exec_drivers
scope_out: 不宣称 Q4/Q6 达标
owner: 朱向群
version: 1.0
---

# Phase agents-stop + diag-legacy-optin 启动纪要

| 项 | 决议 |
|----|------|
| `agents.stop` | `note_external_resume(source=agents.stop)` |
| `/diagnostics/exec/backends` | legacy healthcheck 仅 `AIPLAT_DIAG_LEGACY_EXEC=1` |
| §91g | 新增 `legacy_exec_registry_imports` baseline |
| Q4/Q6 | **仍部分** |
