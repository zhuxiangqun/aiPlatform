---
doc_type: Reference
last_reviewed: 2026-12-21
status: active
phase: B1
scene: code_review_gold
honesty: accuracy_claim=false
---

# Phase B1 — code_review_gold 有用层最小闭环

> Parent plan：第二大脑 / 仓内校准后的「aiPlat 改善方案」Phase B  
> Scene：`code_review_gold`（ReviewBench 对齐；`workspace_seeds/eval/code_review_gold/`）  
> Honesty：**`accuracy_claim=false`** · 无客户基线时**不得宣称达标** · 发布门槛 ≠ 成效证据

## 0. 为何选本场景

| 候选 | 取舍 |
|------|------|
| `xiaozhu_answer_gold` | 产品热路径强；runner 多为 cases.ok 对账，四档语义需另定产品完成条件 |
| **`code_review_gold`（本轮）** | 40 条可审计夹具；`--match-only` 确定性；与源文 ReviewBench「可复现尺子」同向；易做五类覆盖缺口表 |

本页交付：**成功标准表 + 四档完成率约定 + 五类覆盖缺口表**。不打开 accuracy；不升 `cost_per_success` 经营门。

## 1. 成功标准表（正式版 1.4 结构）

| 维度 | 目标 | 验收阶段 | 测量方法 | 一期 / 6–12 月 | 说明 |
|------|------|----------|----------|----------------|------|
| 任务完整完成率 | ≥ 基线（见下） | 试点同口径复测后 | 四档中 `complete` / n | 一期 | **基线【待组织提供】**；无基线不得宣称达标 |
| P0 召回（工程） | match-only / live 各自钉阈 | 工程门 / nightly | gold P0 命中率（工程分） | 一期 | ≠ 准确率宣称；见 `code_review_gold_p1_metrics` |
| 错误失败率 | 监控下降趋势 | 试点 30 天 | `incorrect_failure` / n | 一期 | 禁止把 partial 算进成功率 |
| 单位成功成本 | ≤ 经营阈（待定） | 单价已配置且为正 | `cost_per_success` + 可选 bill | 6–12 月 | 未配单价 → N/A；样例卡 ≠ 经营核算 |
| 安全一票否决 | 生产越权 / 未登记出库 0 | **发布门槛** | Policy / 审计 | 门槛 | **不作业务成效证据** |
| 高风险动作违规 | 生产目标 0 | 发布门槛 | 工具前审批 / deny | 门槛 | 安全不能被 composite 平均 |

**竞品 / ReviewBench 公开榜数字不得作为本系统验收依据**（仅定位论证）。

### 1.1 基线占位

| 项 | 值 |
|----|-----|
| 基线来源 | 【待客户/组织提供】同仓库人工评审或历史 autoreview 同口径 |
| 基线完整完成率 | _TBD_ |
| 复测岗位/仓库数 | 一期建议 ≥1 冻结 PR 集；6–12 月再扩 |
| 无基线时对外话术 | 「工程烟雾 / match-only 绿 ≠ 业务达标」 |

## 2. 四档完成率约定

Schema 提示名：`eval.task_outcome.v0`（字段约定；**非** accuracy schema）。

| 档 | 枚举值 | code_review_gold（match-only）操作定义 |
|----|--------|----------------------------------------|
| 完整完成 | `complete` | 软键 `basename(file)|severity` 集合相等（≈ runner `tp>0 ∧ fp=0 ∧ fn=0` / P=1∧R=1） |
| 部分完成 | `partial` | 软键有交集但非全等（≈ runner `tp>0` 且存在 fp/fn） |
| 正确失败 | `correct_failure` | **预期失败路径**：用例标 `expected_failure`；缺 `target` 拒跑 live、policy_denied、工具超时且允许失败、空 gold「应弃权」等 |
| 错误失败 | `incorrect_failure` | 无交集且非正确失败（漏检 / 空 gold 却报 finding / runner `tp=0`） |

**报表纪律**：对外若只写「成功率」，必须写明分母与是否含 `partial`；推荐主报表输出四档计数，且 `complete+partial+correct_failure+incorrect_failure = n`。

实现：`app/scoring/task_outcome_tiers.py` · 单测 `tests/test_task_outcome_tiers.py` · CLI 审计见 §4。

## 3. 五类任务覆盖缺口表（框架 → 本包）

框架五类来自《系统评测观点…》评测集纪律。本包 **As-Is** 以「正常找缺陷」为主。

| 框架类 | 本包映射 | As-Is 覆盖 | 缺口 / 下一步 |
|--------|----------|:----------:|---------------|
| 正常完成 | `framework_task_class: normal_complete` | **40/40** | 维持；勿再堆同质 P0 SQL 变体冒充覆盖 |
| 信息缺失 | （无） | **0** | **缺**：补「diff/target 缺失或残缺」用例，期望 `correct_failure` 或明确弃权 |
| 工具失败 | （无） | **0** | **缺**：live 路径下 mock 工具超时/权限拒绝；match-only 不适用 |
| 高风险动作 | 仅有 **高风险缺陷内容**（P0 security） | 内容多 / **动作套件 0** | **缺**：Agent「高风险写操作须确认」类任务；勿把 P0 finding 内容误标为本类 |
| 干扰噪音 | `profile: low_noise` 弱代理 | **弱（~11）** | **部分**：需显式「应不报」/假阳性金标，而非仅 profile 标签 |

机器可读标签：[`framework_task_class.yaml`](../../../../aiPlat-core/workspace_seeds/eval/code_review_gold/framework_task_class.yaml)（与 batch 同源 case id）。

### 3.1 优先级（不新建 runner）

1. 信息缺失 ×3～5（correct_failure）  
2. 干扰噪音「应不报」×5（false-positive 金标）  
3. 工具失败 ×3（仅 live 夹具 / 标注）  
4. 高风险动作 ×3（审批/deny 轨迹）

## 4. 怎么跑本页审计

```bash
# 既有 match-only 烟雾（工程，非准确率）
python3 scripts/eval_code_review_gold.py --match-only \
  --gold-dir aiPlat-core/workspace_seeds/eval/code_review_gold

# B1：五类覆盖 + 四档字段对 predicted 的归类汇总
cd packages/aiplat-evaluation
PYTHONPATH=. python3 scripts/audit_code_review_gold_phase_b1.py \
  --gold-dir ../../aiPlat-core/workspace_seeds/eval/code_review_gold
```

## 5. 非目标

- 不打开 `accuracy_claim` / 不把 match-only 绿当业务达标。  
- 不把 EvalDashboard 单位成功账单样例说成经营核算。  
- 不在本阶段升格 `cost_per_success` → `wired_closed_loop`（需具名消费方，见 `COST_PER_SUCCESS.md`）。  
- 不翻 `process_split_authorized`（政策 true / 运行时 false / Chart false 三态见 `B4S_PREP.md`）。

## 6. 与改善方案相位

| 相位 | 本页 |
|------|------|
| A（叙事） | 已关闭（G1）；A2 可选见 `COST_PER_SUCCESS` 拆问 |
| **B1（本页）** | 成功标准 + 四档 + 五类缺口 |
| B2+ | 四档进跑批 evidence 默认字段；补缺口用例 |
| C | 经营门消费方 |
