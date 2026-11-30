---
doc_type: Architecture
doc_id: DOC_CLEANUP_LAYERS_20261130
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: 全仓文档瘦身分层计划；每层可独立合入、可回滚
scope_in: 归档/stub/去复读；不改 canonical 契约正文语义
scope_out: 删 CAPABILITIES、改代码行为、无 stub 硬删入链文
owner: 朱向群
version: 1.0
review_cycle: on-change
---

# 全仓文档瘦身 — 分层计划（低风险）

> 原则：**一层一 PR 心智**；只归档 + 原路径留 stub；不物理合并 canonical；不做无证据删除。

## 层序

| 层 | 范围 | 风险 | 状态 |
|----|------|------|------|
| **L1** | `aiPlat-core/docs` 已标 historical / PLAN / 验收快照 → `_archive/` + stub | 低 | ✅ 2026-11-30 完成 |
| **L2** | 根 `docs/` stub 清点 + 过程审计/过期对照 → `docs/archive/` | 低 | ✅ 2026-11-30 完成 |
| **L3** | 真复读消歧 / 修正过期重定向；C2 同名异职明确保留 | 中 | ✅ 2026-11-30 完成 |
| **L4** | 其他子仓 `*/docs` historical/过程稿归档 | 中 | ✅ 2026-11-30 完成 |
| **L5** | `reports/` 保留期扫描（§8.3）：到期进 `_archive` | 中 | ✅ 2026-11-30 完成 |
| **L6** | 可选：把 `check_doc_sync` 升硬门 / 假路径断言进 CI | 高（流程） | ✅ 2026-11-30 完成 |

## L1 清单（core）

| 原路径 | 处置 |
|--------|------|
| `architecture/system-overview.md` | → `_archive/` + stub |
| `architecture/gateway-multi-channel.md` | → `_archive/` + stub |
| `architecture/aiPlat-optimization-plan.md` | → `_archive/` + stub |
| `design/evaluation/hermes-phase-gate-convergence-plan.md` | → `_archive/` + stub |
| `design/learning_loop/aiPlat-learning-loop-spec.md` | → `_archive/` + stub |
| `design/kernel_orchestrator/ACCEPTANCE_REPORT.md` | → `_archive/` + stub |
| `skills/lifecycle.md` | → `_archive/` + stub（To-Be 进化引擎） |

**本层不归档**：`DOC_FIDELITY_AUDIT_2026-11-30.md`（现行保真度底账）、`contracts/*`、`ARCHITECTURE_STATUS.md`、harness 现行分册。

## L2 结果（2026-11-30）

### Stub 清点（无双正文真问题）

| 结论 | 说明 |
|------|------|
| 根路径 stub | `agent-system.md`、`hermes-agent-…`、ontology 契约、ADR 旧位 — **短 stub，健康** |
| 同名异职（C2 已消歧，**勿合并**） | `private-control-plane` 短入口 vs 长文；两份 `PR_ARCHITECTURE_CHECKLIST`；`enhancement` 根草案 vs core As-Is |
| research 维护区 | `plan-app-factory-*` / `plan-g6` / `plan-tier` / 对标主报告 — **按 research README 保留**（验收/设计依据） |

### 本层归档

| 原路径 | → archive |
|--------|-----------|
| `docs/audit/document-system-2026-11/**` | `docs/archive/document-system-2026-11/` + stub README |
| `docs/audit/latest.md` | `docs/archive/audit-latest-2026-08-18.md` + stub |
| `docs/reference/framework/hermes-comparison.md` | `docs/archive/hermes-comparison-2026-07.md` + stub |

## L3 结果（2026-11-30）

### 明确保留（勿合并）

| 对 | 理由 |
|----|------|
| `enhancement` 根草案 vs core As-Is | C2 同主题异职 |
| 双份 `PR_ARCHITECTURE_CHECKLIST` | CI `test -f` 路径 vs 手册评审清单 |
| `private-control-plane` 短入口 vs 长文 | 架构索引 vs 文章 |
| `verification-protocol` framework vs explanatory | 三框架评估 vs L5 定级协议 |
| core/infra `TESTING_*` | 按层分册 |
| management `harness`/`memory` vs core | E4 运维 UI vs 机制正文 |

### 本层实际改动

| 项 | 处置 |
|----|------|
| 8× 子仓 `DEPLOYMENT`/`DEVELOPMENT` 重定向 | 标题/文案 `manuals/` → `guides/`；权威指向根 `docs/guides/*` |
| core/infra TESTING_GUIDE + CHECKLIST | 加强 L3 按层消歧横幅 |
| management harness/memory | 强化「非 core 机制」+ 权威链 |
| enhancement 双份 | 标注 L3 复核保留 |

## L4 结果（2026-11-30）

### 归档

| 原路径 | → |
|--------|---|
| `aiPlat-management/docs/IMPLEMENTATION_STATUS.md` | `_archive/` + stub |
| `aiPlat-infra/docs/testing/INFRA_DETAILED_TESTING_GUIDE.md` | `_archive/testing/` + stub |

### 保真修正（不归档）

| 文件 | 处置 |
|------|------|
| `aiPlat-platform/docs/index.md` / `api/index.md` | 去掉过时 `response_model=Dict` 宣称 |
| `aiPlat-infra/docs/mcp/index.md` | **保留**诚实占位（MCP 不在 infra） |

### 未批量归档

各仓 by-role / 模块 index 虽信号偏多，多为现行分册 + 旧日期噪音；**不**因日期 alone 整包迁 archive（避免空导航）。后续 L5 再扫 reports。

## L5 结果（2026-11-30）

### 保留期扫描（`python3 scripts/cleanup_reports.py`）

| 指标 | 结果 |
|------|------|
| governed | 192 → 规则扩展后含根目录二进制快照 |
| candidates（§8.3 到期） | **0** |
| undated | 0 |
| 最近到期 | `aiplat-core-gate-audit.md`（74/90 天） |

### 本层归档（规则外缺口：根目录 Word 复审导出）

| 原路径 | → |
|--------|---|
| 根 `reports/aiPlat_*复审*.docx` 等 13 份 | `reports/_archive/` + Index [`WORD_REVIEW_EXPORTS.md`](../../../reports/WORD_REVIEW_EXPORTS.md) |

### 规则同步

| 文件 | 变更 |
|------|------|
| `scripts/cleanup_reports.py` | 根 `.docx`/`.csv`/`.json` 纳入 90 天；二进制用 mtime；活 `audit_findings*.json` 豁免 |
| `docs/DOCUMENT_SYSTEM.md` §8.3 / `reports/README.md` | 与脚本对齐 |

### 未动

`products/**/ops`、`security/evidence`、`docs-governance` 均在保留期内；`architecture/` / `framework/` / `whitepapers/` 不在 §8.3 表内，本层不扩面。

## L6 结果（2026-11-30）

### 决策落地（窄硬门，非把提醒全量升阻断）

| 项 | 处置 |
|----|------|
| `code_doc_map.yaml` | 23 条过期 manuals/whitepaper 路径 → 现行 guides/reference/reports；design_targets 同步 |
| map 完整性 | `scripts/check_code_doc_map.py` **硬失败**（pre-commit Step 2.55 + Docs Verify） |
| 假路径 denylist | `scripts/check_doc_claimed_paths.py`：As-Is（langchain / per-provider adapter）+ **NO_CANONICAL**（`execution/engine.py`、`core/docs/`；「禁止 import」不豁免）+ 六份 CLAUDE.md；`model_registry`「待删除」化石 |
| `check_doc_sync` 提醒 | **保持 WARNING**（与既有设计一致；CAPABILITIES 仍由 `verify_doc_sync.sh --ci` 硬拦） |
| 顺手修文 | `aiPlat-core/docs/by-role/developer/harness.md` 去掉 langchain 假树 |

### 未做（刻意）

全量 backtick 路径存在性扫描（噪声大）；叙事保真度 LLM 审计不进 CI。

## 全波次收口验收（2026-11-30）

| 检查 | 结果 |
|------|------|
| `check_code_doc_map.py --ci` | ✅ targets=36 missing=0 |
| `check_doc_claimed_paths.py --ci` | ✅ hits=0 |
| `cleanup_reports.py` | ✅ candidates=0 |
| `verify_doc_links.py` | ✅ fail-scope broken=0 |
| `verify_canonical.py --strict` | ✅ |
| `verify_document_system.py` | ✅ |
| `test ! -d …/infrastructure/langchain` | ✅ NO_LC_OK |
| fidelity CLEAN grep | ✅ CLEAN |

**层序状态**：L1–L6 全部 ✅。工作树未提交；需合入时再 commit / PR。

## 每层验收

1. 原路径仍存在且为 stub（旧链不断）  
2. `python3 scripts/verify_doc_links.py` 通过  
3. 默认导航（`aiPlat-core/docs/index.md` 等）不再把归档文当 As-Is  
4. L6：`check_code_doc_map.py` + `check_doc_claimed_paths.py` 硬绿  

## 回滚

`git mv` 从 `_archive/` 移回 + 删 stub 即可；L6 回滚则还原 `docs-verify.yml` / pre-commit Step 2.55 与两脚本。
