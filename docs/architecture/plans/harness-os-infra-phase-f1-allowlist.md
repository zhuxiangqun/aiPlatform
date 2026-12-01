---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F1_ALLOWLIST
last_reviewed: 2026-11-30
status: archived
authority: supporting
purpose: Phase F1 归档——harness 准入 allowlist + 迁移候选表；写死 Q3「季」起算日
scope_in: 允许留在 core/harness 的包/路径；迁出候选；M5 ratchet 基线数字
scope_out: 不宣称 Q3 达标；不执行 F2 大爆炸迁出；不替代 C5①
owner: 朱向群
version: 1.0
---

# Phase F1 归档 — Harness 准入 allowlist + 迁移候选

> 规划：[`harness-os-infra-managed-agents.md`](./harness-os-infra-managed-agents.md) Phase F · F1。  
> **无本表不得宣称「F 已启动」。** 本文件归档即 F 启动。

## 0. Q3「季」起算（写死）

| 项 | 值 |
| ---- | ----- |
| **起算日** | **2026-11-30**（本 F1 表评审归档日） |
| 复测窗 | 约 90 天（或团队约定窗）；与 M5 ratchet 同节奏 |
| 不是 | 自然日历季；不是 A2 清零日 |
| Q3→达标 | allowlist **外**命中连续 **两季为 0** 且 A2 全部 move/wrap 有证据 |

机器可读副本：[`harness-f1-allowlist.yaml`](./harness-f1-allowlist.yaml)。

---

## 1. 准入 allowlist（允许留在 `core/harness/`）

原则：**机制 / 语义内核**可留；**设备实现 / 厚领域策略 / 产品面**进迁移候选。

| 包 / 路径 | 理由（机制内核） |
| ----------- | ------------------ |
| `syscalls/` | 唯一能力入口面 |
| `execution/`（含 `loop/`、`session_events`、`exec_adapter`、pipeline） | 运行时调度与 Session 门面 |
| `execution/engines/`、`execution/langgraph/` | 执行后端抽象（非 docker CLI 直调） |
| `kernel/` | 执行上下文 / profile |
| `infrastructure/gates/` | Policy / Sandbox / Approval 门禁 |
| `infrastructure/crypto/`、`infrastructure/di/`、`infrastructure/hooks/`、`infrastructure/config/`、`infrastructure/approval/`、`infrastructure/gateway/` | 横切基础设施（非容器 SDK） |
| `assembly/` | 上下文/提示装配 |
| `interfaces/` | 端口与协议 |
| `memory/` | 记忆子系统（机制） |
| `routing/`、`registry/`、`schemas/` | 配置驱动路由与 schema |
| `observability/`、`observation/`、`monitoring/`、`health/`、`audit/` | 观测与审计机制 |
| `meta/`、`maintenance/` | 元治理 / 资产兼容 |
| `context/`、`coordination/` | 协调机制（非业务角色硬编码） |
| `utils/`（通用工具，禁业务角色分支） | 共享工具 |
| `BOUNDARY.yaml`（及子树 BOUNDARY） | 边界声明 |
| `state.py`、`__init__.py` | 根入口 |

**说明**：allowlist **内**仍禁止新增 docker/bwrap/seatbelt/`os_sandbox` 直依赖（C5② ratchet）；设备实现走 wrap→move，不因「在 execution 包内」豁免。

---

## 2. 迁移候选表（allowlist 外或包内设备嫌疑）

处置：`keep-observe`（观测保留）/ `wrap-to-infra` / `move` / `retire` / `relocate-apps`（迁 `core/apps` 或 platform）。

### 2.1 顶层包（整包倾向迁出或瘦身）

| 路径 | 处置 | 备注 |
| ------ | ------ | ------ |
| `digital_human/` | **relocate 已结（F2-12）** | 实现早在 apps；`XIAOZHU.md`→apps；harness 包删除；kickoff `…-f2-12-digital-human-kickoff.md` |
| `evo_compute/` | **keep-observe（F2-22）+ F2-78..90 + F2-172** | Eval 夹具→apps；**honesty/algo 核 keep-observe**（F2-172 再确认）；kickoff `…-f2-90-…` / `…-f2-172-…` |
| `knowledge/` | **keep-observe（F2-22）+ F2-105..171** | 产品面+漏网+外围剥离；真核 keep-observe；kickoff `…-f2-171-knowledge-kernel-periphery-close-kickoff.md` |
| `ontology_engine/` | **keep-observe（F2-22）+ 子模块迁出（F2-92..103）+ F2-104** | 产品面→`apps/evaluation`；余核/data_source 观察；kickoff `…-f2-104-ontology-product-wave-close-kickoff.md` |
| `knowledge_pipeline/` | **keep-observe（F2-22）+ F2-49..76 + F2-77 + F2-173..177** | 产品面→apps；**FactLedger keep-observe**；纯 Gateway/eval gates/vendor suite→apps；**ledger-bound suite 仍核（F2-177）**；kickoff `…-f2-177-…` |
| `evaluation/` | **relocate-done（F2-23..41）** | 厚包+`standards_rules.yaml`→`apps/evaluation`；harness=shim；kickoff `…-f2-41-eval-standards-yaml-kickoff.md` |
| `learning/` | **relocate-done（F2-42..46）** | 厚包→`apps/learning`；harness=shim；kickoff `…-f2-46-learning-network-kickoff.md` |
| `training/` | **relocate-done（F2-47）** | →`apps/finetune`；harness=shim；kickoff `…-f2-47-training-finetune-kickoff.md` |
| `agents/` | **relocate 已结（F2-13）** | kpi/strategy → `apps/agents`；harness shim；kickoff `…-f2-13-agents-kickoff.md` |
| `tools/` | **keep-observe（F2-14）** | harness 仅 `toolsets` 运行时门禁；实现在 `apps/tools`；kickoff `…-f2-14-tools-kickoff.md` |
| `document/` | **relocate 已结（F2-10）** | → `core/apps/document`；harness shim；kickoff `…-f2-10-document-kickoff.md` |
| `multimodal/` | **relocate 已结（F2-11）** | → `core/apps/multimodal`；harness shim；kickoff `…-f2-11-multimodal-kickoff.md`；**media_* 已并入（F2-4）** |
| `generation/` | **relocate 已结（F2-7）** | → `document_intelligence/answer_generator`；harness shim；kickoff `…-f2-7-generation-kickoff.md` |
| `deployment/` | **relocate 已结（F2-8）** | → `core/apps/ops/deployment`；harness shim；kickoff `…-f2-8-deployment-kickoff.md` |
| `canary/` | **relocate 已结（F2-9）** | → `core/apps/ops/canary`；harness shim；kickoff `…-f2-9-canary-kickoff.md` |
| `finance/` | **relocate 已结（F2-15）** | → `core/apps/value`；harness shim；kickoff `…-f2-15-finance-kickoff.md` |
| `arena/` | **relocate 已结（F2-16）** | → `core/apps/eval/arena`；harness shim；kickoff `…-f2-16-arena-kickoff.md` |
| `practice/` | **keep-observe（F2-20）** | PraxisRecorder=Loop 可观测；kickoff `…-f2-20-practice-kickoff.md` |
| `decision_shadow/` | **keep-observe（F2-22）** | Ollaya 旁路；默认 enabled=false |
| `models/` | **relocate 已结（F2-17）** | `spec_lifecycle`→`core/apps/workbench`；harness shim；kickoff `…-f2-17-models-kickoff.md` |
| `data_source/` | **relocate 已结（F2-18）** | `realtime_context`→`apps/agents`；harness shim；kickoff `…-f2-18-data-source-kickoff.md` |
| `actions/` | **relocate 已结（F2-19）** | `action_bridge`→`apps/agents`；harness shim；kickoff `…-f2-19-actions-kickoff.md` |
| `artifacts/` | **keep-observe（F2-21）** | ArtifactRegistry=Pipeline 产物存储；kickoff `…-f2-21-artifacts-kickoff.md` |
| `scheduler/`、`optimization/`、`feedback_loops/`、`intervention/`、`restatement/`、`named_workspace/`、`security/` | **keep-observe（F2-22）** | 内核机制薄包；见 F2-22 波次纪要 |
| `smoke/` | **relocate 已结（F2-6）** | → `core/apps/ops/smoke`；harness 留 shim；kickoff `…-f2-6-smoke-kickoff.md` |
| 根 `team_*.py`、`teamai_seed_export.py` | **relocate-done（F2-1+F2-48）** | → `harness/team/`；根留 shim；F2-48 callers→canonical；kickoff `…-f2-48-root-shim-consolidate-kickoff.md` |
| 根 `integration.py` | **retire 已结（F2-2）** | 死影；运行时始终为 `integration/` 包；kickoff `…-f2-2-kickoff.md` |
| 根 `evolution_engine.py` | **relocate-done（F2-3+F2-48）** | → `evo_compute/evolution_engine.py`；根留 shim；F2-48 callers→canonical |
| 根 `media_ops.py`、`media_skill_handlers.py` | **relocate-done（F2-4+F2-48）** | → `apps/multimodal/media_*.py`；根留 shim；F2-48 callers→canonical |

### 2.2 A2 设备嫌疑点（延续 inventory；漏列=守卫盲区）

| ID | 调用点 | 处置（F1 时点） | 状态（2026-11-30） |
| ---- | -------- | ----------------- | ------------------- |
| A2-01 | `os_sandbox.build_os_sandbox_cmd` | wrap→move | **已 move（F2-5）**→`infra.exec.os_sandbox`；harness shim |
| A2-02 | `execution/sandbox.py` → os_sandbox | wrap-to-infra | **经 Adapter→infra**（F2-5）；无直 import |
| A2-03 | `exec_drivers/local.py` | wrap-to-infra | **经 Adapter→infra**（F2-5）；无直 import |
| A2-04 | `core_facade.get_os_sandbox_status` | keep→infra 探测 | **已指 infra.exec.os_sandbox**（keep 探针） |
| A2-05 | production_depth / harness_factors | keep-observe | **已指 infra.exec.os_sandbox**（keep 探针） |
| A2-06 | DockerSandbox / `docker run` | wrap-to-infra | **经 `run_docker_cli`（C5①）**；无直 subprocess |
| A2-07 | `exec_drivers/docker.py` | wrap-to-infra | **经 `run_docker_cli`（C5①）**；无直 subprocess |
| A2-08 | pipeline `create_sandbox` | wrap（Exec Adapter） | 已 lazy + adapter |
| A2-09 | exec_drivers registry | wrap 随 driver | **keep（已在 `core/apps/exec_drivers`）**；非 harness 设备债 |
| A2-10 | bwrap / seatbelt | move 随 A2-01 | **已随 A2-01 move（F2-5）** |
| A2-11 | sandbox env 剥离过窄 | D-min-1 | **已扩面** |
| A2-12 | secrets getenv 回退 | D-min-3 | **已禁宽回退** |
| A2-13 | adapter 明文 api_key | D-min-2 | **已禁明文落库** |
| A2-14 | security_view | keep-observe | keep |
| A2-15 | exec_drivers/ssh | wrap（infra.exec.ssh 已并存） | **infra `kill_hand` + spawn_hand/remote kill（Q2-kill-remote + ssh-pkill）**；apps/ssh 遗留并存 |

**A2 计数（复测 2026-11-30 晚）**：全表 **15**；已结/wrap·move/keep：**14**；剩余 observe keep：**1**（A2-14 security_view）；**open/partial 设备债 → 0**（09→apps keep；15→infra kill_hand）。

---

## 3. M5 ratchet 基线 + F5-min + F5-progress

| 指标 | 2026-11-30 基线 | F5-min | F5-progress（post F2-171） | 方向 |
| ------ | ----------------- | -------- | --------------------------- | ------ |
| A2 设备嫌疑点（全表） | 15 | 15 | **15** | — |
| A2 仍 open/partial | 12→**0**（仅 A2-14 keep-observe） | **0** | **0** | 持平 |
| relocate-apps **未结**（机读） | ≥8 候选 | **0**（`relocate-done`=17） | **0**（`relocate-done`=17） | 持平 |
| keep-observe 顶层包（机读） | ~25 | 20→**17** | **17** | 对齐机读 |
| C5 直依赖新增 | 0 | **0** | **0** | 不升 |
| F3 文档 | 未结 | **已结** | **已结** | — |

> F5-min = 季中检查点；F5-progress = 满季复测**流程立档** + F2-171 后快照（season_day≈1）。**均不是** 90 天整季退出；Q3 仍「部分」。  
> 纪要：[`harness-os-infra-phase-f5-min-kickoff.md`](../../archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-f5-min-kickoff.md)、[`harness-os-infra-phase-f5-kickoff.md`](../../archive/harness-os-infra-kickoffs-2026-12/harness-os-infra-phase-f5-kickoff.md)。  
> 复测对比本表 + `harness-f1-allowlist.yaml`；**禁止**无理由调高基线。

---

## 4. 非本归档

- F2 迁出主线（**F2-1..171**）：产品厚包已结 + kpipe + evo + ontology_engine + knowledge（F2-105..171）；真核 keep-observe  
- **F3 已结**：`harness/index.md` substrate vs kernel；kickoff `…-f3-kickoff.md`  
- **F5-min 已结**；**F5 流程已立**（进度快照）；season_day≥90 正式退出另签  
- C5 选项① 生产零直依赖（另见 C5① kickoff）  
- D-vault 实现（另见 D-vault kickoffs）  

---

## 5. 签字（归档）

| 角色 | 姓名 | 日期 |
| ------ | ------ | ------ |
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
| 代码 Owner | 朱向群 | 2026-11-30 |
