---
doc_type: Index
doc_id: ARCH_PLANS_INDEX
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: architecture/plans 目录导航；标明全体非现状
scope_in: 规划/草案/评审材料索引
scope_out: 跨层契约正文、As-Is 实现状态
owner: 朱向群
version: 1.0
review_cycle: on-change
---

# 架构规划（`plans/`）

> **非现状。** 本目录描述目标边界、落地方案、评审材料与执行草案（DOCUMENT_SYSTEM §十一 `keep`）。  
> **不得**当作当前仓库已实现的架构说明书。

## 读现状请去

1. [`../system-architecture-contract.md`](../system-architecture-contract.md) — 跨层 canonical  
2. [`../core/core-layer1-latest.md`](../core/core-layer1-latest.md) — Layer 1 指针  
3. [`../../../aiPlat-core/docs/ARCHITECTURE_STATUS.md`](../../../aiPlat-core/docs/ARCHITECTURE_STATUS.md) — 实现状态（须证据）  
4. [`../README.md`](../README.md)「产品能力面读序」— Pi / 评测 / 知识 / 进化 / FDE / 外源  
5. [`../../reference/glossary.md`](../../reference/glossary.md) — **全工作区术语 SSOT**

## 本目录里

| 类型 | 示例 |
|------|------|
| 现行交付摘要（仍非契约） | [`pi-thin-runtime.md`](./pi-thin-runtime.md) |
| Harness×infra×Managed Agents 分析与优化 | [`harness-os-infra-managed-agents.md`](./harness-os-infra-managed-agents.md)（draft v1.6） |
| 同上 · A0 独立评审纪要 | [`harness-os-infra-managed-agents-a0-review.md`](./harness-os-infra-managed-agents-a0-review.md)（签字用） |
| 同上 · Phase A 盘点（A2/A3/A4） | [`harness-os-infra-phase-a-inventory.md`](./harness-os-infra-phase-a-inventory.md)（门 1） |
| 同上 · Phase A 决议纪要 | [`harness-os-infra-phase-a-resolution.md`](./harness-os-infra-phase-a-resolution.md)（门 2 · **已批准**） |
| Phase B Session 门面（代码） | `session_events.py` + B6 守卫 + B-Hard `test_session_b_hard.py`（内部符号；非 CAPABILITIES） |
| Phase C Exec kickoff | [`harness-os-infra-phase-c-kickoff.md`](./harness-os-infra-phase-c-kickoff.md) + `infra/exec/` + C5 守卫 |
| Phase C5① OS sandbox via Adapter | [`harness-os-infra-phase-c5-option1-kickoff.md`](./harness-os-infra-phase-c5-option1-kickoff.md) + `wrap_os_sandbox_cmd` |
| Phase D-min 安全基线 kickoff | [`harness-os-infra-phase-d-min-kickoff.md`](./harness-os-infra-phase-d-min-kickoff.md) + `credential_isolation.py` |
| Phase D-vault 估工（另估） | [`harness-os-infra-phase-d-vault-estimate.md`](./harness-os-infra-phase-d-vault-estimate.md) |
| Phase D-vault-1 Secret Handle | [`harness-os-infra-phase-d-vault-1-kickoff.md`](./harness-os-infra-phase-d-vault-1-kickoff.md) + `infra/secrets` + `secret_handle_bridge.py` |
| Phase D-vault-2 Git remote 注入 | [`harness-os-infra-phase-d-vault-2-kickoff.md`](./harness-os-infra-phase-d-vault-2-kickoff.md) + `git_remote.py` + team_harness |
| Phase D-vault-3 出站 proxy | [`harness-os-infra-phase-d-vault-3-kickoff.md`](./harness-os-infra-phase-d-vault-3-kickoff.md) + `egress_proxy.py` |
| Phase E / Q7 kickoff | [`harness-os-infra-phase-e-kickoff.md`](./harness-os-infra-phase-e-kickoff.md) + `spawn_child_session` |
| Phase F1 allowlist 归档 | [`harness-os-infra-phase-f1-allowlist.md`](./harness-os-infra-phase-f1-allowlist.md) + [`harness-f1-allowlist.yaml`](./harness-f1-allowlist.yaml)（季起算 2026-11-30） |
| Phase F2-1 team_* consolidate | [`harness-os-infra-phase-f2-1-kickoff.md`](./harness-os-infra-phase-f2-1-kickoff.md) + `harness/team/` + ADR-HARNESS-TEAM-PACKAGE |
| Phase F2-2 integration.py retire | [`harness-os-infra-phase-f2-2-kickoff.md`](./harness-os-infra-phase-f2-2-kickoff.md)（删根死影；包为准） |
| Phase F2-3 evolution_engine consolidate | [`harness-os-infra-phase-f2-3-kickoff.md`](./harness-os-infra-phase-f2-3-kickoff.md) + `evo_compute/evolution_engine.py` |
| Phase F2-4 media_* consolidate | [`harness-os-infra-phase-f2-4-kickoff.md`](./harness-os-infra-phase-f2-4-kickoff.md) + `multimodal/media_*.py` |
| Phase F2-5 os_sandbox→infra | [`harness-os-infra-phase-f2-5-os-sandbox-kickoff.md`](./harness-os-infra-phase-f2-5-os-sandbox-kickoff.md) + `infra/exec/os_sandbox.py` |
| Phase F2-6 smoke→apps/ops | [`harness-os-infra-phase-f2-6-smoke-kickoff.md`](./harness-os-infra-phase-f2-6-smoke-kickoff.md) + `core/apps/ops/smoke` |
| Phase F2-7 generation→docintel | [`harness-os-infra-phase-f2-7-generation-kickoff.md`](./harness-os-infra-phase-f2-7-generation-kickoff.md) + `document_intelligence/answer_generator` |
| Phase F2-8 deployment→ops | [`harness-os-infra-phase-f2-8-deployment-kickoff.md`](./harness-os-infra-phase-f2-8-deployment-kickoff.md) + `core/apps/ops/deployment` |
| Phase F2-9 canary→ops | [`harness-os-infra-phase-f2-9-canary-kickoff.md`](./harness-os-infra-phase-f2-9-canary-kickoff.md) + `core/apps/ops/canary` |
| Phase F2-10 document→apps | [`harness-os-infra-phase-f2-10-document-kickoff.md`](./harness-os-infra-phase-f2-10-document-kickoff.md) + `core/apps/document` |
| Phase F2-11 multimodal→apps | [`harness-os-infra-phase-f2-11-multimodal-kickoff.md`](./harness-os-infra-phase-f2-11-multimodal-kickoff.md) + `core/apps/multimodal` |
| Phase F2-12 digital_human 残渣 | [`harness-os-infra-phase-f2-12-digital-human-kickoff.md`](./harness-os-infra-phase-f2-12-digital-human-kickoff.md) + `apps/digital_human/XIAOZHU.md` |
| Phase F2-13 agents kpi/strategy | [`harness-os-infra-phase-f2-13-agents-kickoff.md`](./harness-os-infra-phase-f2-13-agents-kickoff.md) + `apps/agents` |
| Phase F2-14 tools keep-observe | [`harness-os-infra-phase-f2-14-tools-kickoff.md`](./harness-os-infra-phase-f2-14-tools-kickoff.md) + `harness/tools/toolsets` |
| Phase F2-15 finance→apps/value | [`harness-os-infra-phase-f2-15-finance-kickoff.md`](./harness-os-infra-phase-f2-15-finance-kickoff.md) + `core/apps/value` |
| Phase F2-16 arena→apps/eval | [`harness-os-infra-phase-f2-16-arena-kickoff.md`](./harness-os-infra-phase-f2-16-arena-kickoff.md) + `core/apps/eval/arena` |
| Phase F2-17 models→workbench | [`harness-os-infra-phase-f2-17-models-kickoff.md`](./harness-os-infra-phase-f2-17-models-kickoff.md) + `core/apps/workbench/spec_lifecycle.py` |
| Phase F2-18 data_source→agents | [`harness-os-infra-phase-f2-18-data-source-kickoff.md`](./harness-os-infra-phase-f2-18-data-source-kickoff.md) + `apps/agents/realtime_context.py` |
| Phase F2-19 actions→agents | [`harness-os-infra-phase-f2-19-actions-kickoff.md`](./harness-os-infra-phase-f2-19-actions-kickoff.md) + `apps/agents/action_bridge.py` |
| Phase F2-20 practice keep-observe | [`harness-os-infra-phase-f2-20-practice-kickoff.md`](./harness-os-infra-phase-f2-20-practice-kickoff.md) + `harness/practice/recorder.py` |
| Phase F2-21 artifacts keep-observe | [`harness-os-infra-phase-f2-21-artifacts-kickoff.md`](./harness-os-infra-phase-f2-21-artifacts-kickoff.md) + `harness/artifacts/registry.py` |
| Phase F2-22 keep-observe wave | [`harness-os-infra-phase-f2-22-keep-observe-wave-kickoff.md`](./harness-os-infra-phase-f2-22-keep-observe-wave-kickoff.md) |
| Phase F2-23 eval_runner→apps/evaluation | [`harness-os-infra-phase-f2-23-eval-runner-kickoff.md`](./harness-os-infra-phase-f2-23-eval-runner-kickoff.md) |
| Phase F3 harness/index | [`harness-os-infra-phase-f3-kickoff.md`](./harness-os-infra-phase-f3-kickoff.md) + `aiPlat-core/docs/harness/index.md` |
| Phase F5-min M5 检查点 | [`harness-os-infra-phase-f5-min-kickoff.md`](./harness-os-infra-phase-f5-min-kickoff.md) + `harness-f1-allowlist.yaml` |
| Phase Q2 kill-hand 夹具 | [`harness-os-infra-phase-q2-kill-hand-kickoff.md`](./harness-os-infra-phase-q2-kill-hand-kickoff.md) + `kill_exec_hand` |
| Phase Q2 kill-remote | [`harness-os-infra-phase-q2-kill-remote-kickoff.md`](./harness-os-infra-phase-q2-kill-remote-kickoff.md) + remote_stub/ssh |
| Phase Q2 ssh-pkill | [`harness-os-infra-phase-q2-ssh-pkill-kickoff.md`](./harness-os-infra-phase-q2-ssh-pkill-kickoff.md) + ssh spawn_hand / remote kill |
| Phase E2-redis 跨机租约 | [`harness-os-infra-phase-e2-redis-lease-kickoff.md`](./harness-os-infra-phase-e2-redis-lease-kickoff.md) + `session_lease` redis backend |
| Phase G 归因 kickoff | [`harness-os-infra-phase-g-kickoff.md`](./harness-os-infra-phase-g-kickoff.md) + `failure_attribution.py` |
| Phase G-panel-min | [`harness-os-infra-phase-g-panel-min-kickoff.md`](./harness-os-infra-phase-g-panel-min-kickoff.md) + `GET /diagnostics/failure-domains` |
| Phase G-panel-ui-min | [`harness-os-infra-phase-g-panel-ui-min-kickoff.md`](./harness-os-infra-phase-g-panel-ui-min-kickoff.md) + `/diagnostics/failure-domains` |
| 五产品 / 评测 / 演化等规划 | `ai-platform-five-products-*`、`eval-*`、`ollaya-*` 等 |
| 文档治理过程 | [`doc-cleanup-layers.md`](./doc-cleanup-layers.md)（L1–L6 已收口） |

过期过程稿见 [`docs/archive/`](../../archive/)。
