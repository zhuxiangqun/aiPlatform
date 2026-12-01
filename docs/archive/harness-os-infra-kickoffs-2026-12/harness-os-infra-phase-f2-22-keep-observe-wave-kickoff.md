---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_22_KEEP_OBSERVE_WAVE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-22——剩余 keep-observe 顶层包一次性决议（非整季退出；不物理大爆炸迁出）
scope_in: F1 全表标注；薄包 BOUNDARY 补齐；厚包「季内观察/勿大爆炸」
scope_out: 不宣称 Q3 达标；不迁 knowledge/evaluation 等厚包；不做满季 F5
owner: 朱向群
version: 1.0
---

# Phase F2-22 启动纪要 — keep-observe 余波决议

> 规划：Phase F2。前置：F2-1..21（relocate + tools/practice/artifacts 等已决）。  
> 本切片把 **尚未单独立项** 的 keep-observe 顶层包一次写清处置，避免「继续」空转。

## 1. 已单独决议（本切片不重开）

| 包 | 决议 | Kickoff |
|----|------|---------|
| tools | keep-observe | F2-14 |
| practice | keep-observe | F2-20 |
| artifacts | keep-observe | F2-21 |
| integration | keep-observe | F2-2 |
| team | keep-observe | F2-1 |

## 2. 本切片决议 — 内核机制薄包（keep-observe）

| 包 | 理由（留内核） |
|----|----------------|
| `decision_shadow/` | Ollaya typed-decision 旁路骨架；默认 enabled=false；经 Facade；≠ 在线主路径 |
| `intervention/` | Howl 运行时干预；caller=`execution/loop` + diagnostics |
| `restatement/` | run_state 注入/合并；caller=loop + facade |
| `security/` | crisis/emotion/SLA/immune 横切门控；非独立产品角色面 |
| `named_workspace/` | 命名工作区分区/解析；横切隔离契约 |
| `scheduler/` | 调度机制 |
| `optimization/` | prompt/系统优化闭环基础设施 |
| `feedback_loops/` | 反馈环存储/推送基础设施 |

## 3. 本切片决议 — 厚包季内观察（keep-observe；勿大爆炸）

| 包 | 备注 |
|----|------|
| `evo_compute/` | 演化计算底座；有 BOUNDARY；远期按子模块立项 |
| `knowledge/` / `knowledge_pipeline/` / `ontology_engine/` | 知识机制厚；按子模块立项 |
| `evaluation/` / `learning/` / `training/` | 与 `apps/eval` / `apps/learning` 边界复核后再迁 |

**验收**：F1 yaml/md 对上表全部有 F2-22 标注；薄包 BOUNDARY 非空壳；`relocate-done` 数字不因本切片变化；Q3 仍「部分」。

## 4. 非本切片

- 满季 F5 / Q3 退出条件判定  
- knowledge / evaluation 物理迁出  
- CI 真主机 Q2  

## 5. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
