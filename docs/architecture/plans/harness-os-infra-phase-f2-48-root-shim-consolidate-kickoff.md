---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_48_ROOT_SHIM_CONSOLIDATE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-48——root team_*/media_*/evolution_engine callers 改走 canonical；consolidate 收口
scope_in: 测试/调用方 import 改写；allowlist consolidate→relocate-done；shim 保留
scope_out: 不删除 root shim；不迁 evo_compute/knowledge；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-48 启动纪要 — root shim consolidate 收口

> 规划：F2-47 后产品厚包（evaluation/learning/training）已 relocate-done。  
> 本切片收口 F1 `consolidate` 项：根 shim 调用方改走 canonical。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `team_*` → `harness.team.*`；`media_*` → `apps.multimodal.*`；`evolution_engine` → `evo_compute.evolution_engine` |
| 理由 | 根 shim 仅为兼容；生产/测试应走 SSOT 路径 |
| 兼容 | 根文件继续留 Compat shim |
| 收口 | allowlist consolidate 项 → **relocate-done** |

**验收**：无生产/测试再直引根 shim 路径（shim 文件自身除外）；disposition 已更新。

## 2. 非本切片

- 删除根 shim  
- `evo_compute` / `knowledge` / `knowledge_pipeline` / `ontology_engine` 物理迁出（仍 keep-observe）  

## 3. 产品波次状态（对照）

| 包 | 状态 |
|----|------|
| evaluation | relocate-done（F2-23..41） |
| learning | relocate-done（F2-42..46） |
| training | relocate-done（F2-47→finetune） |
| root consolidate | relocate-done（F2-48） |

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
