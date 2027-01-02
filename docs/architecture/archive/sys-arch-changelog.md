---
doc_type: Archive
doc_id: SYS_ARCH_CHANGELOG_ARCHIVE
status: archived
authority: supporting
purpose: SYS_ARCH changelog 超长条目归档（D2；主文件 keep_head=40）
---

# SYS_ARCH changelog archive

> 由 `scripts/check_sys_arch_changelog_probes.py --apply-archive` 生成；主文件仅保留最近条目。

> 2026-12-31：质量保证 P1 policy syscall lazy-import——skill/tool syscall 内懒加载 `get_policy_gate`（破 facade→execution→loop 环；修 `sys_tool_call` ImportError）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 policy single-check 收口——`deps/guard`→`check_http_rbac`；syscall agent/skill/tool→`get_policy_gate`（allowlist 6→2；仅 facade+policy_gate 定义位点）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 policy traces_graphs——graph resume HTTP ACL 改 `get_policy_gate().check_execute`（删 allowlist traces 行；allowlist 7→6）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 policy runs dedupe——`runs` 去掉 `rbac_check_permission`+`rbac_guard` 叠床，统一 `rbac_decide`（allowlist 8→7）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 policy get_policy_gate——operator/k_wave/pipeline_healing/fde 3d 直构改 `get_policy_gate`（allowlist 13→8）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 policy integration——`integration` agent/skill 权限判定改 `get_policy_gate().check_*`（删 allowlist 两行；须 ActiveRequestContext）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 purpose/policy——`agent_creation` alias→`agent`（去 overlay 平行键）；policy allowlist `other`→`grandfather`（integration/healing；真收敛仍待改走 PolicyGate）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 P1 baseline 债——删未挂载 `harness_admin`；`artifact_digest` 语义 digest 直写 purpose=`clarify`（去掉 overlay `factory_digest`；非 local 仍 skip）；skip_claude `other` 重分类；`auto_sync` 不再补登 staged delete。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 clause-sync——计划/G3 表述/`gaps` status/GATE 去伪 `§99*`/norm 挂 docs source；平行入口去同名（playbook/hooks/gold reports/wiki reject/smoke transport）；`quality_guarantee_baseline_debt.yaml` 台账。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 Phase J——NORM-POLICY-001 / CONTENT-003 / HITL-001 `enforce=guard`（既有 §99k/§99l/§99n STRICT 机械门）；checklist 仅留 GATE-001。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-31：质量保证 Phase I——NORM-API-001 `enforce=guard`（`check_capability_entry_uniqueness` 同签名平行入口 ratchet §99u）+ G3 有第二 human write collaborator 时 `defect_gate_independence` 自动要求非作者 Approve（solo 仍允许自签且不算达标）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-30：工厂 `factory_*` purpose 别名进既有 `code_gen`（`best_model_for_purpose` / `_resolve_llm_purpose`，禁止平行 `purpose_profiles`）；内核去掉中文角色展示表（NORM-KERNEL-001）；learning LLM 模板迁 `apps/learning/prompts`；core `/workbench/fde-dashboard` 经 CoreFacade `dispatch("fde_dashboard")`，禁止 `from apps.fde`。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-30：质量保证 Phase D/D+——`contract_probes`（§99q）+ SYS_ARCH changelog 强制 `probes:` 与超长归档（§99r / `check_sys_arch_changelog_probes`）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-30：质量保证闭环批准 v1.1（Phase A + B0）——§0 裁决与 G3 分模式 / break-glass / hard_invariant-only guard 占比；`norm_index` touch_globs 补全；purpose_profiles 存量 baseline + ratchet WARNING；dual register 门。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: all。`clause-sync`

---

> 2026-12-30：工厂同阶段上游覆盖闸 + Agent 种子物化——`quality_gate.fail_on_upstream_id_coverage` → `collect_upstream_id_coverage_gaps` / `UPSTREAM_COVERAGE` 同阶段打回（非 L0/L1；缺基线不执法）；telemetry `_upstream_coverage_defect` / `_generation_contract_defect`；HITL soft_advisory 匹配串英文化（§78b）；`agent_seed_sync.materialize_workspace_agent_seeds` 启动物化 workspace_seeds→运行时 agents。规范↔守卫：`norm_index`/`arch_guard_norm_map`/§99d STRICT（工程横切，非第二运行时）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-30：规范↔守卫存量清债——`arch_guard` 201 条全部挂 `NORM-*`（`legacy_unmapped` 基线清零）；`NORM-CACHE-001` 由 `enforce=none` 毕业为 `guard`；新增 `NORM-OBS-001` / `NORM-GATE-FEAT-001` / `NORM-RUNTIME-004` / `NORM-HITL-002`。**不改变** 运行时语义。`clause-sync`

---

> 2026-12-29：工厂 HITL 上游键 Agent 契约回退——`resolve_stage_input_artifact_keys` 在 stage 空声明时回退 AGENT.md（种子 fill-empty，如 PM→`prd_data`）；hydrate 对存量空上游强制重算；生成与 L1 同 resolve。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-29：任意团队阶段自动接线 + 小朱菜单导航答审——`auto_wire_team_stages`（Agent `input_artifacts`∪`depends_on` ∪ 前序产出）为 create/update/对话组装/TeamAssembly SSOT（platform 仅经 CoreFacade）；`asks_menu_navigation` 强制全站简报（`/workspace/teams`≠工厂「团队配置」）；answer_audit / factory_blame 对齐 Ollaya 多轴 typed decide。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-28：应用工厂 HITL L1 证据与生成对齐——L1 Ollaya typed decide 与阶段生成共用 `input_artifacts`/`depends_on→output_artifact` 上游正文（`resolve_stage_input_artifact_keys` + `assemble_l1_upstream_excerpts`）；经 `independent_decide`；sidecar/hydrate 复用落盘键；主因含 upstream_gap/mismatch；「同意预审并驳回」=反馈重生成≠就地改稿；小朱答审默认 Ollaya。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-28：应用工厂上游 SSOT——团队 `input_artifacts` 可多键（阶段产物 + 项目基线 `prd_data`）；生成与 L1 按键从 state 取同一证据；PM 种子声明 `input_artifacts:[prd_data]`。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-28：应用工厂 HITL L1 证据与生成对齐——`factory_hitl_prereview` L1 与生成共用 `input_artifacts`/`depends_on→output_artifact` 上游正文；裁决经 `independent_decide`（typed Ollaya）；sidecar/`_hitl_prereviews` hydrate；默认参谋非法官；小朱答审默认可走同一入口。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-28：应用工厂 Bind→Create SSOT（废止 Path0 特权叙事）——`capability_bom` 为能力真源；仅落盘 hard 门 + BOM 回填；HITL 预审默认参谋非法官（无 auto-reject）；QA invoke 按 `test_id` 回写；媒体降为可 bind 资产。计划：`docs/architecture/plans/factory-bind-create-ssot.md`。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-24：P0-G Phase 0 工程收口——`p0g_prod_switch_probe.py --markdown` 输出可贴回 §2.4「生产实值」；运维待办 RBAC enforced / harness hard / 实值回填（变更窗）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-24：P0-G §2.4 `AIPLAT_HARNESS_CHANGE_HARD` 姿态——`collect_p0g_switch_posture` 暴露 `harness_change_hard`；prodish 未开→watch（不硬翻默认；生产开硬拒仍变更窗）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-24：P0-G §2.4 发布习惯门——`ops_harness_ready_check.sh` 调 `p0g_prod_switch_probe.py --strict`（severity=block→exit 1）；与 contracts-guard「Ops harness ready」同门；**不发明**生产实值；RBAC enforced 仍变更窗。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-24：P0-G §2.4 值班板开关姿态——`collect_p0g_switch_posture` → `build_duty_board.p0g_switches`（`drift_fail_open_in_prodish`/prodish `approvals_disabled`→block + `envelope_for_p0g_switch_block`）；探活 `scripts/p0g_prod_switch_probe.py`；**不发明**生产 HA 实值；fail-mode 审计不可用 demote→watch。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Harness V2 契约/分支健壮性——`contract_gates_v2.run_contract_robustness_v2`（routing→SKILL.md / harness_intent / 占位与空 catalog）→`release_input.contract_gates`；占位/空 catalog 失败折进 `skill_routing_has_files=false` 供 E5 release 否决；**不**第二发布执行器、**不** live LLM。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Harness S1 同模架构对照——`architecture_experiment_s1.run_architecture_experiment_s1`（噪声带内选更简单架构）→`release_input.selection`；**不**第二发布执行器、**不** live LLM。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Harness V1 Skill 验证包——`skill_pack_v1.run_skill_verification_pack`（点名/隐式/负例，离线）产出 `pack_pass`→`release_input`；**不**第二发布执行器、**不** live LLM。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Agent Harness `harness_change` hard——`AIPLAT_HARNESS_CHANGE_HARD=1` 时非法/缺层或单提案不同 layer ≥3 硬拒（`attach_harness_change` → 经验登记/进化提案）；默认仍 warn-only。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：P0-G 豁免台账——`approval_exemption` YAML（具名 `approved_by`+`expires_at`）；PolicyGate 对非 hard-floor ASK/EXTERNAL 默认可放行（`approval_source=exemption`）；到期自动失效；HTTP `GET/POST /platform/approvals/exemptions` + `POST …/revoke`（可信签批人）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：P0-R `release_input`——评测 E5 `run_e5_gate(mode=release, release_input=)` 消费 Harness 验证/选型输入；`pack_pass`/契约门一票否决；`accuracy_claim` 钳制 false。**不**新增第二发布执行器。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：P0-G G1 EXTERNAL——`approval_gate` 为 email/slack/notifier 升 HIGH→ASK；PolicyGate 对 `RiskClass.EXTERNAL` 未命中细规则时默认 `REQUIRE_APPROVAL`（`external_default`）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：P0-G G2——`approval_trust`：生产/预发忽略 tool_args `_auto_approve`/`_approval_reviewer`（除非 env+`AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS`）；`/platform/approvals` 签批人只用 `_resolve_identity` 可信 actor，禁 body 默认 `admin`。**加强**签批可信源，**不改变** `run_id`/`trace_id`/`request_id` 或 JWT/API-key 透传字段语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Agent Harness Phase 1——`forbid_default_multi` soft-block（sanitize 覆盖前保留 `original_architecture_mode`，`multi`/`multi_agent`→`agent`）；P0-G G1：`ApprovalGate` browser `click`/`submit` LOW→HIGH→ASK（禁 LOW 直通 ALLOW）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Agent Harness Phase 0——`harness_placement`（选型手册/Skill）+ architecture `harness_intent` 只存/软推荐 + 进化/经验 `harness_change.layer` warn-only（platform 经 CoreFacade）；发布输入合同见 `docs/architecture/plans/harness-release-input-vs-eval-phase-d.md`（执行仍归评测 Phase D）。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-23：Agent 工厂 `ensure_agent_app_cross_artifact_consistency`——`skill_routing` / AGENT `required_skills` 每个键必须有 `skills/<name>/SKILL.md` FILE；禁空 `skills` catalog 占位放行（`fail_on_agent_app_contract` → `contract_blocking`）。**不改变** `run_id`/`trace_id`/`request_id` 或流水线阶段语义。probes: n/a。`clause-sync`

---

> 2026-12-22：UserWorkbench `submit` 失败文案诚实化——展示后端 `detail`/`HTTP status`，禁「workbench 端点尚未实现」误导。**不改变** `run_id`/`trace_id`/`request_id` 或 submit 契约语义。probes: n/a。`clause-sync`

---

> 2026-12-22：Factory incomplete UX——黄条展示真实 `state.error`；默认 CTA「从此阶段续跑」（整管重建次级）。**不改变** `run_id`/`trace_id`/`request_id` 或流水线阶段语义。probes: n/a。`clause-sync`

---

> 2026-12-22：Factory resume 进度可见——`stage-operation` 先 HTTP `accepted` 再后台 `_reconstruct_engine`；Platform 超时软 accepted；FE 乐观 executing + 45s rebuild grace（防陈旧 incomplete/Model-error 打回）。**不改变** `run_id`/`trace_id`/`request_id` 或阶段语义。probes: n/a。`clause-sync`

---

> 2026-12-22：infra `LLMManager.get_model_stats` / `get_routing_stats` 诚实不可用——禁硬编码请求/延迟/吞吐假数；无测得 latency 时 `least_latency` 回退 round_robin。**不改变** `run_id`/`trace_id`/`request_id` 或生产选模（`best_model_for_purpose` / ModelManager）语义。probes: n/a。`clause-sync`

---

> 2026-12-22：platform `api/rest/routes.py` 静默 `except Exception` 卫生——无 log/noqa 处补 `# noqa` + `platform.routes` debug/warning（软 JSON 降级 / 资产隐藏 / 可选依赖）；`list_api_keys`/billing 失败不再无日志空返回。**不改变** `run_id`/`trace_id`/`request_id` 或鉴权透传语义。probes: n/a。`clause-sync`

---

> 2026-12-22：技术债收口（诚实探测）——`AdapterManager.test_connection` 禁固定假绿（有模型→infra chat ping；无模型→HTTP `/models`；401/403 失败）；`search/logs` 与 skill `captures` 无 store → `available:false`；`evidence_chain` database 源显式 `database_source_unavailable`（禁 `[DB]…` 伪 data）；evolution tool→skill 映射禁硬编码假 ID。**不改变** `run_id`/`trace_id`/`request_id` 语义。probes: n/a。`clause-sync`

---

> 2026-12-22：技术债收口——`meta_agent` 失败信号改为同步读 pipeline run store（禁事件循环内 `asyncio.run` / 不存在的 `list_recent_failures`）；`harness_recursion` `commit=True` 写入 improvement library（库空仍 unavailable，禁假成功率）；HTTP `ingest_seed` 将 entities 合成 `text` 对齐 process-and-write。**不改变** `run_id`/`trace_id`/`request_id` 语义。probes: n/a。`clause-sync`

---

> 2026-12-21：`core_chat` / `resolve_core_chat_loop_binding`——`conversational` 若声明 `required_tools`/`required_skills` 或厚 `architecture_profile`，提升为 `react` 并绑定，禁止薄快路径吞掉厚声明；纯对话仍 direct_syscall。**不改变** `run_id`/`trace_id`/`request_id` 语义（session≠run）。probes: n/a。`clause-sync`

---

> 2026-12-21：workbench `POST /submit` 厚路径——`core_chat` + 稳定 `session_id`（显式或 `wb_{capability}[_tenant][_user]` / `run_id`）；`AIPLAT_WORKBENCH_SIMULATE` / 无模型 / Agent 失败时模拟 fallback；未知 capability 可委托 Builder。验收清单 §5。**不改变** `run_id`/`trace_id`/`request_id` 语义（session≠run）。probes: n/a。`clause-sync`

---

> 2026-12-21：工厂执行路径收口——编码 stage（落盘+autoreview）须厚路径（`architecture_profile=react_tools` 等，`KEEP_LLM` 不得留 oneshot）；生成应用 `execute/{skill}` 稳定 `session_id`（显式或 `{project_id}_fe[+tenant][+user]`，媒体 Path0 与 Agent 共用）；PRD 定稿薄路径硬拦；验收清单见 `execution-path-acceptance-checklist.md`。**不改变** `run_id`/`trace_id`/`request_id` 语义（session≠run）。probes: n/a。`clause-sync`

---

> 2026-12-18：OS Envelope ReAct 会话绑定——`inference._os_envelope_generate_kwargs` 须把 LoopState 对话 `session_id`（及 `tenant_id`）显式传给 `sys_llm_generate`；**禁止**仅用 `trace.run_id` 顶替会话导致 Working/ContextBus 错绑。矩阵审计 `check_os_envelope_audit.py` 扫各族 `verify`。**不改变** `run_id`/`trace_id`/`request_id` 语义（run_id 仍只作执行标识）。probes: n/a。`clause-sync`

---

> 2026-12-15：借口注释基线清零（Lauren P2 weed）——8 处 for-now/workaround 改为诚实意图注释；`excuse_comments_baseline` 8→0；§99b 仍硬拦新增借口。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。probes: n/a。`clause-sync`

---

> 2026-12-15：`fde_notifier` 同步入口对齐 MessagingGateway async API；无通道配置早退，禁止丢弃裸协程。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。probes: n/a。`clause-sync`

---

> 2026-12-15：`srs_delivery_review/compliance_presets.json` 为评估合规勾选字面量 SSOT；前端 `compliancePresets.json` 镜像；bootstrap 注入 understand-spec；禁前端别名表归一。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。probes: n/a。`clause-sync`

---

> 2026-12-15：`field_assessment` 痛点映射输入闭集诚实——空痛点却有映射行视为编造；fallback 注入输入约束；禁串域工单模板当成功。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。probes: n/a。`clause-sync`

---

> 2026-12-14：FDE 诊断/引导停碰词字段抽取——前端 `extractAssessFieldsFromDraft` 与 `clarify_dialog.simple_extract_fields` 改为空桩；`srs_delivery_review` bootstrap 提示改为「有主张才填 / 禁标题标签词表碰词」。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。probes: n/a。`clause-sync`

---

2026-12-13：小朱机制题取证 + 心智卡降权：代码/能力图现行短摘；选源偏置 `code_graph`；**闭集已移除 constitution 心智卡**；Wiki 过滤非现行 status；仍禁开放全库 CRAG。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-13：ReAct `tools_desc` 空清单（如顾问 `tool_whitelist: []`）→ `format_react_capability_blocks` **省略整段 Available tools**，禁止「No tools available」占位句；模型仅从列出的 tools/skills 选 `tool_call`/`skill_call`。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-13：answer_audit 主路径改为卫生门 + **独立裁决**（`AIPLAT_ANSWER_AUDIT_JUDGE=auto|ollaya|llm`：有 endpoint 时同步 Ollaya `/api/decide`，否则 clarify 审计模）；人写 overlap/过满硬规不再出 trusted；对照影子仍可选。`classify_hook_wired=false`；≠ DomainRouter 挂钩 / ≠ 省 token / ≠ Phase 1b 全量替换。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-12：decision_shadow 可配 Ollaya `POST /api/decide`（默关；须 endpoint；异步可丢；answer_audit 三态影子可选）；`classify_hook_wired=false`；≠ soft-audit 替换 / ≠ 省 token / ≠ Phase 1b。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-12：`srs_delivery_review` bootstrap JSON 加固（压缩卡片/抽样、`skill_execution`、解析失败修复重试）；仍为选域+诊断预填唯一内核，禁止平行 LLM。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-12：FDE ②③ 规格引导收敛进 `srs_delivery_review.bootstrap_fde_from_requirement`（与审阅共用 TOC/精读窗）；CoreFacade `bootstrap_fde_from_requirement_spec` + `POST /understand-spec-for-fde` 薄封装；禁止平台平行 LLM 路径。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-10：恢复 engine Skill `srs_delivery_review`（execution_type=handler）为交付前 SRS 审阅唯一内核；CoreFacade `review_fde_requirement_for_delivery` + FDE `/delivery-plan/review-requirement` + 小朱口令收敛同一路径；`apps/fde/requirement_review` 仅 deprecated shim。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-12-10：F2 评测迁 `core/apps/evaluation/` 后，`prompt_loader.auto_classify` 将 `core/apps/evaluation/` 视作 admin（与原 harness/evaluation 同级）；constitution 迁移清单对齐 apps 路径。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-12：Wiki router 的 F821 导入修复，不改变跨层运行时契约。
> 2026-11-30：文档归属收敛 — `docs/architecture/core/core-layer1-latest.md` 降为 Layer 1 导航指针（正文在 `aiPlat-core/docs/`）；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：aiPlat-core/docs 保真度全量审计 + ARCHITECTURE_STATUS 增量对账 + architecture/index As-Is 重绘（去 gRPC）；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：文档瘦身 L1 — core historical/PLAN/验收稿迁 `aiPlat-core/docs/_archive/`（原路径 stub）；计划见 `docs/architecture/plans/doc-cleanup-layers.md`；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：文档瘦身 L2 — `docs/audit/document-system-2026-11` + audit-latest + hermes-comparison → `docs/archive/`（stub）；同名异职不合并；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：文档瘦身 L3 — 子仓 guides 重定向修正 manuals→guides；TESTING/enhancement/management 消歧保留双份；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：文档瘦身 L4 — management IMPLEMENTATION_STATUS + infra DETAILED_TESTING 归档；platform 去 response_model=dict 误称；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：文档瘦身 L5 — `reports/` 保留期扫描（到期 0）+ 根 Word 复审导出进 `_archive`；`cleanup_reports` 扩根二进制 90 天规则；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：文档瘦身 L6 — `check_code_doc_map` + `check_doc_claimed_paths` 硬门进 Docs Verify / pre-commit；`code_doc_map` 路径纠偏；提醒仍 WARNING；不改变跨层运行时契约。`clause-sync`
> 2026-11-30：小朱 Phase F2 — evo_compute 直导 `core.apps.digital_human.service`；harness/digital_human 仅 BOUNDARY+XIAOZHU（shim 删尽）。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-30：小朱 Phase E slice1 — `consultant_command_{dispatch,handlers,rate_limit}` 迁 `core/apps/digital_human/service/`（harness 仅 re-export）。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-30：小朱 A0 退出（≥50 dispatch + 金标）；默认 `AIPLAT_XIAOZHU_AGENT_REV=v2`；删除 v1 空 scopes 软信任委托壳。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-29：小朱进化口令薄 dispatch（`consultant_commands.yaml` + decide/apply 拆分；WS/口令同鉴权）+ 本页 `consultantGuides`；登记 `apps.yaml` digital_human；`harness/digital_human` 标 app-misplaced + 层出生冻结。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-29：小朱 FDE/评测/工厂页签名跟画面真源（`fdeSteps` / `evalTabs` / `selectedProjectPhase`）；顾问去掉平行叫法链；不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-29：生命体 L7 上下文/记忆只读对照探针（`probe_context_receipt_compare` / `probe_memory_receipt_compare` / `probe_l7_context_memory_receipt_compare` + CoreFacade）；回执→对照建议；不写 ControlProfile.context_layers/compression_strictness、不改 ContextBus/默认压缩、不改全局选模；非 E5/certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-29：生命体 L3/L4 只读对照白名单探针（`probe_persona_receipt_whitelist` / `probe_factory_receipt_whitelist` + CoreFacade）；回执 tool_policy→符号白名单对照；不写 ControlProfile、不热更生成物运行时、不改全局选模；非 E5/certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：进化系统补「如何管理进化」：白皮书 §11 + 附录 L + `evolution-management.md` + EV16–EV19；仅文档未改程序；非 E5；草案 ≠ 批准 ≠ certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：进化系统文档续补：`domains/catalog.yaml`、健康目标目录、标准交叉表、评审清单、假宿主 stub；仅文档未改程序；非 E5；草案 ≠ 批准 ≠ certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：进化系统标准包重定义**全系统进化域**（`D.*`；不限于数字人七目标切片）；附录 K + `system-evolution-domains.md`；仅文档未改程序；非 E5；草案 ≠ 批准 ≠ certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：进化系统标准包 v1.0 **草案文档完善**（证据目录/生命体边界/宿主模板/状态映射/入口盘点；仅文档未改程序）；非 E5；草案 ≠ 批准 ≠ certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：进化系统标准包 v1.0 **草案**（`docs/standards/evolution-system/v1.0/` + 实施方案）；定位进化协处理器 + 宿主三端口；非 E5；标准草案 ≠ 批准 ≠ certified。不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：自进化七域（含 MemoryManager/ContextBus）+ goal_metrics 真历史曲线 + EvolutionStatus UI；记忆/上下文提案仅回执；不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-28：自进化状态五域目标增加可读 title/description（`evolution_goals` + EvolutionStatus UI）；不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-27：小朱/五域自进化状态台账（`digital_human/evolution_*` + `/diagnostics/evolution-status` + 有界 rollback）；HUMAN_GATE 本地 jsonl，不改变 run_id/trace_id/request_id、鉴权透传或生产选模语义。`clause-sync`
> 2026-11-14：Python 可读性注释/docstring 全仓清零（含 platform auth/tenant/gateway 与 core harness），不改变跨层运行时契约、鉴权透传或 run/trace 语义。`clause-sync`
> 2026-11-14：文档诚实对齐——平台对外仅为 REST（GraphQL/平台 WS 未实现）；MCP 仅在 core；FDEBuilderOrchestrator 已归档。不改变跨层运行时契约。`clause-sync`
> 2026-11-14：续修文档路径/入口诚实性（`execution/loop/`、`wiki_indexer`、infra 配置 section、去根仓 Makefile 幻影）。不改变跨层运行时契约。`clause-sync`
> 2026-11-14：infra developer 目录树去掉已删 `mcp/`；测试入口改为 pytest。不改变跨层运行时契约。`clause-sync`
> 2026-11-14：core docs 路径对账（coordination/engines/memory/services/models 幻影路径 → 现网入口）。不改变跨层运行时契约。`clause-sync`
> 2026-11-14：infra developer 独立 yaml 示例改 `default.yaml` section；`reports/` / `docs/archive` 标明非现网契约。不改变跨层运行时契约。`clause-sync`
> 2026-11-15：评测 `eval_protocol` 将 `report.gate` 钳制为 schema 枚举（pass|fail|warn|skip）；platform Eval 信封（`StatusResponse`/`ItemResponse` `extra="allow"` + ItemResponse 包裹）透传 `eval_protocol` 等域字段。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-15：知识系统 v4.3.1 Phase 1 Fact Ledger（G1）合入 harness `knowledge_pipeline`；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-15：知识系统 v4.3.1 Phase 2 G2 最小切片（Action L1 required_permissions + Fact→Graph 投影）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-15：知识系统 v4.3.1 G2 收口 — extraction confirm 经 ActionRegistry L1（`kb:write`）；handler 经 CoreFacade，禁止 harness→apps 直导。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 Wiki 读模型硬门（试点 collection 人工 POST/DELETE 拦截）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W5 FunctionContract 最小切片（`side_effects_forbidden` + L1 `required_permissions`；CoreFacade `invoke_function`）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W6 ObjectSet 最小切片（租户前置只读查询 + L1 `kb:read`；CoreFacade `query_object_set`）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W5 Interface 最小切片（兼容性校验 + L1 `kb:read`；CoreFacade `check_interface_compatibility`）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W6 Agent Tool 最小切片（`object.query`/`function.call` 经 Facade；禁 SQL/直写）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W6 link.traverse 最小切片（FactLedger BFS + L1；CoreFacade `traverse_object_links`）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W6 object_set.aggregate 工具最小切片（仅 count；经 ObjectSet Facade）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W6 action.execute 工具最小切片（经 ActionRegistry L1；禁 bypass）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W7 ActionExecution 最小切片（customer_action 幂等键 + before/after；经 Facade）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W8 ObjectSet ABox ACL 最小切片（实例 deny + 字段脱敏；role 透传）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W9 Knowledge Scenario 最小切片（dry_run 分支；模拟不写主事实；合并人审）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W9 Ontology Package 最小切片（semver 发布；content_hash 可验证；兼容矩阵；依赖锁定；回滚）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W10 Confidence Calibration 最小切片（附录 O 报告门槛；失败/缺失/过期 → confidence 最高 medium）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W10 OCS 完整度最小切片（§13.4 六维权重；C5 实例/边覆盖禁节点数档位；域 `ocs_threshold` 门槛门；诚实锁）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W10 Knowledge Migration 最小切片（双写 source 权威；对账 missing/stale/orphan + 修复；影子读；回滚演练；`process_cutover_authorized=false`）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W10 Conformance / 认证证据包最小切片（附录 N 机读目录 + §9.4 槽位；结构门槛门；禁止自动 certified）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W10 N18 实现方语义测试最小切片（FactLedger+ActionExecution 5 探针；门槛门；禁止自动 certified）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W3 N04 Source Policy / Conflict 最小切片（策略登记；冲突不自动选边；人审 actor/reason；未裁决挡 published；门槛门禁止 certified）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W3 N12 Fact 状态机最小切片（review/lifecycle/claim 边表；转换审计；禁 draft→published；retracted 不删；门槛门禁止 certified）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 W3 写入硬门加深（put_fact 强制策略登记/禁直发 published/禁裸改状态；transition→published 经冲突门）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N08 审批 bypass 收紧（裸 `_bypass_approval` 拒绝；仅 approve 重入 + `_approval_reentry_lock_id`；HTTP confirm/assert_inferred 去裸 bypass）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N07/N22 ACL 召回扩面（link.traverse 经 ABox 实例/字段 ACL；role 透传 Facade/Tool）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N05 重建条件三分类（rebuild_mode+reason；门槛门禁 non→exact；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N01 Raw 读时完整性加深（verify_raw_integrity/read_raw_bytes；篡改拒绝；门槛门 certified 恒 false；DataSourceConfig 未强制）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N06 Gateway 查询契约加深（附录 F.1 字段+confidence_factors；abstain 语义；门槛门 certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N09 跨租户隔离加深（FactLedger 四探针套件+门槛门；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 试点认证就绪包（N01/N06/N09 门槛汇总；pilot_certified/certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 F1 认证槽位补齐（slo/exception_adr 目标与例外 ADR 包；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-16：知识系统 v4.3.1 N03 Claim 证据加深（published 硬门 + conflict_key 冲突记录 + 门槛门；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N01 DataSourceConfig→Raw（content_hash 强制/校验 + ingest_datasource_raw + 门槛门；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-20：知识系统 v4.3.1 N01 process_from_datasource → Raw 默认强制（可 opt-out；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N01 Core file/sql/api 连接器矩阵（hash 强制快照 + suite/gate；非 vendor；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N01 SQL vendor 驱动软依赖矩阵（sqlite/postgresql/mysql 探测；oracle declared_unavailable；非生产连库；certified 恒 false；n01_raw_integrity_freeze 保持）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：外源互通信任边界声明（§2.1：默认可调度≠内容安全；启用后 handler 无沙箱；MCP connected≠最小权限已验证）+ 评测计分/Claim 口径地图 SSOT；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N03 Claim 状态写路径（transition→put_claim + suite/gate；非全量生命周期产品；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N06 统一 Query Gateway（fact+object_set→F.1；非 Wiki/Index；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N06 Wiki/Index 路由加深（wiki→Wiki N21 / index→KB N21 → F.1；非 MaterialsChat 全入口；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N06 materials_chat 路由加深（N21 RAG enforce→F.1；RAG 出口挂 gateway_f1；非全 Agent 出口；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N06 materials trivial/cache_hit→F.1（gateway_f1；trivial 允许无引用命中；非其它应用；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N06 graphrag 路由加深（N21 信封→F.1；retrieve 挂 gateway_f1；非全部其它应用；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N21 MaterialsChat trivial 捷径 abstain（time/math/greeting 走 shortcut 门；假捷径回退 RAG；非 cache_hit 全量；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N21 MaterialsChat cache_hit abstain（语义缓存双出口须 citations；假缓存回退 RAG；非 list API 改写；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N21 list 挂 n21_query 信封（sys_wiki_context/kb·wiki facade；不改 list 主返回类型；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N21 MaterialsChat trivial 捷径 abstain（time/math/greeting → `enforce_materials_chat_shortcut_output`；非 cache_hit 全量；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N09 统一 Gateway 跨租户探针（fact/object_set 纳入 isolation suite；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N13 Operational 校准流水线（查询路径封顶 + suite/gate；非真实 ECE；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N23 企业域 OCS 扫描（DomainRouter+词汇预注册+门槛地板；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N04/N12 reviewer 角色门（publish 配置角色 + suite/gate；非部署 RBAC 真源；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N08 Policy/Approval/Audit deepen（kill switch + require_approval 强制入队；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N11/N14 切写授权（token+actor+reason+对账；作业级≠生产认证；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N07/N22 角色×动作轴（配置矩阵 + check_entity_acl；非部署 RBAC 真源；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N07/N22 ObjectSet 嵌套 filter（$and/$or/$not + 字段算子；非 Wiki/KB 全入口；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N17 记录级语义运行时权威（validate/transition/FactLedger scan；非 RBAC 真源替换；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N18 部署侧 RBAC 真源（禁 reference_policy 作权威；permission+suite/gate；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N19 Fact/Query 统一审计快照 + put_fact/unified/query_facts(_gateway)/MaterialsChat/GraphRAG/Wiki-KB/裸 list/KB Q&A·CRAG/统一 knowledge_retrieve 热路径 best-effort（before/after+runtime_authority；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N20 知识面 L1>L2>L3 约束栈 + Gateway/put_fact/query_facts_gateway/MaterialsChat/GraphRAG/Wiki-KB/裸 list/`query_facts` list 热路径 n20_constraint（高风险无 L1 拒；list 主返回不变；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N21 查询 abstain+citations 防假绿（Fact/object_set + Wiki/KB + Materials RAG + GraphRAG 信封；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N14 Raw↔Fact↔Index 全链路对账（非生产切写；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-21：知识系统 v4.3.1 N08 Lv4 误报门 v2（禁 0 样本假绿 + rollback；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-20：知识系统 v4.3.1 N01 process_from_datasource → Raw ingest opt-in（snapshot_datasource_bytes；默认关；失败硬停；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Fact Revision 最小账本（put_fact 抬号+归档；list/get/diff + 门槛门；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Claim Revision 最小账本（put_claim 抬号+归档；list/get/diff + 门槛门；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Source Revision 最小账本（register_source 抬号+归档；list/get/diff + 门槛门；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Revision Restore（restore_fact/claim/source_at_revision + 门槛门；certified 恒 false；非回滚 UI）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Revision Audit（revision_audit append-only + list/suite/gate；certified 恒 false；非 Package+Action 总线）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 审批式 Restore（request/approve/reject + 门槛门；certified 恒 false；非回滚 UI）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Revision→ActionExecution 桥接（approve/reject 决策幂等落 ActionExecution；certified 恒 false；非全量总线）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Revision Restore HTTP（FDE `/revision-restore/*` → CoreFacade；certified 恒 false；非管理端 UI）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Revision Restore 管理端薄 UI（知识工厂面板→J1 HTTP；certified 恒 false；非全量总线）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Unified Audit View（Package+ActionExecution+revision_audit 只读汇合 + 门槛门；certified 恒 false；非写总线）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-17：知识系统 v4.3.1 N24 Unified Audit 管理端薄 UI（知识工厂面板→J3 HTTP；certified 恒 false；非写总线）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-18：知识系统 v4.3.1 N09 default session SSOT（`PLATFORM_DEFAULT_SESSION` + `default_session()`；kernel/syscall/FDE voice 签名默认清零；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 default tenant 运行时回退（memory/retrieval/pipeline/agents → `default_tenant()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 facade/diagnostics tenant 运行时回退（`core_facade`/`diagnostics` → `default_tenant()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 platform tenant 运行时回退（routes/kb/delivery → `default_tenant()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 apps/ontology tenant 运行时回退（ontology_branch/state_history + org/value/fde/prompt → `default_tenant()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 loop/agent tenant+session 运行时回退（`_facade`/operator/integration → `default_tenant()`/`default_session()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 session 运行时回退加深（facade/gates/checkpoint/routes → `default_session()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 agents/pipeline session 运行时回退（agents/jobs/plugins/pipeline/tool/skill → `default_session()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 integration/memory session 运行时回退（integration/server/memory/approvals/gateway → `default_session()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 collection/namespace 运行时回退（facade/kb/wiki/routes + MemoryManager → `default_collection()`/`default_session()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 domain_id 运行时回退（FDE/extraction/ontology/agents/diagnostics/wiki/CRAG → `default_graph_domain()` classmethod；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 view_name 运行时回退（CrossDomainResolver + K-wave arbit → `default_view_name()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 workspace_id 运行时回退（named_workspace + eval external → `default_workspace_id()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 profile + AIPLAT_DEFAULT_TENANT 运行时回退（ProfileConfig/kanban/cron/inference/diagnostics/judge + tenants manager → `default_profile()`/`default_tenant()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 Query/Form/签名默认参数（workbench/FDE/wiki/server/org/value + MemoryManager → `default_*()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 builder module_id 默认（L2–L5/project_service/schema_migration → `default_module_id()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N09 杂项 label 默认（channel/agent_type/benchmark/output_style → `default_label()`；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：`output_style` **adhd_v2** 硬约束（禁编造 ETA / 高风险旁支升级 / list_cap 仅呈现）+ `enterprise_deployment.md` 选型三问；pre-commit Phase 45 真阻断 arch-pattern。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：Interop S6 薄切片（A-P5 deps / A-P4 `declared_unavailable` / B-P3 gate / B-P5 `composite_profile_id`）；**未宣称** 生产沙箱完备。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N07/N22 ObjectSet `$where`/`$expr` 显式 residual（`$where` unavailable；`$expr` 有界二元比较；freeze 仍 true；certified 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N07/N22 ObjectSet `$where`/`$expr` 产品面第一刀（`evaluate_object_set_where_expr_product`；默认可用有界 `$expr`；`$where` 仍 unavailable；objectset_where_expr_product_surface=true；certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N10 gold LLM judge 显式 residual（`judge_mode=llm` / `llm_judge_object_equiv`；不可用诚实上报；freeze 仍 true；accuracy/certified 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N10 gold LLM judge 产品面第一刀（`llm_judge_object_equiv_product`；默认可用；llm_judge_product_surface=true；accuracy/certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N11/N14 生产切写就绪回执显式 residual（`attest_production_cutover_readiness`；不可用诚实上报；freeze 仍 true；production_cutover_certified/certified 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N11/N14 生产切写就绪产品面第一刀（`attest_production_cutover_readiness_product`；默认可用；prod_attest_product_surface=true；certified/production_cutover_certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N13 样本 ECE 训练显式 residual（`compute_ece_from_samples`；不可用诚实上报；freeze 仍 true；accuracy/certified 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N13 样本 ECE 训练产品面第一刀（`compute_ece_from_samples_product`；默认可用；ece_train_product_surface=true；accuracy/certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 SLO 告警候选显式 residual（`evaluate_slo_alert_candidates`；不可用诚实上报；freeze 仍 true；certified/Full 恒 false；并同步 N01/N02 freeze note landed 文案）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 SLO 告警候选产品面第一刀（`evaluate_slo_alert_candidates_product`；默认可用；slo_alert_product_surface=true；certified/attainment_ok 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N02 多租户批量发布显式 residual（`bulk_transition_object_types`；不可用诚实上报；freeze 仍 true；certified/seed_replacement 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：知识系统 N02 多租户批量发布产品面第一刀（`bulk_transition_object_types_product`；默认可用；bulk_product_surface=true；certified/seed_replacement 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N24 运维台薄壳显式 residual（`build_ops_console_snapshot`；不可用诚实上报；freeze 仍 true；certified/full_ops_console 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N24 运维台有界导出显式 residual（`export_ops_console_snapshot`；不可用诚实上报；freeze 仍 true；certified/full_ops_console/export_complete 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N24 运维台产品面第一刀（`build_ops_console_product_snapshot` + schema JSON + 浏览器导出；默认可用；full_ops_console=true；certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N24 运维台 Schema 表单字段编辑器（`normalize_ops_console_schema_form` / save `form=` + 管理端字段表；schema_form_editor=true；certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：知识系统 N24 运维台产品面第二刀（四面板 `panel_summaries` + 通用 ops bundle `ops_console_general_export=true`；audit_sample≤20；export_complete/certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：知识系统 N02 种子权威产品面第二刀（allowlist `backup`/`restore`；`seed_migrate_rollback=true`；不改写 workspace_seeds；seed_replacement_complete/certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：知识系统 N05 Wiki 重建产品面第一刀（`project_facts_to_wiki_product` + 有界 FTS upsert/`rebuild_wiki_fts_product`；`wiki_rebuild_product_surface`/`wiki_fts_product_sync=true`；`wiki_engine_fts_full`/certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N08 有界 Lv4 auto-close 显式 residual（`evaluate_bounded_lv4_auto_close`；不可用诚实上报；freeze 仍 true；certified/full_action_lv4 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N08 有界 Lv4 auto-close 产品面第一刀（`evaluate_bounded_lv4_auto_close_product`；默认可用；lv4_product_surface=true；仍仅 low；certified/full_action_lv4 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：知识系统 N08 有界 Lv4 auto-close 产品面第二刀（medium 须 approval_attested+kill_switch_clear；lv4_medium_approval_product=true；high 仍拒；full_action_lv4/certified 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：受控演化计算 Phase 0 / G0 底座 slice-1（`core/harness/evo_compute` Genome/Fitness/Sandbox/Candidate.status+HUMAN_GATE + 闭环 KPI 基线落盘；经 CoreFacade；phase0_complete/e2/certified 恒 false；不写生产配置）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：受控演化计算 Phase 0 / G0 slice-2（三试点 genome + 预算硬上限 + 安全边界签字契约 + 夹具离线回放 + G0 出口就绪；缺人工签字则 phase0_complete=false；经 CoreFacade；不写生产配置/不采生产流量）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：受控演化计算 Phase 0 / G0 人工签批证据落盘（预算+安全边界 actor=`zhu-ying`；夹具回放后 exit readiness 可 phase0_complete=true；certified/e2 恒 false；不写生产配置）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：受控演化计算 Phase 1 / G1 slice-1（DE/ES 离线 Orchestrator + holdout 代理确认 + Human Gate/Canary/回滚演练；经 CoreFacade；g1_complete/certified/e2 恒 false；不写生产/不采生产流量）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：受控演化计算 Phase 1 / G1 slice-2（三试点 DE/ES 电池 + 可复现/血缘/holdout 汇总；经 CoreFacade；g1_complete/certified/e2 恒 false；代理适应度；不写生产）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-25：受控演化计算 Phase 2 / G2 slice-1（离散 GA 离线循环 + 评测/FDE 覆盖率诚实探针 + G2 suite/gate；经 CoreFacade；g2_complete/certified/e2 恒 false；缺测 baseline_missing；不写生产）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 Phase 2 / G2 slice-2（库存/报告实测覆盖 + Facade 评测桥接 + slice-2 suite；经 CoreFacade；g2_complete/certified/e2 恒 false；夹具达标≠生产 L4；不写生产）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 Phase 2 / G2 slice-3（冻结回归集自动回归门；feeds_evolution=false；经 CoreFacade；g2_complete/certified/e2 恒 false；夹具≠生产回归认证）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 Phase 3 / G3 slice-1（AIS 检测-only + 预注册误报预算 + G3 suite/gate；经 CoreFacade；auto_remediate/g3_complete/certified/e2 恒 false；不写生产）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 Phase 3 / G3 slice-2（GP 强类型 DSL 沙箱；禁止核心代码；经 CoreFacade；g3_complete/certified/e2 恒 false；不写生产）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 Phase 3 / G3 slice-3（HUMAN_GATE 100% 审计 + 闭环 L4 评估报告/缓释 + 回滚演练；经 CoreFacade；g3_complete/certified/e2 恒 false；夹具≠生产宣称）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算生产加深 D1（活评测/FDE 摘要 + HUMAN_GATE 台账 + 只读 Canary 探针 + baseline→L4；经 CoreFacade；g*_complete/certified/e2 恒 false；无切流/不写生产配置）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算生产加深 D2（版本化 holdout 分区 + compare_holdout 优先 dataset；经 CoreFacade；production_traffic/certified/e2 恒 false；可 surrogate/unavailable）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算生产加深 D3（候选↔SkillRouter Canary 切流/观察/回滚；默认沙箱；`use_global_router` 才 production_write；经 CoreFacade；g*_complete/certified/e2 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算生产加深 D4（活台账 HITL 100% + 已测 L4/缓释签批；`d4_signed≠g3_complete`；经 CoreFacade；certified/e2 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 PSO 离线基线对照（`run_pso_offline` / vs DE/ES；baseline_only；经 CoreFacade；不宣称优于 DE/ES；g1_complete/certified/e2 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-26：受控演化计算 PSO 离线基线对照（`run_pso_offline` / vs DE/ES；baseline_only；经 CoreFacade；不宣称优于 DE/ES；g1_complete/certified/e2 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N02 种子权威覆盖显式 residual（`apply_published_seed_authority`；不改写 workspace_seeds；不可用诚实上报；freeze 仍 true；certified/seed_replacement_complete 恒 false）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-24：知识系统 N02 种子权威产品面第一刀（`list_object_type_seed_catalog` + `apply_published_seed_authority_product`；默认可用；不改写 workspace_seeds；seed_product_surface=true；certified/seed_replacement_complete 恒 false；freeze 仍 true）。不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 W6 Knowledge SDK 最小切片（ObjectType→Client 表面/源码经 Facade；L1 kb:read）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 F1 deepen 生产 SLO 遥测接线（三指标采集/快照/wiring 门经 Facade；attainment/certified 恒假）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen Wiki/KB 统一检索字段 ACL（sys_knowledge_retrieve/KB/CRAG）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen 裸 Wiki + GraphRAG chunks 字段 ACL（sys_wiki_retrieve / GraphRAGRetriever / CRAG L0）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen OKF 导出写盘字段 ACL（OKFExporter + FDE export-okf）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen OWL/RDF 导出 A-Box 字段 ACL（export_to_owl_rdf + wiki-ontology-export）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen suggestions OWL / offline_owl_review 身份透传（export_suggestions_to_owl + review_domain_owl_offline）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen EvolutionRunner suggestions OWL 落盘身份透传（evolve HTTP + wiki_auto_update）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen platform ingest/watch/vault → wiki_auto_update 身份透传（有启动身份则透传；无身份不伪造）；certified 恒 false；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-19：知识系统 v4.3.1 N07/N22 deepen 字段 ACL 管理端薄 UI（FieldAclPanel + list API；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-20：知识系统 v4.3.1 N07/N22 deepen ABox 实例 ACL 管理端薄 UI（AboxAclPanel + FDE graph/acl certified=false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-20：知识系统 v4.3.1 N07/N22 deepen ABox ACL DELETE（remove_* + FDE DELETE + AboxAclPanel 删除；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-20：知识系统 v4.3.1 N07/N22 deepen ABox ACL preview-as-role（preview_abox_acl + POST graph/acl/preview；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-20：知识系统 v4.3.1 N07/N22 deepen ABox ACL H.1 condition 等值匹配（match_abox_condition + ObjectSet/link.traverse attrs；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL H.1 矩阵配置轴（h1_matrix_axes + crud_matrix.h1_matrix_* → AboxAclPanel；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N07/N22 deepen ABox ACL H.1 有界表达式切片 A+B（嵌套 $elemMatch≤2 + 布尔谓词 + 点号路径 + $size/$type；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N07/N22 deepen ABox ACL H.1 有界表达式切片 C（字段级 $not；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N07/N22 H.1 有界条件面冻结（`n07_n22_h1_condition_freeze`；Extended-sufficient；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N08 Action Policy 面冻结（`n08_action_policy_freeze`；Extended-sufficient；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N24 统一审计面冻结（`n24_unified_audit_freeze`；Operational-sufficient；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 SLO 遥测面冻结（`slo_telemetry_freeze`；Operational-sufficient；wiring≠attainment）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N01 Raw/连接器面冻结（`n01_raw_integrity_freeze`；Core-sufficient；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N02 ObjectType 发布面冻结（`n02_object_type_freeze`；Core-sufficient；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 剩余 ADR 例外面批量冻结（`n03_claim_freeze` 等 13 旗；sufficient；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 Phase 2 sufficient-freeze 程序收口（`phase2_sufficient_freeze_complete`；20 旗；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 SLO 达标窗口显式 residual（`evaluate_slo_attainment_window`；`attainment_ok`≠certified；`slo_telemetry_freeze` 仍成立）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 SDK Python 写盘安装显式 residual（`install_sdk_python`；allowlist `aiplat-sdk/aiplat/knowledge`；非多语言/PyPI）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 2（_BOOL_MAX_DEPTH=2；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL $not 否定字段或纯字段 $and/$or（禁 $not→$not / 子树再嵌布尔；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL $not→$not（正规求值再取反；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 3（_BOOL_MAX_DEPTH=3；深度 4 拒配；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 4（_BOOL_MAX_DEPTH=4；拒配 None 不可被 $not 取反；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 5（_BOOL_MAX_DEPTH=5；深度 6 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 6（_BOOL_MAX_DEPTH=6；深度 7 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 7（_BOOL_MAX_DEPTH=7；深度 8 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 8（_BOOL_MAX_DEPTH=8；深度 9 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 9（_BOOL_MAX_DEPTH=9；深度 10 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 10（_BOOL_MAX_DEPTH=10；深度 11 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 11（_BOOL_MAX_DEPTH=11；深度 12 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 12（_BOOL_MAX_DEPTH=12；深度 13 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 13（_BOOL_MAX_DEPTH=13；深度 14 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 14（_BOOL_MAX_DEPTH=14；深度 15 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 15（_BOOL_MAX_DEPTH=15；深度 16 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 16（_BOOL_MAX_DEPTH=16；深度 17 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 17（_BOOL_MAX_DEPTH=17；深度 18 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 18（_BOOL_MAX_DEPTH=18；深度 19 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 19（_BOOL_MAX_DEPTH=19；深度 20 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 20（_BOOL_MAX_DEPTH=20；深度 21 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 21（_BOOL_MAX_DEPTH=21；深度 22 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 22（_BOOL_MAX_DEPTH=22；深度 23 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 23（_BOOL_MAX_DEPTH=23；深度 24 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 24（_BOOL_MAX_DEPTH=24；深度 25 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 25（_BOOL_MAX_DEPTH=25；深度 26 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-22：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 26（_BOOL_MAX_DEPTH=26；深度 27 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 27（_BOOL_MAX_DEPTH=27；深度 28 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $nor（≡¬∨；并入 _BOOL_OPS；拒配传播；布尔深度停刀不再 +1；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
> 2026-11-23：知识系统 v4.3.1 N07/N22 deepen ABox ACL condition $and/$or 深度 28（_BOOL_MAX_DEPTH=28；深度 29 拒配+拒配传播；certified 恒 false）；不改变 run_id/trace_id/request_id 或鉴权透传语义。`clause-sync`
