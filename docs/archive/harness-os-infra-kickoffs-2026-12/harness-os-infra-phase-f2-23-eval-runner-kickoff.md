---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_23_EVAL_RUNNER_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-23——evaluation 厚包首个子模块：eval_runner/types/metrics → apps/evaluation
scope_in: 三文件迁出；harness shim；learning/eval/pipeline caller 改 canonical；registry 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改评测语义
owner: 朱向群
version: 1.0
---

# Phase F2-23 启动纪要 — eval_runner → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」。前置：`learning/manager` 已 import `core.apps.evaluation.eval_runner` 但文件缺失。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `eval_runner.py` + `eval_types.py` + `eval_metrics.py` → `core/apps/evaluation/` |
| 理由 | 评测执行面属 Eval 产品；修断链 import；厚包首刀，非大爆炸 |
| 兼容 | `harness/evaluation/{eval_runner,eval_types,eval_metrics}` 薄 shim |
| 生产 | learning / apps/eval service / pipeline_engine / loop → canonical |

**验收**：`from core.apps.evaluation.eval_runner import EvalRunner`；shim 兼容；相关单测绿。

## 2. 非本切片

- 其余 harness/evaluation/*（protocol/hallucination/…）  
- 与 `apps/eval` 服务树进一步合并  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
