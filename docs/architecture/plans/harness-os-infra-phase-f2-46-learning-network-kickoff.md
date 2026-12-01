---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_46_LEARNING_NETWORK_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-46——learning 残留厚模块收口：agent_network/specialization/cmm → apps/learning；标 relocate-done
scope_in: 三文件迁出；harness shim；allowlist disposition 更新
scope_out: 不删除 harness/learning shim；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-46 启动纪要 — learning network leftovers + relocate-done

> 规划：F2-45 后仍余 agent_network / specialization / cmm；本切片收口并关闭 learning 迁出主线。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `agent_network` + `agent_specialization` + `cmm_graduation` → `apps/learning` |
| 理由 | Agent 网络分析、专长向量与 CMM 毕业属 Learning 产品面 |
| 收口 | `harness-f1-allowlist` 中 `learning` → **relocate-done**（shim 残留） |

**验收**：canonical import；shim 兼容；harness/learning 无厚 `.py`；disposition 已更新。

## 2. 非本切片

- training 包；knowledge 厚包；批量删除 harness shim  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
