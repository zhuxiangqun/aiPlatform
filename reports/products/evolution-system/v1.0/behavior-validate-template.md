---
doc_type: Report
doc_id: EVO_SYS_V10_BEHAVIOR_VALIDATE_TEMPLATE
status: measurement
authority: evidence
purpose: 行为教训「最小对照验证」证据模板（OD12 / §12 B2）
created: 2026-12-04
last_reviewed: 2026-12-04
---

# 最小对照验证证据模板

> 用于 `record_verification` 的独立 `case_id` 或 EvaluatePort 复跑。填全后方可在话术上称「已验证」（ADR 1.1 Accepted / OD12）。  
> 程序入口：`core.apps.digital_human.service.behavior_validate.run_behavior_validate_case`（默认假宿主 EvaluatePort）。  
> 域样例：`fixtures/behavior-validate-d-exec-sample.json`（D.exec 夹具，非认证）。

```yaml
behavior_lesson_id: ""          # experience_feedback rule_id 或等价
case_id: ""                     # 必须与其它成功验证 case_id 不同
hypothesis: ""                  # 一句话失败模式
control:
  description: ""               # 去掉嫌疑因子 / 基线条件
  command_or_fixture: ""
  expect: "pass|fail|metric"
  actual: ""
treatment:
  description: ""               # 仅改变嫌疑因子
  command_or_fixture: ""
  expect: "pass|fail|metric"
  actual: ""
confounders_ruled_out: []       # 已排除的干扰
outcome: "success|fail"         # → record_verification
limitations: []
next_check: ""
```

**最低条数**：同一 `behavior_lesson_id` 至少 **2** 条 `outcome=success` 且 `case_id` 互异，方可进入 promoted（低风险）或 `require_review`（高风险）。
