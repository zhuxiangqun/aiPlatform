# Break-glass（紧急豁免）机读约定

路径：`.aiplat/break_glass/<yyyy-mm-dd>-<short>.yaml`（可提交）或 CI artifact。

```yaml
schema: aiplat.break_glass.v1
reason: "≥15 chars, 为什么必须绕门"
owner: "github_login_or_email"
expires_on: "2026-12-31T23:59:59+08:00"  # ISO8601；默认 ≤24h
gates:
  - "arch_guard:<rule_id>"   # 或 script:… / contracts-probe:…
norm_ids:
  - NORM-…
follow_up_pr: null           # 补审 PR 号；到期前必填
```

规则：

1. **禁止**直接注释 / 删除 `arch_guard_rules` 或守卫脚本冒充豁免。  
2. CI 识别到豁免文件后：对应门可 WARN 放行一次，并写入 posture `break_glass_active`。  
3. `expires_on` 过后未关单 / 无 follow_up → **ERROR**。  
4. defect-gate 回执可引用同一 `break_glass` id；G3 solo 自签 ≠ break-glass。
