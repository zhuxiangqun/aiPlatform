---
doc_type: Reference
last_reviewed: 2026-12-21
status: active
---

# Harness As-Is 接线矩阵（起步集）

> **目的**：把「已调用」与「已闭环」分成可审计标签，避免设计稿充当实现。  
> **口径**：以 2026-12-20/21 代码快照抽样为准；非逐行审计。  
> **标签定义**（本矩阵自定义，须与团队词典对齐）：

| 标签 | 含义 |
|------|------|
| `wired_closed_loop` | 有生产调用，且输出驱动门禁/否决/回滚等行为，可验收 |
| `wired_record_only` | 有生产调用，仅记录/分析，不驱动完成或安全决策 |
| `structure_only` | 模块/类存在，主路径无或仅测试调用 |
| `dead_path` | 函数存在，全仓无生产调用方 |
| `to_be_doc_only` | 仅文档/To-Be，代码无对等实现 |

## 起步集定级

| 组件 | 路径 | 标签 | 非测试 caller（证据） | 是否驱动行为 | 文档声称 | 差距 | owner | 下次复核 |
|------|------|------|----------------------|:------------:|----------|------|-------|----------|
| done_verify | `harness/execution/done_verify.py` | `wired_closed_loop` | `done_verify_enabled` L30；pipeline_stage / ReActLoop / CoreFacade | 是（否决 DONE） | ✅ 已接线 | — | harness | 结构大改时 |
| completion_receipt | `harness/execution/completion_receipt.py` | `wired_closed_loop` | `bind_completion_to_receipts` L149 | 是（unverified/failed） | ✅ 已接线 | — | harness | 结构大改时 |
| approval_reviewer + provenance hard_floor | `gates/approval_reviewer.py`、`approval_gate.py` | `wired_closed_loop` | reviewer L8/L144 No untrusted；`_provenance_hard_floor` L412 | 是（硬底线） | ✅ 已接线 | — | harness | 安全策略变更时 |
| BudgetLedger | `harness/assembly/budget_ledger.py` | `wired_closed_loop` | `class BudgetLedger` L25；`sys_llm_generate` 上卷 | 是（预算台账） | ✅ 已接线 | — | harness | 信封矩阵变更时 |
| LocalFeedbackLoop | `harness/feedback_loops/local.py` | `wired_record_only` | `get_local_feedback` L236；`react_learning.py:74/75`；`llm.py:2967/2969` | 否 | 旧文档「未接线」过时 | 记录 ≠ 验收驱动闭环 | TBD | 填验收证据时 |
| ProductionFeedbackLoop | `harness/feedback_loops/prod.py` | `wired_record_only` | `get_production_feedback` L471；`react_learning.py:61/62` | 否 | 同上 | 同上 | TBD | 同上 |
| EvolutionEngine（feedback_loops re-export） | `feedback_loops` → `apps/skills/evolution/engine` | `structure_only` / 待深读 | 需与 evo_compute EvolutionEngine **分列** | 待核 | 「未形成默认闭环」 | 同名异物风险 | TBD | 深读后 |
| ToolEvolutionEngine / AutoToolRegenerator | `harness/optimization/tool_evolution.py` | `wired_record_only`（度量）+ 判定默认关 | `syscalls/tool.py:931–951` `record_call`；cron `enabled=False` | 写库默认关；窗口+Wilson 只产候选 | 曾暗示自淘汰 | status 无消费方；正确性标注靠上游可选字段 | harness | status 消费**立项**时 |
| `auto_bootstrap_gaps` | 同上 | `dead_path` | **无**生产 caller；cron 不调 | 否 | — | 接线后高风险（写 handler） | harness | 禁止无门禁接线 |
| QualityGate（feedback-gates To-Be） | `docs/harness/feedback-gates.md` | `to_be_doc_only` | — | 否 | 文档 P0 规划 | 勿当已实现 | TBD | 实现 PR 时 |
| ApprovalManager（工具前审批） | `harness/infrastructure/` gates | `wired_closed_loop` | PolicyGate 路径 | 是 | ✅ | — | harness | — |
| SprintContractManager | contract hooks | `wired_closed_loop`（As-Is 声称） | PRE/POST_CONTRACT | 是 | ✅ | 未在本起步集逐行复验 | TBD | 可选深读 |
| EvolutionEngine（evo_compute） | `harness/evo_compute/evolution_engine.py` | `wired_record_only` | `_do_meta_analysis` L275→`get_meta_agent`；套件 `certified`/`feeds_evolution` **恒 false** | 否（刻意不喂回进化） | 有调度/步骤 | ≠ 元进化闭环；genome apply=HUMAN_GATE | harness | 并行停点变更时 |
| MetaAgent | `harness/meta/meta_agent.py` | `wired_record_only` | `get_meta_agent` L121；`evolution_engine._do_meta_analysis` 调用 `analyze` | 否（策略建议） | 元认知分析器 | 不引入 LLM；非改模型闭环 | harness | — |
| cost_per_success（评测） | `packages/aiplat-evaluation` `semantics.efficiency_dimension` | `wired_record_only` | `P1_DIMENSIONS.md`；`COST_PER_SUCCESS.md`；单测 groundedness_latency | 否 | 分母=成功次数 | 未进 Dashboard；单价默认未配置则不可作门 | eval | 经营立项时 |
| record_stage_tokens | `harness/execution/pipeline_stage.py` | `wired_closed_loop`（账单采集） | `record_stage_tokens` L53；`budget_ledger` 上卷；stage_runner / stage_core | 是（Factory tokens_used） | ✅ 账单原语 | 货币尺子另见 cost_per_success | harness | — |
| LLM 单价门（fail-closed） | `aiplat-evaluation/app/llm/client.py` | `wired_closed_loop`（样例/CLI 门路径） | `assert_cost_pricing_configured`；`unit_success_bill_sample.py` 未配置→exit 2 | 是（拒无单价门） | 2.5+3 | Dashboard 仍未接 | eval | 经营立项时 |
| unit_success_bill 样例 | `aiplat-evaluation/app/scoring/unit_success_bill.py` | `wired_record_only`（样例回执） | `live_llm_smoke.py` 写 `unit_success_bill`；CLI + 单测 | 否（样例≠经营核算） | 步骤 3 | 可选 tool/HITL；未进 Dashboard | eval | Dashboard 接线时 |

## 回归锚点（改善不得破坏）

| ID | 锚点 | 落点（行号） |
|----|------|------|
| R1 | DONE 前确定性校验 | `done_verify.py:30` `done_verify_enabled` |
| R2 | 完成回执 No LLM | `completion_receipt.py:149` `bind_completion_to_receipts` |
| R3 | 会话写入硬底线 | `approval_gate.py:412` `_provenance_hard_floor` |
| R4 | 工具入口四门 | `syscalls/tool.py` Policy/Trace/Context/Resilience |
| R5 | No untrusted content | `approval_reviewer.py:8,144` |
| R6 | BudgetLedger 预算台账 | `budget_ledger.py:25` |
| R7 | 成本门单价 fail-closed | `client.py` `assert_cost_pricing_configured`；见 `COST_PER_SUCCESS.md` |
| R8 | evo 不假认证 | 套件 / honesty：`certified` 与 `feeds_evolution` 恒 false |

## F2 薄 shim 退役（Phase 2）

权威表：[`shim_retire_registry.yaml`](./shim_retire_registry.yaml)。  
校验：`python3 scripts/check_shim_retire_registry.py`。

| 要求 | 说明 |
|------|------|
| 必填字段 | `shim_for` / `added` / `retire_by` / `retire_when` / `owner` / `status` |
| 新 shim | 禁止无 `retire_by` 入库；建议 ≤2 季度，延期须改登记表 |
| 告警 | import 时 `DeprecationWarning`（`AIPLAT_SHIM_DEPRECATION_WARN`，默认开） |
| 到期未退役 | 记结构债；禁止再叠同类 shim；优先切 import 或显式延期 |

起步集（2026-12-20）：`document` / `multimodal` / `smoke` / `deployment` / `canary` / `generation` / `agents` — 抽样无生产 caller，`status=warn`，`retire_by=2027-06-20`。

上帝对象软预算见同 YAML `god_files`（规划口径，非硬门禁）：`pipeline_engine`（~1882，+OrchestrateMixin：run/stages_from/exec_single；deploy/registry/event_bus/crystallize/stage_core/skill_runner/healing 已迁出）/ `_facade`（~282，PlanExecuteLoop + Step/Dispatch/Acceptance/Learning/Catalog/Routing mixin 已迁出）/ `fact_ledger`。  
7 个 F2 shim 状态均为 `retire_ready`（生产 caller=0）；校验：`python3 scripts/check_shim_retire_registry.py`。

## 维护规则

1. 宣称 ✅ / `wired_closed_loop` 必须填非测试 caller 文件与行号级证据。  
2. `emit` / `record` / 度量写入最高标 `wired_record_only`。  
3. `dead_path` 禁止用 feature flag=false 伪装完成。  
4. Phase 3（工具淘汰产品化）进入前：本表须有 tool_evolution 行 + 脏数据复核门禁。  
5. 新增 harness 薄 shim 必须同步 `shim_retire_registry.yaml` 一行。  
6. 用 `cost_per_success` / stage 账单作回归门前：单价须配置且为正（R7）；禁止默认 0 伪装门生效。  
7. evo/meta/cost 路径统一用本表五档标签；`cost_per_success` 经营定义见 `packages/aiplat-evaluation/docs/a3/COST_PER_SUCCESS.md`。
