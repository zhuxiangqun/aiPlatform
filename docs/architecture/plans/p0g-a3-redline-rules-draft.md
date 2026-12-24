---
doc_type: Architecture
doc_id: DOC_P0G_A3_REDLINE
last_reviewed: 2026-12-24
status: active
authority: engineering
---

# P0-G A3 业务红线规则目录（草案 · Phase 0 硬出口）

> 依据：[[aiPlatform自主度分级与人工审核红线实现核对-2026-12-22]] + 拍板附件。  
> **本文件是设计/勘察出口，不等于代码已全部接线。**

## 1. 默认策略（拍板）

| 规则 | 定稿 |
|------|------|
| 未枚举的 A3 业务动作 | 默认 **`REQUIRE_APPROVAL`** |
| 豁免 | 须 **具名审批人 + 到期复核日 + 理由**；到期未复核 → 收回豁免 |
| 禁止 | 无到期日的永久豁免；以「豁免台账」名义延续 fail-open |
| 金额阈值 | 不以单一 `10000 CNY` 为全球默认；多币种须配置化（对日等） |

## 2. G1 v1 必覆盖（实现优先）

| 工具/动作族 | 风险意图 | v1 默认处置 | 备注 |
|-------------|----------|-------------|------|
| email / slack / notifier | EXTERNAL 外发 | `REQUIRE_APPROVAL` | **已接线**：`approval_gate` HIGH + PolicyGate `external_risk_default_require_approval` |
| browser `click` / `submit` | 高后果交互 | `REQUIRE_APPROVAL`（升格评审） | **已接线**：`approval_gate` 规则升为 HIGH→ASK（不再 LOW 直通） |
| browser 只读导航 | EGRESS 只读 | 可 ALLOW（显式） | 须与 click/submit 分开 |

## 3. A3 业务类（未细规则前仍默认审批）

资金、合同、价格、退款、人事、客户承诺、法务、对外发布、生产部署、主数据写回 → **一律 `REQUIRE_APPROVAL`**，直至写入细规则或具名豁免。

## 4. G2 签批可信源（设计要点 · Phase 0 评审）

- 审批人来自 **认证身份 / 服务端会话**，禁止请求体伪造 `approved_by`  
- 禁止经 `tool_args` 自持 `_auto_approve` / reviewer 闭环批准（生产默认关；运维开关须审计）  
- RBAC / fail-open / harness_change：仓内默认见 [`p0g-a3-approval-trust-design.md`](./p0g-a3-approval-trust-design.md) §2.4；值班板已接 `drift_fail_open_in_prodish` + prodish 未开 `AIPLAT_HARNESS_CHANGE_HARD`→watch；`ops_harness_ready_check.sh` 对 severity=block `--strict` 硬拦；生产实值用 `p0g_prod_switch_probe.py --markdown` 回填；RBAC enforced / harness hard 仍变更窗（§5.1）  


## 5. Phase 0 出口检查清单

- [x] 默认 REQUIRE_APPROVAL 策略成文（本文）  
- [x] G2 设计评审稿（签批可信源）→ [`p0g-a3-approval-trust-design.md`](./p0g-a3-approval-trust-design.md)  
- [x] 生产开关勘察表（仓内默认已填；生产实值用 `p0g_prod_switch_probe.py --markdown` 回填）  
- [x] 代码落地（G1 browser + EXTERNAL 外发；G2 签批可信源）  
- [x] 豁免台账：YAML + PolicyGate + HTTP + 管理端 `/core/approvals`（具名审批人 + 到期日 + 收回；hard floor 不豁免）  
- [x] Phase 0 **工程收口**（值班板 / ops `--strict` / harness_change 姿态 / probe `--markdown`）— 见 trust-design §5；运维变更窗见 §5.1  


## 6. 与 L5

组织叙事「风控焊死起点」**只引用本轨**；L5 文案不假装 A3 已闭合。
