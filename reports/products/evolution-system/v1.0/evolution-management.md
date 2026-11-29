---
doc_type: Reference
doc_id: EVO_SYS_V10_EVO_MGMT
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化管理（元治理）— 如何管理进化过程本身；非业务程序
---
# 进化管理（Managing Evolution）

> **问题**：有了生命体、域、基因和算法，仍会失败——若无人管理「谁可以变、何时变、花多少、积压多久、坏了如何停」。  
> **范围**：管理进化过程与协处理器（`D.evolution`），不是管理某一个业务 Skill。  
> **归属域**：主要 `D.evolution`；与 `D.governance` / `D.security` 交叉。  
> **本轮仅文档**。

---

## 0. 一句话

```text
进化管理 = 对「可变面、实验、预算、人批、灰度、回滚、退役」的持续运营与审计
         ≠ 再写一套优化算法
         ≠ 用适应度关掉人批或宪法
```

---

## 1. 管理对象（管什么）

| # | 管理对象 | 说明 |
|---|---|---|
| 1 | **域可变级** | `open/gated/sealed` 变更须评审；sealed 域禁止「方便起见」打开 |
| 2 | **Genome 生命周期** | 登记、版本、冻结、退役；无 `evaluation_profile` 不得搜索 |
| 3 | **实验（Experiment）** | 一次有边界的搜索计划：域、Genome、预算、数据集版本、负责人 |
| 4 | **预算** | 候选数/代数/token/墙钟/费用硬上限；超限停搜 |
| 5 | **人批队列** | HUMAN_GATE 积压、SLA、升级路径 |
| 6 | **表达与灰度** | sandbox → canary → production_write 授权 |
| 7 | **监控与回滚** | 上线后回归、自动/人工回滚演练 |
| 8 | **台账与血缘** | 保留期限、审计导出、证据完整性 |
| 9 | **健康仪表与切片** | 缺测诚实、禁止假曲线；切片文案不得冒充域全集 |
| 10 | **协处理器自身** | 门面唯一性、并行入口 shim、标准/实现冲突 ADR |

---

## 2. 角色与 RACI（谁管）

| 角色 | 职责 | R/A/C/I（摘要） |
|---|---|---|
| **Domain Owner** | 域目标、是否开实验、器官稳定 | A：域实验；C：Genome |
| **Genome Owner** | 字段边界、评估集、回滚方式 | A：Genome 版本；R：登记材料 |
| **Evolution Operator** | 跑离线搜索、盯预算、准备人批包 | R：实验执行 |
| **Human Approver** | HUMAN_GATE 批准/拒绝/要求补证 | A：生产表达前批准 |
| **Security** | 硬约束、租户、禁区、Canary 风险 | A：高风险/生产写；Veto |
| **Product / 业务** | 对外承诺边界；禁止假增益话术 | C：claim_eligible |
| **数字人/诊断 UX** | 可见台账与切片展示 | R：展示诚实；I：决策 |
| **Architecture** | 标准包、`D.constitution`、门面唯一 | A：标准变更；sealed 域 |

原则：

- **Genome Owner ≠ 自动 Approver**（职责分离；紧急豁免须书面）。  
- Security 对 `production_write=true` / 打开 sealed 域有一票否决。  
- 作者不得单独批准进化标准或自签 `certified`。

---

## 3. 进化运营生命周期（怎么管）

```text
0. 域健康审视（缺测？积压？）
1. 提案实验（域 + Genome + 假设增益 + 风险）
2. 登记/确认 Genome（白名单 + evaluation_profile + rollback）
3. 批准预算（Budget Policy / 本次额度）
4. 离线搜索（tune/validate；禁读 holdout）
5. Safety Gate → 组装人批材料（血缘、证据、副作用域）
6. HUMAN_GATE 决定：批准 | 拒绝 | 退回补证
7. 表达：默认 sandbox/canary；production_write 另授
8. 监控：回归门 + 业务/健康 KPI
9. 收口：保留 | 退役 | 回滚；写台账教训
10. 复盘：是否调整域可变级 / 预算策略 / 评估集版本
```

每步 MUST 可审计（谁、何时、对象 id、证据引用）。

---

## 4. 实验（Experiment）最小字段

| 字段 | MUST / SHOULD |
|---|---|
| `experiment_id` | MUST |
| `domain_id` | MUST（主域） |
| `genome_id` | MUST |
| `hypothesis` | MUST（一句话） |
| `budget_ref` | MUST |
| `evaluation_profile` + 数据集版本 | MUST |
| `owner` / `approver_role` | MUST |
| `risk_class` | SHOULD |
| `secondary_domains[]` | SHOULD（跨域副作用） |
| `production_write_intent` | MUST（默认 false） |
| `e5_claimed` | MUST false |

无实验对象而「后台悄悄 DE」= 不合规管理。

---

## 5. 预算管理

| 规则 | 级别 |
|---|---|
| 全局 Budget Policy 有默认硬上限 | MUST |
| 单次实验可申请子额度，不可超过全局 | MUST |
| 超限 → 停止搜索，状态可查 | MUST |
| 提高上限须人批（不可由适应度自动加预算） | MUST |
| 预算耗尽率进入 `D.evolution` Health | SHOULD |

管理问题示例：「这周进化是否把评测/LLM 预算吃光？」→ 代谢仪表，而非再开一轮无预算搜索。

---

## 6. 人批队列管理

| 规则 | 级别 |
|---|---|
| 待批列表可按域/风险/账龄排序 | SHOULD |
| 账龄 SLA（如 P1 高风险 2 工作日）预注册 | SHOULD |
| 超时升级到 Domain Owner / Security | SHOULD |
| 拒绝必须可写原因（供纠偏） | MUST |
| 禁止「批量一键全批」无打开详情（高风险） | MUST |
| 数字人口令批准 = 同一台账，不另造队列 | MUST |

积压本身是健康信号：`evo.hg_backlog`（见健康目标目录建议项）。

---

## 7. 变更窗口与冻结

| 机制 | 用途 |
|---|---|
| **进化冻结窗** | 大促/发布周：仅允许 rollback，禁止新 production_write |
| **Genome 冻结** | `mutable:false` 临时冻结搜索 |
| **评估集冻结** | profile 版本锁定；禁止静默改 holdout |
| **标准冻结** | 标准包 Major 变更期暂停宣称符合 |

冻结决定记入台账；解冻须 Domain Owner +（若曾 production）Security。

---

## 8. 监控、回滚与退役

### 8.1 上线后监控（管理清单）

- 回归集结果；  
- 相关域 Health 是否恶化；  
- `production_write` 候选的业务副作用；  
- 预算与人批是否异常飙升（代谢过载）。

### 8.2 回滚

- 每个生产表达 MUST 有回滚计划或显式 `rollback_unavailable`+理由；  
- 定期 **回滚演练**（可 sandbox）；结果进证据目录；  
- 错误方向：ROLLED_BACK + 原因，禁止静默再搜索同一坏指纹而不改假设。

### 8.3 退役

- Genome 长期无增益 / 持续负增益 → 退役提案（人批）；  
- 退役 ≠ 删血缘；历史 Candidate 只读保留。

---

## 9. 管理面与可见性（产品）

| 面 | 职责 | 非职责 |
|---|---|---|
| 进化状态 / 诊断台 | 域健康切片、待批、曲线、回滚入口 | 宣称 E5；冒充域全集 |
| 数字人简报/口令 | 社会选择快捷入口 | 绕过 Security 否决 |
| CoreFacade / Ops | 实验、预算、Registry API | 平行第二语义引擎 |
| 标准包 / ADR | 规则变更 | 日常批候选 |

管理文案 MUST：

```text
健康切片 ≠ 系统域全集
待批批准 ≠ 全局选模已改
套件绿 ≠ certified
```

---

## 10. 管理 KPI（元指标）

| KPI | 含义 | 备注 |
|---|---|---|
| HG 积压账龄 P95 | 人批是否拖死进化 | 过高 → 加人批或少开实验 |
| 预算耗尽率 | 代谢是否过载 | 过高 → 降并发/收紧 Genome |
| 候选可复现率 | 管理可信度 | 对齐架构 KPI ≥95% 目标 |
| Canary 回滚率 | 表达质量 | 过高 → 收紧人批材料 |
| 无主域实验占比 | 管理纪律 | 目标 → 0 |
| sealed 域违规搜索次数 | 禁区压迫 | 目标 → 0 |
| 假增益/假曲线事件 | 诚实锁 | 目标 → 0 |

这些 KPI 属于 `D.evolution` Health，**不是**业务域的业务 KPI 替代品。

---

## 11. 协处理器自身如何被管理（`D.evolution`）

允许（gated）：

- 调整默认预算策略（人批）；  
- 试点 Genome 集合变更（登记 + 评审）；  
- 仪表与台账 UX 改进。

禁止：

- 搜索出「关闭 HUMAN_GATE」的基因；  
- 用适应度优化掉鉴权/ID/守卫（`D.constitution`）；  
- 无 ADR 宣称 E5 / certified。

---

## 12. 运营节奏（建议）

| 节奏 | 动作 |
|---|---|
| 每日 | Operator 看预算与失败搜索；处理紧急回滚 |
| 每两日/每周 | Approver 清理 HG 队列；Domain Owner 看本域 Health |
| 每双周 | 实验复盘：增益（holdout）、回滚、教训 |
| 每月 | 域可变级与 Genome 清单评审；入口 shim 表 |
| 每季度 | 标准包/附录 N 测量刷新；回滚演练 |

节奏可裁剪；**不可裁掉**的是：预算硬上限、高风险人批、生产写审计。

---

## 13. 反模式（管理向）

| 反模式 | 应做 |
|---|---|
| 只上算法不上人批运营 | 建 HG SLA 与积压仪表 |
| 看板只有七目标 | 同时管域表 + 实验 + 预算 + 队列 |
| 无限后台进化 | 实验对象 + 预算 + 冻结窗 |
| 谁方便谁批生产写 | RACI + Security veto |
| 回滚从不演练 | 定期 drill |
| 管理进化 = 改内核放开门禁 | 管理是约束与可见性，不是拆掉约束 |

---

## 14. 与文档包其它文件

| 文件 | 关系 |
|---|---|
| `system-evolution-domains.md` | 管「域」定义 |
| `domains/catalog.yaml` | 管域清单机读 |
| `health-goals-catalog.md` | 管传感 |
| `host-adapter-template.md` | 管外部宿主接入 |
| `entrypoints-inventory.md` | 管入口唯一语义 |
| 本文件 | 管**运营与元治理** |

---

## 15. 符合性提示（文档）

建议 Extended/Operational 测量增加管理项（批准后可写入附录 N）：

| 建议 ID | 项 |
|---|---|
| EV16 | 实验对象字段与预算绑定可审计 |
| EV17 | HG 队列账龄/拒绝原因可查 |
| EV18 | 进化冻结窗或等价变更控制有记录 |
| EV19 | 回滚演练证据周期性存在 |
