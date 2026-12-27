---
doc_type: Architecture
title: 能力资产统一生命周期（工厂 ∩ 单独生成，对齐 COMPAT）
status: draft
authority: design-target
language: zh-CN
created: 2026-12-23
updated: 2026-12-26
doc_id: CAPABILITY_ASSET_UNIFIED_LIFECYCLE
last_reviewed: 2026-12-26
purpose: 工厂与单独生成共用 admit 回执与薄 lifecycle；不另起 COMPAT 状态机；P0–P5 已落地
scope_in: Agent / Skill / Tool / MCP / Team 准入、app-scope 解析、deploy 硬门、BOM、一键晋升、§98f 守卫
scope_out: 不替代契约 82–85；不把 capability_registry.yaml 当 bind 投影；sanitize 媒体合同模板不得长期留在 harness（见 harness-media-pack-decouple.md）
---

# 能力资产统一生命周期 — 完整可落地方案（修订终稿）

> **设计权威（非契约正文）。** P0–P5 已按切片落地；执行/可调度真源仍是 `asset_compat.py` 与契约 82–85。  
> 对照：[`external-asset-interop-compat-tiers.md`](./external-asset-interop-compat-tiers.md)、[`system-architecture-contract.md`](../system-architecture-contract.md) 条款 82–85。  
> **相对「旧完整终稿」**：废弃独立状态机（`schema_ok → compat_resolved → reviewed → schedulable`）；保留产品/BOM/晋升/流水线叙述与流程图。  
> **评审吸收**：第 1–2 轮 8 项裁决 + 第 3 轮 4 处文档修正已写入；守卫见 `scripts/check_capability_asset_lifecycle_gates.py`（§98f）。

---

## 0. 一句话

单独创建与应用工厂共用同一套 **Agent / Skill / Tool / MCP / Team** 准入语义；在**现有 COMPAT tier + `schedulable` 推导**之上加统一 **admit 回执**与薄 lifecycle；**架构出 BOM**，**工程师按 BOM + 可执行边界规则落地**；可绑能力来自**运行时注册表投影**；工厂默认 **App 内资产**，经 **显式一键晋升** 进入工作区应用库。

产品文案可写「Workflow」；资产 kind / BOM 一律用 **`team`**（见 §3）。

---

## 1. 开工裁决（三轮闭合）

| 轮 | 点 | 裁决 |
|----|----|------|
| 1 | 勿新建状态真源 | **接受**；admit 只出薄 lifecycle + 映射，不取代 COMPAT **tier** |
| 1 | Workflow vs Team | **定死**：BOM/`AssetKind` = **`team`**；「Workflow」= Team 画布/声明式形态；**不**新建 `~/.aiplat/workflows` |
| 1 | app-scope 解析 | **接受**；P0 必含定义 + 验收 |
| 1 | 边界规则可执行化 | **接受**；抽 `asset_boundary_rules.yaml` |
| 1 | 投影源口径 | **定死**：运行时注册表（Path0 `HANDLERS` + ToolRegistry + MCP 已连接面 ∩ allowlist + 可引用 Engine Skill）；**不是** `capability_registry.yaml` |
| 1 | P0 deploy 硬消费回执 | **接受**（拆成对话预览 / 全功能两档，见 §8.1 / §12） |
| 2 | Agent `schedulable` 语义 | **写死** = `chat_ok`（含 `needs_binding`）；deploy 不得一刀切误杀对话预览 |
| 2 | lifecycle ↔ tier 正交 | **写死**；补 `deprecated` 读侧兼容 + Agent `bound_ready`；`compat_resolved` 含 `needs_binding` |
| 2 | resolve 签名 / 搜索链 | 可选 `app_name`，无参行为不变；Path0 / 内置引擎资产不可被 app 同名遮蔽 |
| 2 | P1 重点 | **不是**媒体名表（HANDLERS 已是真源）；补三路投影统一 + 边界 YAML 三处消费 |
| 2 | §12 验收切片 | 5→P1b、6→P3、8b 晋升后可见→P4；P0 只验未晋升不写工作区 |
| 3 | MCP/Skill `schedulable` 对拍代码 | **接受**；gated≠allowlist 一刀切；Skill 含 missing/cycle |
| 3 | 图 6/7 连线与命名 | **接受**；已修 |
| 3 | app 路径 / teams / UI 双口径 | **接受**；已修 |
| 3 | lifecycle ≠ 运行态；契约仅加链 | **接受**；已写明 |
| 3b | 契约 82–85 证据链 | **已落地**（工作区 diff：仅加链+两档说明，不改原语义） |
| 3b | `enabled` 跨资产归一 | **定死**：Tool→`draft`；Agent→`ready`；admit 复用现网，不统一映射 |

**结论：修订终稿可以开工 P0。** 不再长第二套状态机。

---

## 2. 问题与目标

### 2.1 现状问题

| 问题 | 表现 |
|------|------|
| 双轨规范 | 单独路径：COMPAT / 审批 / listed；工厂：sanitize + conformance + 落盘即用 |
| 工厂封闭名单 | 媒体名表曾被工厂私用；与「可绑=注册实现」语义不符（媒体侧 As-Is 已收口到 HANDLERS，见 §7） |
| 生成过窄 | `agent_engineering` 几乎只出 Agent+Skill，未按边界按需出 Tool/MCP/Team |
| 架构未约束物料 | `architecture` 很少给出「该建哪类资产」 |
| 晋升断裂 | 工厂产物在 `apps/{app}/`，工作区 `/workspace/*` 看不到；只能手工导入 |
| 缺口时机错 | 执行期 `Skill not found` 才暴露，再回工厂补 |

#### 图 1 — 现状双轨（问题）

```mermaid
flowchart TB
  subgraph alone [单独路径_已有规范]
    A1[创建_导入_草稿]
    A2[COMPAT_tier]
    A3[试用_schedulable]
    A4[审核_listed上架]
    A1 --> A2 --> A3 --> A4
  end
  subgraph factory [工厂路径_平行逻辑]
    F1[agent_engineering写apps包]
    F2[factory_sanitize私有remap]
    F3[generated_conformance]
    F4[落盘即本app可用]
    F1 --> F2 --> F3 --> F4
  end
  A3 --> RT[运行时_sys_skill_call_Path0_ToolRegistry]
  F4 --> RT
```

### 2.2 目标

1. **单一准入** `admit`（CoreFacade）：工厂与单独 UI 共用。  
2. **Bindable catalog = 运行时注册表投影**（废除工厂私有封闭名单概念）。  
3. **架构 BOM → 工程师按边界生成**（含 Tool/MCP/Team 草稿）。  
4. **生成期闭合缺口**；执行期不生成资产。  
5. **工厂一键晋升到工作区**（显式、可勾选、可审计；完整实现属 P4）。  
6. 对齐已有边界：`AssetBoundaryHint.tsx`、外源 COMPAT 方案、契约 82–85。

#### 图 2 — 目标合流

```mermaid
flowchart LR
  subgraph entries [双入口]
    Alone[单独创建_导入]
    Factory[应用工厂_BOM发射]
  end
  Admit[admit_复用_asset_compat]
  Axes[薄lifecycle_正交_COMPAT_tier]
  RT[运行时调度]
  Promo[可选晋升工作区_P4]
  Alone --> Admit
  Factory --> Admit
  Admit --> Axes --> RT
  Axes --> Promo
```

### 2.3 非目标

- 不自动把每个工厂领域 Skill 上全球 `listed`。  
- 不写进 `/core/*` 引擎目录（晋升目标仅工作区）。  
- 不宣称 E5 / N24 certified。  
- 不删除工厂 HITL / 测真；改为消费 admit 回执。  
- 自动生成的代码实现默认 **draft**，不直接 schedulable。  
- **不**另起与 COMPAT tier 平行的状态真源（旧稿状态机作废，见 §4.0）。

### 2.4 双入口何时调 admit

| 入口 | 何时调 admit | scope 默认 | lifecycle 默认 | COMPAT |
|------|--------------|------------|----------------|--------|
| 单独创建 / 导入 | 写出文件后、试用或上架前 | `workspace` | draft（或既有工作区规则） | 写/刷新 `COMPAT.yaml`（现网 Phase A–C） |
| 工厂 batch | engineer 产物齐后、HITL/deploy 前 | `app` | draft（app 内） | app 目录写出或刷新 COMPAT；与工作区文件分离 |
| 一键晋升 | 复制到工作区后每项再 admit | `workspace` | **draft** | 工作区路径上 finalize |

---

## 3. 五类资产边界（沿用，不重写）

| 资产 | 定位 | 工厂何时新建 |
|------|------|----------------|
| **Agent** | 数字员工 / 责任单元 | BOM 声明编排职责 |
| **Skill** | 可复用流程（有 I/O） | 多步 SOP；非纯原子 I/O |
| **Tool** | 本进程原子能力 | 文件/HTTP/计算等单次副作用；无多步编排 |
| **MCP** | 外接工具箱 | 外部进程/第三方；Agent 绑定 |
| **Team** | 多阶段编排（产品名可称 Workflow） | 多 Agent / 审批分支 / 阶段串；单闭环可不建 |

链：**Agent 编排 → Skill 流程 → Tool 原子 → MCP 外部**；Team 组装已上架或本 app Agent。

选型提示 SSOT：`AssetBoundaryHint` + Core CLAUDE §5.9–5.11 → P0/P1 抽到 `asset_boundary_rules.yaml`。

### 3.1 Workflow / Team（定死）

| 概念 | 含义 |
|------|------|
| **Team** | 资产 kind（与 `AssetBoundaryHint`、`server.py` teams 一致） |
| **Workflow** | 产品/画布名：Team 的声明式多阶段编排 UI |
| 落库 | 现有 Team / workflow 模板服务路径，**不**新增 `~/.aiplat/workflows` |
| BOM | `kind: team`（文案可写「Workflow/Team」） |

---

## 4. 状态模型（修订 — 最关键）

### 4.0 旧稿状态机作废

旧「完整终稿」中的独立状态机（`draft → schema_ok → compat_resolved → reviewed → schedulable → listed`）**不得**作为实现真源或第二套 COMPAT。下列名称仅作 **派生视图**（§4.3），由 lifecycle 薄标签 + COMPAT tier / `schedulable` / `chat_ok` / `full_ok` 推导。

### 4.1 真源不变

- **执行/可调度真源**：各资产 COMPAT **tier** + 依赖 +（MCP 见 §4.2 分档）→ 推导布尔（`aiPlat-core/core/harness/maintenance/asset_compat.py`、契约 82–85）。
- **admit 不发明第二套 tier**，只附加：
  - **lifecycle**（**审批/上架轴**，与技术 tier **正交**）：`draft | ready | published | listed | deprecated`
  - **legacy `enabled` 归一口径（按资产复用现网，admit 不自造统一映射）**：
    - **Tool**：`enabled → draft`（`core/apps/tools/lifecycle.py` 165–167）
    - **Agent**：`enabled → ready`（`agent_manager._normalize_status`：「already enabled = functionally ready for review」）
    - Skill/MCP/Team：无统一 `enabled` 读路径时，沿各资产既有 lifecycle/COMPAT 字段，禁止跨资产强行同一映射
  - **scope**：`app | workspace`
  - **receipt**：issues / resolved_as / binding / mapped_tier / `chat_ok` / `full_ok` / `schedulable`
- **与运行态分离（强制）**：本文 `lifecycle` **不是** Agent 运行态。现网 `agent_manager` 已区分治理 `status`（审批生命周期）与 `runtime_state`（`initializing|running|stopped|error`）；legacy `running/stopped/...` 经 `_normalize_status` 归一到治理值。admit **不写入** `runtime_state`，禁止把 `running/stopped/error/disabled` 混进 lifecycle 枚举。

### 4.2 两轴正交（勿把下表读成绑定）

#### 图 3 — 两轴正交（非状态机真源）

```mermaid
flowchart TB
  subgraph approval [审批轴_lifecycle]
    L1[draft]
    L2[ready]
    L3[published]
    L4[listed]
    L5[deprecated]
    L1 --> L2 --> L3 --> L4
    L3 --> L5
    L4 --> L5
  end
  subgraph tech [技术轴_COMPAT_tier]
    T1[per_kind_tiers]
    T2[schedulable_bool]
    T3[Agent_chat_ok_full_ok]
    T1 --> T2
    T1 --> T3
  end
  AdmitOut[admit_Receipt映射两轴]
  AdmitOut --> approval
  AdmitOut --> tech
```

下表是 **lifecycle × 技术 tier 的共现举例**，不是「draft 绑定 needs_handler」这类状态机边。同一 lifecycle 可配任意非 blocked 的 tier；同一 tier 可处于 draft 或 listed（listed 另受 listing gate / `schedulable` 约束，契约 85）。

**UI 两栏口径（勿混写）**：

| 栏 | 来源 | 取值例 |
|----|------|--------|
| **兼容三态** | COMPAT tier / `schedulable` / `chat_ok` | 还能用 / 还差几步 / 不能用 |
| **审批标签** | lifecycle | 草稿 / 待审核 / 已发布 / 已上架 / 已弃用 |

下表最后一列只写**审批标签**；兼容三态见下方 `schedulable` 表与契约 UI。

| lifecycle（薄，审批轴） | Skill tier 例 | Agent tier 例 | Tool tier 例 | MCP tier 例 | 审批标签 |
|-------------------------|---------------|---------------|--------------|-------------|---------|
| draft | prompt_ready / handler_ready / needs_handler | persona_ready / **bound_ready** / needs_binding | schema_only / needs_impl / mapped | connectable / gated / connected | 草稿 |
| ready | 同上 + 已提交审 | 同上 | 同上 | 同上 | 待审核 |
| published | 功能审过 | 同上 | 同上 | 同上 | 已发布 |
| listed | 上架 | 同上 | listing gate 过 | 同上 | 已上架 |
| deprecated | 任意（读侧保留，禁止新 listed） | 同上 | 同上 | 同上 | 已弃用 |

**`schedulable` 推导（写死，必须与 `asset_compat` 对拍）：**

| 资产 | 代码事实 | 语义 |
|------|----------|------|
| Skill | `tier in {prompt_ready, handler_ready, tool_mapped}` **且** 无 `dependencies.missing`、无 dependency `cycle`（`asset_compat.py` ~351） | 默认可 `sys_skill_call`；缺依赖或环 → 不可默认可调度（环升 `blocked`） |
| Tool | `tier == mapped` | 默认可 `sys_tool_call`；discovery 热加载 |
| MCP | **分档**：`gated → True`（与 allowlist **无关**，工具级确认）；`connected → tool_allowlist 非空`（`allowlist_configured`）；`connectable\|blocked → False`（`asset_compat.py` 1504–1512；外源方案 §2.1·4） | 禁止写成「connected\|gated 且 allowlist 非空」一刀切 |
| **Agent** | **`schedulable = chat_ok`**；`chat_ok = tier in {persona_ready, bound_ready, needs_binding}` | **对话/试用路径**可进；**不是**全功能 |

证据：`asset_compat.py` `_AGENT_CHAT_OK`；`compute_agent_compat` 写出 `"schedulable": chat_ok`。`full_ok = tier in {persona_ready, bound_ready}`。因此 **`needs_binding` ⇒ `schedulable=True` 且 `full_ok=False`**。

**契约 83（强制）**：`needs_binding` → UI「还差几步」；对话仍可用（chat-lite）；**不是**趋向 `blocked` 的失败分支。admit 必须回传 `chat_ok` / `full_ok`。

### 4.3 派生视图（含 Agent `needs_binding`）

| 视图 | 定义 |
|------|------|
| `schema_ok` | 过 conformance 且未 `blocked` |
| **`compat_resolved`** | COMPAT 已算出可解释 tier（含诚实降级）。**Skill/Tool**：依赖满足或明确 `binding=none`。**Agent：`persona_ready` / `bound_ready` / `needs_binding` 均算 resolved**（`needs_binding` 不得在视图层被排除）。`blocked` / 应写 COMPAT 却缺失 = 未 resolve |
| `reviewed` | lifecycle ∈ {published, listed} **或** 工厂批次 HITL 通过 |
| `schedulable` | §4.2 布尔；Agent 场景必须同时看 `full_ok` |

### 4.4 clause 82–85 映射说明（不另起条款）

| 条款 | 本方案消费方式 |
|------|----------------|
| 82 Skill | admit 调现有 `compute_skill_compat` / `is_skill_schedulable`；handler 仍只写 `.draft`，升格页不变 |
| 83 Agent | admit 透传 `chat_ok`/`full_ok`/`tier`；deploy **对话预览**看 `chat_ok`，**全功能**看 `full_ok` |
| 84 Tool/MCP | 草稿 / gated / 空 allowlist 语义不变；admit 不改 min-priv |
| 85 listing | `listed` 仍要求对应资产 `schedulable`（Agent 上架全功能面另要求 `full_ok`）；无 COMPAT fail-open 不变 |

---

## 5. 核心抽象

### 5.1 Bindable catalog（运行时注册表投影）

```text
list_bindable_capabilities(kinds?) -> {
  media, tools, mcp_tools, engine_skills  # 窄可引用子集
}
```

- **规则固定**：无注册 / 不可调度 → 不可绑。  
- **成员可变**：新登记 handler/Tool/MCP → 投影变长。  
- **禁止**工厂维护第二份名字表作真源。  
- **禁止**把全历史 `apps/*/skills` 当可绑真源。  
- **禁止**把 `capability_registry.yaml` 当 bind 投影。

### 5.2 admit（统一准入）

```text
admit_capability_asset(kind, name, files, *, scope=app|workspace, ...) -> Receipt
admit_capability_batch(app_name, files_or_text, *, bom=...) -> BatchReceipt
```

实现建议：`core/harness/maintenance/asset_admit.py`，**复用** `asset_compat`（不替换 tier 计算）；经 **CoreFacade** 导出。

步骤：schema/conformance → ContentGate（如需）→ catalog resolve → draft 纪律 → 回执。

#### Receipt 字段表（规划）

| 字段 | 类型 | 说明 |
|------|------|------|
| `receipt_id` | str | 回执 id |
| `kind` | agent\|skill\|tool\|mcp\|team | 资产类 |
| `name` | str | 资产名 |
| `scope` | app\|workspace | 作用域 |
| `lifecycle` | draft\|ready\|published\|listed\|deprecated | 薄审批轴 |
| `mapped_tier` | str | 来自 `asset_compat` 的 tier，原样透传 |
| `schedulable` | bool | 与 compat 一致；Agent=`chat_ok` |
| `chat_ok` | bool | Agent 必填；其它可省略 |
| `full_ok` | bool | Agent 必填；其它可省略 |
| `compat_resolved` | bool | 派生；Agent 含 `needs_binding` |
| `resolved_as` | str\|null | catalog / Path0 / engine 命中名 |
| `binding` | none\|path0\|tool\|mcp\|engine\|… | 绑定类型 |
| `issues[]` | {code,severity,message} | 与 compat issues 对齐 |
| `fail_code` | str\|null | 硬失败时见 §5.4 |

#### BatchReceipt 字段表（规划）

| 字段 | 类型 | 说明 |
|------|------|------|
| `batch_id` | str | 批次 id |
| `app_name` | str | 工厂 app |
| `assets[]` | Receipt | 逐项回执 |
| `bom_ok` | bool | BOM 与产物集合一致 |
| `hard_fail` | bool | 任一项 blocked / 平台声称未 resolve（全功能语义） |
| `chat_preview_ok` | bool | 对话预览档可通过 |
| `full_ok` | bool | 全功能档可通过 |

### 5.3 工厂一键晋升（完整实现 = P4；P0 可 stub）

```text
promote_factory_assets_to_workspace(
  project_id, app_name, items[{kind,name}],
  *, submit_for_review=False, on_conflict=skip|bump|overwrite_draft
) -> PromoteReport
```

- 仅写入 `~/.aiplat/{agents,skills,tools,mcps,teams}`（Team 用现有工作区位置，**不**新建 `workflows` 根）。  
- 每项再 `admit(scope=workspace)` → 默认 lifecycle **draft**。  
- 审计 `factory_promote`；禁止 deploy 静默写入工作区。  
- 不写 `/core`；平台壳（已 Path0 resolve）默认 skip 或只升引用元数据。  
- handler/Tool 保持 draft/needs_impl 直至升格。

### 5.4 fail_code 最小清单

| fail_code | 含义 | 典型切片 |
|-----------|------|----------|
| `boundary_kind_mismatch` | BOM/边界判为 Tool 却只写空 Skill 等 | P1b |
| `platform_claim_unresolved` | 声称 Path0/已有 Tool 等未命中投影 | P0 全功能档 |
| `batch_receipt_missing` | deploy 无 batch 回执 | P0 |
| `agent_blocked` | Agent tier=`blocked` | P0 |
| `agent_not_full_ok` | 全功能档需要 `full_ok` | P0 |
| `bom_product_mismatch` | BOM 项与 FILE 产物集合不一致 | P1 |
| `bom_multi_agent_without_contract` | BOM ≥2 个 agent create 且无 `bom_multi_agent_waiver`（team 不豁免；缺开单契约） | P1 / 架构 sanitize |
| `schema_fail` | conformance / schema 失败 | P0/P2 |

---

## 6. App-scope 解析（P0 硬需求）

### 6.1 问题

`resolve_skill_dir(skill_id)` / `resolve_tool_py_path(tool_id)` 现为**单参**；测真读产物 FILE 块。无 app 搜索路径则「不晋升也能跑」为空话。`test_asset_compat_s6_deps.py` 对 `resolve_skill_dir` 做 mock，改签名必须保留无参行为。

### 6.2 签名与搜索链（定死）

```text
resolve_skill_dir(skill_id: str, app_name: str | None = None) -> Path | None
resolve_tool_py_path(tool_id: str, app_name: str | None = None) -> Path | None
# Agent / MCP 对称：可选 app_name；默认 None
```

#### 图 4 — app-scope 搜索链

```mermaid
flowchart TD
  Start[resolve_id_plus_optional_app_name]
  HasApp{app_name_set}
  Canon[Canonical_Path0_or_engine_hit]
  AppDir["apps/app_name/skills_tools_agents_mcps"]
  Workspace[workspace_env_engine_roots]
  ReturnHit[return_path]
  ReturnNone[return_None]
  Start --> HasApp
  HasApp -->|no| Workspace
  HasApp -->|yes| Canon
  Canon -->|hit| ReturnHit
  Canon -->|miss| AppDir
  AppDir -->|hit| ReturnHit
  AppDir -->|miss| Workspace
  Workspace -->|hit| ReturnHit
  Workspace -->|miss| ReturnNone
```

- **`app_name is None`**：与现网 **完全一致**（当前 roots：工作区 data dir → env 路径 → 打包 engine skills）。禁止借机重排现网顺序。
- **`app_name` 已给**（`scope=app`）：Canonical 命中立即返回（禁止 app 同名遮蔽 Path0 / 引擎资产）→ `~/.aiplat/apps/{app_name}/…` → 现网 roots。

工厂运行时 / 测真 / `sys_skill_call`（app 上下文）把 `app_name` 注入 execution context。Tool/MCP `.draft`：路径可解析，升格前不可 schedulable。

### 6.3 P0 验收

- 仅存在于 `apps/{app}/skills/foo` 的领域 Skill，带 `app_name` 能命中。  
- 无 `app_name` 与现网一致；不误解析其它 app。  
- 与 Path0 / 引擎同名的 app 文件 **不得**盖住正式 handler。  
- `test_asset_compat_s6_deps.py` 等单参 mock 仍绿。

### 6.4 App 内 COMPAT

- App 内资产（`scope=app`）在 admit 时写出/刷新 **同 schema** 的 `COMPAT.yaml`（或 Tool 的 `{stem}.COMPAT.yaml`），落在 app 目录树内，**不**自动写入工作区。  
- 晋升到工作区时再 `admit(scope=workspace)`，在工作区路径写 COMPAT；两边文件分离，禁止「deploy 顺带写 `~/.aiplat/skills`」。

---

## 7. Catalog 投影源（唯一口径）

```text
list_bindable_capabilities()
  ← Path0 HANDLERS（+ aliases）          # As-Is：sanitize 已 from …media_skill_handlers import HANDLERS
  ← ToolRegistry                         # P1 补进投影
  ← MCP 已连接面 ∩ allowlist             # P1 补进投影
  ← Engine Skill 窄可引用子集            # P1 补进投影
```

废除「工厂封闭名单」概念。媒体名 **现网已**以 HANDLERS 为唯一真源（`factory_artifact_sanitize.normalize_media_skill_names`）。**P1 不要再把「清媒体名表」当主目标**；真正要补的是三路投影统一 + `asset_boundary_rules.yaml` 被 Hint / BOM 闸门 / admit 三处消费。

---

## 8. 工厂流水线（目标态）

#### 图 5 — 工厂目标流水线

```mermaid
flowchart TD
  PM[pm_agent_prd]
  Arch[architect_capability_bom]
  Eng[agent_engineer_emit_by_bom]
  Admit[admit_capability_batch]
  HITL[stage_HITL_reviewed]
  Deploy[deploy_two_tier_gate]
  FE[frontend_bind_routing]
  QA[qa_true_test]
  Promo[optional_promote_workspace_P4]
  PM --> Arch --> Eng --> Admit --> HITL --> Deploy --> FE --> QA
  Deploy --> Promo
```

| Stage | 职责变更 |
|-------|----------|
| **architect_agent** | `architecture` **必须**含 `capability_bom[]`：`kind/name/reason/bind_or_create`；对照五类边界 + catalog |
| **agent_engineer** | 读 BOM + catalog；生成 Agent/Skill；BOM 要求则生成 Tool `.draft`、MCP 配置草稿、Team 草稿；能绑则只绑 |
| **闸门** | `admit_batch` 替代工厂私有 remap 真源；BOM 与 FILE 集合一致 |
| **frontend** | 只绑已 admit 的 skill_routing |
| **qa / promotion_gate** | 增加 `admit_batch_green`（按档：对话预览 vs 全功能） |
| **工厂 UI** | 「晋升到工作区应用库」勾选面板（P4） |

当前 `agent_engineering` 只出 Agent+Skill 视为 **P1b 前过渡**；终态必须跟 BOM。

### 8.1 deploy 硬门两档（对齐契约 83，禁止一刀切）

#### 图 6 — deploy 两档硬门

```mermaid
flowchart TB
  Batch[has_BatchReceipt]
  Batch --> Missing{missing_receipt_or_blocked}
  Missing -->|yes| FailMissing[fail_batch_receipt_missing_or_blocked]
  Missing -->|no| Split{gate_mode}
  Split -->|chat_preview| ChatOk{Agent_chat_ok}
  ChatOk -->|yes| PassChat[allow_chat_preview]
  ChatOk -->|no| FailChat[reject]
  Split -->|full| FullOk{Agent_full_ok_and_skill_tool_schedulable}
  FullOk -->|no| FailFull[reject]
  FullOk -->|yes| Claim{platform_claims_resolved}
  Claim -->|yes| PassFull[allow_full_deploy]
  Claim -->|no| FailClaim[fail_platform_claim_unresolved]
```

说明：`missing_receipt_or_blocked` **仅**表示无 batch 回执或 Agent/`blocked` 硬拦；「平台声称未 resolve」**只**走全功能档的 `Claim`，不得并入 Missing（避免误杀对话预览）。

| 档 | 何时 | 硬条件 |
|----|------|--------|
| **对话预览** | 工厂对话 / chat-lite 测真 | 有 batch 回执；Agent：`chat_ok`（`needs_binding` **通过**）；无 batch 硬失败 / `blocked` → 拒绝 |
| **全功能** | 全功能测真、宣称平台实现可跑、上架前部署 | Agent：`full_ok`；Skill/Tool：`schedulable`；BOM 中「平台声称」必须 `compat_resolved` 且 `resolved_as` 命中投影 |

P0 验收「未 resolve → 失败」**只适用于全功能档的平台声称**，不得误杀对话预览。

---

## 9. 按 BOM 的产出契约

### 9.1 `capability_bom[]` 字段（规划）

| 字段 | 必填 | 说明 |
|------|:----:|------|
| `kind` | 是 | `agent\|skill\|tool\|mcp\|team` |
| `name` | 是 | 资产 id / 建议名 |
| `reason` | 是 | 为何需要该类 |
| `bind_or_create` | 是 | `bind` \| `create` |
| `bind_target` | bind 时 | catalog / Path0 / tool / mcp 名 |
| `notes` | 否 | 边界提示 |

### 9.2 产出路径

| kind | 路径/形态（app 内） | 默认可调度 |
|------|---------------------|------------|
| agent | `apps/{app}/agents/.../AGENT.md` | 对话预览按 `chat_ok`；全功能按 `full_ok` |
| skill | `apps/{app}/skills/.../SKILL.md`（媒体壳绑 Path0） | 按 Skill `schedulable`；Path0 名走真实 handler |
| tool | `apps/{app}/tools/{name}.py.draft` + COMPAT | 否，须升格 |
| mcp | `apps/{app}/mcps/{name}/server.yaml` + COMPAT | 否，须 enable + allowlist；`gated` 可调度但工具级确认 |
| team | `apps/{app}/` 下 Team/画布定义（节点 = 本轮 Agent id；落点对齐现有 teams 服务，不新建 workflows 根） | 依赖 Agent；经现有 Team 契约 |

`bind_or_create=bind` 且 catalog 命中 → 不新建实现，只写引用。  
`create` 但边界判应为 Tool 却只写了空 Skill → admit **失败**（`boundary_kind_mismatch`，P1b）。

---

## 10. 「不存在」时（生成期）

#### 图 7 — 生成期缺口决策 + 执行期旁路

```mermaid
flowchart TD
  Miss[claimed_or_needed_capability]
  Miss --> Hard{hard_platform_claim}
  Hard -->|yes| CatHard{catalog_hit}
  CatHard -->|yes| BindHard[remap_or_bind_canonical]
  CatHard -->|no| Fail[stage_fail_fix_hint]
  Hard -->|no| Cat{catalog_hit}
  Cat -->|yes| Bind[remap_or_bind_canonical]
  Cat -->|no| Kind{boundary_kind}
  Kind -->|domain_SOP| GenSkill[create_Skill_binding_none]
  Kind -->|atomic_IO| GenTool[create_Tool_draft]
  Kind -->|external| GenMcp[create_MCP_draft]
  Kind -->|multi_stage| GenTeam[create_Team_draft]
  subgraph execTime [execution_time_not_generation]
    RuntimeMiss[execution_not_found]
    RuntimeMiss --> Alert[defect_alert_no_codegen]
  end
```

说明：上方为主生成期路径；`execution_time` 子图是**执行期旁路**（禁止在此触发资产生成），与 `Cat`/`Kind` 无边，刻意隔离。

| 情况 | 动作 |
|------|------|
| Catalog 可解析 | remap/绑 canonical |
| 无匹配 + 领域 SOP | 生成 Skill，`binding=none` |
| 无匹配 + 原子 I/O | 生成 Tool draft |
| 外部系统 | 生成 MCP draft |
| 多阶段编排 | 生成 Team draft（产品名 Workflow） |
| 硬声称可绑失败 | 阶段失败 + fix_hint（全功能档） |
| Agent 依赖未齐 | `needs_binding`：对话预览可过；全功能不过 |
| 执行期仍缺 | 缺陷/告警；**不**自动生成 |

---

## 11. 管理面可见性与晋升

| 位置 | 默认 |
|------|------|
| 工厂项目 / 生成应用 | 可见 app 包 |
| `/workspace/agents\|skills\|tools\|mcp\|teams` | 须一键晋升（或现行 ImportBar）；与 §5.3 写入面一致 |
| `/core/*` | 不作为工厂晋升目标 |
| `/approval` | 晋升后提交审批 → 通过 → 上架 |

#### 图 8 — 一键晋升

```mermaid
flowchart TD
  UI[factory_UI_multi_select]
  Call[promote_factory_assets_to_workspace]
  Copy[copy_to_aiplat_agents_skills_tools_mcps_teams]
  AdmitWS[admit_scope_workspace]
  Draft[lifecycle_draft]
  Submit{submit_for_review}
  Ready[lifecycle_ready]
  Approval["/approval_then_listed"]
  UI --> Call --> Copy --> AdmitWS --> Draft
  Draft --> Submit
  Submit -->|yes| Ready --> Approval
  Submit -->|no| StayDraft[stay_draft_visible_in_workspace]
```

晋升后状态默认 **draft**；可选一并 submit → ready。  
**P0**：promote 可 stub；只验收 **未点晋升则不写工作区**。

---

## 12. 实施切片与验收

### 12.1 切片

#### P0 — 对齐骨架 + 硬门（可开工）

1. **已完成**：本设计文档（三轮共 12+ 项裁决 + 流程图 + Receipt/BOM/fail_code）。  
2. **已核对 / 已落地**：clause 82–85 证据链已写入 `system-architecture-contract.md`（仅加链与两档说明，**不改**条款语义）；P0 **勿再改契约**。  
3. `admit_capability_asset` / batch：包装现有 `asset_compat`，输出 Receipt（含 `mapped_tier`/`schedulable`/`chat_ok`/`full_ok`），**不**替换 tier 计算；经 CoreFacade；单测与 `asset_compat` 对拍。  
4. **deploy 硬消费回执**（两档：对话预览看 `chat_ok`；全功能看 `full_ok` + `compat_resolved`）。  
5. **app-scope**：`resolve_*` 可选 `app_name`；Canonical 优先；无参行为不变；不破坏 s6 mock。  
6. `asset_boundary_rules.yaml` 最小集（3–5 条 + 读规则单测）；P0 **不要求** Hint/BOM/admit 三处全接线。  
7. CoreFacade + CAPABILITIES（admit / list_bindable；**promote 可 stub**，只验未晋升不写工作区）。

#### P1 — 投影统一 + 回执接入（重点不在媒体名）✅ 已落地

- sanitize / quality_gate：**写入并检查** admit 回执（`admit_agent_app_receipt` / `admit_agent_app_artifact`）。  
- **`list_bindable_capabilities`**：ToolRegistry、MCP 已连接面 ∩ allowlist、可引用 Engine Skill 与已有 HANDLERS **收成同一投影**。  
- **`asset_boundary_rules.yaml` 三处消费**：Hint（`boundary_hints` + AssetBoundaryHint note）、BOM 闸门、admit。  
- architecture `capability_bom` 字段 + 与产物集合校验（`bom_product_mismatch`）。  
- catalog 注入 `agent_engineering`（`inject_bindable_catalog`；先 media + 窄 tools）。  
- **不下线**全部 sanitize 私有模板/启发式；存在性名单退役见 **P1-retire ✅**。

#### P1-retire — sanitize 重复判定/私有名单 ✅ 已落地

- 折叠 `exclusive` → `_platform_media_canonical_names()`（HANDLERS canonical）。  
- 工具名过滤 → `_platform_tool_names()`（`list_bindable` tools；空时 FALLBACK）。  
- `_FIELD_OWNER_SKILLS` 校验侧过滤非 HANDLERS owner；发明 lifecycle 丢弃名单改名
  `_INVENT_LIFECYCLE_SKILL_DROP`（denylist ≠ catalog）。  
- §98f 加硬编码 `exclusive` / `_PLATFORM_TOOL_NAMES` SSOT 禁令。  
- 合同模板 / 字段归属启发式保留（非存在性真源）。

#### P1b — BOM 发射 Tool/MCP draft ✅ 已落地

边界规则驱动；mismatch → admit `fail_code`；默认 draft / 非 schedulable。  
`emit_bom_capability_drafts` + `validate_capability_bom`/`admit` 同码 `boundary_kind_mismatch`。  
**验收 5 在本切片。**

#### P2 — schema 共用 ✅ 已落地

conformance 与 create 同一 `schema_ok` 实现（`asset_schema.py` + `asset_schema_contract.yaml`；platform `generated_conformance` 薄委托；admit / skill·agent create 接线）。

#### P3 — Team（Workflow 画布）按 BOM ✅ 已落地

`kind: team`（`workflow` 别名归一）；绑本 app Agent；落点 `apps/{app}/teams/*.yaml`；禁 `~/.aiplat/workflows`。  
**验收 6 在本切片。**

#### P4 — 一键晋升 UI + API + 审计 ✅ 已落地

`list_promotable_factory_assets` + `promote_factory_assets_to_workspace`：写
`~/.aiplat/{agents,skills,tools,mcps}` 与 `data/teams`；`admit(scope=workspace)`
默认 `draft`（`submit_for_review`→`ready`）；`on_conflict` skip|bump|overwrite_draft；
审计 `factory_promote.jsonl`；Path0 媒体 Skill / workflows 根 skip；
Facade + GET/POST builder + 工厂 UI 勾选面板。  
**验收 8b「晋升后 draft 可见」在本切片。**

#### P5 — 守卫与文档收口 ✅ 已落地

禁 deploy 静默写工作区；禁第二套存在性判定；执行 not found ≠ 生成触发器。  
`scripts/check_capability_asset_lifecycle_gates.py` + `architecture_guard.sh` §98f：  
deploy 须 `admit_capability_batch`/`evaluate_deploy_gate`/`workspace_written`、函数体内禁 copy
`~/.aiplat/{agents,skills}` / 禁调 promote；`list_bindable` 禁读 `capability_registry.yaml`、媒体走
HANDLERS；执行 loop 禁 `emit_bom`/`admit`/`promote`；sanitize 禁私有 `MEDIA_*` frozenset / 硬编码 `exclusive` / `_PLATFORM_TOOL_NAMES` SSOT
（存在性拆除见 **P1-retire ✅**）。  
文档：图 7 / 本切片 + glossary / CAP / 契约 82–85 clause-sync。

### 12.2 验收（按切片；禁止拿后期项卡 P0）

| # | 项 | 切片 |
|---|----|------|
| 1 | admit 回执的 tier/`schedulable`/`chat_ok` 与直接调 `asset_compat` 一致（抽样） | **P0** |
| 2 | Agent `needs_binding` 不导致 admit「blocked」或误杀**对话预览** | **P0** |
| 3 | app-scope 解析命中 `apps/{app}/…`；canonical 不被 app 同名遮蔽；无参行为不变 | **P0** |
| 4a | 对话预览：有回执且 Agent `chat_ok`（含 `needs_binding`）可通过 | **P0** |
| 4b | 全功能 / 平台声称：无回执或未 `compat_resolved` → **失败** | **P0** |
| 5 | 该 Tool 却空 Skill → 同一 `fail_code` 在 BOM 闸门与 admit 出现 | **P1b** |
| 6 | BOM `team` 与 UI AssetKind 一致；无 `~/.aiplat/workflows` 新根 | **P3** |
| 7 | catalog 投影测的是 HANDLERS/ToolRegistry/MCP 连接面，不是 `capability_registry.yaml` | P0 口径 + **P1** 三路齐 |
| 8a | **未晋升不写工作区** | **P0**（无 app / 未调用 promote） |
| 8b | 晋升后 draft 可见 | **P4** |
| 9 | 媒体真源唯一为 HANDLERS；sanitize 不得另维护 canonical 集合 | **P1-retire**（§98f + 单测） |

---

## 13. 模块与 API 清单

| 项 | 位置 |
|----|------|
| 文档 SSOT | 本文 `docs/architecture/plans/capability-asset-unified-lifecycle.md` |
| admit | `asset_admit.py` + CoreFacade（规划） |
| catalog | `list_bindable_capabilities`（包装 media/tool/mcp/engine） |
| 工厂委托 | `factory_artifact_sanitize` → batch admit（P1） |
| schema 共用 | conformance 核心入 core（P2） |
| BOM | `architecture_design` SOP + 校验；`agent_engineering` 消费 |
| 边界规则 | `asset_boundary_rules.yaml`（P0 最小集；P1 三处消费） |
| 晋升 | Facade + `POST .../promote-to-workspace` + 工厂 UI（P4；P0 stub） |
| 守卫 | `scripts/check_capability_asset_lifecycle_gates.py` + §98f（P5 ✅） |
| 登记 | `AIPLAT_CAPABILITIES.md` + `capability_registry.yaml`（随实现） |
| 契约 | clause 82–85 映射说明（§4.4），不另起状态机条款 |

---

## 14. 风险与缓解

| 风险 | 缓解 |
|------|------|
| 再长第二套状态机 | admit 只出薄 lifecycle；验收 1 对拍 `asset_compat`；图 3 标明两轴正交 |
| Agent 一刀切误杀对话 | deploy 两档（图 6）；`schedulable=chat_ok` 写死 |
| 上下文灌爆 | catalog 只投影可绑面 |
| BOM 乱标 kind | 校验对照 boundary_rules + 失败样例（P1b） |
| sanitize 难拆 | P1 先委托回执；**P1-retire ✅** 拆存在性名单，保留合同模板 |
| Team 与 Pipeline 双轨 | Team 只表达组装；运行仍 Harness Pipeline |
| 误上架 | `schedulable ≠ listed`；晋升默认 draft |
| app 同名遮蔽 Path0 | 搜索链 Canonical 优先（图 4） |

---

## 15. 已拍板决策汇总

1. 统一入口 = **admit（CoreFacade）**；复用 COMPAT，不替换 tier。  
2. **无工厂封闭名单**；可绑 = **运行时注册表投影**。  
3. **架构出 BOM**；工程师按 BOM + `asset_boundary_rules` 生成 Agent/Skill/Tool/MCP/**Team**。  
4. 工厂默认 **App 内**；**一键晋升** 到工作区；不上引擎 `/core`。  
5. 执行期 **不**生成资产；代码实现默认 **draft**。  
6. **Agent：`schedulable = chat_ok`**；全功能看 `full_ok`；deploy 两档。  
7. lifecycle 与 tier **正交**；含 `deprecated`；读侧兼容 `enabled`。  
8. `compat_resolved` **包含** Agent `needs_binding`。  
9. app-scope：可选 `app_name`；Canonical 不可被 app 遮蔽。  
10. 实施顺序 **P0 → P1 → P1-retire / P1b → P2 → P3 → P4 → P5**；验收按切片。

---

## 16. 代码锚点（核实用，非宣称 admit 已实现）

| 声明 | 证据 |
|------|------|
| Agent `schedulable = chat_ok`，`needs_binding` ∈ chat_ok | `aiPlat-core/core/harness/maintenance/asset_compat.py` `_AGENT_CHAT_OK`；`compute_agent_compat` `"schedulable": chat_ok` |
| Skill `schedulable` 含 missing/cycle | 同文件 ~351：`tier in _SCHEDULABLE and not missing and not cycle` |
| MCP：`gated→True`；`connected→allowlist_configured` | 同文件 1504–1512；外源方案 §2.1·4 |
| Tool：`enabled→draft` | `aiPlat-core/core/apps/tools/lifecycle.py` 165–167 |
| Agent：`enabled→ready` | `agent_manager._normalize_status` 294–295 |
| lifecycle ≠ 运行态 | `agent_manager.py`：`status` 治理 vs `runtime_state` 运行 |
| 契约 82–85 证据链 | **已落地**：`system-architecture-contract.md` 仅加链+两档说明 |
| resolve 现为单参 | `resolve_skill_dir(skill_id)` / `resolve_tool_py_path(tool_id)`；`test_asset_compat_s6_deps.py` mock |
| 媒体名真源已是 HANDLERS | `factory_artifact_sanitize.py` `normalize_media_skill_names` → `HANDLERS` |

---

## 17. 流程图索引

| 图 | 章节 | 主题 |
|----|------|------|
| 1 | §2.1 | 现状双轨 |
| 2 | §2.2 | 目标合流（双入口 → admit） |
| 3 | §4.2 | 两轴正交（非状态机） |
| 4 | §6.2 | app-scope 搜索链 |
| 5 | §8 | 工厂目标流水线 |
| 6 | §8.1 | deploy 两档硬门 |
| 7 | §10 | 生成期缺口决策 + 执行期旁路 |
| 8 | §11 | 一键晋升 |

---

**下一步**：P0–P5 + P1-retire 已落地。宣称完成/开 PR 前走 defect-gate。
