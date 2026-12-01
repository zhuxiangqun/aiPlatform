---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_47_TRAINING_FINETUNE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-47——training 厚包整体迁至 apps/finetune；标 relocate-done
scope_in: 五文件迁出；harness shim；facade/evo/tests canonical
scope_out: 不删除 harness/training shim；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-47 启动纪要 — training → apps/finetune

> 规划：learning/evaluation 已 relocate-done；本切片将 `harness/training` 收敛到已有 `apps/finetune` 产品面。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `auto_trigger` + `distillation` + `full_training` + `rl_trainer` + `trajectory_scorer` → `apps/finetune` |
| 理由 | SFT/RL/蒸馏与轨迹评分属 Finetune 产品面；`apps/finetune` 已有 job/dataset/mlx |
| 兼容 | harness/training 对应薄 shim |
| 收口 | allowlist `training` → **relocate-done** |

**验收**：canonical import；shim 兼容；harness/training 无厚 `.py`；disposition 已更新。

## 2. 非本切片

- evo_compute / knowledge 厚包；批量删除 shim  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
