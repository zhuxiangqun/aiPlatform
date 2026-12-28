---
doc_type: Architecture
title: Harness 与媒体垂直包解耦（内核无关立约）
status: active
authority: design-target
language: zh-CN
created: 2026-12-26
updated: 2026-12-27
doc_id: HARNESS_MEDIA_PACK_DECOUPLE
last_reviewed: 2026-12-27
purpose: 定死「Path0 媒体不算 harness 合法垂直内核」；立约 + 守卫探针 + 存量债务 + 分阶段拆包
scope_in: core/harness 工厂链、prd_quality_gate、true_test、workspace_seeds 媒体种子、与 apps/multimodal 边界
scope_out: 不改 Path0 handler 业务语义；不一次删除存量；不替代 CAPABILITY_ASSET_UNIFIED_LIFECYCLE 的 admit/BOM
supersedes_note: 覆盖 capability-asset-unified-lifecycle.md frontmatter「sanitize 合同模板启发式可保留」——合同模板须外置，不得继续视为可保留内核启发式
---

# Harness × 媒体垂直包解耦 — 立约与拆包 SSOT

> **设计权威（非现状说明书）。** 产品裁决（2026-12-26）：**Path0 媒体不算 harness 允许的「平台垂直包特权」。**  
> 对照：根 `CLAUDE.md` §8 / core `CLAUDE.md` §5.29；生命周期计划 [`capability-asset-unified-lifecycle.md`](./capability-asset-unified-lifecycle.md)；工厂复用 [`factory-bind-create-ssot.md`](./factory-bind-create-ssot.md)；探针 `scripts/check_harness_media_pack_debt.py`。

---

## 0. 一句话

**媒体是应用域能力包；工厂 harness 是通用装配与测真引擎。包可以厚，引擎必须瘦。**

---

## 1. 立约条文（强制口径）

### 1.1 允许 / 禁止

| # | 条文 | 说明 |
|---|------|------|
| C1 | **Harness 禁止新增** 媒体领域 SOP、SKILL 合同全文、PRD 垂直 checklist、测真剧本中的产品字段语义 | 含抽帧默认秒、ASR vs 声学粗标签、软/硬字幕、keyframes 归属等 |
| C2 | **Path0 / 媒体实现** 只住在 `core/apps/multimodal`（或未来独立 pack 目录），**不是** `core/harness/execution` | harness 可调**窄接口**，不可内嵌合同正文 |
| C3 | Harness 若需策略，只认 **role / 通用协议 / 外部 pack API** | 例：`list_roles()`、`default_for_role(role)`、`contract_md(role)`、`rewrite_assert(text)`；禁止 `if skill == "frame_analyzer"` |
| C4 | 垂直定义文件默认归属 **workspace / pack 安装面** | `workspace_seeds/prd_gates/media.yaml`、`factory_sanitize/*.SKILL.md` 视为可安装种子，不得当作「内核通用定义」 |
| C5 | 字符串进 YAML **≠** 去业务化 | token 表可配置；领域模型（字段别名、合同模板、decision 键语义）仍须离开 harness |
| C6 | **冻结新增**：本立约生效后，harness 内媒体债务行数只降不升 | 探针 ratchet；违反 = PR 阻断 |

### 1.2 与既有文档的关系

| 文档 | 关系 |
|------|------|
| `capability-asset-unified-lifecycle.md` | admit / BOM / HANDLERS 投影真源仍有效；**废止**「sanitize 合同模板启发式可保留」作为长期立场 |
| §98f `check_capability_asset_lifecycle_gates.py` | 继续禁 Path0 **实名字面量**；本立约探针管 **合同/语义/模板** 债务，互补不替代 |
| 根 / core CLAUDE §内核无关 | 本立约是媒体垂直场景的执行细则 |

### 1.3 目标分层（验收心智模型）

```text
core/harness/execution     → 通用：FILE 块、BOM 基数、assert 类型白名单、测真协议解释器
apps/multimodal (+ pack)   → 垂直：HANDLERS、中文出参、SKILL 合同、字段别名、media PRD pack
~/.aiplat / workspace_seeds → 安装面：可选垂直种子；无 pack 时非媒体工厂仍可跑
```

---

## 2. 存量债务表（As-Is，2026-12-26）

> 证据以仓库路径为准；拆包时逐项勾销并更新本表。`status`: open / ratchet-frozen / moved。

| ID | 严重度 | 位置 | 债务形态 | 目标归属 | status |
|----|:------:|------|----------|----------|:------:|
| D1 | P0 | `harness/execution/factory_artifact_sanitize.py` `_canonical_*_skill_md` | harness 内嵌完整媒体 SKILL.md 模板（中文 SOP/triggers/schema） | pack：`_pack_skill_contract_md(role)` ← `factory_sanitize` 种子 | moved |
| D2 | P0 | 同上 `ensure_platform_media_skill_contracts` / `_frame_contract_ok` 等 | 媒体合同启发式写在 harness | `apps/multimodal/media_pack_contracts.py`；sanitize 仅 `_media_role_contract_ok` 派发 | moved |
| D3 | P0 | 同上 `_AGENT_FIELD_ALIASES` / `_FIELD_OWNER_ROLES` | PRD 叙事字段 → schema、字段归属 role 表 | YAML `media_pack_field_policy` + `get_media_pack_field_policy()` | moved |
| D4 | P0 | `workspace_seeds/factory_sanitize/*.SKILL.md` | 与 Path0 同名的垂直种子打进 core 发行 | 合同 SSOT 保留；`AIPLAT_MEDIA_PACK=0` 跳过 media gate + Path0 套种/注入 | moved |
| D5 | P1 | `workspace_seeds/prd_gates/media.yaml` + `prd_quality_gate.py` 硬语义 | 垂直 checklist + `infer_speech_pipeline` 等 | `media_pack_prd` + gate 委托；checklist 在 seeds，pack 关则不加载 | moved |
| D6 | P1 | `true_test_runtime.py` / `factory_fix_plan.py` / `true_test_plain.py` | 媒体 fixture、skip、错绑修复剧本 | prepare + `extract_media_skill_remaps_from_report`→pack；fix_plan 薄委托 | moved |
| D7 | P1 | harness → `apps.multimodal.media_skill_handlers` 宽 import | sanitize/fix_plan/admit 直接依赖厚模块 | `media_pack_api` 窄 re-export；execution/admit/boundary/compat 已切 | moved |
| D8 | P1 | `harness/media_skill_handlers.py`、`harness/multimodal/*` shim | 历史路径兼容，强化「媒体在 harness」错觉 | 2026-12-27 物理删除（0 caller）；registry `retired`；debt 禁再 import | ✅ retired |
| D9 | P2 | `asset_boundary_rules.yaml` `true_test_*` / `assert_text_rewrites` | 配置化后的媒体合同词/口语针 | 已迁 `media_pack_true_test`；lifecycle SSOT 禁回落 | ✅ moved |
| D10 | P2 | 单测大量 `videosense` / Path0 实名 | 回归面绑死单一垂直 | 保留 videosense 回归；已补 `test_non_media_factory_smoke_without_media_pack` | moved |
| D11 | P2 | `prd_quality_gate` / sanitize 中文注释与用户可见文案混用 | 可读性 OK；比较逻辑须英合同或 pack | 比较逻辑已迁 pack；注释存量可随改随清 | ratchet-frozen |

**非债务（明确允许）：**

- `core/apps/multimodal/**` 内 Path0 实现与中文错误文案  
- 通用 SSRF / `platform.*` assert 解释（无视频语义）  
- §98f 对 harness 实名字面量的禁止（继续加强）

---

## 3. 守卫探针草案

### 3.1 脚本

- 路径：`scripts/check_harness_media_pack_debt.py`
- 基线：`scripts/baselines/harness_media_pack_debt_baseline.txt`
- 用法：
  - `python3 scripts/check_harness_media_pack_debt.py` — 打印库存
  - `python3 scripts/check_harness_media_pack_debt.py --ci` — **ratchet**：仅当出现基线外新命中时失败（冻新增）
  - `python3 scripts/check_harness_media_pack_debt.py --write-baseline` — 重建基线（仅债务下降的提交允许）

### 3.2 探针类别（needle）

| code | 含义 | 扫描范围 |
|------|------|----------|
| `canonical_skill_md` | `def _canonical_.*_skill_md` | `harness/execution/*.py` |
| `field_alias_ssot` | `_AGENT_FIELD_ALIASES` / `_FIELD_OWNER_ROLES` 赋值 | 同上 |
| `speech_pipeline_hard` | `infer_speech_pipeline` / `audio_features_only` 硬编码 | `prd_quality_gate.py` |
| `media_handlers_wide_import` | `from core.apps.multimodal.media_skill_handlers import` | `harness/execution/` |
| `product_zh_trigger` | 字面量 `画面分析`/`语音转写`/`字幕提取`/`结构化报告`（非纯注释行优先） | `harness/execution/` |
| `factory_sanitize_embed` | 内嵌多行 SKILL frontmatter 特征 `completion_criterion:` 长模板 | sanitize |

> Phase 0：**只 ratchet、不要求清零**。清零是 Phase 1–3 目标。  
> 初版基线：**71** → Phase 1：**55** → Phase 2/3：**0**（探针六类在 `harness/execution` 清零；D5 语义已迁 `media_pack_prd`）。

### 3.3 接入节奏

| 步 | 动作 |
|----|------|
| ✅ Phase 0 | 脚本 + 基线入库；文档引用 |
| ✅ Phase 0.5 | `architecture_guard.sh` §98g 已接 `--ci` |
| 拆包 PR | 允许 `--write-baseline` 且 diff 证明命中数下降 |

---

## 4. 分阶段拆包（与先前建议对齐）

| 阶段 | 内容 | 完成定义 |
|------|------|----------|
| **0 立约** ✅ | 本文 + 探针 + 基线；生命周期文档废止「模板可保留」 | ratchet 绿；评审接受 C1–C6 |
| **0.5 守卫** ✅ | `architecture_guard.sh` §98g | `--ci` 冻新增 |
| **1 外置定义** ✅ | D1：模板迁入 `factory_sanitize`；`_pack_skill_contract_md` 加载 | harness 无 `_canonical_*_skill_md` 内嵌正文 |
| **2 收窄流水线** ✅ | D2/D3/D6：strengthen/别名/测真钩子走 pack API | D2/D3/D6 ✅；invent 报告壳 ✅ |
| **3 窄接口** ✅ | D7/D8：facade；删 shim | D7 ✅；D5 ✅；D8 shim deprecate + registry ✅ |
| **4 种子安装面** ✅ | D4 + media PRD checklist 可选安装 | `AIPLAT_MEDIA_PACK=0` + 非媒体 finalize 冒烟 |

**明确不做：** 一次 PR 删光；把 handlers 搬回 harness；继续用「再 YAML 化几个中文词」冒充完成。

**完成态（2026-12-27）：** Phase 0–4 已交付；债务探针基线 **0**；D8/D9 已退役或迁 pack；D11 注释存量可随改随清。防回潮靠 §98f/§98g + pre-commit 1.8/1.85。

---

## 5. 验收命令（阶段门）

```bash
# Phase 0 — 冻新增
python3 scripts/check_harness_media_pack_debt.py --ci

# 与既有实名守卫互补
python3 scripts/check_capability_asset_lifecycle_gates.py --ci

# 拆包后（目标）基线行数应单调下降
wc -l scripts/baselines/harness_media_pack_debt_baseline.txt
```

---

## 6. 修订记录

| 日期 | 变更 |
|------|------|
| 2026-12-26 | 初稿：产品裁决「媒体不算 harness 垂直特权」；立约 C1–C6；债务 D1–D11；探针草案 |
| 2026-12-26 | Phase 0.5 §98g + Phase 1：合同模板外置到 `factory_sanitize`；基线 71→55 |
| 2026-12-26 | Phase 2 部分：D3→`media_pack_field_policy`；`_report_skill_md`→`report_skill_generic` 种子 |
| 2026-12-27 | Phase 2/3 收口：D2→`media_pack_contracts`；D7→`media_pack_api`；D5→`media_pack_prd`；D6 prepare→`media_pack_true_test`；D8 shim warn；基线 **0** |
| 2026-12-27 | Phase 4：`AIPLAT_MEDIA_PACK=0` 跳过 media gate/Path0 套种；D10 非媒体 finalize 冒烟 |
| 2026-12-27 | Phase 4：`media_pack_enabled` + gate 跳过；D6 remaps→pack；D10 非媒体冒烟 |
| 2026-12-27 | Phase 4 补强：sanitize Path0 套种/注入亦受 `AIPLAT_MEDIA_PACK` 门禁 |
| 2026-12-27 | 防回潮：`media_pack_true_test` SSOT（role/ac_ref/口语针）+ debt 规则扩 `product_zh_assert`/`video_qa`/`ac_ref_fallback`；pre-commit 1.8 硬阻断 + 1.85 触碰跑 ratchet |
| 2026-12-27 | ASR 注入 `ac_ref` 改 `_ac_label`；pack 关则跳过 ASR 注入 / 清空 `media_pack_field_policy` 与 `path0_internal_tool_creates`；debt 增 `ac_ref_literal_hard` |
| 2026-12-27 | 媒体 contains/field_path 近义表迁 `media_pack_true_test`；harness 基表只留横切；debt 增 `fixture_s3_hardcode`/`product_zh_contains` |
| 2026-12-27 | status/demo-host/fixture-alias/handler-fix-signals/skip-needles/gte-paths 迁 pack；debt 增 `fixture_tmp_media`/`demo_host_literal`/`media_track_code_literal` |
| 2026-12-27 | assert-needle/section-key/overview-token/skill-body-hints 迁 pack；清 media_pack_true_test 重复定义；debt 增 `skill_body_zh_hint` |
| 2026-12-27 | 声学合并句/缺省 dashboard sections 迁 pack；字幕 skill 改 role 发现；`speech_pipeline_context_block` pack 门控 |
| 2026-12-27 | enrich 角色断言/视频扩展名白名单迁 `media_enrich_role_case`；debt 增 `media_ext_whitelist_hard` / `media_enrich_assert_hard` |
| 2026-12-27 | assert needle / section key / overview 近义迁 pack；upsert_fr/us 禁默认媒体中文 match；debt 增 `media_narrative_alias_hard` |
| 2026-12-27 | QA 中文 contains 近义迁 `media_contains_synonyms`；禁 Python `s3://media` 硬兜底；`path0_internal_tool_creates` 迁入 `media_pack_true_test`；debt 增 `fixture_s3_hard`/`product_zh_qa_syn` |
| 2026-12-27 | D8 物理删除 `harness/multimodal` + `harness/media_skill_handlers`；`non_video` 迁 pack；debt 禁再 import 旧 shim |
| 2026-12-27 | D8：`harness.media_skill_handlers` 入 shim_retire_registry；multimodal leaf 统一 deprecate warn |
| 2026-12-27 | 抽帧 `interval_tokens`/`default_interval_sec` 迁 `media_pack_true_test` YAML；sanitize 禁 `or 5` 硬兜底；debt `media_interval_fallback_hard` |
