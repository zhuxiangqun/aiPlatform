---
doc_type: Architecture
doc_id: ARCH_OVERVIEW
status: active
authority: supporting
purpose: 整机架构全景——四层平台 × 产品能力面 × Harness-OS × 进化协处理器（非规范）
scope_in: 系统一张图、读序锚点、诚实边界（As-Is / 标准 / 规划）
scope_out: 跨层硬约束正文；Genome/EV MUST 细则；kickoff 收据
owner: 朱向群
version: 1.1
last_reviewed: 2026-12-04
---

# aiPlatform 系统架构全景

> **supporting**：帮你「先看见整机」。硬约束仍以 [system-architecture-contract.md](system-architecture-contract.md) 为准；冲突以**代码**为准。  
> 能力计数见 [`AIPLAT_CAPABILITIES.md`](../../AIPLAT_CAPABILITIES.md)。导航见 [README.md](README.md)。

---

## 0. 怎么读这一页（两分钟）

整机有 **三条正交切面**，不要混成一张「已全部建成」的图：

| 切面 | 回答什么 | 权威入口 | 诚实状态 |
|------|----------|----------|----------|
| **A. 部署四层** | 代码仓怎么叠、依赖怎么走 | [system-architecture-contract.md](system-architecture-contract.md) | **As-Is canonical** |
| **B. 产品能力面** | 用户/业务看见哪些产品块 | [products/five-products](../products/five-products/README.md) · 下表 | 模块定义 + 指南；进度不一 |
| **C. 运行时隐喻** | Harness≈OS；进化≈协处理器 | 本节 §2–§3；细则在标准/规划 | OS 规划 **≠** 全部达标；进化标准 **≠ certified** |

**禁止**：把 `plans/`、白皮书评分、CLAUDE 8 层口号当成「已交付架构说明书」。

---

## 1. 整机一张图（合成视图）

```
                    ┌─────────────────────────────────────────────┐
                    │  管理 / 诊断 / 治理 UI（management · 横切）   │
                    │  EvolutionStatus · SessionHarness · 诊断中心 │
                    └──────────────────────┬──────────────────────┘
                                           │ REST（平台网关）
┌──────────────────────────────────────────▼──────────────────────────────────────────┐
│ L3 app          渠道 / 会话 / Onboarding / 对外接入                                      │
│ L2 platform     鉴权 · 租户 · 网关 · Builder · 应用工厂路由（唯一身份权威）              │
│ L1 core         Harness 内核 + apps/* 业务模块 + CoreFacade（平台唯一入核口）            │
│ L0 infra        ModelManager · Exec/沙箱 · 存储/网络（零业务角色名）                      │
└───────────────────────────────────────────────────────────────────────────────────────┘
  依赖单向：app → platform → core → infra

在 L1「心脏」内部，再切两刀（不是新仓库层）：

  ┌─ Harness = 语义操作系统 ─────────────────────────────────────────┐
  │  Session 事件面 · Pipeline/ReAct · Syscall 边界 · Gate/记忆/知识   │
  │  To-Be 质变：Q1–Q7（cattle / hand≠brain / lazy hand / 多 brain…） │
  │  规划：plans/harness-os-infra-managed-agents.md                   │
  │  As-Is 证据：aiPlat-core/docs/ARCHITECTURE_STATUS.md              │
  └───────────────────────────────────────────────────────────────────┘

  ┌─ 进化 = 协处理器（Genetic / Genome 通道）─────────────────────────┐
  │  evo_compute（Genome/Fitness/Holdout/Canary…）+ 宿主三端口          │
  │  运营面：digital_human/evolution_* · EvolutionStatus               │
  │  标准包：docs/standards/evolution-system/v1.0/（ADR Accepted）     │
  │  诚实锁：e5_claimed / certified / production_eval_bridged 默认 false│
  └───────────────────────────────────────────────────────────────────┘
```

**一句话**：四层管「仓与依赖」；Harness 管「怎么跑 Agent」；进化管「怎么在门禁下搜索/沉淀改进」——三者咬合，但权威文档分册。

---

## 2. AI 操作系统（Harness × infra）

| 概念 | 含义 | 去哪读 |
|------|------|--------|
| Harness = OS，Agent = App | 内核不硬编码业务角色/阶段名；分叉靠配置 | 契约 §1 + 本节历史决策表 |
| Syscall 边界 | LLM/Tool/Skill/检索走 `sys_*`，禁旁路 | `harness/syscalls/` |
| Session 真相 | 进度/续跑事件面；对外 `resume_session` | STATUS **Q4 达标** |
| Managed Agents 质变 | Q1–Q7（运维/失败域/层边界/安全/供给/多 brain） | [harness-os-infra-managed-agents.md](plans/harness-os-infra-managed-agents.md)（**规划**） |
| 证据与冻结 | 哪些已部分、挡住达标的是什么 | [ARCHITECTURE_STATUS.md](../../aiPlat-core/docs/ARCHITECTURE_STATUS.md)「残差冻结（2026-12-04）」 |

**现状一句**：Q4 已达标；Q1/Q2/Q3/Q5/Q6/Q7 为「部分」——软件/CI min 已饱和，跨机 HA / 物理机 / 季窗 / 企业 CA 等见冻结表。**禁止**无解冻条件再开同构 kickoff 冒充达标。

---

## 3. 遗传进化（进化系统）

| 概念 | 含义 | 去哪读 |
|------|------|--------|
| 进化协处理器 | 不另起平行「第二内核」；经端口挂宿主 | [standards/evolution-system/v1.0](../standards/evolution-system/v1.0/README.md) |
| Genome / Fitness / Holdout | 假说登记、多目标硬约束、增益诚实（EV01–EV07） | 同上附录 N + `core/harness/evo_compute/` |
| 行为资产 EV20 | 教训→验证→草案→人批表达；**禁自动改 SKILL.md** | ADR 1.1；CHANGELOG `+prog*` |
| 运营面 | 人批 / 实验 / fitness 草稿 / 冻结窗 / 演练 | `/diagnostics/evolution-status` |
| 程序停刀 | P-prog + P4-min + bridge 草稿已合入；等非作者 **P4 Gate** | CHANGELOG `1.0.0+freeze1` |

**现状一句**：`core_ready` 可按批准记录谈；**不可**谈 certified / E5 / `production_eval_bridged=true`（仍恒 false）。

---

## 4. 产品能力面（与四层互补）

| 能力 | 优先入口 |
|------|----------|
| 总索引 | [products/five-products/README.md](../products/five-products/README.md) |
| Pi Thin Runtime | [packages/aiplat-pi-runtime/README.md](../../packages/aiplat-pi-runtime/README.md) |
| 知识 / 本体 | [guides/knowledge/knowledge-system.md](../guides/knowledge/knowledge-system.md) |
| 评测 | [modules/evaluation](../products/five-products/modules/evaluation/README.md) |
| **进化** | [standards/evolution-system/v1.0](../standards/evolution-system/v1.0/README.md) |
| FDE | [guides/fde/](../guides/fde/) |
| 诊断 / 外源 | [modules/diagnosis](../products/five-products/modules/diagnosis/MODULE.md) |
| 平台控制面 | [modules/aiplat](../products/five-products/modules/aiplat/MODULE.md) |

---

## 5. 部署四层（As-Is 简图）

```
┌──────────────────────────────────────────────────────────┐
│ L3: 应用接入层 (app)                                      │
│     前端 UI · 管理端 · Onboarding · 频道/会话             │
│     aiPlat-management/ · aiPlat-app/                      │
├──────────────────────────────────────────────────────────┤
│ L2: 平台服务层 (platform)                                  │
│     网关 · 鉴权 · 限流 · 路由 · Builder · KB 面            │
│     aiPlat-platform/    依赖方向: ↓ core                  │
├──────────────────────────────────────────────────────────┤
│ L1: AI 核心引擎 (core) ←── 系统心脏                        │
│     Harness · apps/* · CoreFacade · evo_compute           │
├──────────────────────────────────────────────────────────┤
│ L0: 基础设施层 (infra)                                    │
│     ModelManager · Exec · Embedding · Storage             │
│     aiPlat-infra/    零应用知识                            │
└──────────────────────────────────────────────────────────┘
```

**依赖方向**: `app → platform → core → infra`（严格单向）。

> 「企业大脑 8 层」（本体/SECI/ContextBus/Quality/FDE/治理/自演进/编码宪法）是 **CLAUDE / 白皮书叙事分层**，映射到上图 L1 子系统，**不是**第六个 git 仓。

---

## 6. 核心运行时数据流（摘要）

```
User / Channel
  → platform（鉴权·租户·request_id）
  → CoreFacade / routers
  → Agent 或 PipelineEngine
  → ReActLoop（Reason/Act/Observe）
  → syscalls → infra（模型/执行）或 Tool/Skill/KB
```

Pipeline：`PipelineEngine → StageRunner → ReActLoop`（+ HITL / sandbox / checkpoint）。  
细节与场景选型：[execution-decision-matrix.md](execution-decision-matrix.md)。

---

## 7. 关键架构决策（仍有效）

| # | 决策 | 说明 |
|:-:|------|------|
| 1 | **Harness = OS, Agent = App** | 行为分叉来自配置，不靠 `if agent_id ==` |
| 2 | **One Harness, Many Agents** | 共享 ReAct / Pipeline |
| 3 | **Syscall 边界** | 唯一外部交互通道族 |
| 4 | **记忆分层** | Working→Episodic→Semantic→TaskSkills |
| 5 | **检索回退** | CRAG 等；以代码为准 |
| 6 | **ModelManager 在 infra** | core 不自建模型目录 |
| 7 | **进化是协处理器** | Genome 通道 + HUMAN_GATE；非 E5 默认 |
| 8 | **文档/能力与 CI 同步** | CAPABILITIES + registry + truth gate |
| 9 | **平台进 core 只经 CoreFacade** | 禁 platform→harness 直导 |
| 10 | **企业治理叠加** | PolicyGate / 多租户 / 架构守卫 |

---

## 8. 子系统速查（入口，非计数 SSOT）

| 子系统 | 代码入口（示意） | 备注 |
|--------|------------------|------|
| Harness 执行 | `harness/execution/pipeline_engine.py` · `loop/` | OS 内核 |
| Session | `session_events` / `resume_session` | Q4 |
| 记忆 | `harness/memory/manager.py` | |
| 知识 / 本体 | `harness/knowledge*` · `ontology_engine` | 标准包另册 |
| Syscall | `harness/syscalls/` | |
| 进化计算 | `harness/evo_compute/` | Genome 主通道 |
| 进化运营 | `apps/digital_human/service/evolution_*` | UI 台账 |
| Agent / Skill / Tool | `apps/agents` · skills · tools | |
| 安全门 | `gates/` · PolicyGate | |
| 模型 | `aiPlat-infra` + `model_injection` | |
| 诊断 | `api/routers/diagnostics.py` · EvolutionStatus | |

完整登记：`AIPLAT_CAPABILITIES.md` + `core/capability_registry.yaml`。

---

## 9. 推荐读序（全面了解整机）

| 步 | 文档 | 目的 |
|:--:|------|------|
| 1 | **本页** | 合成视图 + 诚实边界 |
| 2 | [system-architecture-contract.md](system-architecture-contract.md) | 跨层 MUST |
| 3 | [boundary-standard.md](boundary-standard.md) | 层边界判定 |
| 4 | [ARCHITECTURE_STATUS.md](../../aiPlat-core/docs/ARCHITECTURE_STATUS.md) | Harness-OS As-Is / 冻结 |
| 5 | [evolution-system v1.0 README](../standards/evolution-system/v1.0/README.md) | 遗传进化标准 |
| 6 | [execution-decision-matrix.md](execution-decision-matrix.md) | 场景怎么选执行形态 |
| 7 | [products/five-products](../products/five-products/README.md) | 产品切分 |
| 8 | 白皮书（可选） | [aiplat-platform-status-whitepaper.md](../../reports/whitepapers/aiplat-platform-status-whitepaper.md) — 叙事长文，**非** Gate 文书 |

`plans/` 仅在你要看 **目标态 / 未达标残差** 时打开；见 [plans/README.md](plans/README.md)。
