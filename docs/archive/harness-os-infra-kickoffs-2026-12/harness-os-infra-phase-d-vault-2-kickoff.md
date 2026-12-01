---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_VAULT_2_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase D-vault-2 启动收口——Git remote 由 infra 注入；Agent 不读 token 文件
scope_in: inject/redact/prepare_git_remote、team_harness 接线、.git-credentials 禁读
scope_out: 不宣称 D-vault-3 / Q5 达标；不做完整 egress proxy
owner: 朱向群
version: 1.0
---

# Phase D-vault-2 启动纪要 — Git remote 注入

> 估工：[`harness-os-infra-phase-d-vault-estimate.md`](../../architecture/plans/harness-os-infra-phase-d-vault-estimate.md)。  
> 依赖：D-vault-1（`infra.secrets` resolver）。

## 1. 本切片动作

| ID | 动作 | 落点 |
|----|------|------|
| D-vault-2a | `inject` / `redact` / `prepare_git_remote` | `infra/secrets/git_remote.py` |
| D-vault-2b | team harness 只存脱敏 URL + `token_secret_ref` | `configure_team_harness` / `pull_team_harness` |
| D-vault-2c | 禁读 git 凭据文件 | `credential_isolation` + `SandboxGate`（`.git-credentials`） |

## 2. 验收对照

① https remote 经 `token_secret_ref` 注入后可 clone 路径可测　② 配置/meta/`would_pull` 无 userinfo　③ Agent 写/读 `.git-credentials` 被 Gate 拒　④ SSH URL 不强制注入。

## 3. 非本切片

- D-vault-3 出站 proxy 完整成功路径  
- SSH agent / deploy key 产品化  
- Q5「达标」宣称

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
