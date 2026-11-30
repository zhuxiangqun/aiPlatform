---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_D_VAULT_ESTIMATE
last_reviewed: 2026-11-30
status: draft
authority: supporting
purpose: D-vault 另估工纪要——不绑 M3；结后 Q5 可标达标
scope_in: 范围、依赖、粗估、非本段
scope_out: 不替代 D-min；不宣称 vault 已落地
owner: 朱向群
version: 1.0
---

# Phase D-vault 估工纪要

> 规划强制：**先结 D-min 再估 D-vault**；CredentialPool ≠ vault。  
> D-min 已落地（`harness-os-infra-phase-d-min-kickoff.md`）；本文件仅估工。

## 1. 范围

| ID | 动作 | 依赖 | 粗估 |
|----|------|------|------|
| D-vault-1 | Secret Handle：tool/MCP 只持 `secret_ref`；infra proxy 取明文 | D-min-2/3；infra 新 proxy 面 | **M**（新建能力面 + Adapter 接线） |
| D-vault-2 | Git/仓库：infra 注入 remote；Agent 不读 token 文件 | D-vault-1；clone 路径 | **S–M** |
| D-vault-3 | 出站 proxy 完整：经 proxy 的 MCP/Git 成功；绕过失败 | D-min-5 应用层 deny；D-vault-1 | **M–L**（与网络策略耦合） |

**合计（粗）**：约 **1 个中型里程碑切片**（不绑 M3 必达「Q5 达标」）。

## 2. 非本段 / 禁混

- 不把 CredentialPool 改名当 vault  
- 不以「只查 env 剥离」宣称 D-vault  
- 不在估工未批前开大规模 vault 实现

## 3. 建议下一步

1. ~~产品/架构批本估工 → 开 `phase-d-vault-kickoff`~~ → **D-vault-1 已开工**（`harness-os-infra-phase-d-vault-1-kickoff.md`）  
2. 并行可做 Phase E（Q7）/ F1 allowlist（不阻塞 vault）— 已推进  
3. ~~D-vault-2~~ → 已开工（`…-d-vault-2-kickoff.md`）  
4. ~~D-vault-3~~ → **已开工**（`harness-os-infra-phase-d-vault-3-kickoff.md`）；完整 forwarder 守护进程另立产品化切片

## 4. 签字（估工知晓）

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-11-30 |
| 架构 Owner | 朱向群 | 2026-11-30 |
