---
doc_type: Architecture
doc_id: QUALITY_GUARANTEE_CLOSED_LOOP
status: approved
authority: supporting
purpose: 在现有 Norm↔Guard / defect-gate / contracts-guard 上达到可验收的「保证质量」（G1–G5）
owner: 朱向群
version: "1.1"
last_reviewed: 2026-12-30
approved_scope: Phase A + chore/quality-guarantee-phase-a-b0
---

# aiPlat 质量保证闭环（批准版 v1.1）

## 批准口径

同意批准 **Phase A** 与切片 **`chore/quality-guarantee-phase-a-b0`**。  
P0 内先落地本文件「必须修正」五条；其余按排期：B 先 WARNING/baseline 再 ratchet，C 硬独立审查仅在 `independent_review_mode` 生效，D 探针先 WARNING。

方向：不另起体系；补齐「清单→守卫、仪式→探针、自签→独立 Approve」。

## 保证边界（G1–G5）

| ID | 含义 |
|----|------|
| G1 | 结构不变量（层边界、选模唯一、内核无关、反向依赖） |
| G2 | 契约语义（run/trace/request/session、鉴权透传、边界） |
| G3 | 合入诚实性（无旧回退/假成功/第二实现/自证健康）— **分模式**，见下 |
| G4 | 规范可追溯（NORM↔guard；改动面 touch_globs） |
| G5 | 登记双写（CAPABILITIES + capability_registry） |

**不保证**：业务/LLM 产物正确率；生产 HA/RBAC 实值（仅姿态可见）。

### G3 分模式（必须修正 #1）

| 模式 | 判定 | G3 是否达标 |
|------|------|:-----------:|
| `independent_review_mode` | 存在第二 write collaborator | 非作者 Approve = 100%；自签合入 = 0 才算达标 |
| `solo_maintainer_mode` | 无其他 write collaborator | **允许**自签，但必须记 `solo_self_approved` 并进 posture；G3 标 **「可见但未独立保证」**，**不算 G3 达标** |

成功标准禁止再写笼统「零自签合入 main」。正确写法：

> main 合入：`independent_review_mode` 下自签 = 0；`solo_maintainer_mode` 下允许自签但 G3 未独立保证。

## 必须修正（相对初稿）

1. **G3 solo 例外**：上表；posture 输出 `g3_mode` / `g3_guaranteed`。  
2. **`enforce=guard` 占比**：只统计 `class=hard_invariant`；`process`/`intent` **不得**为冲占比改 `guard`。checklist 消减须伴随失败用例 + 误报 baseline + ratchet。  
3. **NORM-MODEL-002**：先存量 baseline + `alias_of` schema，再「净增无 alias → ERROR」；失败用例含同职 purpose、`factory_*` 绕过。  
4. **C2 审查证据**：敏感路径全覆盖或显式 `scope: docs-only|non-sensitive`+理由；禁止「30% `*.py`」凑数。  
5. **break-glass**：CI 记录 `break_glass: reason/owner/expires_on`；24h 内补审；过期升 ERROR；禁止直接注释/删守卫（defect-gate 检查）。

## 建议补强（已纳入）

- **A4 先于 B**：11 条 checklist 完整 `mechanize` 台账进仓后才开 B 升门。  
- **replay 集固定**：`scripts/baselines/quality_guarantee_replay_prs.yaml`（5 个 PR）。  
- **D1 探针**：WARNING + golden → Phase E **默认 STRICT**。  
- **C4 bot fallback**：bot 不可用 → 人工 `security-review` label + 记录。  
- **CI 时长**：posture 含 `ci_gate_duration`；超预算先优化再升 ERROR。

## 度量（90 天）

| 指标 | 口径 | 目标 |
|------|------|------|
| hard_invariant 且 enforce=guard 占比 | **仅** `class=hard_invariant` | ≥ 85% |
| checklist 条数 | 全量 | ≤ 5（消减须失败用例+baseline+ratchet） |
| 无 touch_globs | 全量 | 0 |
| legacy_unmapped | map | 保持 0 |
| G3 | 分模式 | `independent_review_mode` 自签=0；solo 不算达标 |
| 敏感面仅靠 changelog 过门 | contracts | 0（须探针；D1 先 WARNING） |
| dual register 漏登 | G5 | 0 |
| replay | 固定 5 PR | ≥4/5 被新门拦 |

## Phase A（本切片必须完成）

| ID | 交付 |
|----|------|
| A1 | SYS_ARCH_CONTRACT「§裁决」+ 根 CLAUDE 指针 |
| A2 | `scripts/report_quality_guarantee_posture.py`（含 G3 模式、guard 占比口径、ci_gate_duration 槽位） |
| A3 | 全量 NORM 补 `touch_globs` |
| A4 | `scripts/baselines/quality_guarantee_gaps.yaml`（11 条 mechanize 全表） |
| + | 固定 replay 清单；break-glass schema 说明 |

## Phase B0（本切片：`chore/quality-guarantee-phase-a-b0`）

顺序（必须修正 #3）：

1. 清点 `purpose_profiles` 存量 key → `scripts/baselines/purpose_profiles_baseline.yaml`  
2. 明确 alias schema（代码 `_PURPOSE_ALIAS` + 基线 `aliases` / 允许净增规则）  
3. `scripts/check_purpose_profiles_ratchet.py`：**本期 WARNING**（净增无 alias/allow）；失败用例覆盖同职 purpose、`factory_*` 绕过  
4. **不**在本切片对存量无 `alias_of` 字段的 YAML key 直接 ERROR  
5. G5：`scripts/check_dual_capability_register.py` 对 PR diff 硬拦（或接线现有 cap check）

**禁止**本切片把 `NORM-MODEL-002`（`class=process`）改成 `enforce=guard` 只为冲占比；机械门以 **script** 挂接，enforce 升级另开 PR 并带失败用例。

## Phase B+（后续；A4 完成后）

见 gaps 台账 `mechanize` 列。B 一律 WARNING/baseline → ratchet → ERROR；**Phase E 已将下列机械门默认 STRICT**（`AIPLAT_*_STRICT=0` 降 WARNING）。

| 切片 | 状态 | 交付 |
|------|:----:|------|
| B-cost（`chore/quality-guarantee-phase-b-cost`） | #1191 | `check_footprint_ladder.py`：新生产 .py 无 caller；**>3 硬拦**；1–3 WARNING（`AIPLAT_FOOTPRINT_STRICT=1` 升全量 ERROR）；`architecture_guard` §99g + pre-commit Phase 43c |
| B-inject（`chore/quality-guarantee-phase-b-inject`） | #1192 | `check_skip_claude_md_allowlist.py`：生产 skip=True 文件须登记；默认 WARNING；`AIPLAT_SKIP_CLAUDE_STRICT=1` 硬拦；§99h + Phase 43d |
| B-api（`chore/quality-guarantee-phase-b-api`） | #1193 | `check_platform_corefacade.py`：platform 禁 `core.harness` 直导 / `PipelineEngine()`；存量 0 默认硬拦；§99i + Phase 43e |
| B-runtime（`chore/quality-guarantee-phase-b-runtime`） | #1194 | `check_reactloop_allowlist.py`：`ReActLoop(` 实例化文件 allowlist；默认 WARNING；`AIPLAT_REACTLOOP_STRICT=1` 硬拦；§99j + Phase 43f |
| B-policy（`chore/quality-guarantee-phase-b-policy`） | #1195 | `check_policy_single_check.py`：权限判定/`PolicyGate()` 位点 allowlist；默认 WARNING；`AIPLAT_POLICY_SINGLE_STRICT=1` 硬拦；§99k + Phase 43g |
| B-content（`chore/quality-guarantee-phase-b-content`） | #1196 | `check_workflow_prompt_fingerprint.py`：workflow `config.prompt` 多行正文指纹 vs AGENT/SKILL；默认 WARNING；`AIPLAT_WORKFLOW_PROMPT_STRICT=1` 硬拦；§99l + Phase 43h |
| B-mgmt（`chore/quality-guarantee-phase-b-mgmt`） | #1197 | `check_mgmt_menu_plane.py`：core/infra `ROLE_MENUS`/`_ROLE_MENU_GROUPS` allowlist；默认 WARNING；`AIPLAT_MGMT_MENU_STRICT=1` 硬拦；§99m + Phase 43i |
| B-hitl（`chore/quality-guarantee-phase-b-hitl`） | #1198 | `check_hitl_l1_reason_codes.py`：L1 FE↔BE reason 金标 + HITL wait 测试锚点；默认 WARNING；`AIPLAT_HITL_L1_STRICT=1` 硬拦；§99n + Phase 43j |

## Phase C（本切片：`chore/quality-guarantee-phase-c`）

| 项 | 交付 |
|----|------|
| C2 敏感面 | `defect_gate_validate`：`scope=docs-only\|non-sensitive\|sensitive-full` + `scope_reason`；敏感路径禁抽样 |
| 修正 #5 | `check_break_glass.py`：schema/过期硬拦；§99o + Phase 43k；posture `break_glass_active` |
| C4 | `check_security_review_fallback.py`：bot 不可用须 `security-review` label；默认 STRICT（Phase E）；`AIPLAT_SECURITY_REVIEW_STRICT=0` 降 WARNING；§99p + Phase 43l |
| G3 硬独立审查 | Phase I 起：有第二 human write collaborator → 自动 `independent_review_mode` hard；solo 仍软且不算达标；collaborator 未知时可 `AIPLAT_DEFECT_GATE_REQUIRE_NON_AUTHOR_APPROVE=1` |

## Phase D（本切片：`chore/quality-guarantee-phase-d`）

| 项 | 交付 |
|----|------|
| D1 探针包 | `scripts/contract_probes/`：`probe_run_id_semantics` / `probe_auth_passthrough` / `probe_core_facade_only` / `probe_session_vs_run` |
| golden | `scripts/baselines/contract_probes_golden.yaml` |
| 接线 | `architecture_guard` **§99q** + pre-commit Phase **43m** + `aiplat-contracts-guard.yml` 敏感面触发 |
| 默认 | **STRICT**（Phase E）；`AIPLAT_CONTRACT_PROBES_STRICT=0` 降 WARNING |
| 口径 | changelog「不改变…」**不再单独**过敏感面门；须探针绿 |

## Phase D+（本切片：`chore/quality-guarantee-phase-d-plus`）

| 项 | 交付 |
|----|------|
| D2 检查 | `scripts/check_sys_arch_changelog_probes.py`（敏感声明须 `probes:`；`keep_head=40`） |
| 归档 | `docs/architecture/archive/sys-arch-changelog.md`（`--apply-archive`） |
| 接线 | `architecture_guard` **§99r** + pre-commit Phase **43n** |
| 默认 | **STRICT**（Phase E）；`AIPLAT_SYS_ARCH_PROBES_STRICT=0` 降 WARNING |

## Phase E（本切片：`chore/quality-guarantee-phase-e`）

| 项 | 交付 |
|----|------|
| 默认 STRICT | B0/B+/C4/D/D+ 机械门：`AIPLAT_*_STRICT` 默认 `1`；`=0` 降 WARNING |
| 覆盖 | purpose / footprint / skip_claude / reactloop / policy / workflow_prompt / mgmt_menu / hitl_l1 / security_review / contract_probes / sys_arch_probes |
| 接线 | `architecture_guard` §99e–§99r + pre-commit 43c–43n + contracts-guard 敏感面探针 |
| 非目标 | 不改 `class=process` → `enforce=guard`；不改 G3 硬独立审查默认 |

## Phase F（本切片：`chore/quality-guarantee-phase-f`）

| 项 | 交付 |
|----|------|
| checklist ≤5 | 6 条已有机械门的 `process` 规范：`enforce` `agent_checklist`→`guard`（**不改 class**，不冲 hard_invariant 占比） |
| 升级 | `NORM-MODEL-002` / `DOC-001` / `COST-001` / `INJECT-001` / `RUNTIME-002` / `MGMT-001` |
| 保留 checklist | Phase J 后仅 `GATE-001`（过程门）；`API/POLICY/CONTENT-003/HITL` 已升 guard |
| 失败用例 | 既有 tool_correctness + `test_purpose_profiles_ratchet` + 新增 `test_check_dual_capability_register` |
| 非目标 | 不改 G3 硬独立审查默认；不把 process 改成 hard_invariant |

## Phase G（本切片：`chore/quality-guarantee-phase-g`）

| 项 | 交付 |
|----|------|
| replay ≥4/5 | `scripts/baselines/quality_guarantee_replay_prs.yaml` 填满 5 槽（#1189/#1141/#369/#1160/#1110） |
| 证明 | `scripts/check_quality_guarantee_replay.py`：槽位完整性 + 合成夹具（purpose/dual/skip_claude/layer） |
| 接线 | `architecture_guard` **§99s** + pre-commit Phase **43o**（默认 STRICT；`AIPLAT_QG_REPLAY_STRICT=0` 降 WARNING） |
| 非目标 | 不伪造「历史 diff 可复现」；夹具证明门可拦对应事故类 |

## Phase H（本切片：`chore/quality-guarantee-phase-h`）

| 项 | 交付 |
|----|------|
| ci_gate_duration | `report_quality_guarantee_posture` 读 `AIPLAT_CI_GATE_DURATION_SECONDS`；预算 `AIPLAT_CI_GATE_BUDGET_SECONDS`（默认 1200） |
| 接线 | `architecture_guard` 自计墙钟 + **§99t** `--check-budget`（默认 WARNING；`AIPLAT_CI_GATE_DURATION_STRICT=1` 硬拦） |
| 收口 | 计划度量：hard_invariant_guard≥85%、checklist≤5、touch_globs=0、legacy=0、replay≥4/5 均已达标；G3 solo 仍「未独立保证」 |
| 非目标 | 不默认开启 G3 硬独立审查；超预算先优化再 STRICT |

## Phase I（本切片：`chore/quality-guarantee-api001-g3`）

| 项 | 交付 |
|----|------|
| NORM-API-001 | `enforce=guard`：`check_capability_entry_uniqueness.py`（同名 def + 参数重叠≥3 平行入口 ratchet + baseline）+ 既有 CoreFacade 门；§99u + Phase 43p |
| checklist | 5→4（保留 `POLICY-001` / `CONTENT-003` / `HITL-001` / `GATE-001`） |
| G3 自动 hard | 有第二 human write collaborator → `independent_review_mode` 自动要求非作者 Approve（`defect_gate_independence`）；solo 仍允许自签且不算达标 |
| posture | `g3_guaranteed=true` 当且仅当 `g3_mode=independent_review_mode` |
| 非目标 | 不把剩余 4 条 process checklist 强改 hard_invariant；不伪造第二协作者 |

## Phase J（本切片：`chore/quality-guarantee-phase-j`）

| 项 | 交付 |
|----|------|
| POLICY / CONTENT-003 / HITL | `enforce=guard`（既有 STRICT 机械门：§99k / §99l / §99n；去掉伪 `arch_guard:§99*` 标签） |
| checklist | 4→1（仅保留 `GATE-001` 过程门） |
| 非目标 | 不把 GATE-001 改成 hard_invariant；不声称运行时「只判一次」/SOP 归属/constraint retry 已全机械证明 |

## 裁决（A1 摘要）

1. 架构边界 / 跨层契约：以 `docs/`（含本契约）为准。  
2. 执行细则：子仓 CLAUDE > 根 CLAUDE。  
3. **新行为**必须以已同步规范裁决；代码现状只触发 `clause-sync`，**不豁免新违规**。  
4. 审计「能力有无」：以代码搜索为准（防文档推断缺失）。

## 切片检查单

- [x] 本计划 v1.1 已合入（PR #1190）  
- [x] A1–A4 + posture 可跑  
- [x] purpose baseline + ratchet WARNING（`architecture_guard` §99e）  
- [x] dual register 门（`architecture_guard` §99f + pre-commit Phase 43b）  
- [x] CAPABILITIES + registry  
- [x] SYS_ARCH clause-sync  
- [x] defect-gate receipt  
- [x] Phase B+ / C / D / D+ 切片 PR 栈（#1191–#1201）  
- [x] Phase E 默认 STRICT ratchet（`chore/quality-guarantee-phase-e`）  
- [x] Phase F checklist ≤5（`chore/quality-guarantee-phase-f`）  
- [x] Phase G replay ≥4/5 + 夹具（`chore/quality-guarantee-phase-g`）  
- [x] Phase H ci_gate_duration + 收口（`chore/quality-guarantee-phase-h`）  
- [x] Phase I NORM-API-001 升 guard + G3 第二协作者自动 hard（`chore/quality-guarantee-api001-g3`）  
- [x] Phase J POLICY/CONTENT-003/HITL 升 guard（`chore/quality-guarantee-phase-j` / #1207）  
- [x] clause-sync：计划/G3 表述/GATE 伪 § 清理/`gaps` status/docs source；平行入口去同名；baseline 债台账  

