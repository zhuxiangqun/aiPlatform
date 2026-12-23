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

## 评测侧消费状态（P0-R · 2026-12-23 确认）

| 项 | 状态 | 证据 |
|----|------|------|
| 合同字段 | ✅ 定义于本文 | YAML 块上 |
| 规范化 | ✅ `normalize_release_input` | `core/apps/eval/service/release_input.py` |
| 一票否决消费 | ✅ `apply_release_input_veto` → `run_e5_gate(..., release_input=)` **仅 mode=release** | `gate_v1.py` |
| V1 验证包执行器 | ✅ `run_skill_verification_pack`（点名/隐式/负例，离线确定性）→ `pack_pass` | `core/harness/meta/skill_pack_v1.py` + seed `workspace_seeds/harness/skill_packs/default.v1.yaml` |
| S1 同模实验执行器 | ✅ `run_architecture_experiment_s1`（噪声带内选更简单架构）→ `selection` | `core/harness/meta/architecture_experiment_s1.py` + seed `workspace_seeds/harness/experiments/default.s1.yaml` |
| V2 契约/分支健壮性 | ✅ `run_contract_robustness_v2`（routing→SKILL.md / harness_intent / 占位分支）→ `contract_gates`；入口 `run_v2_and_normalize_release_input` / CoreFacade | `core/harness/meta/contract_gates_v2.py` |
| 第二发布执行器 | ❌ 禁止 | 单一门 = E5 release |

**否决规则（有 `release_input` 时）**：`pack_pass=false` / `skill_routing_has_files=false` / `harness_intent_present=false` / 上游 `accuracy_claim=true` → `decision=fail`；未传 `release_input` → 行为与接线前一致（可选合同）。

## 决策规则（选型）

分数差 ≤ 噪声带 → 选更简单架构；**验证失败则不论分数禁止宣称生产就绪**。
