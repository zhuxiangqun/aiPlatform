---
doc_type: Report
doc_id: EVO_BEHAVIOR_FDE_CLEAR_UPLOAD
status: measurement
authority: evidence
created: 2026-12-04
purpose: EV20 行为教训草案——小朱答「可删」却不指路画面按钮；非 certified
---

# 行为教训：清除已载入需求必须指路 UI

## 触发（用户对话）

1. 问：已上传需求文件能否删除？  
2. 小朱：可以删，不影响已生成计划；想留底先别删。  
3. 追问：画面怎么删？没有删除按钮。  
4. 小朱：重复政策句，**仍不指路**。  
5. 用户判定：有用（点出缺口）/ 不对（答非所问）→ 扫描领域进化。

## 根因（代码核对）

- `FdeDeliveryPlanTab` 原先只有「选择文件」，**无「清除已载入」**。  
- 顾问答法只有「可删/留底」政策，无 `deliveryPlanClearUploadHowTo` 字段。

## 修复（本批）

| 项 | 位置 |
|----|------|
| UI「清除已载入」 | `FdeDeliveryPlanTab.tsx`（上传区 + 绿框旁） |
| pageData 指路 | `deliveryPlanClearUploadHowTo` |
| glossary / guides | `fdeGlossary.ts` · `fdeConsultantGuides.ts` · `FdeDashboard` howTo |

诚实边界：原文不落服务端 → 无「服务端删文件」；清的是本页草稿/文件名；已生成计划仍保留。

## 登记经验（可选本地）

```bash
cd /Users/apple/workdata/person/zy/aiPlatform
PYTHONPATH=aiPlat-platform python3 -c "
from governance.experience_feedback import register_failure
print(register_failure(
  rule_id='fde.clear_upload_point_to_ui',
  content='问清除/删除已上传需求时必须指路「清除已载入」按钮；禁止只复述可删/留底政策。清草稿≠删已生成计划；原文不落盘。',
  source='user_dialog_2026-12-04',
  risk='low',
))
"
```

不自动改 SKILL.md；验证满 2 次后再 `promote_draft` → 表达人批。
