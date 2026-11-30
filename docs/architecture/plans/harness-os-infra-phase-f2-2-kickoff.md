---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_2_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: F2-2——删除根死影 integration.py（包路径已为准）
scope_in: 删除 harness/integration.py；CAPABILITIES/registry 路径改指向 integration 包；F1 勾销
scope_out: 不重构 integration/__init__.py；不迁 evolution_engine/media；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-2 启动纪要 — 根 integration.py 死影退休

> 规划：Phase F2。前置：F2-1 team consolidate。

## 1. 事实

| 项 | 证据 |
|----|------|
| 运行时模块 | `import core.harness.integration` → `harness/integration/__init__.py` |
| 根 `integration.py` | 与包 public 符号集合相同，但**从不被 import 加载**（包优先） |
| 处置 | **retire**（删除死影），非再搬一次 |

## 2. 本切片

1. 删除 `aiPlat-core/core/harness/integration.py`  
2. CAPABILITIES / `capability_registry.yaml` 路径改为 `harness/integration/`（或 `__init__.py`）  
3. F1 候选表勾销根 `integration.py`；STATUS#Q3 补证据  

**验收**：`python -c "from core.harness.integration import get_harness"`；相关冒烟/既有 import 路径无回归。

## 3. 非本切片

- 拆薄 `integration/__init__.py`  
- `evolution_engine.py` / `media_*.py` consolidate  

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
