---
doc_type: Architecture
doc_id: EXECUTION_PATH_ACCEPTANCE_CHECKLIST_A8F21C
last_reviewed: 2026-12-21
status: active
authority: supporting
---
# 执行路径验收清单（apps.yaml × 代表 API × 厚/薄/程序）

> **一句话**：按平台模块勾选「该厚的厚、该薄的薄、该程序的程序」——与 [execution-decision-matrix.md](execution-decision-matrix.md) 互补；矩阵讲「怎么选」，本清单讲「入口对不对」。  
> **模块登记 SSOT**：[`aiPlat-platform/registry/apps.yaml`](../../aiPlat-platform/registry/apps.yaml)  
> **冲突裁决**：代码优先；As-Is 与建议不一致时，勾「已验收」前须改配置/接线或更新本文。  
> **图例**：
>
> | 符号 | 含义 |
> |------|------|
> | **厚** | Agent 环（如 `react_tools`）+ 稳定 `session_id`；可走 Memory/Compact |
> | **半厚** | `BaseAgent.execute` / `core_chat` oneshot，可带 session，非无限多轮主环 |
> | **薄** | `sys_llm_generate` oneshot（完整门控） |
> | **信封最薄** | `gate_mode=minimal`（须有 `minimal-ok` / why 理由） |
> | **程序** | handler / 规则 / CRUD / 状态机，不靠 LLM 环 |
>
> **勾选约定**：`- [ ]` 未验；`- [x]` 已对照代码/配置确认「建议路径」成立（或已按 P0/P1 改完）。检查人在节末签名。

---

## 横切口诀（先勾）

- [x] 用户多轮对话（生成 app / 小朱主回合 / 工厂澄清）→ **厚 + 稳定 session**
  （生成 app `execute/{skill}`、工厂澄清 `core_chat`、小朱 voice 听答 `create_agent`；turn plan 等规划子步保持薄）
- [x] 定稿文档、打分、抽取、行业推断、delivery-plan 文案 → **薄或信封最薄**
- [x] media / CRUD / 审批 / 看板 / 训练作业 / 诊断收集 → **程序**
- [x] 评测「被测 Agent」→ 厚 Subject；**评测器本身**仍薄/程序
- [x] 生成应用**不**自建第二套 Memory/Compact（只吃平台 Envelope）

**P0 总票（未勾则不得宣称「全平台路径合理」）**

- [x] **P0-1** 工厂团队 YAML：带落盘 + autoreview 的编码 stage → `execution_backend` / profile 为厚（如 `react_tools`），非默认纯 `llm` oneshot
- [x] **P0-2** 生成物对话：`POST …/projects/{id}/execute/{skill}` / 使用页会话 → 稳定 `session_id`（对话型勿丢；现有 `{project_id}_fe` 可作基线）
- [x] **P0-3** 评测 / FDE 旁路 / Learning / Value：**未**误升厚环；抽查无「评测器走 ReAct」

检查人：agent　日期：2026-12-21

---

## 0. 工厂（不在 `apps.yaml`；产出物与制造入口）

前缀：`/api/platform/builder` · 路由：`aiPlat-platform/api/routers/builder.py` · 运行时：`builder/builder_project_service.py`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST …/sessions/{id}/chat` | `core_chat` → `create_agent(conversational)` + `session_id=project_id`（Memory 读写） | 多轮澄清 → **厚会话** | Keep（已验收） |
| `POST …/projects/{id}/start` | Pipeline；团队 stage 多为 `llm` | 定稿薄；编码+落盘+autoreview → **厚** | P0 |
| `POST …/projects/{id}/confirm` | 状态机 | **程序** | Keep |
| `POST …/projects/{id}/execute/{skill}` | media→程序；否则 `core_chat` + 稳定 session（默认 `{pid}_fe`，可 tenant/user 作用域） | 对话技能厚；媒体 **程序** | Keep/P0 |
| `POST …/projects/{id}/runtime/launch` | daemon 托管 | **程序** | Keep |

- [x] `sessions/.../chat` 路径符合「多轮澄清」建议（`core_chat` + 稳定 `session_id`；定稿 repair 用 `{pid}_prd_repair` 旁路 session）
- [x] `projects/.../start` 团队种子：P0 编码 stage 已升厚（对照团队 YAML）
- [x] `execute/{skill}`：media 仍走 `execute_media_skill`；Agent 路径带稳定 session
- [x] `runtime/launch|stop|smoke` 无 LLM 环依赖
- [x] 生成物 AGENT.md 对话型声明 `react` 等，且**无**应用内平行 Memory 实现

检查人：agent　日期：2026-12-21

---

## 1. `digital_human`（小朱）

`apps.yaml`：`api_prefix: null` · 服务：`core/apps/digital_human/service/` · 进化路由：`core/api/routers/digital_human_evolution.py`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| 管理端顾问主回合（答法包 / turn plan） | turn plan：`sys_llm_generate` + session（规划子步薄）；听答主链见 voice | **主回合厚会话**；规划子步可薄 | Keep（拆分已验收） |
| `consult_clarify` / `lookup_plan` | 薄 + session | Keep **薄旁路** | Keep |
| `POST /digital-human/evolution/*` | 状态机 + 偶发 LLM | **程序为主**；提案薄 | Keep |
| voice pipeline | ASR/TTS + `create_agent(materials_chat)` 听答 | 听答走会话；编解码 **程序** | Keep |

- [x] 主咨询回合非「整段 `gate_mode=minimal`」冒充多轮 Agent（voice 听答走 Agent；turn plan 故意薄）
- [x] 旁路（clarify / lookup / genome 抽取）保持薄或程序
- [x] evolution CRUD / freeze / drill 以程序为准，无默默 ReAct 改生产

检查人：agent　日期：2026-12-21

---

## 2. `fde` — `/api/platform/apps/fde`

路由根：`aiPlat-platform/apps/fde/api/` · 服务：`core/apps/fde/service/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST /clarify` | 薄 + session + `skip_claude_md` | Keep **多轮澄清=薄会话**（非 ReAct） | Keep |
| `POST /ask` | 薄 oneshot | Keep 薄；有交付 session 则传入 | Keep |
| `POST /assess/dialog` + one_shot agents | `BaseAgent.execute` + session | Keep **半厚**；勿当无限多轮主环 | Keep |
| `POST /delivery-plan/generate` | `gate_mode=minimal` | Keep **信封最薄** | Keep |
| `POST /delivery-pipeline/start` | 状态机 + HITL；可链 Builder | Keep **程序编排**；制造走 §0 | Keep |
| `POST /infer-industry` | 薄 oneshot | Keep 薄 | Keep |
| CRUD：`/customers`、`/package`、ontology/graph | 程序 | Keep 程序 | Keep |

- [x] `/clarify` 与 `/ask` 入口文档/前端未把 one_shot 当无限多轮主环
- [x] `run_fde_agent_one_shot` 调用点均为任务型半厚（非替代澄清会话）
- [x] `delivery-plan/*` LLM 段仍为 minimal 或已有豁免注释
- [x] `delivery-pipeline/*` 不内嵌第二套工厂编码环
- [x] 客户/包/图谱治理端点无 LLM 环

检查人：agent　日期：2026-12-21

---

## 3. `eval` — `/api/platform/apps/eval`

路由：`aiPlat-platform/apps/eval/api/` · 服务：`core/apps/eval/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| Prompt eval / case 生成 | 多为 `minimal` | Keep **信封最薄** | Keep |
| `POST …/skill-evals/suites/{id}/run` | 跑 skill + 断言 | **评测器薄**；SUT 按类型 | Keep |
| `POST …/kb-eval/run` | 检索评测 | 程序 + 薄裁判 | Keep |
| `POST …/code-review-gold/evaluate` | gold | Keep | Keep |
| `POST …/runs/{id}/evaluate` | runs_eval | Keep **程序** | Keep |
| security_* live（service） | 强制 `create_agent` | Keep：被测 = 厚构造 | Keep |
| xiaozhu smoke / answer-gold | 能力冒烟 | 冒烟薄；live 可走顾问会话 | Keep |

- [x] case 生成 / prompt 评测路径仍为 `minimal`（或等价薄）
- [x] 无「评测编排器整段 ReAct」误接线
- [x] security live 仍禁裸 chat，走 `create_agent`
- [x] runs_eval / unit bill / store CRUD 为程序路径

检查人：agent　日期：2026-12-21

---

## 4. `org` — `/api/platform/apps/org`

路由：`aiPlat-platform/apps/org/api/routes.py`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST /goals/{id}/runs` | OrgRun 状态机 | Keep **程序** | Keep |
| `POST /runs/{id}/resume` + approvals | HITL | Keep **程序** | Keep |
| `GET /goals/{id}/weekly` | KPI 聚合 | Keep；若摘要 LLM → 薄 | Keep |
| `POST /skills/drafts` | 草稿 | 程序；文案薄 | Keep |
| `GET/PUT /signoff/*` | 签核 | Keep **程序** | Keep |

- [x] OrgRun / resume / approvals 无 Agent 环依赖
- [x] 周报若引入 LLM，仅为薄摘要（As-Is：`org_weekly_kpi` 聚合，无 ReAct）
- [x] signoff / evidence-pack 为程序路径

检查人：agent　日期：2026-12-21

---

## 5. `workbench` — `/api/platform/apps/workbench`

路由：`aiPlat-platform/apps/workbench/api/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST /submit` | **厚**：`core_chat` + 稳定 `session_id`；`AIPLAT_WORKBENCH_SIMULATE` / 无模型 → 模拟 fallback | 真任务厚；未知 capability → Builder | Keep |
| `GET /tasks/{run_id}` | 状态 | Keep **程序** | Keep |
| `POST /spec/{id}/revise` | Spec 修订 | 程序/薄 | Keep |
| `GET /overview`、`/kanban/*` | 看板 | Keep **程序** | Keep |
| `POST /skill/install` | 安装 | Keep **程序** | Keep |

- [x] `/submit` 默认厚路径（`core_chat` + 稳定 `session_id`）；模拟仅开关/无模型/失败 fallback
- [x] overview / kanban / task 查询为程序
- [x] skill install 无 LLM 环

检查人：agent　日期：2026-12-21

---

## 6. `value` — `/api/platform/apps/value`

路由：`aiPlat-platform/apps/value/api/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `GET/POST …/goals` | KPI CRUD | Keep **程序** | Keep |
| `PUT /agents/{id}`、strategy | 配置 | Keep **程序** | Keep |
| `POST /crisis-check`、`/session-check` | 规则检查 | Keep **程序** | Keep |
| `POST /emotion-state` | 状态写入 | Keep **程序** | Keep |

- [x] goals / strategy CRUD 无 LLM 环
- [x] safety 检查为规则/程序，非 ReAct
- [x] 未把价值看板误接厚 Agent

检查人：agent　日期：2026-12-21

---

## 7. `learning` — `/api/platform/apps/learning`

路由：`aiPlat-platform/apps/learning/api/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST /learning/autocapture` | 抽 artifact | Keep 程序/薄 | Keep |
| `…/to_prompt_revision`、`to_skill_evolution` | 确定性 patch | Keep **程序** | Keep |
| `POST /learning/releases/{id}/publish` | 发布门禁 | Keep **程序** | Keep |
| `POST …/auto-rollback/regression` | 回滚规则 | Keep **程序** | Keep |

- [x] autocapture / revision / evolution 无厚环
- [x] publish / rollback 为程序门禁
- [x] 未为「学习引擎」新建平行 Memory 运行时

检查人：agent　日期：2026-12-21

---

## 8. `prompt` — `/api/platform/apps/prompt`

路由：`aiPlat-platform/apps/prompt/api/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `GET/POST /prompts`、versions/release | 模板 CRUD | Keep **程序** | Keep |
| `POST /prompts/optimize`、`auto-optimize` | `sys_llm_generate` | Keep **薄** | Keep |
| `POST /prompts/app/run` | 模板 oneshot | Keep **薄** | Keep |
| `POST /prompts/app/preview*` | 预览 | Keep 薄/程序 | Keep |

- [x] CRUD / release / rollback 为程序
- [x] optimize / app/run 为薄 oneshot（非 ReAct）
- [x] preview 不引入会话记忆环

检查人：agent　日期：2026-12-21

---

## 9. `diagnosis` — `/api/platform/apps/diagnosis`

路由：`aiPlat-platform/apps/diagnosis/api/cases.py`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST /cases`、`…/collect` | Case/证据 | Keep **程序** | Keep |
| `GET …/report`、`…/hypotheses` | 读模型 | Keep **程序** | Keep |
| `POST …/recommendations` | 推荐（非修复） | 薄或程序；**禁止厚环自动修** | Keep |
| `POST …/remediate` | 产品禁（403） | Keep **禁** | Keep |

- [x] collect / evidence / report 为程序管线
- [x] recommendations 未接自动 remediate
- [x] `/remediate` 仍拒绝（产品边界）

检查人：agent　日期：2026-12-21

---

## 10. `misc` — `/api/platform/apps/misc`

路由：`aiPlat-platform/apps/misc/api/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `POST /browser/test/*` | BrowserTest | Keep **程序**；生成用例可薄 | Keep |
| `POST /autosmoke/run` | 冒烟 | Keep **程序** | Keep |
| finetune `POST /train`、`/distill` | 训练作业 | Keep **程序** | Keep |
| code-intel scan / hubs / cycles | 静态分析 | Keep **程序**；plan 可薄 | Keep |
| playbook import/export | I/O | Keep **程序** | Keep |

- [x] browser / autosmoke / finetune 作业路径无 Agent 环
- [x] code-intel 扫描为程序；若有 security-plan LLM 则为薄
- [x] playbook 为程序 I/O

检查人：agent　日期：2026-12-21

---

## 11. `ontology-editor` — `/api/platform/apps/ontology-editor`

路由：`aiPlat-platform/apps/ontology_editor/api/`

| 代表入口 | As-Is（摘要） | 建议 | 优先级 |
|----------|---------------|------|:------:|
| `GET/POST /domains*` | 域 CRUD | Keep **程序** | Keep |
| views / metrics / monitor | 读算 | Keep **程序** | Keep |
| `POST /run-cycle`、governance approve | 治理 | Keep **程序** | Keep |
| `GET /scenarios/recommend` | 规则（`recommend_order` / `compare_domains`） | Keep 薄或规则 | Keep |

- [x] domain / view / metric CRUD 为程序
- [x] governance cycle / approve 为程序
- [x] scenarios/recommend 若用 LLM 则为薄（As-Is：规则/成熟度，无 LLM）

检查人：agent　日期：2026-12-21

---

## 签名汇总

| 节 | 模块 | 全部项已勾 | 检查人 | 日期 |
|----|------|:----------:|--------|------|
| 横切 | P0 总票 | [x] | agent | 2026-12-21 |
| 0 | 工厂 Builder | [x] | agent | 2026-12-21 |
| 1 | digital_human | [x] | agent | 2026-12-21 |
| 2 | fde | [x] | agent | 2026-12-21 |
| 3 | eval | [x] | agent | 2026-12-21 |
| 4 | org | [x] | agent | 2026-12-21 |
| 5 | workbench | [x] | agent | 2026-12-21 |
| 6 | value | [x] | agent | 2026-12-21 |
| 7 | learning | [x] | agent | 2026-12-21 |
| 8 | prompt | [x] | agent | 2026-12-21 |
| 9 | diagnosis | [x] | agent | 2026-12-21 |
| 10 | misc | [x] | agent | 2026-12-21 |
| 11 | ontology-editor | [x] | agent | 2026-12-21 |

**宣称完成条件**：横切 P0-1～P0-3 已勾，且 §0–§11 无未决 P0；Keep 项允许「已确认无需改」勾选。  
**已知延期**：无（workbench `POST /submit` 已接厚路径 + 模拟 fallback）。  
**本批残留收口**：`core_chat` 对 `conversational` 但声明 `required_tools` / `required_skills` / 厚 `architecture_profile` 的 Agent **提升为 react 并绑定**（避免薄快路径吞掉厚声明）；纯对话仍走 direct_syscall。Skill `prompt`↔`handler` 扫描 0 不一致；软/硬 autoreview 落盘 stage 已强制 `react_tools`。

---

## 相关文档

| 文档 | 关系 |
|------|------|
| [execution-decision-matrix.md](execution-decision-matrix.md) | 场景选型权威（Living Spec） |
| [execution-quality-gates.md](execution-quality-gates.md) | 产物质量门禁（与路径选型正交） |
| [capability-profile.md](capability-profile.md) | 能力剖面 / `gate_mode=minimal` |
| [plans/app-module-layout.md](plans/app-module-layout.md) | 应用模块目录规范 |
| [`aiPlat-platform/registry/apps.yaml`](../../aiPlat-platform/registry/apps.yaml) | 模块登记 SSOT |

---

## 维护

- 新增 `apps.yaml` 模块 → **同批**在本清单加一节（≥3 代表入口）。
- 代表入口路径变更 → 更新表内路径，并重新勾选该节。
- 仅改建议优先级（Keep↔P0）→ 更新表 + `last_reviewed`，不要求重勾无关节。
