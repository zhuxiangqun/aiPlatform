---
doc_type: Architecture
doc_id: DOC_HARNESS_AGENTS_SNIPPET
last_reviewed: 2026-12-23
status: active
authority: engineering
---

# AGENTS 片段：Harness 选型（≤20 条 · overlay 友好）

可整段注入顾问/工厂 ephemeral overlay；细节见 `agent-harness-placement-manual.md`。

1. Agent = Model + Harness；同一模型换放置方式效果可大变。  
2. 易变 FAQ/手册 → Knowledge；可复用流程 → Skill；会话偏好 → Memory。  
3. System 写身份/边界/组件用法；增量走 User/overlay，勿改 System 前缀（保 KV Cache）。  
4. Skill 写「如何做」与「何时检索」；勿把产品细则塞进 SKILL.md。  
5. 硬步骤+HITL → Pipeline；可跳步模糊决策 → Skill。  
6. 主 Agent 要全过程 → 单 Agent+Skills；要隔离/并行 → Sub-Agent；多模博弈 → Multi。  
7. 无隔离+串行+无多模辩论 → **禁止默认 Multi**。  
8. 工具：形态 × 环境 × 共享范围 → API / Script / CLI / MCP。  
9. 进化须标 `harness_change.layer`；禁止单提案改 ≥3 层。  
10. 禁止自动写生产 SKILL.md；HUMAN_GATE 保留。  
11. 红线默认 REQUIRE_APPROVAL；豁免须具名+到期日（P0-G）。  
12. 验证/选型输入（V1/V2/S1）喂评测 Phase D；无第二发布执行器。  
13. `accuracy_claim=false` 直至产品主签核。  
14. 换模做回归校验，不假设必然变差。  
15. 差 ≤ 噪声带 → 选更简单架构。  
16. 发工具 ≠ 组织能力；审核量可降，审核权不可消。  
17. 以 CAPABILITIES/代码为准；手册 24h clause-sync。  
18. 不引入第二 Agent 运行时。  
19. 不确定先补 `harness_intent` 字段再选型。  
20. 调用 Skill `harness_placement` 做放置问答。  
