---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_CODE_LEGACY_LAZY_IMPORT_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: CodeExecutionTool 顶层去耦合 exec_drivers；legacy import 仅 ALLOW 路径
scope_in: code.py lazy import；STATUS kickoff 计数
scope_out: 不删 apps/exec_drivers；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase code-legacy-lazy-import 启动纪要

| 项 | 决议 |
|----|------|
| `code.py` | 顶层不再 `import exec_drivers`；仅 ALLOW legacy fallback 内 lazy import |
| §91g | `get_exec_driver` 调用者仍为 code.py（ratchet 不变） |
| Q6 | **仍部分** |
