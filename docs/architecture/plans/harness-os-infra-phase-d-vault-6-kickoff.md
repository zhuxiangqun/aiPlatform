---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_VAULT_6_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: D-vault-6——egress forwarder TLS-min（本机自签名 HTTPS）
scope_in: ensure_self_signed_pair；start_* tls=；execute 经 HTTPS 代理
scope_out: 生产 HA / 企业 CA / mTLS；不宣称 Q5 达标
owner: 朱向群
version: 1.0
---

# Phase D-vault-6 启动纪要 — forwarder TLS-min

## 1. 本切片
本机自签名证书终止 TLS；夹具经 `https://` 代理完成上游 HTTP 真跳。

## 2. 签字
| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
