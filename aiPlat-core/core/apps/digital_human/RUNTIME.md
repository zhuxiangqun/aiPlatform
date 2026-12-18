# 小朱 — 运行与迭代手册

> **文档定位**：端到端接线、环境变量、测试、缺口、文件速查。  
> **能力契约**：[`XIAOZHU.md`](./XIAOZHU.md)　**产品定义**：[`小朱产品定义.md`](../../../../docs/products/digital-human/小朱产品定义.md)　**演进详设**：[`EVOLUTION.md`](./EVOLUTION.md)  
> **状态**：2026-12-11；冲突以代码为准，24h 回填。

---

## 1. 端到端链路

```mermaid
flowchart LR
  UI["FloatingDigitalHuman textOnly"]
  WS["WS /ws/voice-chat"]
  GA["generate_answer"]
  Brief["build_platform_status_brief"]
  Agent["platform_consultant.execute"]
  LLM["best_model_for_purpose auto → unified_pipeline"]

  UI -->|context: route + PAGE_PURPOSE + pageData| WS
  UI -->|text + session dh_*| WS
  WS --> GA
  GA -->|先平台答法规则，再口令 dispatch| Brief
  GA --> Agent
  Agent --> LLM
```

| 层 | 路径 | 作用 |
| --- | --- | --- |
| 浮层 UI | `aiPlat-management/frontend/src/components/digital-human/FloatingDigitalHuman.tsx` | 拖拽面板、问答、模型 chip、`[ACTION:navigate:/path]`（角色可见；已在目标 path 不展示 CTA） |
| 菜单可见性 | `frontend/src/lib/roleMenuAccess.ts` + brief `ui_role` | 简报菜单按登录身份裁剪 |
| 会话 hook | `frontend/src/hooks/useVoiceChat.ts` | `textOnly: true`；localStorage session；发 `context`/`text` |
| 页面桥 | `frontend/src/lib/pageDataBridge.ts` + `captureVisiblePage.ts` | 结构化上报 + 可见控件地图 |
| WS | `core/server.py` `@app.websocket("/ws/voice-chat")` | 可选 `AIPLAT_VOICE_WS_TOKEN` |
| 管线 | `core/apps/digital_human/service/voice_pipeline.py` | payload、顾问、选模、兜底、轨迹 |
| 提示词工程 | `prompts/` → `prompt_loader`（`dh-*`） | 理解闸/澄清/选源/答链/核对重试/审计；禁 service 内嵌角色正文 |
| OS Envelope | `harness/assembly/envelope.py` + `sys_llm_generate` | session / Memory budget / Assembler / ContextBus slim；应用只传 ephemeral |
| 上下文薄入口 | `consultant_context.build_consultant_domain_block` | 委托信封 overlay（可选）；热路径 `domain_context=""` 由信封注入 |
| 简报 | `platform_status_brief.py` + `menu_catalog.json` | 磁盘资产 + 菜单 + Chat purpose |
| 个人笔记 | `consultant_personal.py` | `~/.aiplat/memory/tenants/{tenant}/xiaozhu.md` |
| 轨迹 | `trajectory_collector.py` | 本会话 JSONL + 可选 SFT 导出 |

超时：`AIPLAT_DIGITAL_HUMAN_TIMEOUT_SEC`（默认 90，下限 15）。无 Agent 时 echo `收到: {text}`。

`generate_answer` 顺序：平台答法规则 → 口令 → 反馈 → 简报 → 薄注入 page_data → Agent。

---

## 2. 运行时身份与迁移动记

| 项 | 值 |
| --- | --- |
| Agent | `platform_consultant`（`~/.aiplat/agents/...`；种子 `aiPlat-core/core/workspace_seeds/agents/platform_consultant/AGENT.md`） |
| UI | `/workspace/xiaozhu`；浮层全局入口 |
| ControlProfile | `tool_whitelist: []`；取证 `required_skills` → `sys_skill_call` |
| A0 观察期 | 已退出 2026-11-30（PR #1085；`architecture_guard.sh` §101） |
| Phase E/F / F2-12 | 实现与文档均在 `core/apps/digital_human/`；`harness/digital_human/` 已删（PR #1086） |

---

## 3. 环境变量

| 变量 | 默认 | 作用 |
| --- | --- | --- |
| `AIPLAT_DIGITAL_HUMAN_TTS` | false | 文字顾问勿开 |
| `AIPLAT_DIGITAL_HUMAN_TIMEOUT_SEC` | 90 | 单轮 Agent 超时 |
| `AIPLAT_VOICE_WS_TOKEN` | 空=开放 | WS 握手 token |
| `AIPLAT_TRAJECTORY_DIR` | `~/.aiplat/trajectories` | 会话 JSONL |
| `AIPLAT_LLM_CONFIG_PATH` | infra `llm_profile.yaml` | purpose 登记 |
| `AIPLAT_HOME` | `~/.aiplat` | 简报扫描根 |
| `AIPLAT_CONSULTANT_WIKI_COLLECTIONS` | 未设=内置默认名 | Layer B 受控 Wiki 白名单；空串=关闭 |
| `AIPLAT_CONSULTANT_PAGE_GUIDES` | 1 | `0` 关闭平台答法规则短路 |
| `AIPLAT_XIAOZHU_CLARIFY` | 1 | `0` 关闭出答前「没听懂先追问」；pytest 须显式 `=1` 才开 |
| `AIPLAT_XIAOZHU_AGENT_REV` | v2 | 顾问修订档 |
| `AIPLAT_XIAOZHU_ANSWER_VERIFY` | 1 | 出答强制核对 |
| `AIPLAT_DH_PURPOSE_BIND` | 关 | `1` 可读已批 purpose_bind 模型 |
| `AIPLAT_DH_SFT_PROMOTE_SKIP_GATE` | 关 | 紧急跳过 SFT 晋级门 |
| `AIPLAT_DH_SFT_MIN_SAMPLES` | 10 | 策展样本门槛 |
| `AIPLAT_DH_SFT_AUTO_SUBMIT` | 1 | `0` 只导出不建 job |
| `AIPLAT_DH_SFT_BASE_MODEL` | 空→chat purpose | 自动微调基座 |

运维：`python3 scripts/digital_human_curated_learn.py [--dry-run|--force]`。

---

## 4. 测试锚点

> 实现：`core/apps/digital_human/`。单测目录名历史遗留：`core/tests/unit/test_harness/test_digital_human/`（**未迁**，非 harness 残渣）。

- `test_platform_status_brief.py` / `test_consultant_knowledge.py`
- `test_trajectory_curated.py` / `test_consultant_personal.py` / `test_consultant_sft_loop.py`
- `test_evolution_proposals.py` / `test_evolution_status.py`
- `test_consultant_sft_gate.py` / `test_consultant_purpose_bind.py` / `test_domain_evolution_bridge.py`
- `test_voice_pipeline_fixes.py` / `test_xiaozhu_answer_gold.py` / `test_consultant_reload.py`
- `core/tests/unit/test_apps/test_materials_chat_consultant_live.py`
- 前端：`captureVisiblePage.test.ts` / `pageDataBridge.test.ts` / `consultantLayerACoverage.test.ts`

改简报/payload/兜底后至少跑 brief + voice 两份。前端改 TSX 后 `npm run build`，hashed dist 须重启 5173 代理。

### 4.1 核心宣称 ↔ 测试（G14 SSOT）

> **规则**：契约/产品里写「已接线 / ✅」必须能在本表或 [`EVOLUTION.md` §6](./EVOLUTION.md) 找到证据行；缺证据则改措辞或补测。历史条目可补 PR，不强制回填全部旧 ✅。

| 宣称 | 证据 |
| --- | --- |
| 平台答法：下一步/去向/删清→DOM | `test_voice_pipeline_fixes.py` + `test_xiaozhu_answer_gold.py` |
| 全站画面定向（在哪/怎么用） | `page_guides.is_where_am_i_question` + purpose/DOM 定稿；`consultantPagePayload` 锚点 `路由/页名/本页目的`；金标 `where_am_i_purpose_only` / `screen_howto_purpose_plus_dom` |
| 小朱答法金标评测包（可单独跑） | `scripts/eval_xiaozhu_answer_gold.py` + `workspace_seeds/eval/xiaozhu_answer_gold/` + `POST …/xiaozhu-answer-gold/evaluate` + 评测中心「验管道」→小朱 runner + `XiaozhuSubjectAdapter` + §12 `#16` |
| 小朱全面评测 A（配额权威面） | `xiaozhu_capability_bank` + `GET …/xiaozhu-regression-status` + Eval「小朱 Regression」；XIAOZHU_V1_CAPS×5；claim=false |
| 小朱薄 B live holdout | Adapter `env.live=True` ≤8 题；`POST …/xiaozhu-capability-live-smoke` + Eval「小朱 Regression」→ Run live smoke；接线冒烟 ≠ 准确率 |
| 感知三件套 / 地图优先 | `captureVisiblePage.test.ts` + `pageDataBridge.test.ts` |
| 简报 / 知识分层 | `test_platform_status_brief.py` + `test_consultant_knowledge.py` |
| 租户笔记 / 轨迹 | `test_consultant_personal.py` + `test_trajectory_curated.py` |
| Layer A deep 覆盖名单 | `consultantLayerACoverage.test.ts` + `scripts/check_consultant_layer_a.py` |
| 顾问 textOnly / TTS 默认关 | `FloatingDigitalHuman.tsx` / `XiaozhuPage.tsx`（`textOnly: true`）；`AIPLAT_DIGITAL_HUMAN_TTS` 默认 false |
| 进化提案 / 诚实锁 | [`EVOLUTION.md` §6](./EVOLUTION.md) |
| A0 观察期退出 | PR #1085；`architecture_guard.sh` §101 |
| F2-12 harness 残渣删除 | PR #1086；`core/apps/digital_human/` 现址 |
| 提示词/上下文工程接线 | `test_prompt_and_context_wiring.py` + `scripts/check_digital_human_prompt_wiring.py`（arch §98d） |
| OS Capability Envelope | `test_os_envelope.py` + `scripts/check_os_envelope_audit.py` / `check_os_envelope_bypass.py`（arch §98e） |
| MemoryManager Working + session_id | `test_memory_assembler_wiring.py`；inference `build_context(session_id)`；旁路 LLM 传 session |

---

## 5. 缺口与关闭记录

### 5.1 已关闭（摘要）

| # | 说明 |
| --- | --- |
| G1–G9、G11–G12 | deep 覆盖 / 简报 / navigate / 禁 CRAG / disclaimer / 笔记 / 热载 / 租户 / SFT / 进化人批 |
| — | 每页 `consultantGuides` hard 数组 → 平台统一答法（2026-12-11） |
| G10 | ASR/TTS **冻结债务**（2026-12-11）：顾问 `textOnly`；`voice_pipeline` 模块头与 `transcribe`/TTS 标注冻结；不删代码、不改 Whisper |
| G13 | 演进详设拆 [`EVOLUTION.md`](./EVOLUTION.md) |
| G14 | 宣称↔证据以 §4.1 为 SSOT；已知 PR #1085/#1086 已回填；新 ✅ 必须挂测试路径 |
| G15 | 运行手册拆本文（2026-12-11） |
| G16 | 三层文档：产品定义 / `XIAOZHU` 能力契约 / `RUNTIME`（2026-12-11） |

### 5.2 仍开放

| # | 缺口 | 建议 |
| --- | --- | --- |
| — | （当前无开放工程缺口） | 语音复活属新产品决策，另开任务；勿在顾问迭代中改 ASR |

---

## 6. 改代码检查单

1. 有没有用关键词把「这个画面」当成意图开关？（禁止）
2. 有没有在顾问业务代码里写死模型名？（禁止）
3. 平台事实是否仍只来自简报/当前页？
4. 通用回答是否仍要求「非 aiPlat 既有」？
5. 本页审核追问是否仍 `use_page_only_brief`？
6. 种子 `AGENT.md` 与 `~/.aiplat/agents/platform_consultant/AGENT.md` 是否同步？
7. `aiPlat-core/workspace_seeds/profiles/control_presets.yaml` 与 `~/.aiplat/profiles/control_presets.yaml` 是否同步？
8. 管道 LLM 正文是否只在 `prompts/`（`python3 scripts/check_digital_human_prompt_wiring.py`）？
9. 热路径是否 `domain_context=""`（ContextBus 由 OS Envelope 注入；禁平行 `assemble_agent_context`）？
10. 信封守卫是否绿（`check_os_envelope_audit.py` + `check_os_envelope_bypass.py`）？
11. 对应 pytest + 若改了前端则 dist/代理？
12. 边界变更同步 [`XIAOZHU.md`](./XIAOZHU.md)；环境/测试/缺口同步本文；演进锁同步 [`EVOLUTION.md`](./EVOLUTION.md)？

---

## 7. 文件速查

```text
aiPlat-core/core/apps/digital_human/
  XIAOZHU.md      # 能力契约
  EVOLUTION.md    # 受控自演进详设
  RUNTIME.md      # 本文
  prompts/        # 管道 LLM 模板（prompt_loader）
  service/        # 实现（consultant_context 委托 OS Envelope）
aiPlat-core/core/harness/assembly/
  envelope.py / envelope_matrix.yaml   # OS Capability Envelope SSOT
aiPlat-core/core/workspace_seeds/agents/platform_consultant/AGENT.md
aiPlat-core/workspace_seeds/profiles/control_presets.yaml
aiPlat-management/frontend/src/components/digital-human/
aiPlat-management/frontend/src/hooks/useVoiceChat.ts
aiPlat-management/frontend/src/lib/pageDataBridge.ts
aiPlat-management/frontend/src/lib/captureVisiblePage.ts
aiPlat-management/frontend/src/lib/consultantLayerARoutes.ts
aiPlat-management/frontend/src/pageManifest.ts
```
