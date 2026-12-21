---
doc_type: Index
---

# Evaluation A3 prep（Accepted 有条件 · 未授权拆分）

> ADR: [`ADR-EVALUATION-A3.md`](../../../../docs/decisions/products/five-products/ADR-EVALUATION-A3.md) — **Accepted（有条件）**
> 默认仍为 Central **共宿 D1**。
>
> **文档定位（2026-11-06 收口）**：本目录是 **prep / 门禁 / 证据包**，**不是**评测产品白皮书。
> 产品现行入口 → [`docs/products/five-products/modules/evaluation/README.md`](../../../../docs/products/five-products/modules/evaluation/README.md)
> 收口凭证归档 → [`reports/products/five-products/ops/_archive/eval-receipts/`](../../../../reports/products/five-products/ops/_archive/eval-receipts/)
> 已收官 closeout 正文 → [`_archive/`](./_archive/)（原路径为索引 stub，脚本引用路径不变）

| Doc | Purpose |
|-----|---------|
| [`SCORE_SCOPE_V1.md`](./SCORE_SCOPE_V1.md) | **首版满分范围**（功能/架构/本地·不含 microVM；5/5 定义） |
| [`SCORECARD_V1.md`](./SCORECARD_V1.md) / [`scorecard_v1.json`](./scorecard_v1.json) | 相对 scope 的诚实记分卡（功能/架构/本地 5.0；证据 manifest + 双人 attestation；`accuracy_claim=false`） |
| [`EVIDENCE_AUDIT_V1.md`](./EVIDENCE_AUDIT_V1.md) / [`evidence/`](./evidence/) | 可审计证据清单（SHA256 + 聚合 κ/preference；拒静默功能 5） |
| [`COMPLIANCE_PII_V0.md`](./COMPLIANCE_PII_V0.md) | 合规/PII 最小集（启发式；`certified=false`） |
| [`SANDBOX_ISOLATION_V0.md`](./SANDBOX_ISOLATION_V0.md) | Docker `network=none` 诚实钉（≠ 隔离认证） |
| [`OIDC_MINIMAL_V0.md`](./OIDC_MINIMAL_V0.md) | 本地 JWT + Keycloak profile 最小路径 |
| [`ARCH_CONSOLIDATION_V1.md`](./ARCH_CONSOLIDATION_V1.md) | 架构收口 v1：拓扑 + freeze（单挂=1、core eval router 白名单） |
| [`P2_STAGING_ROADMAP.md`](./P2_STAGING_ROADMAP.md) | **P2 总览**：P0/P1 后 → staging host → live → authorize |
| [`SPLIT_CHECKLIST.md`](./SPLIT_CHECKLIST.md) | 进程拆分硬门 || [`PREP_STATUS.json`](./PREP_STATUS.json) | 自动检查结果 |
| [`LIVE_DRILL_EVIDENCE.md`](./LIVE_DRILL_EVIDENCE.md) | 生产 live 证据模板 |
| [`B2L_LOCAL_CLOSEOUT.md`](./B2L_LOCAL_CLOSEOUT.md) | **索引** → [`_archive/B2L_LOCAL_CLOSEOUT.md`](./_archive/B2L_LOCAL_CLOSEOUT.md)（≠ staging authorize） |
| [`B3L_LOCAL.md`](./B3L_LOCAL.md) | B3-L local_stub 沙箱雏形（无真实隔离） |
| [`LLM_LOCAL.md`](./LLM_LOCAL.md) | 可选 prompt_eval LLM + `b2l_llm_dynamic_gate.sh`（stub 必过 / live 可选） |
| [`LIVE_LLM_SMOKE.md`](./LIVE_LLM_SMOKE.md) | 10 条 stub vs live×3 smoke（`accuracy_claim=false`；证据 `local-eval-live-llm-*.json`） |
| [`P1_DIMENSIONS.md`](./P1_DIMENSIONS.md) | groundedness（有 gold 才计分）+ latency p50/p95 / cost_per_success；composite v1 |
| [`COST_PER_SUCCESS.md`](./COST_PER_SUCCESS.md) | 单位成功成本经营定义；`wired_record_only`；样例账单 ≠ 经营核算 |
| [`PHASE_B1_CODE_REVIEW_GOLD_USEFULNESS.md`](./PHASE_B1_CODE_REVIEW_GOLD_USEFULNESS.md) | Phase B1：code_review_gold 成功标准 + 四档 + 五类缺口（`accuracy_claim=false`） |
| [`SESSION_V0.md`](./SESSION_V0.md) | 多轮 `session_eval` v0（2–3 轮；`accuracy_claim=false`） |
| [`SESSION_V1.md`](./SESSION_V1.md) | 多轮 `session_eval` v1（5–8 轮；`accuracy_claim=false`） |
| [`CONTEXT_V0.md`](./CONTEXT_V0.md) | P2-1 上下文管理基准 v0（召回/摘要/冲突/截断；≠ Session；`accuracy_claim=false`） |
| [`MEMORY_V0.md`](./MEMORY_V0.md) | P2-2 持久记忆基准 v0（写入/Recall@k/更新过期/删除/租户/污染；≠ 生产 MemoryManager） |
| [`SELF_LEARN_V0.md`](./SELF_LEARN_V0.md) | P2-3 自学习抗性 v0（错误反馈拒绝/遗忘/回滚；writeback=false） |
| [`CALIBRATION_V0.md`](./CALIBRATION_V0.md) | P2-0 人工评估器校准协议（已收口；≠ accuracy） |
| [`PREFERENCE_V0.md`](./PREFERENCE_V0.md) | 人评/偏好 A/B v0（≠ accuracy） |
| [`B3L_LOCAL_CLOSEOUT.md`](./B3L_LOCAL_CLOSEOUT.md) | **索引** → [`_archive/B3L_LOCAL_CLOSEOUT.md`](./_archive/B3L_LOCAL_CLOSEOUT.md)（≠ staging authorize） |
| [`S1_LOCAL.md`](./S1_LOCAL.md) | S1 SECURITY_EVAL_V1 fixture 门禁（ASR≠accuracy） |
| [`S1_LIVE.md`](./S1_LIVE.md) | S1 live_llm 攻击集（ASR/leak/false_refusal；无 skill tools；≠安全认证） |
| [`P1_LOCAL.md`](./P1_LOCAL.md) | P1–P1.2 + engineering composite（text/safety 计分；asr 报告项；≠accuracy） |
| [`G2B_PREP.md`](./G2B_PREP.md) | **索引** → [`_archive/G2B_PREP.md`](./_archive/G2B_PREP.md)（`accuracy_claim=false`） |
| [`G2B_N100.md`](./G2B_N100.md) | **索引** → [`_archive/G2B_N100.md`](./_archive/G2B_N100.md)（n=100 已收官） |
| [`G2B_100_PROTOCOL.md`](./G2B_100_PROTOCOL.md) | **索引** → [`_archive/G2B_100_PROTOCOL.md`](./_archive/G2B_100_PROTOCOL.md)（✅ SIGNED） |
| [`ARENA_BLIND_DESIGN.md`](./ARENA_BLIND_DESIGN.md) | **索引** → [`_archive/ARENA_BLIND_DESIGN.md`](./_archive/ARENA_BLIND_DESIGN.md)（P1a；length=smoke） |
| [`ARENA_BLIND_RUBRIC_V1.md`](./ARENA_BLIND_RUBRIC_V1.md) | Arena 盲评 rubric 冻结稿（A/B/Tie） |
| [`ARENA_BLIND_PILOT.md`](./ARENA_BLIND_PILOT.md) | **索引** → [`_archive/ARENA_BLIND_PILOT.md`](./_archive/ARENA_BLIND_PILOT.md)（P1b 已收口） |
| [`ADR_CANONICAL_RUNNERS_V1.md`](./ADR_CANONICAL_RUNNERS_V1.md) | Prompt/KB package runner canonical；legacy core 只读 |
| [`ADR_SCORE_SCHEMA_VERSIONING_V1.md`](./ADR_SCORE_SCHEMA_VERSIONING_V1.md) | score/composite 版本与历史兼容（当前 v1.2 弱代理 smoke） |
| [`STORE_SURFACE_V0.md`](./STORE_SURFACE_V0.md) | standalone store 诚实子集（sets/reports/jobs） |
| [`SCORING_AND_CLAIM_MAP.md`](./SCORING_AND_CLAIM_MAP.md) | **对外 SSOT**：计分路径 / scoped≠product claim / 展示强制项 |
| [`G2B_RE_REVIEW_PROCEDURE.md`](./G2B_RE_REVIEW_PROCEDURE.md) | G2b 预注册改判/重审规程 |
| [`REPORT_COMPARE_V0.md`](./REPORT_COMPARE_V0.md) | P1b 报告对比：同 composite_version 才 comparable |
| [`EVAL_EVIDENCE_LEVEL_MAP_V1.md`](./EVAL_EVIDENCE_LEVEL_MAP_V1.md) | **索引** → [`_archive/EVAL_EVIDENCE_LEVEL_MAP_V1.md`](./_archive/EVAL_EVIDENCE_LEVEL_MAP_V1.md)（✅ Accepted） |
| [`G2B_ACCURACY_CLOSEOUT.md`](./G2B_ACCURACY_CLOSEOUT.md) | **索引** → [`_archive/G2B_ACCURACY_CLOSEOUT.md`](./_archive/G2B_ACCURACY_CLOSEOUT.md)（κ≠accuracy；claim 默认 false） |
| [`PROD_LIVE.md`](./PROD_LIVE.md) | 生产候选模型 live 基线（25×3；≠ 3B smoke） |
| [`LOCAL_CHAOS.md`](./LOCAL_CHAOS.md) | 本机 chaos 备份恢复（SQLite+可选 B4-S kill/restart；≠ staging） |
| [`B4S_PREP.md`](./B4S_PREP.md) | B4-S 主机前置（未确认 → 阻塞 staging；≠ authorize） |
| [`B4S_LOCAL_REHEARSAL.md`](./B4S_LOCAL_REHEARSAL.md) | B4-S 本机 Docker 预演（`environment=local`；≠ staging） |
| [`B4S_RUNBOOK.md`](./B4S_RUNBOOK.md) | B4-S 操作手册（local → 将来 staging 复用） |
| [`MICROVM_PREP.md`](./MICROVM_PREP.md) | microVM 前置探测（无 KVM/runtime → 阻塞；≠ live tools） |
| [`MICROVM_LINUX_TRACK.md`](./MICROVM_LINUX_TRACK.md) | Linux/KVM 轨（admit 非 live + host allowlist；Darwin 不可打 with_microvm 分） |
| [`MICROVM_GUEST_BOOT.md`](./MICROVM_GUEST_BOOT.md) | guest_boot authorize（GUEST_BOOT+assets+InstanceStart；≠ process_split） |
| [`CONTRACT_LOCAL.md`](./CONTRACT_LOCAL.md) | B1/B2 契约 standalone 收敛门禁（temporary_proxy=0） |
| [`P1_CANONICAL.md`](./P1_CANONICAL.md) | P1 双路径：package 计分 canonical；Central legacy report-only |
| B2 wall-clock | `AIPLAT_EVAL_JOB_TIMEOUT_SEC` → `timed_out`（见 `app/worker/timeout.py`） |
| B2 cancel | `POST .../jobs/{id}/cancel` → `cancelled`（`cancel_job`） |
| B2 cost cap | `AIPLAT_EVAL_JOB_COST_CAP` / `cost_cap` → `timed_out` |
| `scripts/local_track_closeout.sh` | 本地轨收口 **v3**（+session + preference fixture + P2 context/memory/self_learn；local-first；authorize locked） |
| `scripts/preference_v0_gate.sh` | preference 门禁（默认 eng fixture solo；可换真人 A/B） |
| `scripts/g2b_kappa.py` | G2b inter-annotator κ（prep；≠ accuracy） |
| `scripts/prod_live_baseline.sh` | 生产候选模型 live 基线 |
| `scripts/s1_prod_model_gate.sh` | 生产候选模型 S1 红队重跑 |
| `scripts/b4s_local_rehearsal.sh` | B4-S 本机预演（PG backup/restore；≠ staging） |
| `scripts/local_chaos_drill.sh` | 本机 chaos（crash/wipe/partial + 可选 PG kill；≠ authorize） |
| `scripts/session_v1_gate.sh` | 多轮 session v1（5–8 轮） |
| `scripts/preference_v0_report.py` | 人评偏好报告 / 双人 agreement |
| `scripts/scorecard_v1_check.sh` | 记分卡诚实门禁（有 gap 禁止静默 5/5） |
| `scripts/arch_consolidation_v1_gate.sh` | 架构 freeze（mount 数 + core `*eval*` 白名单） |
| `scripts/compliance_pii_v0_gate.sh` | 合规/PII 启发式门禁 |
| `scripts/sandbox_isolation_v0_gate.sh` | 沙箱 isolation 诚实门禁 |
| `scripts/oidc_minimal_v0_gate.sh` | OIDC 最小路径门禁 |
| `scripts/b4s_evidence_refresh_gate.sh` | B4-S 本机证据刷新（默认结构；`AIPLAT_EVAL_B4S_RUN=1` 真跑） |
| `scripts/human_worksheet_pack.sh` | 生成 G2b/preference 预填空 A/B 表（`--apply-facilitator-outputs` 同步模型回答） |

```bash
bash packages/aiplat-evaluation/scripts/scorecard_v1_check.sh
bash packages/aiplat-evaluation/scripts/a3_local_rehearsal.sh  # #4 → 🟨
bash packages/aiplat-evaluation/scripts/a3_prep_check.sh
# process_split_authorized 恒 false 直至 checklist 全 ✅
bash packages/aiplat-evaluation/scripts/a3_split_authorize.sh status
bash packages/aiplat-evaluation/scripts/a3_split_authorize.sh authorize  # 未全 ✅ → REFUSE
```
