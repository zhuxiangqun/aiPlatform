---
doc_type: Reference
last_reviewed: 2026-12-21
status: active
---

# cost_per_success 经营定义（趋势 4 吸收 · 步骤 2 / 2.5）

> Parent: [`P1_DIMENSIONS.md`](./P1_DIMENSIONS.md) · 决策：第二大脑 `wiki/comparisons/aiPlatform八大趋势吸收决策.md`  
> Honesty: **`accuracy_claim=false`** · Engineering only · **未配置单价 ≠ 成本门已通过**

## 公式（As-Is）

| 项 | 定义 |
|----|------|
| 分母 | `n_success`（成功次数；失败/重试的 audit **成本仍计入分子**） |
| 分子（当前） | `sum(cost_estimate)`，仅 LLM audit 行；`cost_estimate = (tokens_in+tokens_out)/1000 × rate` |
| 单价 | `AIPLAT_EVAL_LLM_COST_PER_1K`（别名 `_COST_PER_1K_TOKENS`） |
| 指标 | `packages/aiplat-evaluation` → `efficiency_dimension` → `cost_per_success` |

单测锚点：`tests/test_p1_groundedness_latency.py`（4 行含 1 失败 → 总成本 / 3）。

## 分子清单（经营目标态）

| 成分 | As-Is | 目标 |
|------|:-----:|------|
| LLM tokens（含失败重试） | ✅ | ✅ |
| 工具调用费 | ❌ | 可选开关 |
| HITL / 人工复核 | ❌ | 可选开关 |
| embedding / reranker | ❌ | 可选开关 |
| Factory `record_stage_tokens` 账单 | ✅ 采集（token 累计） | 与本尺子语义对齐后可对照 |

## Dashboard / 经营核算

| 问题 | 现状 |
|------|------|
| 是否进 FDE Dashboard / 经营核算？ | **否**（2026-12-21）；本指标属评测服务 efficiency 维度 |
| 接线矩阵定级 | `wired_record_only`（有 emit/聚合；不驱动完成或安全决策） |
| 升格 `wired_closed_loop` 条件 | 单价已配置且为正 **且** 有消费方用 `assert_cost_pricing_configured` / `cost_gate_eligible` 作门 |

## 单价 fail-closed（步骤 2.5）

| 行为 | 约定 |
|------|------|
| 未设置 / 空串 / 非法值 | `llm_cost_rate_configured()=False`；`estimate_cost` 返回 `0.0`（audit 可写） |
| 成本门 | 必须先 `assert_cost_pricing_configured()` 或检查 `cost_gate_eligible`；**禁止**把「默认 0」当成门已生效 |
| 显式 `0` | 视为已配置（演练），但默认 `cost_gate_eligible(require_positive_rate=True)=False` |
| API | `app/llm/client.py`：`llm_cost_rate_per_1k` / `cost_gate_eligible` / `assert_cost_pricing_configured` / `estimate_cost(..., require_configured=True)` |

## 与 stage 账单的关系

- `record_stage_tokens`（`pipeline_stage.py`）= Factory run **token 采集**，非货币经营尺子。
- `BudgetLedger` = per-call 预算台账，上卷到 stage_tokens。
- 用 `cost_per_success` / stage 账单做**回归门**前：必须单价配置且为正（本页 2.5）。

## 步骤 3：单位成功任务账单样例

| 项 | 说明 |
|----|------|
| API | `app/scoring/unit_success_bill.py` → `build_unit_success_bill` |
| 平台入口 | `CoreFacade.sample_unit_success_bill` → `GET /api/platform/apps/eval/unit-success-bill-sample` |
| Dashboard | EvalDashboard「单位成功账单样例」卡片（只读；422/错误时提示配单价） |
| CLI | `PYTHONPATH=. python3 scripts/unit_success_bill_sample.py`（须先 `export AIPLAT_EVAL_LLM_COST_PER_1K=…`） |
| 跑批接线 | `scripts/live_llm_smoke.py` → evidence JSON 字段 `unit_success_bill`（stub/live 跑批） |
| 固定样例 | 4 audit / 3 成功 / 1 失败重试；LLM-only `cost_per_success = 0.1/3` |
| 可选分子 | `--with-tool` / `--with-hitl`（未传则 0；As-Is 默认仅 LLM） |
| 未配置单价 | CLI 退出码 2；JSON `ok=false`；smoke 仍写回执且 `cost_gate_eligible=false`；Dashboard 提示不可展示 |

```bash
cd packages/aiplat-evaluation
export AIPLAT_EVAL_LLM_COST_PER_1K=0.002
PYTHONPATH=. python3 scripts/unit_success_bill_sample.py
PYTHONPATH=. python3 scripts/unit_success_bill_sample.py --with-tool 0.01 --with-hitl 0.05
PYTHONPATH=. pytest tests/test_unit_success_bill.py -q
```

## A2 拆问（叙事关闭后仍开放）

| 问 | 答（As-Is） |
|----|-------------|
| 样例账单能否当经营门？ | **否** — Dashboard/API 只读演示；须单价且为正才 `cost_gate_eligible` |
| 何时升 `wired_closed_loop`？ | 具名消费方用 `assert_cost_pricing_configured` / `cost_gate_eligible` 作门（非本页单独宣称） |
| 与有用层四档关系？ | 四档分母见 [`PHASE_B1_CODE_REVIEW_GOLD_USEFULNESS.md`](./PHASE_B1_CODE_REVIEW_GOLD_USEFULNESS.md)；本页只定义成本分子/单价门 |

## 非目标

- 不把本页当作「已接入经营核算」的证明。
- 不把 QualityGate 散文升格为实现。
- 不对齐大会叙事去造元进化 / 物理 AI 闭环。
- 不把 Phase B1 `complete_rate` 与本页 `cost_per_success` 混成单一「达标」话术。
