---
doc_type: Decision
doc_id: ADR-INFRA-SECRETS-PACKAGE-2026-11-30
last_reviewed: 2026-11-30
status: accepted
authority: supporting
purpose: 批准 aiPlat-infra/infra/secrets 作为基板 Secret Handle / vault proxy 顶层包
---

# ADR：infra.secrets 顶层包出生

## 背景

Phase D-vault-1 要求 tool/MCP 只持 `secret_ref`，由 **infra proxy** 取明文。  
`check_layer_birth.py` 禁止未白名单 infra 顶层包。

## 决策

将 **`secrets`** 加入 `scripts/layer_birth_allowlist.yaml` → `infra_packages`。

## 理由（为何不是 apps.yaml）

1. 无产品名/用户角色面 — 凭证供给是基板能力。  
2. CredentialPool ≠ vault；本包专责 handle 解析，不混业务 CredentialPool。  
3. 与 `exec` / `llm` 同层：接口-工厂，无 Agent 语义。

## 后果

- 允许 `aiPlat-infra/infra/secrets/`。  
- core 经 bridge 注册 resolver；生产路径 tool 参数持 ref，不明文回传。  
- D-vault-2/3（Git remote 注入、完整出站 proxy）另立切片。

## 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 架构 Owner | 朱向群 | 2026-11-30 |
