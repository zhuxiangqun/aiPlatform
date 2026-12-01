---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_VAULT_4_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: D-vault-4——egress forwarder-min（进程内 HTTP 正向代理 + plan 真跳）
scope_in: infra/secrets/egress_forwarder.py；execute_proxied_http_get；夹具 test_egress_forwarder_d_vault4
scope_out: 生产守护进程/HA；HTTPS CONNECT 隧道产品化；不宣称 Q5 达标
owner: 朱向群
version: 1.0
---

# Phase D-vault-4 启动纪要 — egress forwarder-min

> 承接 D-vault-3（classify / plan / Gate）。本切片补 **可跑的最小转发面**。

## 1. 本切片

| 项 | 决议 |
|----|------|
| 形态 | 进程内 `ThreadingHTTPServer` 正向代理（absolute-form HTTP） |
| 金路径 | `plan_proxied_egress` → `execute_proxied_http_get` → upstream；`access_log` 记跳 + Authorization |
| 生产改动 | 新增 infra 模块；无强制常驻进程 |

## 2. 非本切片

- systemd/K8s 守护、多副本、TLS 终止产品化  
- Q5 标「达标」  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
