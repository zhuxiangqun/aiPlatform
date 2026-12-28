# 小朱数字人 — 能力契约

> **文档定位**：内部**能力契约**（边界 / 感知 / 知识分层 / 已接线能力）。不是面向用户的产品定义，也不是运维手册。  
> **产品定义**：[`小朱产品定义.md`](../../../../docs/products/digital-human/小朱产品定义.md)  
> **运行与迭代**：[`RUNTIME.md`](./RUNTIME.md)（链路 / 环境变量 / 测试 / 缺口 / 速查）  
> **受控自演进**：[`EVOLUTION.md`](./EVOLUTION.md)  
> **状态**：2026-12-11 代码为准。设计变更先改契约再改代码；缺陷可代码先行 + 24h 回填。冲突以代码为准。  
> **规约**：Agent SOP 仍只属于 `AGENT.md`。

### 0. 术语

| 词 | 含义 |
| --- | --- |
| **DOM / 页面地图** | 问时从真实 DOM 扫的可见控件；经 `context.dom` 结构化上送 |
| **pageData** | 页面上报的隐形短事实（进度、下一步、锁原文等）；不含名词表 |
| **简报** | `platform_status_brief`：本机资产/菜单实况 |
| **知识层** | CAPABILITIES / 受控 Wiki / 简报；词义与机制按需 `query_platform_knowledge` |
| **deep 路由** | 须 `reportPageData` 短实况的高频页（**不**要求名词表） |
| **HUMAN_GATE** | 人批后才能写入组织知识/进化提案生效 |

---

## 1. 它是什么

管理端**规范工作区 Agent** `platform_consultant`：专用页 `/workspace/xiaozhu`，浮层 `FloatingDigitalHuman` 全局入口。应用 `apps.yaml` → `digital_human`。实现在 `core/apps/digital_human/`。

用户问 aiPlat「现在有什么、这一页怎么用、该走工厂还是 Agent」；通用知识可答，须标明 **不是本平台既有资产/能力**。指导 ≠ 代执行。

**能力脊**：`capturePageMap`（DOM）+ `reportPageData`（隐形实况）→ `generate_answer`：**一轮理解契约** `consult_turn_plan`（澄清 ask/proceed + 闭集选源 + 粗意图，同一次 LLM；失败再规则降级）→ 口令/反馈/简报灌证 → `platform_consultant` 按计划调 Skill → **`answer_verify`（结构闸：禁析页原文、禁只推顶栏）** → **`answer_audit`（依据审计，用户可见三态）**。知识范围=域 YAML + CAPABILITIES/受控 Wiki（非 CRAG）。**禁止**人手 `when_to_use` YAML / 心智卡当权威；**禁止**澄清/选源/粗意图三套独立 LLM 打架；`understand_ask` 仅作 turn_plan 失败降级。

| | answer_verify | answer_audit |
| --- | --- | --- |
| 时机 | 出答后闸门（可重试/降级） | 最终稿上；WS `audit` 字段 |
| 真值 | 答是否点名证据 token/DOM label | **重查**已接线源后答与依据是否成立 |
| 用户可见 | 通常不展示 gaps | 答末「溯源：」中文源名 + 三态/分析/检查项；展开才见重查摘（禁止「正确」措辞） |

可信 = 挂已接线权威源 + 过结构核对 + 无捏造标识；用户反馈只改体验。审计员不吃小朱附件当唯一真相；**不认答面中文口癖**。

**审计分层**：① 卫生门（无 citation / 未接线源 id / 重查空 → `untrusted`；**不**用人写 overlap/过满硬规出 `trusted`）→ ② **独立裁决主路径**（默认 `AIPLAT_ANSWER_AUDIT_JUDGE=ollaya`，经平台 `independent_decide` → Ollaya **多轴** `/api/decide`：三态+主因+passable+风险，证据分栏对齐工厂 HITL；失败诚实 unavailable，不偷换 LLM。`auto`=Ollaya 优先+**同构多轴** LLM 兜底；`llm`=仅 clarify 多轴 JSON）→ ③ 可选对照影子（`AIPLAT_ANSWER_AUDIT_SHADOW=1`，不替代主裁决）。`AIPLAT_ANSWER_AUDIT_INDEPENDENT=0` 可关独立裁决（仅卫生门→`partial`）。工厂 HITL / blame 同走多轴 typed decide。

画布操作说明给人看（页面 UI 文案），顾问靠 DOM + pageData 短实况 + 知识层；**不**维护平行答法 SSOT / 名词表。

运行时身份与历史迁移动记见 [`RUNTIME.md` §2](./RUNTIME.md)。

### 1.1 能力边界

| 能做 | 不能做 |
| ------ | -------- |
| 任意路由解释当前页用途、可见字段、告警、按钮 | 执行器 / 审批人 / 改配置 / `pipeline.start` |
| 据磁盘简报答资产名单与菜单路径 | 开放 Wiki/CRAG 客服（`semantic_injection: false`） |
| 心智卡答用法；概念题优先系统真相/受控 Wiki；**仅显式要能力清单**才灌 CAPABILITIES AUTO-STATS/章节目录 | 手册全文注入；无检索词仍灌整章目录；用 Wiki 覆盖简报名单 |
| `[ACTION:navigate:/path]`（须在本轮简报内，每答最多一个） | 设计目标说成已实现；猜未上报本页字段 |
| 外部通识 + 「通用说明，非 aiPlat 既有」 | 语音唤醒（浮层 `textOnly`） |

### 1.1b 安全与合规

| 必须 | 禁止 |
| --- | --- |
| `tool_whitelist: []`；取证仅 `required_skills` | 开放检索 Tool / CRAG |
| navigate ∈ 简报且角色可见 | 无权跳转、跨租户臆造 |
| 笔记/轨迹按 `tenant_id` 隔离 | 跨租户读写 |
| 简报只报 id/status/error_code | 贴源码、密钥、密码、验证码 |
| 指导操作；诚实未见 | 代执行 / 审批 / 静默改选模 |

### 1.1a 感知两件 + 知识层（强制）

> 看见什么指什么（DOM）；看不见才上报（pageData）；词义/机制走知识层。**禁止**人工名词表与答法包定稿短路。

| 件 | 只允许 | 禁止 | 入口 |
| --- | --- | --- | --- |
| **DOM** | 按钮/顶栏/下拉选项/表单值/页签/标题 | 旁白、`data-consultant-note`、操作口令；塞进可截断 `data` 文本当 SSOT | `capturePageMap` → `context.dom` → `analyze_page` |
| **pageData** | 绑定、进度、算好的 `*下一步`、首选去向、锁原文、列表计数 | 控件目录、howto、`guideGlossary`、每页答法数组 | `reportPageData` → `context.data` |
| **知识层** | 词义/机制/能力登记 | 每页人手名词表；答法包短路当权威 | `query_platform_knowledge` / 简报 / CAPABILITIES |

**裁决**：Agent + Skill（analyze_page / query_platform_knowledge）→ pageData 实况 → 简报。`present|trimmed` 的 DOM 禁止说「未见地图」。

#### 1.1a-1 防越界自检（改小朱相关代码前必问）

| 你要放的内容 | 放哪 | 禁止放哪 |
| --- | --- | --- |
| 本屏会变的状态（绑没绑域、进度%、有无计划） | **pageData** 短字段 | 心智卡当实时源 |
| 算好的「下一步 / 首选去向」一句 | **pageData** `*下一步` / 首选去向 | 每页答法数组 |
| 本轮按钮/下拉叫什么 | **DOM** | pageData 控件目录 |
| 稳定产品规矩（规格不落盘、Vault≠SRS、选模链） | **CAPABILITIES / 简报 / AGENT 边界**（闭集已无心智卡源） | 人手心智卡当权威；pageData howto；机制启发式 |
| 「点哪里做完」操作说明书 | **画面给人看**；顾问靠 DOM + `*下一步` | pageData / 答法包 per-page 条目 |
| 登记能力 / 符号 / 机制实现 | **query_platform_knowledge**（域 YAML + **capability_registry 符号** + CAPABILITIES 章摘且跳过「自动同步」空壳 + **代码图/能力图现行短摘**）；机制题**不注**心智卡全文、不摘 design/draft Wiki | 全图灌 prompt；把自动同步错章当事实；开放 CRAG |
| 本轮查哪类权威源 / 能否作答 | **decide_consult_turn_plan**（同一次 LLM：ask/proceed + 闭集 sources + ask_type；`EvidenceProvider` 校验；失败规则降级）。旧 `select_lookup_plan` / `decide_consult_clarify` 仅作降级兼容 | 人手 when_to_use；澄清/选源/粗意图三套 LLM；问句 if 主路由；模型自造源 id |
| 答是否可采信 | **run_answer_audit**（重查活证据 → Ollaya **多轴** typed decide：三态+主因+passable+风险，证据分栏对齐工厂 HITL；失败再审计模） | 人写硬规当主裁判；单题三态糊弄；答法=审法自检回声；只吃小朱附件；开放通识当真值 |

**纠错纪律**：小朱答错时，先判「缺的是实时事实还是稳定规矩」——缺事实补 pageData/DOM；缺规矩补 Layer B；**禁止**为图省事把 `what/can/why/not` 或操作说明书写进 `reportPageData`（定向靠 `purpose`+DOM；说明书留 UI / Layer B）。  
**形状门禁（防复发）**：
1. **写入前剥除** — `sanitizePageDataBoundary`：越界键永不进 store / 顾问 payload  
2. **开发态 throw** — `assertPageDataBoundary` 在 Vite `DEV` 抛错（禁止只 warn 继续塞）  
3. **CI 硬拦** — `scripts/check_pagedata_boundary.py`（含 `what|can|why|not`）经 `architecture_guard.sh` §102b  
4. vitest + deep 路由覆盖仍由 `check_consultant_layer_a` / `consultantLayerACoverage.test.ts` 负责

### 1.2 知识分层 A / B / C

| 层 | 放什么 | 载体 |
| :--: | -------- | ------ |
| **A** | 会变短事实 | pageData / 简报（**无**名词表） |
| **B** | 稳定怎么用 | 心智卡；CAPABILITIES；受控 Wiki 短摘 |
| **C** | 通识 | 模型 + disclaimer |

优先级：**当前页 > 会话 > 笔记 > 简报 > 心智卡/B > 通用**。B 内：**简报/当前页 > CAPABILITIES > Wiki**。

信息面 ≠ 知识沉淀（产品 §5.1）。Wiki 短摘门禁：概念题触发、白名单集合、≤2 段 ≤800 字、禁 CRAG；详环境变量见 [`RUNTIME.md` §3](./RUNTIME.md)。

### 1.3 全站页面感知契约

| 契约 | 状态 |
| -------- | ------ |
| 菜单均有 `PAGE_PURPOSE` | ✅ `pageManifest.ts` |
| 浮层带 route/label/group/purpose | ✅ |
| 画面定向（在哪/怎么用） | ✅ payload 锚点 `路由/页名/本页目的` + DOM；Agent 定稿，无答法包短路 |
| 无 pageData 时 | ✅ PURPOSE + DOM + 简报；字段题可前置「未上报科目」 |
| Layer B/C 全局一次 | ✅ 心智卡 + on_demand_pack + disclaimer |

未列页靠 PURPOSE + DOM。评小朱：评测中心「验管道」→ runner「小朱答法金标」（≠ 评测生成应用）。

### 1.4 Layer A deep 覆盖

SSOT：`consultantLayerARoutes.ts`。门禁：`consultantLayerACoverage.test.ts` + `scripts/check_consultant_layer_a.py`。

deep 路由须 `reportPageData` **短实况**（进度/`*下一步`/首选去向等）；**不要求** guideGlossary / 名词表文件。

| 级别 | 做什么 |
| ------ | -------- |
| **deep** | `reportPageData` 短实况 + Routes 表 |
| **purpose_only** | 仅 PAGE_PURPOSE |
| **增量回填** | 假阴性再升 deep；禁止一次刷全站 DOM dump |

---

## 2. 能力清单（已接线）

### 2.1 文字咨询

- 浮层与工作台均 `textOnly`；TTS 默认关。
- ASR/TTS 代码路径**冻结**（兼容保留，非顾问主路径）；见 [`RUNTIME.md` G10](./RUNTIME.md)。
- 去 CoT / 内部代号白话化（`_polish_consultant_answer`）。
- 产品硬要求：白话、禁外露推理、禁念字段名（产品定义 §1.1 / §12）。
- 人格/工厂/FDE/评测/上下文记忆等基因：人批回执为主，**不**静默改选模 / ControlProfile；详 [`EVOLUTION.md`](./EVOLUTION.md)。

### 2.2 答平台问题（实况）

`_consultant_user_payload`：本句 → 本会话刚才 → 关于你 → 心智卡 → 按需摘录 → 简报/当前页（偏好链/事实链分区）。

简报扫描 `AIPLAT_HOME`：Agent/Skill/Tool/MCP/Workflow 名单、团队 stages、Chat purpose 入口、Adapters 摘要、最近失败运行（无 I/O）、菜单、构建路径索引。**不扫**能力图谱。

### 2.3 当前页感知

始终带 route/label/group/PURPOSE。`reportPageData` 报实况；deep 页见 §1.4。审核弹窗：`reportAssetAuditToPage`；`use_page_only_brief` 仅「这个画面/审核」类，不把「这个画面」当意图分类器。
「在哪里创建/新建」走 `asks_menu_navigation` → 全站菜单简报（含 `/workspace/teams`）；工厂「团队配置」≠新建入口。

### 2.4 三类回答

| 类 | 规则 |
| --- | --- |
| A 平台事实 | 只引简报/页面；未见则明说 |
| B 怎么用 | 心智卡 + 按需摘录 + 简报路径 |
| C 通识 | 「通用说明，非 aiPlat 既有」 |

### 2.5 选模与提示词工程

`model: auto` → `best_model_for_purpose("auto")`；`intent_route` 只出 purpose 名。禁止业务写死模型名。ControlProfile：`tool_whitelist: []`、`episodic_injection/semantic_injection: false`。

热路径走 **OS Capability Envelope**（`sys_llm_generate` / ReAct）：应用只选画像 + ephemeral（pageData），禁止平行拼装栈。SSOT：`harness/assembly/envelope_matrix.yaml`。

| 内容 | 归属 |
| --- | --- |
| 人设 / Agent SOP | `AGENT.md` only |
| 管道 LLM 模板（理解闸/澄清/选源/答链骨架/审计员） | `core/apps/digital_human/prompts/` → `prompt_loader._register`；调用 `_sync_resolve("dh-*")` |
| 禁止 | 在 `service/*.py` 新增多行「你是…」正文；平行 Memory/Assembler/ContextBus |

### 2.6 记忆与上下文工程（Core OS Envelope）

顾问只选 ControlProfile + ephemeral（pageData）；装配由 `sys_llm_generate` / ReAct 的 **OS Capability Envelope**（`harness/assembly/envelope_matrix.yaml`）完成，禁止平行栈。

| 层 | 热路径 | 作用 |
| --- | --- | --- |
| Working 会话 | 是 | **权威**=`MemoryManager`（`collect_turn` 双写 + ReAct `build_context(session_id)`）；payload 仅短指代去重 |
| 压缩 | 是 | Working 压力下 `ContextCompression`（随 MemoryManager / 信封，应用不另接） |
| PromptAssembler | 是 | 信封 always 面；旁路 LLM 须传 `session_id`；`skip_claude_md` 只跳过宪法 |
| 个人笔记 | 是 | 称呼/偏好/纠偏；不当资产名单 |
| ContextBus slim | 是 | 信封 gated 面 `build_context_bus_overlay`；热路径 `domain_context=""`；**不得盖过 pageData** |
| Episodic/Semantic | 否 | ControlProfile 关 → 信封 `retrieval_budget=working_only` |
| Wiki 语义注入 | 否 | 防手册盖实况 |
| 轨迹 JSONL | 是 | 策展/SFT；非 LLM Working 权威 |
| PromptOptimizer | 否（离线） | 信封 offline 面；`platform_consultant`；人批改 AGENT.md |
| 进化台账 | 是 | 升生产须 HUMAN_GATE |

守卫：`check_os_envelope_*.py`（arch §98e）+ `check_digital_human_prompt_wiring.py`（§98d）。  
策展与 SFT 运维见 [`RUNTIME.md`](./RUNTIME.md)。演进摘要：[`§2.7`](#27-受控自演进摘要) / [`EVOLUTION.md`](./EVOLUTION.md)。

### 2.7 受控自演进摘要

| 顾问侧 | 硬锁 |
| --- | --- |
| 能说清待批；`/diagnostics/evolution-status`；口令扫描/批准 | `e5_claimed` 恒 false；永不静默改选模 |
| 习性可自动；升生产须人批 | 试点不默认 global router；`PURPOSE_BIND=1` 才读绑定 |

### 2.8 执行与兜底

- 无工具空转：直调 `sys_llm_generate`；`skip_claude_md` / coding policy off（澄清向）。
- 禁止代执行流水线。navigate 确认按钮；无权只提示。
- 角色确认腔 / 未问工厂模板 → 回退本页解读（仅 page_only 简报时）。
- 无 `platform_consultant` → `materials_chat` 降级仍禁 CRAG。

---

## 3. 文档地图

| 层 | 文件 | 内容 |
| --- | --- | --- |
| 产品 | `docs/products/digital-human/小朱产品定义.md` | 是什么、不是什么、用户价值 |
| 能力契约 | **本文** | 边界、感知、知识、能力清单 |
| 演进 | `EVOLUTION.md` | 七域、提案、诚实锁 |
| 运行迭代 | `RUNTIME.md` | 链路、环境变量、测试、缺口、检查单 |
