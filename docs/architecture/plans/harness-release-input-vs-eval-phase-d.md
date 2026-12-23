---
doc_type: Architecture
doc_id: DOC_HARNESS_RELEASE_INPUT
last_reviewed: 2026-12-23
status: active
authority: engineering
---

# Harness 验证/选型输入 ↔ 评测 Phase D 发布门（编号对照）

> **工程 SSOT**：本文（仓内）。第二大脑阅读地图可双向链接，**不以导航页为施工依据**。  
> **诚实锁**：`accuracy_claim=false`，直至产品主签核。  
> **刻意断开**：`process_split_authorized=false` 等需 **产品授权决策**，不是再加一道门悄悄接通。

## 角色分工（单一发布门）

| 角色 | 负责方 | 编号 | 内容 |
|------|--------|------|------|
| 验证输入 | Harness 改善方案 | **V1** | Skill 系统验证包（点名/隐式/负例） |
| 验证输入 | Harness 改善方案 | **V2** | 契约/分支健壮性（含 skill_routing→SKILL.md） |
| 选型输入 | Harness 改善方案 | **S1** | 同模下架构对照实验 |
| 发布执行门 | 12-21 评测改善方案 | **Phase D** | 一票否决、门槛清单、授权 |

**禁止**：本方案再实现独立「工厂发布执行器」（旧稿 D3 已废止）。

## `release_input` 合同（本方案产出 → Phase D 消费）

```yaml
release_input:
  verification:
    skill_pack_id: string   # V1
    pack_pass: bool
  selection:
    experiment_id: string   # S1 可选
    chosen_architecture: single_agent_skills | multi | pipeline_heavy | mixed
    simpler_wins_within_noise: bool
  contract_gates:
    skill_routing_has_files: bool
    harness_intent_present: bool
  honesty:
    accuracy_claim: false
```

Phase 0：合同字段定义落地；**评测侧是否已接线消费**须对接人确认（决策清单）。

## 决策规则（选型）

分数差 ≤ 噪声带 → 选更简单架构；**验证失败则不论分数禁止宣称生产就绪**。
