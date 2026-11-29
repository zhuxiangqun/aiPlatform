---
doc_type: Reference
doc_id: EVO_SYS_V10_STD_CROSSWALK
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化系统域 ↔ 其它标准包 / 闭环的交叉表
---
# 标准与闭环交叉表

> 进化标准不替代知识/评测/FDE/外援标准；只规定「在哪些生理域上如何受控进化」。

## 1. 子系统标准包 → 系统进化域

| 标准包 | 主要消费/约束的进化域 | 关系一句话 |
|---|---|---|
| 知识体系 v4.3.1 | `D.knowledge`（主）、`D.context`、`D.quality` | Fact/证据是知识真相；检索参数可 Genome；Wiki ≠ 适应度真相源 |
| 评测系统 v1.0 | `D.eval`、`D.quality` | EvaluatePort 可委托评测 Runner；进化增益 ≠ accuracy claim |
| FDE 系统 v1.0 | `D.fde` | 签收是交付门；评测绿 ≠ 客户签收 |
| 外援互通 v1.0 | `D.exec` / `D.factory`（工具器官） | Tool/MCP 是器官；成基因须登记 + 沙箱 |
| 进化系统 v1.0（本包） | `D.evolution` + 全域协作 | 协处理器与域表本体 |

## 2. 五闭环 → 域（复述）

见 `system-evolution-domains.md` §3。实施时「先闭环可测，再开该闭环相关域的 Genome」。

## 3. 冲突裁决

| 冲突 | 裁决 |
|---|---|
| 进化增益 vs 评测 accuracy 声明 | 评测标准附录 O；进化侧 `claim_eligible` 默认 false |
| 进化候选 vs FDE 签收 | 签收不因候选排名自动变更 |
| 进化 vs 知识 Fact | 不得用进化结果直接改 Fact 而不走知识写入契约 |
| 进化 vs PolicyGate | `D.security` sealed；硬约束一票否决 |

## 4. 生成物

Builder 生成应用若自带「可进化配置」，归属 `D.factory`，MUST 经宿主三端口；不得在生成物内另起一套 Candidate 状态机语义。
