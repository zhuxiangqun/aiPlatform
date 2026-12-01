---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_41_EVAL_STANDARDS_YAML_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-41——补迁 standards_rules.yaml；evaluation 标 relocate-done（harness shim 残留）
scope_in: yaml 迁至 apps/evaluation；allowlist disposition 更新
scope_out: 不删除 harness/evaluation shim；不宣称 Q3 达标
owner: 朱向群
version: 1.0
---

# Phase F2-41 启动纪要 — standards_rules.yaml + evaluation relocate-done

> 规划：F2-40 后 harness/evaluation 仅剩 shim；本切片补迁 `standards_rules.yaml`（F2-37 遗漏），并关闭 evaluation 迁出主线。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `standards_rules.yaml` → `apps/evaluation/`（与 `standards_validator` 同目录） |
| 理由 | validator 用 `Path(__file__).parent / standards_rules.yaml`；yaml 留 harness 会断加载 |
| 收口 | `harness-f1-allowlist` 中 `evaluation` → **relocate-done**（shim 残留） |

**验收**：apps 侧 yaml 存在；harness 侧无厚 `.py`；disposition 已更新。

## 2. 非本切片

- 批量删除 harness shim；其它 keep-observe 厚包（knowledge/learning/…）另立切片  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
