---
doc_type: Report
doc_id: EVO_BEHAVIOR_FDE_AFTER_UPLOAD_NEXT
status: measurement
authority: evidence
created: 2026-12-05
updated: 2026-12-05
purpose: EV20 行为教训——已上传下一步被脑补成「计划已出」；修法为 intent:next_step 绑实况，非关键词穷举
---

# 行为教训：下一步跟页面 NextStep 实况，不穷举上传词

## 触发

1. 清除已载入 → 指路按钮 ✅  
2. 「我已经上传了文件，下面应该怎么做？」→ 假定计划已出 + 背进场 ❌  

## 错误修法（已弃）

再加一条 `after_upload_requirement`，用 when/about 穷举「上传/文件/已载入」——问法一变就漏，堆规则不可扩展。

## 正确修法

| 层 | 做法 |
|----|------|
| 实况 | 页面继续算 `deliveryPlanNextStep` |
| 协议 | `page_guides` 认 `intent: "next_step"`（粗意图线索） |
| 页面 | FDE 声明 `page_next_step` → `answer_from: 交付计划下一步` |
| 语料 | glossary「本页下一步」只写诚实边界 |

不在内核写 FDE/上传 if；不靠关键词包猜用户卡在哪一步。
