---
doc_type: Index
doc_id: DOCS_INDEX
status: active
authority: index
purpose: 文档导航唯一入口
owner: 朱向群
version: 2.4
last_reviewed: 2026-11-30
---

# aiPlat 文档导航

> 系统文档的唯一入口。按角色或主题找到你需要的文档。

> **根目录只留**：本 README、[DOCUMENT_SYSTEM.md](DOCUMENT_SYSTEM.md)、[doc-paths.yaml](doc-paths.yaml)，以及短 Index stub（如 `agent-system.md`、`hermes-agent-v0.20.1-source-analysis.md`）。正文在子目录；勿在根级堆长文。

---

## 新手必读

| 顺序 | 文档 | 说明 |
| :---: | ------ | ------ |
| 1 | [guides/getting-started.md](guides/getting-started.md) | 5 分钟体验 |
| 2 | [knowledge-system.md](guides/knowledge/knowledge-system.md) | 知识管理完整指南（管线/存储/本体/RAG/运维） |
| 3 | [guides/deployment.md](guides/deployment.md) | 部署指南 |

## 架构读序（As-Is）

| 顺序 | 文档 | 说明 |
| :---: | ------ | ------ |
| 0 | [architecture/overview.md](architecture/overview.md) | **整机全景**（四层 × Harness-OS × 遗传进化 × 产品能力面） |
| 1 | [architecture/system-architecture-contract.md](architecture/system-architecture-contract.md) | 跨层 **canonical** |
| 2 | [architecture/boundary-standard.md](architecture/boundary-standard.md) | 层边界判定 |
| 3 | [architecture/core/core-layer1-latest.md](architecture/core/core-layer1-latest.md) | Layer 1 指针 → `aiPlat-core/docs/` |
| 4 | [architecture/README.md](architecture/README.md) | 架构导航（含 OS/进化锚点 · Living Spec · 合规） |
| — | [architecture/plans/](architecture/plans/) | **非现状**规划（见 [plans/README](architecture/plans/README.md)） |

## 产品能力面读序

> 与「四层平台」互补：Pi / 评测 / 知识 / 进化 / FDE / 外源·诊断。完整表见 [architecture/README.md §产品能力面](architecture/README.md)。

| 能力 | 入口 |
| ------ | ------ |
| 总索引 | [products/five-products/README.md](products/five-products/README.md) |
| Pi | [packages/aiplat-pi-runtime/README.md](../packages/aiplat-pi-runtime/README.md) |
| 评测 | [products/.../evaluation/README.md](products/five-products/modules/evaluation/README.md) |
| 知识 | [guides/knowledge/knowledge-system.md](guides/knowledge/knowledge-system.md) |
| 进化 | [standards/evolution-system/v1.0/README.md](standards/evolution-system/v1.0/README.md)（草案≠certified） |
| FDE | [guides/fde/](guides/fde/) |
| 外源·诊断 | [products/.../diagnosis/MODULE.md](products/five-products/modules/diagnosis/MODULE.md) |

---

## 按角色导航

| 角色 | 入口文档 |
| ------ | ------ |
| **架构师** | [architecture/overview.md](architecture/overview.md) 整机 → 上表「架构读序」→ [architecture/README.md](architecture/README.md)（勿先读 `plans/` 当现状） |
| **开发者** | [guides/development.md](guides/development.md) → 对应层的 `CLAUDE.md` |
| **运维** | [guides/deployment.md](guides/deployment.md) → [architecture/enterprise_deployment.md](architecture/enterprise_deployment.md)（选型三问）→ [guides/management.md](guides/management.md) |
| **安全/合规架构** | [architecture/enterprise_deployment.md](architecture/enterprise_deployment.md) → [architecture/private-control-plane.md](architecture/private-control-plane.md) → [architecture/eu-ai-act-compliance.md](architecture/eu-ai-act-compliance.md) |
| **知识管理员** | [knowledge-system.md](guides/knowledge/knowledge-system.md) |
| **FDE 交付工程师** | [guides/README.md](guides/README.md)（手册总目录）→ 按需选择 |
| **新用户** | [guides/getting-started.md](guides/getting-started.md) → [AIPLAT_CAPABILITIES.md](../AIPLAT_CAPABILITIES.md) |
| **Pi Thin Runtime（当前交付）** | [../packages/aiplat-pi-runtime/README.md](../packages/aiplat-pi-runtime/README.md) · living 摘要 [architecture/plans/pi-thin-runtime.md](architecture/plans/pi-thin-runtime.md)（≠ 五产品目标 Enterprise Runtime） |
| **要完整平台现状白皮书** | [reports/whitepapers/aiplat-platform-status-whitepaper.md](../reports/whitepapers/aiplat-platform-status-whitepaper.md) · 五维分卷 [reports/whitepapers/volumes/](../reports/whitepapers/volumes/) · 体系 [WHITEPAPER_SYSTEM.md](reference/explanatory/WHITEPAPER_SYSTEM.md) |

---

## 按目录导航

### 架构设计（architecture/）

[architecture/README.md](architecture/README.md) — 核心参考含 [execution-decision-matrix.md](architecture/execution-decision-matrix.md)、[execution-path-acceptance-checklist.md](architecture/execution-path-acceptance-checklist.md) 与 [execution-quality-gates.md](architecture/execution-quality-gates.md)；另有 ADR / 规划（非现状）/ 合规

### 操作手册（guides/）

[guides/README.md](guides/README.md) — 开发/部署/测试/本体/知识/FDE 交付等操作手册

### 设计提案（architecture/plans/design/）

[architecture/plans/design/](architecture/plans/design/) — To-Be 设计文档（非当前实现状态，以代码为准）

### 框架评估（reference/framework/）

[reference/framework/](reference/framework/) — 成熟度评估/对比/评分

### 安全（security/）

[security/](security/) — 安全架构与测试

### 跨层规范（standards/）

[standards/](standards/) — 跨层强制性规范（`规范-*.md`）

### 契约（contracts/）

[contracts/README.md](contracts/README.md) — FDE / Ontology 等跨仓契约索引（阅读顺序见该 README）

### 策略配置（reference/policy/）

[reference/policy/](reference/policy/) — 安全/运维策略

### API 协议（API/）

[API/](reference/API/) — API 参考与归因协议

### 项目（project/）

[project/PHASE_STATUS.md](project/PHASE_STATUS.md) — Phase 实施状态快照

### 其他

[reference/agents/](reference/agents/) · [reference/articles/](reference/articles/) · [audit/](audit/) · [reference/by-role/](reference/by-role/) · [reference/compliance/](reference/compliance/) · [guides/](guides/) · [reference/harness/](reference/harness/) · [reference/matrix/](reference/matrix/) · [reference/mcp/](reference/mcp/) · [reports/](reports/) · [reference/research/](reference/research/) · [skills/](skills/) · [reference/strategy/](reference/strategy/) · [tools/](tools/) · [reference/explanatory/](reference/explanatory/) · [archive/](archive/)

---

## 目录速查

> **统计口径**：`docs/**/*.md`，排除路径含 `node_modules`。
> **时点**：`2026-10-23`（D0–D5 收口 + E0–E4 guides/链接轮次后现算）。静态计数会再漂。
> **维护区**（C0 公式，同口径）：**178**（≠ 下表合计；合计含 archive / volumes / 生成快照）。
> 说明：`docs/` 树内总数 **253**（相对 C0–C4 收口 259：−7 移至根 `reports/docs-governance/`；D2 迁 archive 不减树内总数）。E1–E3 **0 迁/删**，计数相对 D5 不变。

| 目录 | 内容 | 文件数 | 维护？ |
| ------ | ------ | :---: | :---: |
| `archive/` | 历史文档 | 60 | **否**（只读） |
| `contracts/` | 跨仓契约（FDE / Ontology 等） | 43 | 是（索引见 README；§3 责任分型） |
| `guides/` | 操作手册 | 38 | 是 |
| `architecture/` | 架构设计 + ADR + 规划 | 29 | 核心参考是；plans 非现状 |
| `reference/research/` | 对标 / 验收钉死规划 | 14 | 主报告 + factory/G6/tier；治理过程见根 reports |
| `reference/explanatory/` | 白皮书体系与分卷 | 16 | 生成物按 suite；体系文档是 |
| `standards/` | 跨层强制性规范 | 10 | 是 |
| `reference/framework/` | 成熟度评估框架 | 6 | 评估时更新 |
| `architecture/plans/design/` | 设计提案（To-Be） | 4 | 过期标注 |
| `security/` | 安全架构与测试 | 4 | 是 |
| `reference/by-role/` | 角色索引 | 4 | 是 |
| `reports/` | 生成报告快照 | 3 | **否**（重新生成） |
| `API/` | API 协议 | 2 | 是 |
| `reference/policy/` | 安全/运维策略 | 2 | 是 |
| `audit/` | 合规审计 | 2 | 按需 |
| `project/` | 项目管理 | 1 | 是 |
| `reference/matrix/` | 能力影响矩阵 | 1 | 是 |
| `guides/` | 补充指南（如 PR 架构检查清单） | 1 | 按需 |
| 根下散文件（5）+ 其余 1 文件专题 | knowledge-system 等 | 5+专题 | 按需 |
| **合计** | | **253** | |

顶层子目录数：**26**（含上表各簇）。

---

## 文档治理

- **[DOCUMENT_SYSTEM.md](DOCUMENT_SYSTEM.md)**：文档系统**宪法**（类型、目录、权威、元数据、生命周期、CI）— canonical Standard，不是导航表
- **本 README**：给人找文的**导航入口**（Index）— 与宪法分工，不重复定义规则
- **[doc-paths.yaml](doc-paths.yaml)**：路径注册表（机读；生成器/自检用）
- **[reports/docs-governance/](../reports/docs-governance/README.md)**：文档治理过程材料唯一索引（C0–C4 / D0–D5 / E0–E4；已移出 `docs/reference/reference/research/`）
- **[AIPLAT_CAPABILITIES.md](../AIPLAT_CAPABILITIES.md)**：能力声明/接线索引（计数见该文件；不等于行为验收）
- **[reports/whitepapers/aiplat-platform-status-whitepaper.md](../reports/whitepapers/aiplat-platform-status-whitepaper.md)**：平台现状白皮书（**从 CAPABILITIES 生成**，`--check` 防过期；非手写第二清单）

### 校验脚本覆盖面（勿过度解读）

| 脚本 | 实际覆盖 | CI（`docs-verify.yml`） |
| ------ | ---------- | ------------------------- |
| `scripts/verify_doc_structure.py` | `docs/` **一级目录**是否已在 DOCUMENT_SYSTEM §一登记 | **已接入** `docs-verify.yml`（2026-10-23） |
| `scripts/verify_doc_links.py` | 维护区 `docs/**/README.md`（非 archive）+ DOCUMENT_SYSTEM + governance README + `docs/README` 入口一层；archive README=WARN | **非**全站正文；勿称「全站链接已检」（E2 2026-10） |
| `scripts/verify_docs.py` | by-role 链接、报告头、archive 免责、能力数裸写等（见 DOCUMENT_SYSTEM §七） | **有**（workflow 调用此脚本） |
| 白皮书 `--check` | 生成物相对指定权威源的**新鲜度** | 按白皮书/suite 流水线；≠ 无重复正文 |

---

*最后更新: 2026-10-23（D0–D5 + E0–E4 收口；`docs/` 253 / maint 178；archive 60 / research 14）*

## 按阅读目的查找

| 我想… | 看这个 | 典型路径 |
| :--- | :--- | ------ |
| 查 CI/规约会拦截的规则 | 核心规约 | 根 `CLAUDE.md`、各子仓 `CLAUDE.md`、`AIPLAT_CAPABILITIES.md` |
| 理解系统怎么设计的 | 架构设计 | `architecture/`、`reference/harness/`、`contracts/`、`reference/agents/` |
| 查某一层怎么实现 | 层设计 | `aiPlat-core/docs/`、`aiPlat-infra/docs/`、`aiPlat-platform/docs/` 等（不在根 `docs/` 一级目录） |
| 学怎么操作交付 | 用户手册 | `guides/`、`guides/fde/`、`reference/by-role/` |
| 看目标态/规划 | 设计与规划 | `architecture/plans/design/`、`architecture/plans/`（含五产品；**非现状**） |
| 用 Pi Thin Runtime | Pi 现行交付 | `packages/aiplat-pi-runtime/README.md`、`architecture/plans/pi-thin-runtime.md` |
| 查本体/Wiki/RAG | 知识引擎 | `knowledge-system.md`、`contracts/ONTOLOGY_*`、`guides/ontology.md`（指向知识系统） |
| 查安全红线 | 合规与安全 | `reference/compliance/`、`security/`、`reference/policy/` |
| 查 MCP/测试工具 | 工具与框架 | `reference/mcp/`、`tools/`、`guides/testing.md` |
| 看系统状态报告 | 报告与审计 | `reports/`、`archive/`、`reference/research/` |
