---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_VAULT_1_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase D-vault-1 启动收口——Secret Handle 最小切片边界与验收
scope_in: secret_ref 面、infra.secrets、SandboxGate 禁明文、SecretsManager wire
scope_out: 不宣称 D-vault-2/3 / Q5 全达标；CredentialPool ≠ vault
owner: 朱向群
version: 1.0
---

# Phase D-vault-1 启动纪要 — Secret Handle 最小面

> 估工：[`harness-os-infra-phase-d-vault-estimate.md`](../../architecture/plans/harness-os-infra-phase-d-vault-estimate.md)。  
> ADR：[`ADR-INFRA-SECRETS-PACKAGE-2026-11-30.md`](../../architecture/decisions/ADR-INFRA-SECRETS-PACKAGE-2026-11-30.md)。

## 1. 本切片动作

| ID | 动作 | 落点 |
|----|------|------|
| D-vault-1a | infra `secrets` 顶层包 | `aiPlat-infra/infra/secrets/` + allowlist |
| D-vault-1b | SecretRef / parse / resolve | `handle.py`；resolver 可插拔 |
| D-vault-1c | core bridge → SecretsManager | `secret_handle_bridge.wire_secret_resolver` → server lifespan |
| D-vault-1d | tool 参数禁明文 | `SandboxGate._check_secret_handle`（`AIPLAT_SECRET_HANDLE=off` 逃生） |

## 2. 验收对照

① `parse_secret_ref` / `resolve_secret_ref` 可测　② bridge 注册后能取明文　③ 明文 `api_key` 被 Gate REJECT　④ `secret_ref:NAME` 放行　⑤ CredentialPool 未改名冒充 vault。

## 3. 非本切片

- D-vault-2 Git remote token 注入  
- D-vault-3 出站 proxy 完整成功路径  
- Q5「达标」宣称（仍为部分）

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
