---
name: harness_placement
display_name: Harness 选型放置
description: >
  回答「内容放 Prompt/Skill/Knowledge/Memory 哪一层」「要不要 Multi-Agent」
  「工具选 API/MCP/Script/CLI」「Skill 还是 Pipeline」。触发：架构选型、错配、
  为何不 multi、动静分离、Harness 调优。跳过：纯业务域字段问答、代执行流水线。
category: advisory
version: 1.0.0
status: enabled
invocation_mode: auto
execution_mode: prompt
execution_type: prompt
triggers:
  - Harness 选型
  - 放哪一层
  - 要不要 Multi-Agent
  - Skill 还是 Workflow
  - 动静分离
permissions:
  - llm:generate
effects:
  - type: read
    resources:
      - filesystem:~/.aiplat
    idempotent: true
    rollback_available: false
input_schema:
  question:
    type: string
    required: true
output_schema:
  recommendation:
    type: string
    required: true
  markdown:
    type: string
    required: true
metadata:
  keywords:
    objects:
      - Harness
      - Skill
      - Memory
      - Multi-Agent
    actions:
      - 选型
      - 放置
      - 分层
---

# Harness 选型放置

## 做了什么

按仓内《Agent Harness 选型手册》四棵树，给出可执行的放置/架构建议；标明依据，不代执行。

## SOP

1. 读用户问题：是内容分层、工具形态、Skill vs Pipeline，还是 Multi/Sub-Agent。
2. 套用对应决策树（手册 §2）；不确定处列出需补的 `harness_intent` 字段。
3. 若倾向 Multi：检查是否满足「隔离 / 并行 / 多模辩论」之一；否则明确建议 **单 Agent + Skills**。
4. 易变 FAQ/产品细则 → Knowledge；可复用流程 → Skill；红线审批 → 指向 P0-G，**不要**用 Skill 文案代替。
5. 输出：一句话推荐 + 最多 5 条理由；指出 Phase 0 只存不强拦的边界。

## 输出格式

```markdown
**推荐：** …
**依据：** …
**建议写入 harness_intent：** …
**勿做：** …
```

## 反模式

- 为酷推荐 Multi-Agent  
- 建议把 FAQ 写进 SKILL.md  
- 建议改 System 前缀「临时加强」  
- 宣称已闭合 A3 红线或已接通发布执行门  

## 参考

- `docs/architecture/plans/agent-harness-placement-manual.md`
- `docs/architecture/plans/harness-release-input-vs-eval-phase-d.md`
- `docs/architecture/plans/p0g-a3-redline-rules-draft.md`
