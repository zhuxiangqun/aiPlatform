---
doc_type: Report
doc_id: EVO_BEHAVIOR_FDE_GENERATED_NE_DONE
status: measurement
authority: evidence
created: 2026-12-05
purpose: EV20——问「交付计划做完了吗」答「做完了」仅因已生成；非 certified
---

# 行为教训：已生成 ≠ 做完

## 触发

问「交付计划做完了吗？」→ 小朱「做完了」+ 核对/进场建议。后半可取；「做完了」过称。

## 根因

无「是否做完」实况字段；LLM 把 `deliveryPlanHasExisting` 读成做完。

## 修复

- `deliveryPlanDoneStatus`（含完成度%）  
- guide `delivery_plan_done` → 禁仅因有计划答「做完了」  
