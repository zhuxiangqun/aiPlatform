---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_MIN_KICKOFF
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: Phase D-min 启动收口——最小安全基线切片边界与验收
scope_in: D-min-1…6 动作边界、非宣称 D-vault / Q5 达标
scope_out: 不替代契约；不宣称完整 vault
owner: 朱向群
version: 1.0
---

# Phase D-min 启动纪要 — 最小安全基线

> 规划：[`harness-os-infra-managed-agents.md`](../../architecture/plans/harness-os-infra-managed-agents.md) Phase D · D-min。  
> A0-9：D-min-5 = **应用层 proxy 拒绝**。

## 1. 本切片动作

| ID | 动作 | 落点 |
|----|------|------|
| D-min-1 | env 消毒扩面 | `credential_isolation.strip_credential_env` → `StageSandbox` |
| D-min-2 | 禁明文落库 | `execution_store.adapter_mixin`：无 `AIPLAT_SECRET_KEY` 时拒绝写明文（除非 `AIPLAT_ALLOW_ADAPTER_PLAINTEXT=1`） |
| D-min-3 | 禁宽 env 回退 | `SecretsManager.get`：默认不读 `os.getenv`；`AIPLAT_SECRETS_ALLOW_ENV=1` 显式放行 |
| D-min-4 | 不挂载凭据路径 | `SandboxGate` 禁写片段扩面；Docker `-v` 跳过凭据路径 |
| D-min-5 | 出站拦截 | `reject_sensitive_egress` 接入 `SandboxGate._check_network`（默认开；`AIPLAT_SENSITIVE_EGRESS=off` 逃生） |
| D-min-6 | PolicyGate 叠加 | 保持 `sys_tool_call` SandboxGate → PolicyGate；不替代 vault |

## 2. 验收对照

① env 剥离可测　② 文件禁挂载/禁写　③ 无新明文列写入（无 ALLOW）/ secrets 无宽回退　④ 敏感 API 主机拒直连　⑤ Gate 仍叠加。

## 3. 非本切片

- D-vault Secret Handle / 出站 proxy 完整成功路径  
- CredentialPool ≠ vault  
- C5 选项① 生产零直依赖  

## 4. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
