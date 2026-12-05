---
doc_type: Report
doc_id: EVO_BEHAVIOR_FDE_NO_INVENT_CLAIM_GP
status: measurement
authority: evidence
created: 2026-12-05
purpose: EV20——用户贴④画面后，把宣称边界脑补进 GP1–3，并外露步骤1/2/3 CoT
---

# 行为教训：贴文无字就说无落点；CoT 无冒号也要剥

## 触发

用户贴「④ 验证价值」POC/GP1–3 → 小朱外露「步骤1 分析关键约束…」且声称宣称边界应在 GP 文字里找 ❌

## 修复

- `_strip_consultant_cot` 兼容无冒号步骤头 /「可能角度」  
- 上报 `deliveryPlanPhaseOutline` + `honesty_locks` + `deliveryPlanClaimCheckHowTo`  
- guide：禁止脑补宣称边界∈GP  
