---
doc_type: Architecture
doc_id: DOC_HARNESS_PLACEMENT
last_reviewed: 2026-12-23
status: active
authority: engineering
---

# Agent Harness 选型手册（仓内工程 SSOT）

> **判据 SSOT**：第二大脑 [[Agent Harness]]（决策原则只引用、不各写一套树）。  
> **工程 SSOT**：本文 + `core/harness/meta/harness_placement.py` + Skill `harness_placement`。  
> **以代码/CAPABILITIES 为准**：闸门行为以仓内实现为准；本文 24h 内 clause-sync。  
> **Phase 0**：`harness_intent` 只存不强拦。  
> **Phase 1+**：`harness_change` 默认仍 warn；`AIPLAT_HARNESS_CHANGE_HARD=1` 时非法/缺层/单提案不同 layer ≥3 **硬拒**。

## 1. 目标

消灭「组件齐但错配」：把内容放对层、工具选对形态、编排选对确定性、协同选对隔离粒度。

## 2. 四棵决策树

### 2.1 内容放哪（动静分离）

| 变更频率 | 放哪 |
|----------|------|
| 每轮/每天 | Memory |
| 产品/FAQ/手册 | Knowledge（Wiki/本体） |
| 可复用、数月稳定流程 | Skill（SOP ± Script） |
| 身份/边界/组件用法（High-level） | System / AGENT.md |
| 增量与环境变化 | User / writing overlay（**禁止**改 System 前缀破坏 KV Cache） |

**反模式**：把易变 FAQ 写进 `SKILL.md`；效果差就大改 System 前缀。

### 2.2 工具形态

现有能力形态 ×（MCP? 沙箱?）× 共享范围 → 内置 API | Skill Script | CLI | MCP。

### 2.3 Skill vs Pipeline

- 硬步骤、不可跳步、强人工卡点 → Pipeline / HITL  
- 可跳步、模糊决策 → Skill  
- 混合：硬进 Pipeline，软进 Skill  

### 2.4 Skill vs Sub-Agent vs Multi-Agent

- 主 Agent 要全过程细节 → **单 Agent + Skills**  
- 主不关心中间、要摘要/并行 → Sub-Agent  
- 多模博弈/独立评审 → Multi-Agent（生成 ≠ 评审）  
- **否则禁止为酷上 Multi**  

规则（代码：`soft_recommend_architecture_mode`）：  
`multi_model_debate=no` ∧ `context_isolation∈{not_need,unknown}` ∧ `parallelism=serial` → `forbid_default_multi`。

## 3. 字段

### 3.1 `harness_intent`（架构/PRD 旁路）

见 `normalize_harness_intent`。Phase 0 **只存**；sanitize 写入 `architecture_mode_soft_recommend` meta。

### 3.2 `harness_change`（进化/经验）

`layer` ∈ `{system_prompt,skill_sop,skill_script,knowledge,memory,tool,workflow,model_bind,guardrail}`。  
缺省 → **warn**，不拒收。  
`AIPLAT_HARNESS_CHANGE_HARD=1` → 非法 layer/缺 action、或单提案不同 layer ≥3（`validate_harness_changes`）→ **拒收**（经验登记 / 进化提案）。

## 4. 与发布门 / 红线

- 验证/选型输入 → 评测发布执行：见 [`harness-release-input-vs-eval-phase-d.md`](./harness-release-input-vs-eval-phase-d.md)  
- A3 业务红线默认 `REQUIRE_APPROVAL`：见 [`p0g-a3-redline-rules-draft.md`](./p0g-a3-redline-rules-draft.md)  
- 红线 **不可**用 Skill 软约束替代；实现归 P0-G，不归本手册叙事  

## 5. 组织一页纸（智能体企业 ↔ aiPlat）

| 五件事 | aiPlat | 备注 |
|--------|--------|------|
| 以 Agent 重绘工作流 | Pipeline + HITL | 判断力卡在最高价值节点 |
| 常驻智能体 | 顾问/数字人/job | ≠ 仅会话 Chat |
| 入职基建 | Wiki/本体/权限/工具 | 发账号 ≠ 能力 |
| 员工当 AI 老板 | Workbench 派活/验收/驳回 | |
| 风控焊死起点 | **P0-G** | 审核量可降，审核权不可消 |

## 6. 非目标

不新建平行 Agent 运行时；不自动写生产 `SKILL.md`；不接自动回归晋升门；不平行第二发布执行器。
