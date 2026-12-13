---
doc_type: Index
doc_id: FDE_GUIDES_INDEX
status: active
authority: index
purpose: FDE 操作手册总目录
owner: 朱向群
version: 1.1
last_reviewed: 2026-11-27
---

# FDE 现场交付体系 — 文档导航

**FDE**（Field Deployment Engineer）是 aiPlat 的核心用户角色——负责到客户现场完成 AI 系统交付。

## 文档角色（Batch C2）

| 文档 | 角色 | 不是 |
|---|---|---|
| `01`、`02`、`03`、`04` | 任务指南 / 操作手册 | 方法论全文 |
| `05` | 交付方法论 | 日常操作步骤 |
| `06` | 标准交付 SOP | 架构设计 |
| `templates/fde-delivery-manual.md` | 交付手册模板 | 方法论正文 |
| `docs/contracts/FDE_WORKBENCH_CONTRACT.md` | 工作台规范契约 | 操作教程 |

### 你是谁？选文档

| 我是… | 看这篇 | 5分钟能上手 |
|------|------|:---:|
| **第一天加入，完全不知道怎么用** | [01 - 快速入门](./01-fde-quickstart.md) | ✅ |
| **我要从零交付一个全新客户域** | [06 - 标准交付 SOP](./06-sop-domain-delivery.md) | ✅ |
| **日常交付客户项目** | [02 - 交付操作手册](./02-fde-delivery.md) | ✅ |
| **需要理解完整交付方法论** | [05 - 实施流程](./05-fde-implementation-process.md) | — |
| **已交付项目需要维护监控** | [03 - 运维与自演进](./03-fde-operations.md) | ✅ |
| **我要扩展系统（创建Agent/Workflow）** | [04 - 管理与扩展](./04-fde-admin.md) | — |
| **建域 / 工厂 apply / 应用库 Agent** | [创建本体+Agent 合册](../../contracts/FDE_ONTOLOGY_AGENT_OPS_MANUAL.md) | ✅ |
| **it-ops 组织试点与签收准备（八闸门）** | [ORG_L5_RUNBOOK](../../contracts/ORG_L5_RUNBOOK.md) · [ORG_M4_SIGNOFF_PACK](../../contracts/ORG_M4_SIGNOFF_PACK.md) · 管理端 `/org/pilot` | ✅ |

> **勿混淆**：本目录「⑦ 验收移交 / 客户签收」指 **FDE 项目交付签收单**；it-ops **Org M4 签收准备**（材料齐可送审，程序不打开 `m4_claim`）在仪表盘 **组织试点**，不在 FDE 工作台编号主流程里完成。

### FDE 工作台工具箱

工具栏包含跨阶段工具，按用途分三组：

| 组 | 工具 | 用途 |
|:--|------|------|
| **治理层** | 沙盒推演 / 决策血缘 / 本体分支 / 蜂群推演 | Agent推演 / 决策追溯 / 本体分支管理 / 原子拆分执行 |
| **协作层** | Agent网络 | 蜂群自组织网络可视化 + 伙伴选择 |
| **执行层** | 模板 / 录制 / 编译 | 文档模板渲染 / 操作录制→Skill生成 / OKF导出+ROI |

> 工具栏收纳策略：沙盒推演/决策血缘/蜂群推演始终可见，其余通过「更多▼」展开。

### FDE 工作台主路径（与画面 Tab 对齐，2026-11-27）

画面 `FDE_STEPS`（`FdeDashboard.tsx`）当前顺序：

```
① 业务认知 → 【交付计划】→ ② 选业务域 → ③ 问题重构 → ④ 验证价值
     选客户      上传/粘贴需求生成清单      选域           诊断           POC

⑤ 平台离线包 → ⑥ 评测护栏 → ⑥b 上线前检查 → ⑦ 验收移交 → ⑧ 运营监控 → ⑨ 快速认知
   打包（≠客户应用）   灰度/质量门      security 预检         项目签收         运维          48h 行业认知
```

**交付计划**（Tab `plan`，不编号进 ①–⑧）：

- 先选用客户 → 本页粘贴或上传需求（≥20 字）→「生成计划」；**不依赖** ③ 诊断。
- 骨架含插段：**Gate0 决策锁定**（进场前手勾部署/性能/合规/范围）、**新建域（插段）**（标准交付可 skipped）、**应用工厂并行**（`/app/factory`，手勾，不替代 ④–⑦）。
- 完成度 ≠ ⑦ 签收；需求原文不落盘；计划 JSON 在 `~/.aiplat/fde_delivery_plans/`。
- 真源：`aiPlat-core/workspace_seeds/fde/delivery_plan_skeleton.yaml` + `FdeDeliveryPlanTab.tsx`（生成/草稿）+ `FdeDeliveryPlanPhases.tsx`（进度面板）；新建域后本页灌规格见 `FdeDomainNewPanel` + `KnowledgeExtractionPanel`。

> 验证：`grep -n "key: 'plan'" aiPlat-management/frontend/src/pages/Diagnostics/FdeDashboard.tsx`；`grep -n "id: gate0" aiPlat-core/workspace_seeds/fde/delivery_plan_skeleton.yaml`。

### 阅读路线图

```
新人入职          日常交付           交付后            系统扩展
    │                │                 │                  │
    ▼                ▼                 ▼                  ▼
┌──────────┐   ┌──────────┐    ┌──────────┐       ┌──────────┐
│ 快速入门  │→  │ 交付操作  │ →  │ 运维自演进 │       │ 管理与扩展 │
│ (5分钟)  │   │ (核心手册) │    │ (持续维护) │       │ (Agent等) │
└──────────┘   └──────────┘    └──────────┘       └──────────┘
```

以上 4 篇是**操作流程**，按角色从入门到日常交付到运维到扩展。

[05 - 实施流程](./05-fde-implementation-process.md) 是**方法论参考**——角色定义、输入输出契约、验收标准、质量门。适合 PM 和 FDE 负责人制定交付计划时查阅，不是操作手册。
```

### 系统访问

| 服务 | 地址 |
|------|------|
| FDE 工作台（前端） | `http://localhost:5173/diagnostics/fde` → FDE Dashboard |
| 平台 API | `http://localhost:8003/api/platform/apps/fde/` |
| Core API | `http://localhost:8002/api/core/` |

### 相关文档

- [交付手册模板](templates/fde-delivery-manual.md) — 交付后自动生成的客户验收文档
- [输入输出文档模板](./templates/) — 10 个标准文档模板（客户档案/诊断报告/签收单等）
- [标书审查实例](./examples/bid-review/delivery-manual.md) — 投标场景实操参考
- [知识系统完整指南](../../guides/knowledge/knowledge-system.md) — 知识库反馈闭环
- [知识系统完整指南](../../guides/knowledge/knowledge-system.md) — 域本体与 FDE 集成
