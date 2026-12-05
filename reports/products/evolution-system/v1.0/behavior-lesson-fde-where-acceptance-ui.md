---
doc_type: Report
doc_id: EVO_BEHAVIOR_FDE_WHERE_ACCEPTANCE
status: measurement
authority: evidence
created: 2026-12-05
purpose: EV20——「验收在哪看」答成有独立栏且可补保存；与真实 UI 不符
---

# 行为教训：交付计划核对对象是阶段步骤/ops/诚实锁

## 触发

问宣称边界/阶段/交付物/验收「在哪里看」→ 小朱说有「交付物栏」「验收那几行」，并说「补上再保存」❌

## 代码事实

- UI：展开 phase → step 标题 + `ops` 列表；可选 `summary.honesty_locks`  
- **无**「交付物」「验收口径」独立字段名  
- **无**阶段内编辑验收并保存的入口（仅手勾 / 重新生成）

## 修复

`deliveryPlanWhereToLookHowTo` + guide `where_phases_acceptance`
