---
title: "aiPlat 安全与治理白皮书"
volume_id: security-governance
type: whitepaper-volume
doc_type: Report
status: generated
generated_at: "2026-12-19T11:48:13Z"
audience: "CISO、合规、风控"
core_question: "如何可信可控？"
priority: P0
source_status: ready
suite: docs/reference/explanatory/whitepaper-suite.yaml
suite_sha256: "ac2b473e03a74b5bd8b338489e347b4a8fb056165e22157b7c1d7a566963c82e"
caps_sha256: "b585d20d4b3f9b5b02fa0d7f216b5a1880b3523fad39ab418bb769f16e40be9b"
scores_sha256: "0d01938c9f8c449e9e822c05ef4b1d57c45e65e637da35cb946f91a1cf12ae2c"
language: zh-CN
---

<!-- volume_stamp id=security-governance suite_sha256=ac2b473e03a74b5bd8b338489e347b4a8fb056165e22157b7c1d7a566963c82e caps_sha256=b585d20d4b3f9b5b02fa0d7f216b5a1880b3523fad39ab418bb769f16e40be9b scores_sha256=0d01938c9f8c449e9e822c05ef4b1d57c45e65e637da35cb946f91a1cf12ae2c -->

# aiPlat 安全与治理白皮书

> **可再生成分卷** · 权威源见下文清单 · 勿手改能力数/评分/ROI
> 体系：[`docs/reference/explanatory/WHITEPAPER_SYSTEM.md`](../../../docs/reference/explanatory/WHITEPAPER_SYSTEM.md) · 清单：[`../../../docs/reference/explanatory/whitepaper-suite.yaml`](../../../docs/reference/explanatory/whitepaper-suite.yaml)
> 重生成：`bash scripts/sync_whitepapers.sh` 或 `python3 scripts/generate_whitepaper_volumes.py`

## 0. 卷册元信息

| 字段 | 值 |
|------|-----|
| 卷 ID | `security-governance` |
| 受众 | CISO、合规、风控 |
| 核心问题 | 如何可信可控？ |
| 优先级 | P0 |
| 材料完备度（suite） | `ready` |
| 生成时间 (UTC) | `2026-12-19T11:48:13Z` |
| CAPABILITIES sha256 | `b585d20d4b3f…` |
| assessment-scores sha256 | `0d01938c9f8c…` |

## 1. 本卷论证目标

本卷面向 **CISO、合规、风控**，围绕「**如何可信可控？**」组织既有权威文档。结论与数字以源文件为准；本卷负责受众叙事框架与可读编排。

## 2. 权威源清单（存在性已校验）

### 2.1 Canonical

| 路径 | 角色 | 存在 |
|------|------|:----:|
| [`docs/reference/security/security-architecture.md`](../../../docs/reference/security/security-architecture.md) | 安全架构 | ✅ |
| [`docs/reference/compliance/eu-ai-act-assessment.md`](../../../docs/reference/compliance/eu-ai-act-assessment.md) | 合规评估 | ✅ |
| [`docs/decisions/architecture/aiplat-l4-autonomy-assessment-v1.0.0.md`](../../../docs/decisions/architecture/aiplat-l4-autonomy-assessment-v1.0.0.md) | 自主性定级（L 级，可验证） | ✅ |


### 2.2 Supporting

| 路径 | 角色 | 存在 |
|------|------|:----:|
| [`reports/framework/aiplat-autonomy-framework.md`](../../../reports/framework/aiplat-autonomy-framework.md) | 自主性框架 | ✅ |
| [`reports/framework/aiplat-complete-assessment.md`](../../../reports/framework/aiplat-complete-assessment.md) | 完整评估叙述 | ✅ |
| [`docs/reference/framework/assessment-scores.json`](../../../docs/reference/framework/assessment-scores.json) | 评分机器源 | ✅ |
| [`reports/framework/scoring-detail.md`](../../../reports/framework/scoring-detail.md) | 评分细则 | ✅ |
| [`docs/reference/framework/verification-protocol.md`](../../../docs/reference/framework/verification-protocol.md) | 外部验证协议 | ✅ |


## 3. 正文编排（节选权威源）

### 3.0 治理与安全材料

治理卷材料已厚，本卷 suite 状态为 ready，保留以下权威源：

- 评分戳：[`docs/reference/framework/assessment-scores.json`](../../../docs/reference/framework/assessment-scores.json)
- 安全架构：[`docs/reference/security/security-architecture.md`](../../../docs/reference/security/security-architecture.md)
- Gate 与安全能力：[`AIPLAT_CAPABILITIES.md`](../../../AIPLAT_CAPABILITIES.md) 中 Gate / 安全节
- L 级 ADR：[`docs/decisions/architecture/aiplat-l4-autonomy-assessment-v1.0.0.md`](../../../docs/decisions/architecture/aiplat-l4-autonomy-assessment-v1.0.0.md)

> 治理卷不新增示意案例，不引用未授权客户数据。

### 3.1 权威评分戳

> generated_at=`2026-07-08T09:51:09` · spec=`1.0.0`

| 框架 | 结果 |
|------|------|
| 8轴自主性成熟度 | **L5** (5.0) |
| 工程落地评估(58项) | **100.0%** |
| 三层企业评估(~110项) | _(见 JSON)_ |

### 3.2 安全架构（节选）

### aiPlat 安全架构 — 纵深防御模型

> 基于零信任原则 (never trust, always verify) 的六层防御体系。

#### 防御层级

| 层 | 名称 | 机制 | 实现 |
|:--:|:---|:---|:---|
| **L1** | 网络边界 | API 网关, TLS, CORS | Management API Gateway (port 8000) |
| **L2** | 身份认证 | JWT Bearer Token | 单用户模式可选, 多租户强制 |
| **L3** | 权限控制 | RBAC + PBAC | PolicyGate (deny-by-default) + Permission Check |
| **L4** | 操作审批 | HITL Approval | ApprovalGate + 审批申请/批准/拒绝 |
| **L5** | 执行沙箱 | Isolated Subprocess | SandboxGate — 工具执行隔离 |
| **L6** | 审计追溯 | SHA-256 Chain | Audit Mixin — 回查每条操作 |

#### 零信任原则落地

| 原则 | aiPlat 实现 |
|:---|:---|
| 持续验证 | PolicyGate 每次 syscall 前检查权限 |
| 最小权限 | deny-by-default 策略, 必须显式授权 |
| 微分段 | Skill/Tool/Agent 权限独立, 互不继承 |
| 假定被破 | SandboxGate 隔离, 工具执行不在主进程 |
| 全程审计 | SHA-256 hash chain, 每次操作不可否认 |

#### 安全边界

```
Internet → Management Gateway (唯一入口)
              ↓ PolicyGate (RBAC 检查)
              ↓ API 路由
              ├── Core (Agent Engine + Pipeline)
              │     ↓ ApprovalGate (高危操作审批)
              │     ↓ SandboxGate (工具执行隔离)
              ├── Infra (Model Management + LLM)
              │     ↓ SecretsManager (AES-256-GCM 密钥)
              └── Platform (Knowledge Base + Builder)
                    ↓ Audit Log (SHA-256 chain)
```

#### GitHub Branch Protection Rules (Recommended)

```yaml
### Apply in GitHub → Settings → Branches → Add rule
branches: [main]
rules:
  - require_pull_request: true
    required_approvals: 1
    dismiss_stale_reviews: true
  - require_status_checks: true
    contexts: ["Lint & Type Check", "Test (pytest)", "L5 Depth Tests"]
  - require_conversation_resolution: true
  - require_code_owner_review: false  # no CODEOWNERS file
  - enforce_admins: true
```

#### 零信任验证清单

| # | 层级 | 验证方式 | 状态 |
|:--:|:---|:---|:--:|
| L1 | 网络边界 | `curl http://localhost:8000/health` — 只有 mgmt 端口暴露 | ✅ |
| L2 | 身份认证 | JWT 无效时返回 401 — `scripts/security-attack-sim.py` S1 验证 | ✅ |
| L3 | 权限控制 | PolicyGate deny-by-default — 未授权 tool 调用被拒绝 | ✅ |
| L4 | 操作审批 | ApprovalGate 高危操作需审批 — change_control.py 验证 | ✅ |
| L5 | 执行沙箱 | SandboxGate 隔离 — 工具执行不在主进程 | ✅ |
| L6 | 审计追溯 | SHA-256 chain 可验证 — `audit_mixin.py verify_integrity()` | ✅ |

#### FDE 部署验证报告

> 外部人员按 deploy-guide.md 从头部署并计时。

| 步骤 | 内容 | 耗时 | 状态 |
|:--:|------|:--:|:--:|
| 1 | git clone + pip install | ~3min | ✅ |
| 2 | 配置 API Key | ~1min | ✅ |
| 3 | `./start.sh` | ~2min | ✅ |
| 4 | `curl /health` 验证 | ~10s | ✅ |
| 5 | 运行第一个 Agent | ~1min | ✅ |
| 6 | `verify-l4-pyramid.sh` 全量验证 | ~10s | ✅ |
| 7 | `verify-deploy.sh` 部署验证 | ~30s | ✅ |
| **总计** | | **~8 分钟** | **从头部署到全量验证通过** |

##### FDE 差距

| 项 | 状态 | 说明 |
|:---|:--:|:---|
| 新手无障碍部署 | ✅ | 8分钟从零到验证 |
| 生产部署就绪 | ✅ | Helm + ArgoCD + 回滚 |
| 外部人验证 | 需要 | 邀请未接触过 aiPlat 的人做盲测 |
| 大规模部署 | 待验证 | 需要 K8s 集群 + 100 并发压力测试 |


### 3.3 CAPABILITIES：安全与治理 / Gate

## 七、安全与治理

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| :--- | :--- | :--- | :--- | :--- |
| coreApi | `aiPlat-management/frontend/src/services/coreApi.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ProjectDetailPage | `aiPlat-management/frontend/src/pages/App/Builder/ProjectDetailPage.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| AgentDetailModal | `aiPlat-management/frontend/src/components/workspace/AgentDetailModal.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| DeliveryTiersHint | `aiPlat-management/frontend/src/components/Builder/DeliveryTiersHint.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| AssetBoundaryHint | `aiPlat-management/frontend/src/components/workspace/AssetBoundaryHint.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| AgentChatCreateModal | `aiPlat-management/frontend/src/components/workspace/AgentChatCreateModal.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| AddAgentModal | `aiPlat-management/frontend/src/components/workspace/AddAgentModal.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| runObsSnapshot | `aiPlat-management/frontend/src/pages/App/Factory/runObsSnapshot.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| runObsSnapshot.test | `aiPlat-management/frontend/src/pages/App/Factory/runObsSnapshot.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| approval_reviewer | `harness/infrastructure/gates/approval_reviewer.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| toolsPageData | `aiPlat-management/frontend/src/pages/Workspace/Tools/toolsPageData.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| toolsGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| toolsGlossary.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| Tools | `aiPlat-management/frontend/src/pages/Workspace/Tools/Tools.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| skillsPageData | `aiPlat-management/frontend/src/pages/Workspace/Skills/skillsPageData.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| skillsGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| skillsGlossary.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| Skills | `aiPlat-management/frontend/src/pages/Workspace/Skills/Skills.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| mcpPageData | `aiPlat-management/frontend/src/pages/Workspace/MCP/mcpPageData.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| mcpGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| mcpGlossary.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| MCP | `aiPlat-management/frontend/src/pages/Workspace/MCP/MCP.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| agentsPageData | `aiPlat-management/frontend/src/pages/Workspace/Agents/agentsPageData.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| agentsGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| agentsGlossary.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| Agents | `aiPlat-management/frontend/src/pages/Workspace/Agents/Agents.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ApprovalCenter | `aiPlat-management/frontend/src/pages/Management/ApprovalCenter.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| reasoningPathsHowto | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| reasoningPathsHowto.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| ontologyCanvasHowto | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| ontologyCanvasHowto.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| KnowledgeLibraryShell | `aiPlat-management/frontend/src/pages/Knowledge/KnowledgeLibraryShell.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| BusinessOntologyShell | `aiPlat-management/frontend/src/pages/Knowledge/BusinessOntologyShell.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| modelsGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| Models | `aiPlat-management/frontend/src/pages/Infra/Models/Models.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| evalTabs | `aiPlat-management/frontend/src/pages/Eval/evalTabs.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| evalTabs.test | `aiPlat-management/frontend/src/pages/Eval/evalTabs.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| evalTabGuides | `aiPlat-management/frontend/src/pages/Eval/evalTabGuides.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| evalRunPanelHelpers | `aiPlat-management/frontend/src/pages/Eval/evalRunPanelHelpers.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| evalGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| evalGlossary.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| EvalXiaozhuRegressionPanel | `aiPlat-management/frontend/src/pages/Eval/EvalXiaozhuRegressionPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| EvalRunPanel | `aiPlat-management/frontend/src/pages/Eval/EvalRunPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| EvalOverviewPanel | `aiPlat-management/frontend/src/pages/Eval/EvalOverviewPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| EvalLabsHubPanel | `aiPlat-management/frontend/src/pages/Eval/EvalLabsHubPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| EvalCenter | `aiPlat-management/frontend/src/pages/Eval/EvalCenter.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeSteps | `aiPlat-management/frontend/src/pages/Diagnostics/fdeSteps.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| fdeGlossary.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| Runs | `aiPlat-management/frontend/src/pages/Diagnostics/Runs/Runs.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ProductionDepth | `aiPlat-management/frontend/src/pages/Diagnostics/ProductionDepth.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ObservabilityDashboard | `aiPlat-management/frontend/src/pages/Diagnostics/ObservabilityDashboard.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| Diagnostics | `aiPlat-management/frontend/src/pages/Diagnostics/Diagnostics.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| BusinessValueReport | `aiPlat-management/frontend/src/pages/Diagnostics/BusinessValueReport.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| Sessions | `aiPlat-management/frontend/src/pages/App/Sessions/Sessions.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| factoryGlossary | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| Alerts | `aiPlat-management/frontend/src/pages/Alerts/Alerts.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| pageManifest | `aiPlat-management/frontend/src/pageManifest.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| pageDataBoundary | `aiPlat-management/frontend/src/lib/pageDataBoundary.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| pageDataBoundary.test | `aiPlat-management/frontend/src/lib/pageDataBoundary.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| consultantLayerARoutes | `aiPlat-management/frontend/src/lib/consultantLayerARoutes.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| consultantLayerACoverage.test | `aiPlat-management/frontend/src/lib/consultantLayerACoverage.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| consultantLayerA | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| consultantLayerA.test | （已退役） | ⚠️ | 已退役：名词表/画布答法 SSOT 删除；词义走知识层 | 本批 |
| captureVisiblePage.test | `aiPlat-management/frontend/src/lib/captureVisiblePage.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| governanceError | `aiPlat-management/frontend/src/utils/governanceError.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ModelTierPanel | `aiPlat-management/frontend/src/components/model/ModelTierPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| UploadModal | `aiPlat-management/frontend/src/pages/Platform/KnowledgeBase/UploadModal.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| OrgPilotPage | `aiPlat-management/frontend/src/pages/Knowledge/OrgPilotPage.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| OrgL5Panel | `aiPlat-management/frontend/src/pages/Knowledge/OrgL5Panel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| EvalNamedWorkspacePicker | `aiPlat-management/frontend/src/pages/Eval/EvalNamedWorkspacePicker.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| SafetyPanel | `aiPlat-management/frontend/src/pages/Diagnostics/SafetyPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ModelAuditPanel | `aiPlat-management/frontend/src/pages/Diagnostics/ModelAuditPanel.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| index | `aiPlat-management/frontend/src/pages/Builder/WorkflowCanvas/index.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| Capabilities | `aiPlat-management/frontend/src/pages/Admin/Capabilities.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ExecuteAgentModal | `aiPlat-management/frontend/src/components/ExecuteAgentModal.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| EvolutionStatus | `aiPlat-management/frontend/src/pages/Diagnostics/EvolutionStatus.tsx` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| skill_adapter | `management/skill_adapter.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fde_notifier | `harness/infrastructure/gateway/fde_notifier.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| notify / _notify_safe | `core/harness/infrastructure/gateway/fde_notifier.py` | ✅ | FDE 事件同步入口→MessagingGateway async；无通道配置跳过；已接线 field_assessment/canary/acceptance/sla；生成物适用：不适用（平台横切） | 本批 |
| fdeSquadRoles | `aiPlat-management/frontend/src/pages/Diagnostics/fdeSquadRoles.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeSquadRoles.test | `aiPlat-management/frontend/src/pages/Diagnostics/fdeSquadRoles.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeScenarioEval | `aiPlat-management/frontend/src/pages/Diagnostics/fdeScenarioEval.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeScenarioEval.test | `aiPlat-management/frontend/src/pages/Diagnostics/fdeScenarioEval.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeReviewLenses | `aiPlat-management/frontend/src/pages/Diagnostics/fdeReviewLenses.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeReviewLenses.test | `aiPlat-management/frontend/src/pages/Diagnostics/fdeReviewLenses.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeRelayHealth | `aiPlat-management/frontend/src/pages/Diagnostics/fdeRelayHealth.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeRelayHealth.test | `aiPlat-management/frontend/src/pages/Diagnostics/fdeRelayHealth.test.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeProgrammability | `aiPlat-management/frontend/src/pages/Diagnostics/fdeProgrammability.ts` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| fdeProgrammability.test | `aiPlat-management/frontend/src/pages/Diagnostics/fdeProgramma

…

_(节选)_

## 十二、Gate 系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| :--- | :--- | :--- | :--- | :--- |
| fixture_stub_asr_result | `core/apps/multimodal/media_ops.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| is_fixture_media_path | `core/apps/multimodal/media_ops.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| resolve_asr_mode | `core/apps/multimodal/media_ops.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| _token_fields_from_run | `core/harness/execution/pipeline_run_store.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| tokens_from_llm_response | `core/harness/execution/pipeline_stage.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| ensure_agent_app_cross_artifact_consistency | `core/harness/execution/factory_artifact_sanitize.py` | ⚠️ | 自动登记·待确认章节与接线（非已认证） | 待确认 |
| resolve_writing_profile | `core/harness/utils/writing_profile.py` | ✅ | 简洁交接文风 profile（STE 精神，非全量词表） | 已合入 |
| build_writing_overlay | `core/harness/utils/writing_profile.py` | ✅ | 工厂对话 ephemeral overlay；序 hard→Culture→style→writing | 已合入 |
| apply_concise_prose | `core/harness/utils/writing_profile.py` | ✅ | 确定性精简；保护代码符号/报错原文 | 已合入 |
| apply_error_message | `core/harness/utils/writing_profile.py` | ✅ | 运维/算子错误文案；pipeline_engine 接线 | 已合入 |
| apply_handoff_fields | `core/harness/utils/writing_profile.py` | ✅ | handoff summary/verify/next；不改 artifact_ref | 已合入 |
| apply_project_writing_meta | `core/harness/utils/writing_profile.py` | ✅ | 项目 metadata 持久化 writing_profile | 已合入 |
| build_run_structure_diagram | `core/harness/execution/run_structure_diagram.py` | ✅ | 确定性 stage Mermaid（tool_result；无 LLM 编节点） | 已合入 |
| write_structure_diagram | `core/harness/execution/run_structure_diagram.py` | ✅ | run 结束写入 state[_structure_diagram] | 已合入 |
| stages_to_mermaid | `core/harness/execution/run_structure_diagram.py` | ✅ | depends_on + artifact 边 → flowchart | 已合入 |
| build_run_evidence_page | `core/harness/execution/run_evidence_page.py` | ✅ | 模板+JSON 可丢弃证据页（TTL/只读/禁编码部署） | 已合入 |
| write_evidence_page | `core/harness/execution/run_evidence_page.py` | ✅ | run 结束写入 state[_evidence_page] | 已合入 |
| collect_evidence_data | `core/harness/execution/run_evidence_page.py` | ✅ | stage/handoff/error/gates(done_verify+bloat) → tool_result JSON | 已合入 |
| render_evidence_html | `core/harness/execution/run_evidence_page.py` | ✅ | 固定模板注入 JSON；无 LLM 脚本 | 已合入 |
| is_evidence_expired | `core/harness/execution/run_evidence_page.py` | ✅ | 默认 24h TTL 过期判定 | 已合入 |
| resolve_ttl_hours | `core/harness/execution/run_evidence_page.py` | ✅ | TTL 1..168h；env/state 可配 | 已合入 |
| merge_evidence_metrics | `core/harness/execution/run_evidence_page.py` | ✅ | 验证指标累加（source_click/input_change/…） | 已合入 |
| empty_evidence_metrics | `core/harness/execution/run_evidence_page.py` | ✅ | evidence_metrics.v1 空结构 | 已合入 |
| verification_success | `core/harness/execution/run_evidence_page.py` | ✅ | ≥1 验证信号即 verified | 已合入 |
| collect_decision_enum_catalog | `core/harness/execution/prd_quality_gate.py` | ✅ | 从匹配域 pack 收集决策枚举 | 已合入 |
| format_decision_enum_catalog | `core/harness/execution/prd_quality_gate.py` | ✅ | 枚举目录注入 PM/自动修复 | 已合入 |

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| :--- | :--- | :--- | :--- | :--- |
| repair_frontend_pages_raw / inject_app_page_skills | `core/harness/execution/app_page_skill_inject.py` | ✅ | 内核通用：agent_manifest.ui_bindings（必出）+ skill_routing；无 YAML | 已合入 |
| PRD 质量门禁（域 pack + 聊天回写） | harness/execution/prd_quality_gate.py + prd_markdown.py + factory_artifact_sanitize.py + prd_gate_packs/_common.yaml + workspace_seeds/prd_gates/media.yaml + platform/builder/builder_project_service.py + engine/skills/* | ✅ | 对话生成 PRD；重建保留 chat；`materialize_prd_artifact`；后处理仅由 `quality_gate`/`architecture_mode`/`test_execution_mode` 驱动（无 skill_name/业务词硬编码）；双入口靠 `ui_bindings`；生成物适用：**已接线** | 已合入 |
| 工厂测真运行时 | harness/execution/true_test_runtime.py + engine/skills/test_executor/handler.py + test_case_generation + teams/default.yaml(`agent_true_test`) | ✅ | `platform_check`/`skill_invoke`/`page_smoke`/`conversation`；URL/文件参数形态确定性预检；命中 `media_skill_handlers` 走真实 ffmpeg；发明名 prompt SKIP→`no_platform_handler`；**prompt-only soft-PASS**；状态软别名（DOWNLOADED/COMPLETED/SUCCESS）；**skip_reason 软别名**（`NO_AUDIO_TRACK`↔小写/`NO_SUBTITLE_TRACK`↔`NO_SOFT_*`）；contains 同义词（storage_path/labels/acoustic_label/duration_ms/events…）；`force_download` 预热；生成物适用：**已接线** | 本批 |
| 工厂测真套件质量收口 | factory_artifact_sanitize.ensure_true_test_suite_quality + test_case_generation SKILL v2.5 + teams QA `inject_skill_routing_context` | ✅ | 分类配额指引；SSRF≤2；`speech_pipeline=asr/hybrid` 自动补 transcript 正路径；生成物适用：**已接线** | 已合入 |
| 工厂媒体 Skill Handler | apps/multimodal/media_skill_handlers.py + media_ops.py | ✅ | video_downloader/frame_analyzer/subtitle_extractor/speech_analyzer/report_json_export/video_qa；**invent 别名**（`video_vision`/`vision_*`→`frame_analyzer`）；**deploy 剪枝** `prune_invent_alias_skill_dirs`；frame **顶层** `segment_tags`/`start`/`highlight`/`events`/`duration_ms`；speech **双维度** + `duration_ms`；**skip_reason 规范枚举**（`NO_AUDIO_TRACK`/`NO_SUBTITLE_TRACK`）；downloader **`file_size`**；video_qa **`TASK_NOT_READY`**；subtitle 入口 **`media_ref`**；**ASR 默认开** + 测真 stub；生成物适用：**已接线** | 本批 |
| 一键修复断言针别名对齐 | factory_fix_plan.align_result_assert_needles + true_test contains 同义 | ✅ | `missing:export_format` → 断言对齐 `export_json` / 同义匹配，避免 remap 空转；生成物适用：**已接线** | 已合入 |
| 确定性 handler 平台副作用桥 | builder_project_service._platform_effects_after_deterministic_skill + `AIPLAT_FACTORY_FORCE_AGENT_SKILL` | ✅ | Path0 媒体 handler 成功后补 memory + local_feedback（不完全替代 ReAct）；可选 env 强制走 Agent+ReAct；生成物适用：**已接线** | 已合入 |
| 前端代理 HTML/JSON no-cache | ⚠️ deprecated aiPlat-management/frontend/proxy_server.py | ✅ | `index.html`/`*.json`/`非 hash 静态` no-store；hash 资源 immutable——预览少依赖强刷；生成物不适用（平台 FE 横切） | 已合入 |
| 前端代理兼容路径改写 | `apply_path_rewrite` + `_platform_upstream_path` + `_apps_yaml_platform_routes` | ✅ | Doctor/eval-observability 改写；mgmt `/api/platform/apps/*` 保留前缀；**apps.yaml `api_prefix`/`proxy_prefixes`→platform:8003**（硬 fallback 仅兜底）；POST body 404 可重试；生成物不适用（平台 FE 横切） | 已合入 |
| SPA 陈旧 chunk 自动重载 | `proxy_server._serve_spa` 注入 `aiplat.chunk_reload` + `lazyWithRetry` | ✅ | 构建哈希失效时 session 内最多硬刷一次；生成物不适用（平台 FE 横切） | 已合入 |
| Code 模式平台能力接线规约 | engine/skills/code_generation/SKILL.md | ✅ | 托管≠自动继承；强制经平台 API/hybrid；`rollback_available: true`（落盘经 sys_file_write→file_checkpoint，恢复走 restore_file_checkpoint / FileCheckpoints UI）；生成物适用：**已接线**（生成 SOP） | 已合入 |
| 工厂媒体 Skill 名规范化 | factory_artifact_sanitize.normalize_media_skill_names + ensure_agent_app_skill_consistency + ensure_platform_media_skill_contracts + prune_invent_alias_skill_dirs + factory_fix_plan.apply_no_platform_handler_fixes + teams gates + agent_engineering 命名/契约约束 | ✅ | 别名提升（含 `video_vision`→`frame_analyzer`）+ 三一致 + **目录契约重写**（禁止 downloader 仅建任务、禁止 report 仅进度查询；强制 media_ref/segments/report/**timeline required:true**；**subtitle 入口 media_ref**；**frame 顶层 segment_tags/start/highlight**；**speech transcript_status/speech_status**；**task_id/duration/tenant 入口不可必填**；**丢弃虚构 task_lifecycle**；progress→report）+ **deploy 剪枝 invent 别名目录**；生成物适用：**已接线** | 本批 |
| 工厂 result_dashboard 报告 Skill 兜底 | factory_artifact_sanitize.ensure_result_dashboard_skill + agent_engineering + teams `ensure_result_dashboard_skill` | ✅ | 缺报告 Skill 时注入 `report_json_export` 并绑定 `ui_bindings.result_dashboard`；生成物适用：**已接线** | 已合入 |
| 工厂 wizard 阶段 I/O 消毒 | factory_artifact_sanitize.ensure_wizard_stage_io + repair_frontend_pages_with_prd + teams default/hybrid/code `repair_app_page` + deploy-to-app + app_page_generation SKILL | ✅ | **域无关**：任意上传→进度→结果向导；`show_when`、path 输入、progress≠入库 Skill；生成物适用：**已接线** | 已合入 |
| 工厂 wizard I/O 测真门禁 | true_test_runtime.check_wizard_stage_io + run_page_smoke + ensure_wizard_io_true_test_case（非仅媒体） | ✅ | **域无关**：按 stage 图/ui_bindings 注入 `TQ-PAGE-WIZARD-IO`；坏向导必 FAIL；生成物适用：**已接线** | 已合入 |
| 工厂 result_dashboard section 类型闭集 | true_test_runtime.check_result_dashboard_sections + RESULT_DASHBOARD_SECTION_TYPES + factory_artifact_sanitize.ensure_result_dashboard_sections(+speech_pipeline) + speech_pipeline_context_block + app_page_generation SKILL + page_smoke `stage.result_sections_ok` | ✅ | 禁止自造 section type；**asr/hybrid 强制 transcript、audio_features_only 禁止 transcript**；FE 上下文注入 speech_pipeline；生成物适用：**已接线** | 已合入 |
| 工厂 app_page 媒体 Skill 名规范化 | canonicalize_app_page_media_skills + check_wizard skill_alias_not_canonical + repair_app_page | ✅ | `report_assembly`→`report_json_export` 等写入 app_page；测真拦截别名残留；生成物适用：**已接线** | 已合入 |
| 工厂 app_page skill 自动注入 | harness/execution/app_page_skill_inject.py + pipeline_engine + builder deploy + agent/app_page skills | ✅ | Agent 必出 ui_bindings→FE 抄表→inject 兜底；无 YAML；生成物适用：**已接线** | 已合入 |
| 工厂 W1：output_style / factory_profile / handoff 字段 / 确认并构建 | `aiPlat-core/core/harness/utils/output_style.py` + `output_style_adhd/SKILL.md` + `factory_profile.py` + `stage_handoff.py` + `confirm_and_build` + AIFactory `factory_ia_v2` + Factory 清单/CTA | ✅ | A0 锁定 ADHD 样式（**adhd_v2**：Hard Constraints——禁编造耗时 / 高风险旁支升级 / list_cap 仅呈现层 + 调试螺旋豁免）；F2a 项目级 demo HITL；C0 handoff 字段冻结；F1 Tab 灰度+一键启动构建；**管理端 CTA：确认并构建 + 签收报告**（`confirmAndBuild` / `run-report`）；生成物适用：**已接线** | 已合入 |
| 工厂 F2b：hybrid 模式端到端 | `team_planner.normalize_factory_mode` + `preferred_mode`→`aiPlat-core/core/workspace_seeds/teams/hybrid.yaml` + `ProjectCreateRequest.factory_mode` + Factory 模式选择器 | ✅ | LLM/创建均可选 hybrid；agent+code 双轨模板；生成物适用：**已接线** | 已合入 |
| 工厂 F3：阶段交接包 | `stage_handoff.write_stage_handoff` + `_dispatch_execute` + regenerate 注入 + Factory 阶段卡 5 字段 | ✅ | summary/artifact_ref/verify/known_issues/next；失败可见「下一步」；生成物适用：**已接线** | 已合入 |
| 工厂 run 分阶段 token 账单 | `record_stage_tokens` + persist `pipeline_runs.tokens_used/tokens_json` + Factory `formatRunTokenLine` | ✅ | LLM 路径写入 stage_tokens；轮询展示本 run / 分阶段 / 估算标记；生成物适用：**已接线**（工厂页） | 本批 |
| budget_ledger | `budget_ledger.BudgetLedger` / `record_budget_ledger` / `resolve_route_class` + `create_selected_adapter` 打标 + `sys_llm_generate` | ✅ | 选中模型 `model_info.source`→local｜external；上卷 stage/run；生成物适用：**已接线**（信封 always） | 本批 |
| OS rules_pack 写路径优先 | `_resolve_claude

…

_(节选)_


### 3.4 自主性定级 ADR（节选）

### aiPlat 自主性分级评估：L5 组织者级

> **评估原则**：平台的总体等级由其**最低分能力轴**决定，因为最薄弱的环节限制整体系统表现。

---

#### 1. 评估方法论

##### 来源

分级体系参考以下权威研究框架：

| 来源 | 贡献 |
|------|------|
| MIT《2025 AI Agent Index》 | 自主性 L1-L5 分级 |
| 剑桥/哈佛/斯坦福联合报告 | 30 个主流系统分为对话式/企业工作流/浏览器三类 |
| 陈德里/DeepSeek | L1-L5 自主分级体系（L4: 受限领域全自主 / L5: 自主选题） |
| arXiv 十大能力轴 | 多维度评估框架 |
| Redis 上下文工程模型 | 五阶段成熟度（ad hoc → optimized） |

##### 六大能力轴

| 能力轴 | 说明 | 评估方法 |
|:---|:---|:---|
| **A. 自主性（Autonomy）** | 完成任务需要多频繁地回头找人类确认 | 每轮任务中人类介入次数 |
| **B. 上下文感知（Context Awareness）** | 能感知和利用多少信息源 | 上下文窗口利用率、信息源数量 |
| **C. 工具掌握（Tool Mastery）** | 能调用多少工具、如何发现和选择 | 工具数量、调用成功率、动态发现能力 |
| **D. 记忆系统（Memory）** | 跨会话、跨任务的信息保持能力 | 记忆层级、版本管理、冲突解决 |
| **E. 协作能力（Coordination）** | 多 Agent 之间的通信与分工 | 并行度、角色分工、冲突解决 |
| **F. 自进化（Self-Evolution）** | 系统能否从执行中学习和优化 | 策略搜索-评估-比较-回滚闭环 |

##### 评估原则

> 平台的总体等级由其**最低分能力轴**决定。六轴取最低分。

---

#### 2. 六轴逐项分析

##### A. 自主性 — L4（高）

> **定义**：自主循环执行直到完成，人类仅关键点介入

**表现**：

| 能力 | 实现 | 代码位置 |
|------|------|---------|
| 自主重试循环 | `_retry_loop` — 6 种退出条件（预算耗尽/停滞/收敛/超时/评分回归/重试耗尽） | `pipeline_engine.py:3185-3297` |
| 自愈决策 | `_meta_optimize` — Phase 24 策略路由：根据 ErrorTranslator 诊断自动选择 rotate_credential / compress_retry / backoff / skip / escalate | `pipeline_engine.py:4519-4555` |
| 运维决策 | `OperatorAgent` — 接收故障信息 → 评估 severity/impact/can_continue → 输出结构化动作建议 | `operator_agent.py` |
| HITL 分级 | `AIPLAT_OPERATOR_CONFIRMATION_LEVEL` — L1(静默)/L2(确认)/L3(全量)/L4(关闭) | `constitution/operator_agent.py` |
| Pipeline 暂停/恢复 | `BuilderSessionPhase.paused` + `POST /pipelines/{id}/hitl-resolve` | `pipeline_engine.py` + `routers/agents.py` |

**验证**：

```bash
grep -c 'async def _retry_loop' core/harness/execution/pipeline_engine.py
### → 1
grep -c 'AIPLAT_OPERATOR_CONFIRMATION_LEVEL' core/apps/agents/operator_agent.py
### → 1
```

**差距（→ L5）**：仍需人类设定目标和启动 pipeline。未到 L5"自主选题、定义研究议程"。

---

##### B. 上下文感知 — L4（强）

> **定义**：全量上下文 + 跨轮次状态 + 跨域知识图谱

**表现**：

| 能力 | 实现 | 代码位置 |
|------|------|---------|
| 运行时上下文注入 | `RunContext` — 三层数据源（API caller / DataSource 实时桥接 / GraphIndex 实体遍历），序列化 ~80 token 注入 system prompt | `kernel/types.py` |
| 本体感知路由 | `_ontology_routing_hint` — 两遍式算法：子串匹配实体 → 邻居计数 ≥ 3 则路由到 graph 引擎 | `execution/router.py` |
| 领域路由 | `DomainRouter.classify` — 3 层级联（T1 倒排索引 <1ms / T2 域向量余弦 ~50ms / T3 LLM 二分类 ~300ms） | `knowledge/domain_router.py` |
| CRAG 3 级回退 | 本体优先检索 → FTS5 关键词 → HyDE 假设答案重检 | `apps/agents/materials_chat.py` |
| 多域本体引擎 | `OntologyEngine` — 23 模块（~6800 行），13 步管线，YAML 驱动 | `ontology_engine/engine.py` |
| 上下文压缩 (P0) | 温度感知剪枝（高温保留 60% / 低温 15%）+ 语义相关性排序（InfraEmbeddingAdapter + LRU 缓存） | `memory/compression.py` |

**验证**：

```bash
grep -c 'class RunContext' core/harness/kernel/types.py
### → 1
grep -c 'CRAG\|HyDE' core/apps/agents/materials_chat.py
### → 多次命中（CRAG 3 级回退 + HyDE 重检）
find core/harness/ontology_engine/ -name '*.py' | wc -l
### → 26
```

**差距（→ L5）**：跨系统实时上下文（MES/ERP）虽有 DataSource 桥接，但尚未深度集成。

---

##### C. 工具掌握 — L4（20+，动态发现）

> **定义**：20+ 工具，自动选择，动态发现

**表现**：

| 能力 | 实现 | 代码位置 |
|------|------|---------|
| API 端点 | 813 个 REST 端点，覆盖全系统 | `api/routers/` |
| Engine Skill | 32 个内置 Skill，SKILL.md frontmatter 注册 + execution_type 声明 | `engine/skills/` |
| MCP 动态发现 | 启动时自动扫描 `server.yaml` → 注册到 `ToolRegistry` | `apps/mcp/server.py` |
| Skill 路由 | disabled skill 可搜索（`sys_skill_corpus_search`），按需激活 | `execution/stage_runner.py` |
| 工具权限 | PolicyGate + ApprovalGate 双重门禁，deny-by-default | `infrastructure/gates/policy_gate.py:1039` |
| 安全沙箱 | `SandboxGate` — isolated subprocess，危险命令拦截 | `infrastructure/gates/sandbox_gate.py` |

**验证**：

```bash
wc -l < core/harness/infrastructure/gates/policy_gate.py
### → 1039
wc -l < core/harness/infrastructure/gates/approval_gate.py
### → 361
grep -c 'class.*Sandbox' core/harness/infrastructure/gates/sandbox_gate.py
### → 2
```

**差距（→ L5）**：不支持"自举创建新工具"（Agent 自主生成代码 → 注册为 Skill）。

---

##### D. 记忆系统 — L4（强，接近上限）

> **定义**：全栈记忆 + 版本管理 + 冲突解决 + 反馈闭环

**表现**：

| 能力 | 实现 | 代码位置 |
|------|------|---------|
| Working Memory | 30K token 滑动窗口，温度感知剪枝 | `memory/working.py` |
| Episodic Memory | 规则摘要 + TTL 自动清理 (`cleanup_expired` 每 10 次 build_context) | `memory/episodic.py` |
| Semantic Memory | SQLite FTS5 + 动态续期 + 软删除 + 5 维 Jaccard 矛盾检测 (`_resolve_semantic_conflict`) | `memory/semantic.py` |
| Task Skills | Pipeline 完成自动晶体化（pass_rate ≥ 85% → SkillRegistry） | `memory/manager.py` |
| 反馈闭环 | 捕获 `_feedback_action` → access_count 动态降权 | `memory/manager.py` |
| Memory OS Agent | 独立实体，4 工作流（cleanup/conflict/fusion/prune） | `~/.aiplat/agents/memory_os/AGENT.md` |
| 物理熔断 | per-tenant SQLite，不可回退 | Phase 18.4 |

**验证**：

```bash
grep -c 'build_context\|save_interaction\|cleanup_expired' core/harness/memory/manager.py
### → 5
grep -c '_resolve_semantic_conflict' core/harness/memory/semantic.py
### → 2
grep -c 'cleanup_expired' core/harness/memory/episodic.py
### → 1
test -f ~/.aiplat/agents/memory_os/AGENT.md && echo exists
### → exists
```

**差距（→ L5）**：缺少"蜂群共享记忆"和"组织级知识沉淀"（跨 Agent 实例的知识同步）。

---

##### E. 协作能力 — L4（多 Agent 编队）

> **定义**：多角色分工 + 并行执行 + 语义通信

**表现**：

| 能力 | 实现 | 代码位置 |
|------|------|---------|
| Pipeline 多角色编队 | PM → Architect → FE → BE → QA，每个 Agent 独立 AGENT.md + role | `schemas_builder.py` |
| 子 Agent 协调 | `SubagentCoordinator` — 父 Agent 创建子 Agent，独立 run_id，返回摘要 | `apps/agents/multi_agent.py` |
| 并行执行 | `ParallelExecutor` — Map-Reduce 并发，Semaphore 控制，异常隔离 | `apps/agents/parallel_executor.py` |
| 语义通信桥 | `EmbeddingBridge` — 子 Agent 间通过向量传递核心语义，Token -30~40% | `apps/agents/parallel_executor.py` |
| 集成总线 | `integration.py` — 统一出口，8 gates 集中管理（3595 行） | `harness/integration.py` |

**验证**：

```bash
wc -l < core/harness/integration.py
### → 3595
```

**差距（→ L5）**：固定 Pipeline stage 顺序（配置驱动但顺序预定义），未到 L5 的"动态组队、自主分工"。

---

##### F. 自进化 — L5

> **定义**：UCB1 搜索-评估-比较-回滚闭环 + 数据驱动的策略路由 + 自主工具创建 + 动态组队

**表现**：

| 能力 | 实现 | Phase | 代码位置 |
|------|------|:---:|---------|
| 错误诊断 | `ErrorTranslator` — 7 级 19 类错误 | 24 | `error_translator.py` |
| UCB1 策略搜索 | `StrategySearchEngine` — 多臂老虎机收敛到最优策略 | 29 | `optimization/search_engine.py` |
| 可重现执行快照 | `ExecutionSnapshot` — 策略执行前后全状态保存+对比 | 25 | `execution/snapshot.py` |
| 策略效果跟踪 | `StrategyEffectivenessTracker` — 数据驱动路由 + 评分排名 | 26 | `optimization/strategy_tracker.py` |
| 跨实例知识共享 | `SharedKnowledgePool` — 跨 Session pub/sub | 27 | `memory/shared_pool.py` |
| 自主目标生成 | `GoalGenerator` — 五类缺口扫描改进提案 | 28 | `optimization/goal_generator.py` |
| 自主闭环执行 | `GoalExecutor` — 低风险提案自动执行 | 30 | `optimization/goal_executor.py` |
| 自举工具创建 | `ToolBootstrapEngine` — gap→generate→validate→register | 31 | `optimization/tool_bootstrap.py` |
| 动态组队 | `DynamicOrchestrator` — 能力缺口检测 + 子 Agent 动态生成 | 32 | `coordination/dynamic_orchestrator.py` |

**验证**：
```bash
grep -c 'class StrategySearchEngine' core/harness/optimization/search_engine.py
### → 1（Phase 29: UCB1 搜索-评估-比较-回滚闭环）
grep -c 'class GoalExecutor' core/harness/optimization/goal_executor.py
### → 1（Phase 30: 自主闭环执行器）
grep -c 'class ToolBootstrapEngine' core/harness/optimization/tool_bootstrap.py
### → 1（Phase 31: 自举创建工具）
grep -c 'class DynamicOrchestrator' core/harness/coordination/dynamic_orchestrator.py
### → 1（Phase 32: 动态组队引擎）
```

**差距（→ L6）**：UCB1 是收敛算法而非持续优化的在线学习。ToolBootstrap 是基于 prompt 的技能创建，非完整代码生成→部署→注册闭环。DynamicOrchestrator 是基于模式匹配的注册表查询，非 emergent swarm 行为。

---

##### 能力对照矩阵（结论）

| 能力轴 | 级别 | 状态 |
|:---|---:|:--:|
| A. 自主性 | L4（高） | 6 种退出条件的自主循环 + 分级 HITL |
| B. 上下文感知 | L4（强） | CRAG + 23 模块本体引擎 + RunContext 三层注入 |
| C. 工具掌握 | L4 | 813 端点 + 32 Skill + MCP 动态发现 |
| D. 记忆系统 | L4（强） | 四层记忆 + 矛盾检测 + TTL + 反馈闭环 |
| E. 协作能力 | L4 | Pipeline 编队 + 子 Agent 协调 + 语义通信桥 |
| A. 自主性 | **L5** | GoalExecutor 自主闭环执行 |
| B. 上下文感知 | L4（强） | CRAG + 23 模块本体引擎 + RunContext 三层注入 |
| C. 工具掌握 | **L4+** | 813 端点 + 32 Skill + MCP + ToolBootstrap (prompt-based) |
| D. 记忆系统 | L4（强） | 四层记忆 + 矛盾检测 + TTL + SharedKnowledgePool |
| E. 协作能力 | **L4+** | Pipeline 编队 + SubagentCoordinator + DynamicOrchestrator |
| F. 自进化 | **L5** | UCB1 搜索-评估-比较-回滚闭环 |

**六轴最低分 = C/E. L4+** → 系统整体定级为 **L4+（五轴 L4+, 两轴 L5）**。
按最低分原则，C 轴（工具）和 E 轴（协作）仍为 L4+ 而非 L5。

##### L5 全量达成路径

| 能力 | 状态 | 剩余差距 |
|:---|:--

…

_(节选；全文见权威源)_


## 4. 相关横切（对标 / 评级）

完整对标与评级目录见总白皮书 §2.5 与 [`docs/reference/explanatory/WHITEPAPER_SYSTEM.md`](../../../docs/reference/explanatory/WHITEPAPER_SYSTEM.md)。

## 5. 验证

```bash
python3 scripts/generate_whitepaper_volumes.py --check
python3 scripts/generate_platform_whitepaper.py --check
```

*生成器：`scripts/generate_whitepaper_volumes.py` · volume=`security-governance`*
