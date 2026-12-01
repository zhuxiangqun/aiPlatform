---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_EXEC_DRIVERS_DIRECT_RATCHET_KICKOFF
last_reviewed: 2026-12-01
status: archived
authority: supporting
purpose: Q6 — 直 import Local/Docker/SSH ExecDriver 纳入 §91g ratchet
scope_in: check_legacy_exec_drivers 扩面；direct_imports baseline；STATUS Q6
scope_out: 不删 apps/exec_drivers；不宣称 Q6 达标
owner: 朱向群
version: 1.0
---

# Phase exec-drivers-direct-ratchet 启动纪要

| 项 | 决议 |
|----|------|
| §91g | 除 `get_exec_driver` 外，直 import `*ExecDriver` 亦不可新增 |
| 白名单 | `security_evidence/handler.py`（行为断言） |
| Q6 | **仍部分**（树仍在；APM TTFT 仍非本切片） |
