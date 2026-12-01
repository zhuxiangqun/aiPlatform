---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_VAULT_3_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase D-vault-3 启动收口——出站 proxy 成功路径；绕过失败
scope_in: classify/plan_proxied_egress、SandboxGate via_proxy、team_harness 强制 plan
scope_out: 不宣称完整 HTTP 正向代理进程产品化；CredentialPool ≠ vault
owner: 朱向群
version: 1.0
---

# Phase D-vault-3 启动纪要 — 出站 proxy

> 估工：[`harness-os-infra-phase-d-vault-estimate.md`](../../architecture/plans/harness-os-infra-phase-d-vault-estimate.md)。  
> 依赖：D-vault-1 Handle；D-min-5 直连拒绝。

## 1. 本切片动作

| ID | 动作 | 落点 |
|----|------|------|
| D-vault-3a | `classify_egress` / `plan_proxied_egress` | `infra/secrets/egress_proxy.py` |
| D-vault-3b | Gate：`via_proxy` 成功 / 直连敏感仍拒 | `SandboxGate._check_network` |
| D-vault-3c | Git pull：proxy 已配置时强制 plan | `team_harness.pull_team_harness` |
| D-vault-3d | bridge 计划入口 | `secret_handle_bridge.plan_tool_egress` |

## 2. 验收对照

① 敏感主机直连 → REJECT　② `via_proxy` + `AIPLAT_EGRESS_PROXY_URL` → PASS / plan 成功　③ plan 的 Authorization 来自 `secret_ref`（不明文出现在 tool 入参）　④ CredentialPool 未改名。

## 3. 非本切片

- 独立 egress forwarder 守护进程  
- 全量 MCP HTTP transport 改造  
- 仅凭本切片宣称「企业级零信任网络」

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
