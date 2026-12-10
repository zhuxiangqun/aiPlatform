---
doc_type: Decision
doc_id: ADR-HARNESS-TEAM-PACKAGE-2026-11-30
last_reviewed: 2026-11-30
status: accepted
authority: supporting
purpose: 批准 harness/team 顶层包——收敛根散落 team_*（Phase F2-1）
---

# ADR：harness.team 顶层包出生

## 背景

F1 迁移候选将根 `team_*.py` / `teamai_seed_export.py` 标为 **consolidate**。  
`check_layer_birth.py` 禁止未白名单 harness 顶层包。

## 决策

将 **`team`** 加入 `scripts/layer_birth_allowlist.yaml` → `harness_packages`。

## 理由（为何不是 apps.yaml）

1. Team harness 是平台协作/种子机制，非独立产品角色面。  
2. 收敛根散落文件，降低 harness 根噪音；实现仍属内核协调能力。  
3. 旧路径保留薄 shim，避免大爆炸改 caller。

## 后果

- 允许 `aiPlat-core/core/harness/team/`。  
- 根 `team_*.py` 变为兼容 re-export（F2 后续可删 shim）。  
- 不宣称整包迁 `core/apps`。

## 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 架构 Owner | 朱向群 | 2026-11-30 |
