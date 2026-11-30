---
doc_type: Reference
doc_id: CORE_DOC_FIDELITY_AUDIT_20261130
last_reviewed: 2026-11-30
status: active
authority: reference
purpose: aiPlat-core/docs 与代码实现一致性全量审计底账（非能力清单）
scope_in: aiPlat-core/docs/**/*.md 保真度分级与 P0/P1 修复跟踪
scope_out: 根 docs 跨层契约正文、AIPLAT_CAPABILITIES 计数、platform/infra docs
owner: 朱向群
version: 1.0
review_cycle: on-change
---

# aiPlat-core 文档保真度审计（2026-11-30）

> 规则：代码优先。本表覆盖 `aiPlat-core/docs` 全部 Markdown。
> 导航指针：[`docs/architecture/core/core-layer1-latest.md`](../../docs/architecture/core/core-layer1-latest.md)。

## 分级说明

| 级别 | 含义 |
|------|------|
| ALIGNED / ALIGNED* | 与 As-Is 大体一致（* = 依赖本次增量修订或读者须看证据） |
| DRIFT / DRIFT→FIX | 存在过时 As-Is 宣称；→FIX 表示本轮已改文 |
| HISTORICAL | 历史专题/旧叙事，已降权 |
| PLAN | To-Be / 规划，不得当现状 |
| STALE_META | 未发现硬漂移，但缺元数据；本轮补 `last_reviewed` |

## 全量表

| 文档 | 结论 | 备注 |
|------|------|------|
| `ARCHITECTURE_STATUS.md` | ALIGNED* | 索引有效；正文大段停 11-14，本次补增量对账 |
| `adapters/llm.md` | DRIFT→FIX | 已改写为 InfraLLMAdapter + mock/scripted |
| `agents/architecture.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `agents/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `apps/index.md` | DRIFT→FIX | 已扩展 digital_human/fde/eval + apps.yaml 出生规则 |
| `architecture/aiPlat-optimization-plan.md` | HISTORICAL→ARCHIVE | L1 迁 `_archive/` + stub |
| `architecture/gateway-multi-channel.md` | HISTORICAL→ARCHIVE | L1 迁 `_archive/` + stub |
| `architecture/index.md` | DRIFT→FIX | 已重绘 As-Is（去 gRPC；CoreFacade；InfraLLM） |
| `architecture/system-overview.md` | HISTORICAL→ARCHIVE | L1 迁 `_archive/` + stub |
| `audit_checklist.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `by-role/architect/index.md` | ALIGNED* | 11-30 已改 CoreFacade As-Is |
| `by-role/developer/harness.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `by-role/developer/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `by-role/ops/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `by-role/ops/packages-registry.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `by-role/user/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `contracts/01-architecture-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/02-runtime-syscall-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/03-tools-skills-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/04-prompt-context-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/05-governance-release-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/06-acceptance-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/07-skill-types-contract.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `contracts/README.md` | ALIGNED* | canonical；last_reviewed 11-15；增量靠根 contract clause-sync |
| `design/document_intelligence/query-routing.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `design/evaluation/acceptance-checklist-p0-p1.md` | ALIGNED* | auto-eval As-Is 文；验收清单属检查表 |
| `design/evaluation/auto-eval-and-regression.md` | ALIGNED* | auto-eval As-Is 文；验收清单属检查表 |
| `design/evaluation/hermes-phase-gate-convergence-plan.md` | PLAN→ARCHIVE | L1 迁 `_archive/` + stub |
| `design/kernel_orchestrator/00-architecture.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/kernel_orchestrator/01-contracts.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/kernel_orchestrator/02-syscalls-and-gates.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/kernel_orchestrator/03-engines-and-routing.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/kernel_orchestrator/04-security-and-audit.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/kernel_orchestrator/05-migration-and-acceptance.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/kernel_orchestrator/ACCEPTANCE_REPORT.md` | ARCHIVE | L1 验收快照迁 `_archive/` + stub |
| `design/kernel_orchestrator/README.md` | ALIGNED* | 与 harness/kernel/syscalls/gates 对应；细节以代码为准 |
| `design/learning_loop/aiPlat-learning-loop-spec.md` | PLAN→ARCHIVE | L1 迁 `_archive/` + stub |
| `errors/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `framework/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `framework/patterns.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `framework/structure.md` | DRIFT→FIX | 已去掉 openai/anthropic/local_adapter 与 langchain/ 假树 |
| `guides/DEPLOYMENT.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `guides/DEVELOPMENT.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `harness/context.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/coordination.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/execution.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/feedback-gates.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/feedback-loops.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/index.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/infrastructure.md` | DRIFT→FIX | 已改为 Infra*Adapter As-Is（langchain/ 树删除） |
| `harness/interfaces.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/memory.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/observability.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/progressive-disclosure.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `harness/security.md` | ALIGNED* | 分册大体可用；infrastructure 中 langchain/ 目录已不存在需读者注意 |
| `index.md` | ALIGNED* | MCP 诚实化 + A+B：去掉 Hand/GraphQL 产品树；工具面 As-Is=`apps/tools` |
| `jobs.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `knowledge/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `mcp/index.md` | DRIFT→FIX | STDIO client 改为 As-Is；prod 默认拒 stdio |
| `memory/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `orchestration/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `runtime/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `services/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `skills/architecture.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `skills/file-format.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `skills/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `skills/lifecycle.md` | PLAN→ARCHIVE | L1 迁 `_archive/` + stub |
| `skills/skill-packs.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `skills/skill-spec-v2.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `sysgraph-tools-api.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `testing/TESTING_CHECKLIST.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `testing/TESTING_GUIDE.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `tools/enhancement.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |
| `tools/index.md` | STALE_META | 内容未发现硬漂移信号；缺/旧元数据，本次盖章 last_reviewed |

## P0（错误 As-Is，本轮必改）

| # | 问题 | 证据 | 处置 |
|---|------|------|------|
| 1 | `architecture/index.md` 大图写 REST/gRPC、LangChain 工具链为主路径 | `rg gRPC` 仅命中该文档；`harness/infrastructure/langchain/` **不存在**；LLM 生产路径 `InfraLLMAdapter` | 重绘 As-Is 图 |
| 2 | `adapters/llm.md` 列出 openai/anthropic/local_adapter.py | `ls core/adapters/llm` → base/mock/scripted；`infra_llm_adapter.py` | 改写为 Infra + mock/scripted |
| 3 | `apps/index.md` 目录树缺业务 apps | `ls core/apps` 含 digital_human/fde/eval/… | 扩展 As-Is 目录 |
| 4 | `ARCHITECTURE_STATUS` 正文停 11-14 | 其后 digital_human Phase E/F、evo_compute、L7 探针已合入 | 增「11-15→11-30 增量对账」 |
| 5 | `framework/structure.md` 仍列 openai/anthropic/local_adapter + `langchain/` | 与 `ls`/`InfraLLMAdapter` 冲突 | 已改 As-Is 树 |

## P1（误导）

| # | 问题 | 处置 |
|---|------|------|
| 1 | `skills/lifecycle.md` 进化引擎未实现 | 保持 PLAN，补 status=historical + authority |
| 2 | `architecture/system-overview.md` 文件名像总览 | 已 historical；审计表重申 |
| 3 | harness 分册仍写 langchain/ 路径 | `harness/index` + `infrastructure.md` 已提示/改写 |
| 4 | `mcp/index.md` 曾称 STDIO client 为 To-Be | 已改为 As-Is（`StdioHandler` + prod 默认拒绝） |
| 5 | `harness/infrastructure.md` 仍画 `langchain/` 树 | 已改为 Infra*Adapter As-Is |

## P2（元数据）

- 对缺 `last_reviewed` 的文档批量盖章 `2026-11-30` + `status`（active/historical/draft）。**已完成。**
- 不借机重写无关正文。

## 本轮处置状态

| 项 | 状态 |
|----|------|
| P0 #1–#5 | ✅ 已改文 |
| P1 #1–#5 | ✅ 已改文或降权 |
| P2 元数据盖章 | ✅ 74 篇已 stamp |
| A+B 导航/压噪（2026-11-30） | ✅ 根/architecture 读序 + plans/README 非现状；`index.md` Hand/GraphQL 已改 |
| 全量审计底账 | ✅ 本文 |

## 验证

```bash
python3 scripts/verify_doc_links.py
python3 scripts/verify_canonical.py
ls aiPlat-core/core/apps/digital_human/service | head
test ! -d aiPlat-core/core/harness/infrastructure/langchain && echo NO_LC_OK
rg -n 'openai_adapter\.py|infrastructure/langchain/' aiPlat-core/docs --glob '*.md' | grep -v DOC_FIDELITY | grep -v '勿再' | grep -v '已删除' | grep -v '不存在' | grep -v '非 per-provider' || echo CLEAN
# L6 硬门（全仓文档瘦身收口后）
python3 scripts/check_code_doc_map.py --ci
python3 scripts/check_doc_claimed_paths.py --ci
```

> 后续归档/重定向见 [`docs/architecture/plans/doc-cleanup-layers.md`](../../docs/architecture/plans/doc-cleanup-layers.md)（L1–L6 ✅）。

*生成于 2026-11-30；文档数 74 + 本审计文；L1–L6 收口同日。*
