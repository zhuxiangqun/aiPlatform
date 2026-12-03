---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_Q6_EXEC_BACKEND_HARNESS_HOME_KICKOFF
last_reviewed: 2026-12-03
status: archived
authority: supporting
purpose: Q6 — get_exec_backend 迁 harness；registry lazy driver；facade/integration 去 registry 直引
scope_in: core/harness/execution/exec_backend.py；registry 懒加载；CoreFacade/security_facade/integration/code 解析路径；registry import ratchet 收窄；单测
scope_out: 删除 apps/exec_drivers 树；APM 级 TTFT；不宣称 Q6 达标；物理双机
owner: 朱向群
version: 1.0
---

# Phase Q6-exec-backend-harness-home 启动纪要

| 项 | 决议 |
|----|------|
| `get_exec_backend` 唯一实现 | `core/harness/execution/exec_backend.py` |
| `apps/exec_drivers/registry` | 委托 + `_drivers()` 懒加载 |
| 生产 import ratchet | registry 直引仅保留 `code.py`（ALLOW→`get_exec_driver`） |
| Q6 | 仍「部分」；遗留：删光 exec_drivers、APM TTFT |
