---
doc_type: Decision
doc_id: ADR-INFRA-EXEC-PACKAGE-2026-11-30
last_reviewed: 2026-11-30
status: accepted
authority: supporting
purpose: 批准 aiPlat-infra/infra/exec 作为基板 Exec Environment 顶层包（非产品应用）
---

# ADR：infra.exec 顶层包出生

## 背景

Phase C 要求 Hands（Exec/Sandbox）沉到 infra：`provision` / `execute` / `teardown`。
`scripts/check_layer_birth.py` 禁止在 `infra/` 新增未白名单顶层包。

## 决策

将 **`exec`** 加入 `scripts/layer_birth_allowlist.yaml` → `infra_packages`。

## 理由（为何不是 apps.yaml）

1. **无产品名 / 用户角色面** — 是基板能力（设备实现），不是 FDE/Builder 等应用模块。  
2. 规划 To-Be：Harness 只认 `execute`，设备生命周期在 infra（Managed Agents Hands）。  
3. 与既有 `llm` / `compute` / `storage` 同层：接口-实现-工厂，无 Agent 语义。

## 后果

- 允许 `aiPlat-infra/infra/exec/` 存在与演进。  
- Harness 经 `exec_adapter` 调用；禁止再往 harness 堆 docker/bwrap 直实现（C5）。  
- 若未来做成面向用户的「远程沙箱产品」，再评估是否另立 `apps.yaml` 模块；本 ADR 不预设。

## 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 架构 Owner | 朱向群 | 2026-11-30 |
