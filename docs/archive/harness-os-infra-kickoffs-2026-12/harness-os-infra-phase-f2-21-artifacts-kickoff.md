---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_21_ARTIFACTS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-21——harness/artifacts 决议：ArtifactRegistry 留内核（keep-observe）
scope_in: 更新 F1 disposition 备注；BOUNDARY 说明；server/pipeline caller 确认
scope_out: 不宣称 Q3 达标；不物理迁出；不改版本化存储语义
owner: 朱向群
version: 1.0
---

# Phase F2-21 启动纪要 — artifacts/ArtifactRegistry keep-observe

> 规划：Phase F2 keep-observe 续。前置：F2-20 practice。对照：F2-14/20。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 现状 | harness 仅 `registry.py`（ArtifactRegistry / ArtifactRecord） |
| 处置 | **keep-observe**（非 relocate） |
| 理由 | 生产 caller 为 `server.py` 启动接线 + `execution/pipeline_prompt.py`；Pipeline 产物版本化存储属运行时机制，不是业务应用面 |
| 对照 | 与 F1 allowlist 中 `execution` / `observability` 同层意图 |

**验收**：F1 yaml/md 标注 keep-observe（F2-21 已决议）；BOUNDARY 写明「仅 ArtifactRegistry」；既有 import 路径不变。

## 2. 非本切片

- 迁入 `observability/` / `assembly/`（可远期 consolidate）  
- Artifact HTTP 产品化 / 跨租户清理策略  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
