---
doc_type: Report
doc_id: EVO_BEHAVIOR_FDE_NEXT_NOT_GATE0
status: measurement
authority: evidence
created: 2026-12-05
purpose: EV20——有计划后问「下一步」被答成立刻进场锁定并把宣称边界塞 Profile；非 certified
---

# 行为教训：有计划的「下一步」≠ 立刻进场锁定

## 触发

1. 问「下一步我要做什么？」  
2. 小朱：下一步就是进场锁定 + 把粘贴的验收/宣称边界写进客户 Profile ❌  
3. 上轮刚说过：那些是验收口径，应落到计划阶段——本轮自相矛盾。

## 根因

- `deliveryPlanNextStep` 有计划时只写「展开 Gate0…」，易被读成「立刻去锁进场」。  
- 未区分 Profile 档案项 vs 计划阶段验收/宣称边界。

## 修复

- NextStep：先核对计划 → 再 Gate0；明示宣称边界进阶段、勿整段塞 Profile  
- Gate0 howTo / glossary / `page_next_step` append 同步诚实边界  
