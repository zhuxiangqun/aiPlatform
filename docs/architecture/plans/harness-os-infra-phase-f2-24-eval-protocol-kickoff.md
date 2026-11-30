---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_24_EVAL_PROTOCOL_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-24——evaluation 厚包子模块：eval_protocol → apps/evaluation
scope_in: eval_protocol 迁出；harness shim；facade/kb_eval/tests canonical；registry/CAPABILITIES 路径
scope_out: 不宣称 Q3 达标；不整包迁 harness/evaluation；不改协议语义
owner: 朱向群
version: 1.0
---

# Phase F2-24 启动纪要 — eval_protocol → apps/evaluation

> 规划：F2-22 厚包「按子模块立项」；F2-23 已迁 eval_runner/types/metrics。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 目标 | `eval_protocol.py` → `core/apps/evaluation/` |
| 理由 | 协议适配面属 Eval 产品交换形；与 runner 同包 |
| 兼容 | `harness/evaluation/eval_protocol` 薄 shim |
| 生产 | CoreFacade / kb_eval_ops / 单测 → canonical |

**验收**：`from core.apps.evaluation.eval_protocol import to_eval_protocol_v0`；shim 兼容；`test_eval_protocol_v0` 绿。

## 2. 非本切片

- code_review_gold / hallucination_tracker 等其余子模块  
- 与 `apps/eval` 服务树进一步合并  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
