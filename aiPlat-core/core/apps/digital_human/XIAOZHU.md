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
| **DOM / 页面地图** | 问时从真实 DOM 扫的可见控件摘录 |
| **pageData** | 页面上报的隐形短事实（进度、下一步、锁原文等） |
| **答法包** | **平台统一规则引擎**（下一步/去向/删清）；不是每页配置表 |
| **简报** | `platform_status_brief`：本机资产/菜单实况 |
| **心智卡** | 稳定平台用法（Layer B） |
| **deep 路由** | 须 `reportPageData` + glossary 的高频页 |
| **HUMAN_GATE** | 人批后才能写入组织知识/进化提案生效 |

---

## 1. 它是什么

管理端**规范工作区 Agent** `platform_consultant`：专用页 `/workspace/xiaozhu`，浮层 `FloatingDigitalHuman` 全局入口。应用 `apps.yaml` → `digital_human`。实现在 `core/apps/digital_human/`。

用户问 aiPlat「现在有什么、这一页怎么用、该走工厂还是 Agent」；通用知识可答，须标明 **不是本平台既有资产/能力**。指导 ≠ 代执行。

**能力脊**：`capturePageMap`（DOM）+ `reportPageData`（隐形实况）→ `generate_answer`：**LLM 选已接线权威源**（`evidence_providers` 注册表 + `lookup_plan`）→ 口令/反馈/简报 → `platform_consultant` 按计划调 Skill → **`answer_verify`（结构闸）** → **`answer_audit`（依据审计，用户可见三态）**。知识范围=域 YAML + CAPABILITIES/受控 Wiki（非 CRAG）。**禁止**人手 `when_to_use` YAML / 心智卡当权威；选源=Provider 接线 + 选源 LLM（**无**「为什么→上图」硬偏置）；`understand_ask` 仅供核对粗类型。

| | answer_verify | answer_audit |
| --- | --- | --- |
| 时机 | 出答后闸门（可重试/降级） | 最终稿上；WS `audit` 字段 |
| 真值 | 答是否点名证据 token/DOM label | **重查**已接线源后答与依据是否成立 |
| 用户可见 | 通常不展示 gaps | 答末「溯源：」中文源名 + 三态/分析/检查项；展开才见重查摘（禁止「正确」措辞） |

可信 = 挂已接线权威源 + 过结构核对 + 无捏造标识；用户反馈只改体验。审计员不吃小朱附件当唯一真相；**不认答面中文口癖**。

**审计分层**：① 卫生门（无 citation / 未接线源 id / 重查空 → `untrusted`；**不**用人写 overlap/过满硬规出 `trusted`）→ ② **独立裁决主路径**（`AIPLAT_ANSWER_AUDIT_JUDGE=auto|ollaya|llm`：Ollaya `/api/decide` 优先，否则 clarify 审计模；输入=问句+答文+重查摘）→ ③ 可选对照影子（`AIPLAT_ANSWER_AUDIT_SHADOW=1`，不替代主裁决）。`AIPLAT_ANSWER_AUDIT_INDEPENDENT=0` 可关独立裁决（仅卫生门→`partial`）。

画布 UI 文案 SSOT：`ontologyCanvasHowto.ts` / `reasoningPathsHowto.ts`（给人看，不经答法包短路）。

运行时身份与历史迁移动记见 [`RUNTIME.md` §2](./RUNTIME.md)。

### 1.1 能力边界

| 能做 | 不能做 |
| ------ | -------- |
| 任意路由解释当前页用途、可见字段、告警、按钮 | 执行器 / 审批人 / 改配置 / `pipeline.start` |
| 据磁盘简报答资产名单与菜单路径 | 开放 Wiki/CRAG 客服（`semantic_injection: false`） |
| 心智卡答用法；概念题 CAPABILITIES + 受控 Wiki 短摘 | 手册全文注入；用 Wiki 覆盖简报名单 |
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

### 1.1a 感知三件套（强制）

> 看见什么指什么（DOM）；看不见才上报（pageData）；**答法包 = 平台统一规则**（动态靠 pageData + DOM）。

| 件 | 只允许 | 禁止 | 入口 |
| --- | --- | --- | --- |
| **DOM** | 按钮/顶栏/下拉选项/表单值/页签/标题 | 旁白、`data-consultant-note`、操作口令 | `capturePageMap` / `analyze_page` |
| **pageData** | 绑定、进度、算好的 `*下一步`、首选去向、锁原文、列表计数 | 控件目录、howto、每页答法数组 | `reportPageData`（地图优先装配） |
| **答法包** | 下一步→`*下一步`；去向→首选去向；删清→DOM 清除/删除按钮；「怎么操作」不定稿 | 每页 when/about/append 说明书 | `page_guides.try_answer_from_page_guides` |

**裁决**：平台答法 → analyze_page 地图 → pageData 实况 → 简报/Agent。地图未见则说未见。

glossary = 本页名词解释，不是按钮地图，不是答法包。

#### 1.1a-1 防越界自检（改小朱相关代码前必问）

| 你要放的内容 | 放哪 | 禁止放哪 |
| --- | --- | --- |
| 本屏会变的状态（绑没绑域、进度%、有无计划） | **pageData** 短字段 | 心智卡当实时源 |
| 算好的「下一步 / 首选去向」一句 | **pageData** `*下一步` / 首选去向 | 每页答法数组 |
| 本轮按钮/下拉叫什么 | **DOM** | pageData 控件目录 |
| 稳定产品规矩（规格不落盘、Vault≠SRS、选模链） | **CAPABILITIES / 简报 / AGENT 边界**（闭集已无心智卡源） | 人手心智卡当权威；pageData howto；机制启发式 |
| 「点哪里做完」操作说明书 | **画面给人看**；顾问靠 DOM + `*下一步` | pageData / 答法包 per-page 条目 |
| 登记能力 / 符号 / 机制实现 | **query_platform_knowledge**（域 YAML + **capability_registry 符号** + CAPABILITIES 章摘且跳过「自动同步」空壳 + **代码图/能力图现行短摘**）；机制题**不注**心智卡全文、不摘 design/draft Wiki | 全图灌 prompt；把自动同步错章当事实；开放 CRAG |
| 本轮查哪类权威源 | **select_lookup_plan**（LLM + **EvidenceProvider 代码注册表**；无机制硬偏置） | 人手 when_to_use；「为什么」硬塞 graph；问句 if 主路由；模型自造源 id |
| 没听懂是否先问 | **decide_consult_clarify**（LLM ask/proceed + 一句追问/选项；形态对齐工厂对话，不套 grilling/FDE 字段） | 关键词表判含糊；猜着答；固定访谈维度 |
| 答是否可采信 | **run_answer_audit**（重查活证据 → **独立裁决** Ollaya/审计模） | 人写硬规当主裁判；答法=审法自检回声；只吃小朱附件；开放通识当真值 |

**纠错纪律**：小朱答错时，先判「缺的是实时事实还是稳定规矩」——缺事实补 pageData/DOM；缺规矩补 Layer B；**禁止**为图省事把说明书写进 `reportPageData`。  
**形状门禁**：`pageDataBoundary.ts`（`reportPageData`/`patchPageData` 开发态告警）+ `scripts/check_pagedata_boundary.py`（CI 硬拦可疑键）+ vitest；deep 路由有无上报仍由 `check_consultant_layer_a` / `consultantLayerACoverage.test.ts` 负责。

### 1.2 知识分层 A / B / C

| 层 | 放什么 | 载体 |
| :--: | -------- | ------ |
| **A** | 会变短事实 | pageData / glossary / 简报 |
| **B** | 稳定怎么用 | 心智卡；CAPABILITIES；受控 Wiki 短摘 |
| **C** | 通识 | 模型 + disclaimer |

优先级：**当前页 > 会话 > 笔记 > 简报 > 心智卡/B > 通用**。B 内：**简报/当前页 > CAPABILITIES > Wiki**。

信息面 ≠ 知识沉淀（产品 §5.1）。Wiki 短摘门禁：概念题触发、白名单集合、≤2 段 ≤800 字、禁 CRAG；详环境变量见 [`RUNTIME.md` §3](./RUNTIME.md)。

### 1.3 全站页面感知契约

| 契约 | 状态 |
| -------- | ------ |
| 菜单均有 `PAGE_PURPOSE` | ✅ `pageManifest.ts` |
| 浮层带 route/label/group/purpose | ✅ |
| 无 pageData 时 | ✅ PURPOSE + DOM + 简报；字段题可前置「未上报科目」 |
| Layer B/C 全局一次 | ✅ 心智卡 + on_demand_pack + disclaimer |

不为每个菜单硬写 glossary；未列页靠 PURPOSE。

### 1.4 Layer A deep 覆盖

SSOT：`consultantLayerARoutes.ts`。门禁：`consultantLayerACoverage.test.ts` + `scripts/check_consultant_layer_a.py`。

| 路由 | 包 |
| ------ | --- |
| `/eval` | evalGlossary + evalTabGuides |
| `/workspace/agents|skills|tools|mcp` | 各 *Glossary |
| `/app/factory` `/infra/models` | factory / models glossary |
| `/governance` `/alerts` `/diagnostics*` | consultantLayerA 各包 |
| `/diagnostics/fde` | fdeGlossary + FdeDashboard pageData |
| `/diagnostics/evolution-status` | evolution glossary + EvolutionStatus |
| `/ontology-editor` `/approval` `/app/sessions` | consultantLayerA |
| `/knowledge/business|library` `/org/pilot` | consultantLayerA（≠ FDE 客户） |

| 级别 | 做什么 |
| ------ | -------- |
| **deep** | `reportPageData` + glossary + Routes 表 |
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

### 2.4 三类回答

| 类 | 规则 |
| --- | --- |
| A 平台事实 | 只引简报/页面；未见则明说 |
| B 怎么用 | 心智卡 + 按需摘录 + 简报路径 |
| C 通识 | 「通用说明，非 aiPlat 既有」 |

### 2.5 选模

`model: auto` → `best_model_for_purpose("auto")`；`intent_route` 只出 purpose 名。禁止业务写死模型名。ControlProfile：`tool_whitelist: []`、`episodic_injection/semantic_injection: false`。

### 2.6 记忆

| 层 | 热路径 | 作用 |
| --- | --- | --- |
| Working 会话 | 是 | 接上一问；租户隔离 |
| 个人笔记 | 是 | 称呼/偏好/纠偏；不当资产名单 |
| Episodic/Semantic | 否 | 避免简报污染 |
| Wiki 语义注入 | 否 | 防手册盖实况 |
| SFT 策展 | 采集/可提 Job | 不自动挂未评测模型进选模 |
| 进化台账 | 是 | 升生产须 HUMAN_GATE |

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
