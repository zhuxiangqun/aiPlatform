---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_42_LEARNING_SKILLS_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-42——learning 厚包子模块：skill_*/playbook → apps/learning
scope_in: 五文件迁出；harness shim；evo_compute/facade/optimization canonical
scope_out: 不宣称 Q3 达标；不整包迁 harness/learning；不迁 training
owner: 朱向群
version: 1.0
---

# Phase F2-42 启动纪要 — learning skill cluster → apps/learning

> 规划：evaluation 已 relocate-done（F2-41）；本切片启动 learning 子模块迁出。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `skill_evolver` + `skill_generator` + `skill_curator` + `skill_simulator` + `playbook` → `apps/learning` |
| 理由 | Skill 演化/生成/策展/仿真与 Playbook 属 Learning 产品面（apps.yaml 已有 learning） |
| 兼容 | harness 对应薄 shim |
| 生产 | evo_compute / optimization / immune_memory / facade → canonical |

**验收**：canonical import；shim 兼容；相关单测绿。

## 2. 非本切片

- experience_vector / agent_refiner / kpi_tracker / training 包  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
