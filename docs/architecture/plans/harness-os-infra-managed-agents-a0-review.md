---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_MA_A0_REVIEW
last_reviewed: 2026-11-30
status: approved
authority: supporting
purpose: Harness×infra×Managed Agents 规划稿 v1.6 的独立 A0 评审纪要（签字用；非契约）
scope_in: 批准结论、A0 必做项决议、签字栏
scope_out: 不替代规划正文；不宣称 To-Be 已落地；不替代缺陷单
owner: 朱向群
version: 1.1
review_cycle: on-change
related:
  - docs/architecture/plans/harness-os-infra-managed-agents.md
  - docs/reference/glossary.md
---

# A0 评审纪要 — Harness × infra × Managed Agents（v1.6）

> **独立纪要。** 批准以本文件签字栏为准；规划稿 §0.3 **不能**代替签字。  
> 规划正文：[`harness-os-infra-managed-agents.md`](./harness-os-infra-managed-agents.md)（version **1.6**）。  
> **状态：已批准**（签字人：朱向群；日期：2026-11-30）。

## 1. 决议摘要

| 项 | 决议 |
| ---- | ------ |
| 规划稿 | **批准** v1.6 作为 Phase A0 / Phase A 签字基线 |
| 文档定位 | `draft` + `supporting`；To-Be 不得作 CAPABILITIES / As-Is 依据 |
| Phase 顺序 | A0 → A →（B0 可抢先）→ B → C ‖ D-min → D-vault 另估 → F 持续 |
| 里程碑 | **M1–M4** 承诺；**M5/F** 持续；**Q1–Q7 全部达标**不设承诺日期 |

## 2. 须在本纪要收口的五项（v1.6）

### 2.1 A0-1b — §0.4 锚点复核（行号 + 语义）

| # | 纠偏结论 | 锚点 | 语义结论（签字确认） | Owner |
| --- | ---------- | ------ | ---------------------- | :-----: |
| 1 | Q6「纯对话零沙箱」假门槛 | `pipeline_engine.py:847` | conversational / 非 `stage.sandbox` **无旁路** `create_sandbox` | ☑ |
| 2 | 守卫禁 SDK 会空过 CLI/`os_sandbox` | `docker.py` subprocess；`os_sandbox` 被 sandbox/local/facade 引用 | 守卫须覆盖 CLI + import，否则 C5/Q3 假完成 | ☑ |
| 3 | resume 死路径 | `pipeline_engine.py:3024/3033`；路由 `:635` | `_load_pipeline_state` **全仓无定义**；对外已暴露 | ☑ |
| 4 | D 安全基线不全 | `sandbox.py:83-87`；`secrets_manager.py` getenv；`adapter_manager` api_key | 明文落库 + 宽回退真实存在；CredentialPool ≠ vault | ☑ |
| 5 | Error taxonomy 非从零 | InfraErrorCode / CoreErrorCode / FailoverReason | A4=合并使用，禁第三套 | ☑ |
| 6 | wake 命名冲突 | `wake_scheduler` / `wake_agent` | 续跑 API 用 `resume_session` | ☑ |

**签字范围**：行号存在 **且** 上表语义结论成立。仅 grep ✅ **不够**。语义不成立 → 回退对应 Q 判据并改规划稿。

代码 Owner 签字：朱向群 日期：2026-11-30

### 2.2 A0-8 — B0 独立缺陷

| 决议 | 内容 |
| ------ | ------ |
| 定性 | **既有缺陷**，非规划带来的工作 |
| 动作 | 开独立缺陷单；**不等** Phase B 启动即可修复合入 |
| 范围 | 补齐 `_load_pipeline_state`（或等价），使 `resume_from_checkpoint` 可续跑 |
| 回归 | 合入须附 **≥1 条非小朱 / 现有 Pipeline resume** 回归证据 |
| 门禁 | 未合入不得宣称 B-Hard / Q4 金路径通过 |

缺陷单号：`local:B0-resume_from_checkpoint` ☑ 已开单 · ☑ **已合入**（`_load_pipeline_state` + `get_stages`；回归 `test_pipeline_resume_b0.py`）

### 2.3 A0-9 — D 拆段 · D-min-5 · baseline

| 决议 | 内容 |
| ------ | ------ |
| D 拆分 | **D-min** 先结（Q5 可「部分」）；**D-vault** 按新建估工（结后 Q5 可「达标」） |
| D-min-5 选型 | ☑ **应用层 proxy 拒绝**　☐ 网络命名空间　☐ 宿主防火墙　☐ 降级为 D-min 可选 / 挪 D-vault |
| 选型说明 | 优先应用层 proxy（与 D-vault 路径同向、改动面可控）；若实施中发现工期≈vault，再纪要降级 |
| baseline SSOT | `scripts/baselines/architecture_guard_baseline.txt`（`architecture_guard.py`） |
| baseline 变更 | 须 PR 评审 + 理由；禁止调高基线绕过「无新增违规」 |
| 相关 ratchet | `engine_state_keys.txt`、`ruff_f821_baseline.json` 等同规 |

### 2.4 A0-6 — 内部符号与 M2 复核

| 决议 | 内容 |
| ------ | ------ |
| 原则 | 新能力优先内部符号，降低 CAPABILITIES 同步成本 |
| M2 复核 | **CAPABILITIES owner + 模块 owner 共同签字**（本仓两角色均由朱向群兼任时可一人双签） |
| 未升级 | 在 `ARCHITECTURE_STATUS` 标「内部符号，非 CAPABILITIES」 |

### 2.5 §0.3 — 里程碑承诺边界

确认写入管理预期：**不以「Q1–Q7 全部达标」为带日期 KPI**；对外承诺以 M1–M4 为准。

管理方知悉签字：朱向群 日期：2026-11-30

## 3. A0 清单状态（执行勾选）

| ID | 项 | 状态 |
| ---- | ----- | :----: |
| A0-1 | 规划稿 + glossary + plans/README 入库 | ☑ |
| A0-1b | 本纪要 §2.1 语义签字 | ☑ |
| A0-2 | 本纪要批准签字（§4） | ☑ |
| A0-3 | §2 To-Be / B 清单 / 部分四要素 / C5 | ☑ 沿用正文 |
| A0-4 | `resume_session` 定名；glossary 已区分 wake_* | ☑ |
| A0-5 | `ARCHITECTURE_STATUS` Q1–Q7 证据骨架 | ☑ |
| A0-6 | M2 复核人已确认（§2.4）；**2026-12-01 首批双签升级已执行**（见 `harness-os-infra-m2-a06-capabilities-review.md`） | ☑ |
| A0-7 | E3：默认独立；`shared_session=true` 显式 | ☑ |
| A0-8 | B0 缺陷单 + 回归要求（§2.2） | ☑ |
| A0-9 | D 拆段 + D-min-5 选型 + baseline（§2.3） | ☑ |

## 4. 批准签字

**批准进入 Phase A0（完成上表后进入 Phase A；B0 可并行抢先）。**

| 角色 | 姓名 | 签字 | 日期 |
| ------ | ------ | ------ | ------ |
| 规划作者 | 朱向群 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 朱向群 | 2026-11-30 |
| 代码 Owner（§0.4） | 朱向群 | 朱向群 | 2026-11-30 |
| CAPABILITIES Owner | 朱向群 | 朱向群 | 2026-11-30 |

## 5. 附录：Phase 启动时再收口（不阻塞本纪要签字）

| 项 | 何时 | 内容 |
|----|------|------|
| 远程 hand 最小定义 | Phase C 启动 | 见规划 Phase C：core 主机外 + infra handle；夹具写死选用 MCP/VPC runner/远程 sandbox 哪一种 |
| Q3「季」起算 | F1 归档 | **已写死 2026-11-30**（见 `harness-os-infra-phase-f1-allowlist.md` §0） |
