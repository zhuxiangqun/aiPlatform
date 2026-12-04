---
doc_type: Architecture
title: 进化系统 v1.0 实施方案
status: draft
authority: supporting
language: zh-CN
created: 2026-11-28
doc_id: EVO_SYS_V10_IMPL_PLAN
last_reviewed: 2026-12-04
purpose: 将进化系统 v1.0 标准落到可认证路径（非标准正文）
---
# 进化系统 v1.0 实施方案

> 依据：
> - `docs/standards/evolution-system/v1.0/technical-whitepaper.md`
> - `docs/standards/evolution-system/v1.0/normative-appendix.md`
>
> 本文是实施计划，不是标准正文，也不是当前实现状态声明。  
> **标准包状态**：见 ADR（批准后 active；本计划仍为 supporting 实施轨）。  
> **承接**：`aiplat-evolutionary-computation-architecture.md`、`aiplat-evolution-implementation-plan.md`、`core/harness/evo_compute/`、数字人进化台账。  
> **证据目录**：`reports/products/evolution-system/v1.0/`。  
> **约束**：**程序修改另开明确任务**，不得借本计划擅自改内核。  
> **P1–P6「字段缺口」**：仅指**另批程序任务**内的对照修补。  
> **管理端范围（另批程序 MUST 含）**：将 `EvolutionStatus`（`/diagnostics/evolution-status`）演进为**人批 + 实验运营面**（见 §1.1 / P5·P10b）。

## 0. 结论先行

```text
先把「协处理器契约」说清楚并对照代码量差距
再闭合 Core（EV01–EV07 + N.2 负向 + RACI 名册）可认证候选
再 Extended（算法 / 域标注 / 实验对象 / HG 运营 / 生产写授权 / AIS）
最后 Operational（第二宿主 / 冻结窗 / 回滚演练周期）
```

```text
不追求 E5
不把健康目标（含数字人七目标切片）当成 Genome
不把七目标切片当成系统进化域全集
不改程序除非另有明确任务
任何生产表达不得跳过 HUMAN_GATE
```

### 0.1 与既有轨关系

| 轨 | 关系 |
|---|---|
| evo_compute G0–G3 / D1–D5 | **实现底座**；映射到附录 N |
| 数字人七目标切片 + HUMAN_GATE 台账 | **第一宿主健康仪表 + 社会选择面** |
| 本标准包 | **符合性契约**；批准后冲突以标准为准（描述性事实仍以代码为准，须 ADR） |
| `reports/products/evolution-system/v1.0/` | **本标准测量面** |
| `reports/architecture/evo-compute/` | 历史证据，可引用不可顶替认证 |

### 0.2 文档轨已交付（2026-11-28）

| 交付 | 路径 |
|---|---|
| 标准包草案 | `docs/standards/evolution-system/v1.0/` |
| Core/Extended/Operational/Management 差距稿 | `*-gap-evidence.md` |
| 生命体边界一页纸 | `organism-boundary-aiplat.md` |
| 全系统进化域表 | `system-evolution-domains.md` |
| 进化管理（元治理） | `evolution-management.md` |
| 域机读 catalog | `domains/catalog.yaml` |
| 健康目标目录 | `health-goals-catalog.md` |
| 标准交叉表 / FAQ / 评审清单 | `standards-crosswalk.md` / `faq.md` / `reviewer-checklist.md` |
| 宿主适配模板 + 假宿主 stub | `host-adapter-template.md` / `host-adapter-example-stub.md` |
| 状态映射 | `status-mapping.md` |
| 入口盘点 | `entrypoints-inventory.md` |
| 示例 | `examples/` |

## 1. 目标

1. **近端（MUST）**：EV01–EV07 测量可复核 + N.2.1 负向用例设计就绪 + **RACI 名册交付** + 非作者路径；  
2. **Extended**：EV08–EV11、EV15、EV16–EV17、EV12–EV13；  
3. **Operational**：EV14、EV18–EV19（另批）；  
4. 至少一份**文档级**第二宿主适配填空（可为假宿主）；  
5. **管理端（另批程序 MUST）**：`EvolutionStatus` → 人批 + 实验运营面（§1.1）；  
6. **不**宣称 certified / E5。

### 1.1 管理端：EvolutionStatus 演进（程序批范围）

| 阶段 | 范围 | 锚定 |
|---|---|---|
| 文案/边界（可先做） | 副标题标明健康切片 ≠ 域全集；≠ E5；≠ 生产选模 | EV10 话术 |
| Core 程序批 | **人批工作台**：待批队列、拒绝原因、账龄、证据/血缘、`honesty_locks`、批准时效展示 | EV05、EV17、G.0 |
| Extended 程序批 | **实验运营**：Experiment 列表/详情、预算引用、Genome 只读卡；与人批同页分区或二级 Tab | EV16、附录 L |
| 非目标（本演进） | 新建平行「自优化中心」；一键全批生产；关掉 HUMAN_GATE 的快捷入口 | L.4 |

实现落点：`aiPlat-management/frontend/src/pages/Diagnostics/EvolutionStatus.tsx` + 既有 evolution API；**另开程序任务**，不在标准批准日改码。

## 2. 非目标

```text
无三端口的黑盒自动进化
借实施计划直接改 evo_compute / 数字人代码
GP 生成核心 Python
PolicyGate / 合同参数基因组化
跨租户自动水平基因落地生产
用数字人曲线回填假增益
以低风险为由跳过 HUMAN_GATE
另起平行管理入口替代 EvolutionStatus（应演进而非分叉）
```

## 3. 实施原则

| # | 原则 |
|---|---|
| 1 | 先生命体边界，后开搜索 |
| 2 | 先 Registry + 状态机，后算法花样 |
| 3 | 先离线，后 Canary，最后 production_write |
| 4 | 先系统进化域表，再健康切片与 Genome 分册维护 |
| 5 | 无证据不写 exists；无非作者批不准 core_ready |
| 6 | 成本阶梯：扩展已有 evo_compute，不另起平行引擎 |
| 7 | **文档先于程序**：契约与差距表未闭合前，不开大规模重构 |
| 8 | 程序变更必须另开任务；本计划 Phase 描述不构成改码授权 |

## 4. 阶段与 Gate（可验收）

| Phase | 内容 | 验收物（MUST） | 复核人 | 程序？ | 状态 |
|---|---|---|---|---|---|
| P0 | 资产盘点与证据目录 | 差距文件 + `validate_schemas_v1.0.py` OK | 作者自检 | 否 | **完成** |
| P1 | Genome 契约对照附录 B | EV01 测量表行 + 字段对照 | 非作者（Architecture） | **校验已收紧** | 对照表已挂；待非作者复核 |
| P2 | 状态映射 + C.3 迁移 | EV02；`status-mapping.md` 含 SAFETY/HUMAN_REJECTED | 非作者 | **分词已接** | `safety_rejected`/`human_rejected`；裸 rejected 映射 |
| P3 | 三端口 + 假宿主 | EV03；stub 填空完整 | 非作者 | **stub 代码已接** | 假宿主可跑；**真实第二宿主尚无** |
| P4 | Fitness 硬约束证据 | EV04 链接 rank/fitness 证据 | 非作者 | **P4-min + bridge 草稿已接** | **部分** — ops 自检+契约+`eval_bridge` 草稿；`production_eval_bridged` 仍 false（未 Gate） |
| P5 | HG / 诚实锁 / G.0 | EV05；EvolutionStatus 人批工作台 | Security（非作者） | **切片已接** | 人批+拒绝原因+账龄；测量仍 partial |
| P6 | 血缘/预算/回滚 | EV06 | 非作者 | **lineage_store 切片** | GA 落盘；预算/Canary 既有；待非作者复核 |
| P6b | holdout + N.2.1 负向 | EV07 + Neg 套件 | 非作者 | **negatives_suite 已接** | 绿 ≠ core_ready |
| P6c | **RACI 名册** | Owner + Approver | Security + Product | 程序已接校验 | 角色桩；`signoff.filled=false` |
| P7–P10 | Extended | EV08–EV11、EV15 | 非作者 | **切片已接** | 试点 `domain_id`；入口盘点已更新 |
| P10b | 进化管理 + 实验运营 UI | EV16–EV17 + Neg-UM | 非作者 | **切片已接** | 实验台账；Facade Neg-UM；UI |
| P10c | 生产写授权 / AIS | EV12–EV13 | Security | **切片已接** | Neg-PW / Neg-AIS + ais_journal（≠ 生产总线） |
| P11–P12 | Operational | EV14、EV18–EV19 | 非作者 | **切片已接** | stub/freeze/drill；OD4 Owner∨Security；OD5=Stub-only |

**Gate 签字物**：每 Phase 结束在证据目录追加一行 `phase-gate-P{n}.md`（或更新 gap 表「复核人/日期」列）；无签字物不得宣称该 Phase Gate 通过。

## 5. 附录 N ↔ 实现模块映射（文档）

| ID | 主要模块（只读对照） |
|---|---|
| EV01 | `evo_compute/genome_registry.py` · `pilots.py` |
| EV02 | `evo_compute/status.py` · `status-mapping.md` · 附录 C.3 |
| EV03 | Facade evo_* · `canary_bridge.py` · 宿主模板 |
| EV04 | `evo_compute/fitness.py` |
| EV05 | `digital_human/evolution_proposals.py` · drills · 附录 G.0 · **EvolutionStatus 人批面** |
| EV06 | `budget.py` · lineage · `rollback_evo_canary` |
| EV07 | `holdout.py` · `partition_guard.py` · Neg-PL |
| EV08 | `orchestrator.run_de_es_offline` |
| EV09 | `ga.run_ga_offline` |
| EV10 | `evolution_goals.py` · `evolution_metrics.py` · 域表 |
| EV11 | `entrypoints-inventory.md` · `core_facade` |
| EV15 | 试点 Genome `domain_id` · catalog |
| EV16 | `evolution_experiments.py` · EvolutionStatus 实验分区 |
| EV17 | HG 台账 · RACI · 账龄/拒绝原因 |
| EV12 | `evolution_production_auth.py` · canary Neg-PW |
| EV13 | `ais.py` Neg-AIS |
| EV14 | `stub_host.py`（假）；真实第二宿主尚无 |
| EV18 | `evolution_freeze.py` |
| EV19 | `evolution_drills.py` · `drills/` |
| EV20（1.1 Accepted · 生效 2026-12-18） | `governance/experience_feedback` · 对照模板 `behavior-validate-template.md` · ADR 1.1 |

## 6. 证据目录

```text
reports/products/evolution-system/v1.0/
  README.md
  core-gap-evidence.md
  extended-gap-evidence.md
  operational-gap-evidence.md
  management-gap-evidence.md
  system-evolution-domains.md
  domains/catalog.yaml
  domains/README.md
  evolution-management.md
  health-goals-catalog.md
  organism-boundary-aiplat.md
  host-adapter-template.md
  host-adapter-example-stub.md
  status-mapping.md
  entrypoints-inventory.md
  standards-crosswalk.md
  faq.md
  reviewer-checklist.md
  examples/
```

## 7. RACI 名册（core_ready 前置）

权威草稿：`reports/products/evolution-system/v1.0/raci-roster.yaml`（角色桩）。

| 域 / Genome | Owner | Approver（≠ Owner） | Security veto |
|---|---|---|---|
| `D.exec` / `routing.weights.v1` | platform-oncall | evo-approver-exec | security-oncall |
| `D.exec` / `timeout.retry.v1` | platform-oncall | evo-approver-exec | security-oncall |
| `D.knowledge` / `retrieval.params.v1` | platform-oncall | evo-approver-knowledge | security-oncall |

`signoff.filled=false`（待真人签字）→ **不得**宣称 `core_ready`。

## 8. 与知识 / 评测 / FDE 关系

| 系统 | 关系 |
|---|---|
| 知识体系 | 检索参数等可作为 Genome；Wiki MUST NOT 当适应度真相源 |
| 评测系统 | EvaluatePort 可委托评测 Runner；进化增益 ≠ accuracy claim |
| FDE | 交付证据是健康/闭环 KPI；客户签收 ≠ 进化 certified |
| 外援互通 | 外部工具是器官；成基因须登记与沙箱评测 |

## 9. 「辅助任意系统」文档检查表

见 `host-adapter-template.md`。缺任一项 = 不得宣称「已支持任意系统」。

## 10. 风险与缓释

| 风险 | 缓释 |
|---|---|
| 双轨文档 | 批准后旧文 supporting；冲突 ADR |
| 七目标被当成基因/域全集 | EV10 + 生命体边界一页纸 |
| 未批先改程序 | 原则 7–8；程序另开任务 |
| 过早 EaaS | 先 Core；跨宿主 EV14 |
| 低风险跳过人批 | 附录 G.0 / EV05 |

## 11. 成功标准

```text
✅ 标准包可评审 + 批准前最小修复
✅ ADR Accepted（2026-11-28）· 生效 2026-12-12
✅ §1.1 EvolutionStatus 人批+实验运营面（程序切片）
✅ 全系统域表 + catalog + 七目标归位
✅ 进化管理规范 + EV12–19 程序切片（见 program-slices-status.md）
✅ N.2 负向套件可跑（绿 ≠ 套件字段徽章；文书另批）
✅ P6c RACI 真人签字（2026-11-28）
✅ 非作者 core_ready（CORE-EVO-SYS-v1.0-20261128；`get_evo_core_approval_status`）
⬜ certified
⬜ 真实第二宿主（EV14 MAY；当前仅 stub）
⬜ 生产 AIS 事件总线（仅 ais_journal）
⬜ E5（禁止宣称）
```

权威：`docs/standards/evolution-system/v1.0/ADR-EVO-SYS-v1.0-2026-11-28.md`。  
实现批准：`reports/products/evolution-system/v1.0/core-approval-record.md`。

## 12. 行为资产闭环（文档轨 · 2026-12-04）

> **触发**：公开叙事对「记忆检索 ≠ 验证闭环」的分层启发 + 现有标准/实现对照。  
> **约束**：本节是 **supporting backlog**；**不**改 ADR Accepted 正文；**不**授权改码（原则 7–8）。  
> **证据**：`reports/products/evolution-system/v1.0/behavior-asset-loop-gap.md`。  
> **开放裁定**：`docs/standards/evolution-system/v1.0/open-decisions.md` OD11–OD13。

### 12.1 目标（近端）

把「失败教训 → 验证 → 草案 →（人批后）表达」从分散能力收成**可验收文档闭环**，再另开程序任务补齐接线。  
Genome / evo_compute 主通道保持不变；本节补的是 **行为教训** 与主通道的衔接，而不是另起平行进化引擎（原则 6）。

### 12.2 文档 Phase（先于程序）

| Phase | 内容 | 验收物 | 程序？ | 状态 |
|---|---|---|---|---|
| P-doc-1 | 差距测量成文 | `behavior-asset-loop-gap.md` + 本 §12 | 否 | **完成** |
| P-doc-2 | OD11–OD13 裁定 | OD 关闭 + ADR 1.1 Proposed | 否 | **完成（2026-12-04 拍板）** |
| P-doc-3 | 附录 N / EV 映射补 EV20（仅文档表） | 附录 N EV20 + L.5；本计划 §5；CHANGELOG +doc4 | 否 | **完成（2026-12-04；ADR 1.1 Accepted）** |
| P-prog-1 | 草案→表达状态机可观测 | `behavior_lessons` 进 evolution status + EvolutionStatus「行为资产」Tab | **是** | **完成（2026-12-04）** |
| P-prog-2 | 域内最小对照复跑模板 | `behavior_validate.py` + `fixtures/behavior-validate-d-exec-sample.json` | **是** | **完成（2026-12-04）** |
| P-prog-3 | promote_draft → HUMAN_GATE 表达桥 | `behavior_lesson` 提案 kind + 送人批 API/UI；批准仅台账、不改 SKILL.md | **是** | **完成（2026-12-04）** |

### 12.3 Backlog（文档勾选）

| ID | 项 | 依赖 | 状态 |
|---|---|---|---|
| B0 | 评审 `behavior-asset-loop-gap.md` §3–§4 与代码符号是否仍一致 | — | 作者拍板视为通过；非作者可抽查 |
| B1 | promoted 草案消费面：仅草案；不得静默改 SKILL.md | OD13 | **已裁定** |
| B2 | 「最小对照验证」证据模板 | OD12 | **完成** → `behavior-validate-template.md` |
| B3 | SECI 原子 vs experience_feedback：对外仅「沉淀」vs「已验证」 | OD12 | **已裁定** |
| B4 | ADR 1.1 Proposed | OD11–OD13 | **完成** → `ADR-EVO-SYS-v1.1-behavior-asset-2026-12-04.md` |

### 12.4 非目标

- 不追求文章中的「跨个体 Capsule Hub / 群体遗传」（v1.0 已限制跨宿主）。  
- 不引入第二套 EvolutionEngine。  
- 不因本节宣称 certified / E5。
