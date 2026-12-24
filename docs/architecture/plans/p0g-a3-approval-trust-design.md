---
doc_type: Architecture
doc_id: DOC_P0G_A3_APPROVAL_TRUST
last_reviewed: 2026-12-24
status: active
authority: engineering
purpose: G2 签批可信源；Phase 0 工程已收口；运维探活用 probe --markdown；RBAC/hard 仍变更窗
---

# P0-G G2：签批可信源设计评审（Phase 0 硬出口）

> 配套：[`p0g-a3-redline-rules-draft.md`](./p0g-a3-redline-rules-draft.md)（G1 默认 `REQUIRE_APPROVAL`）  
> **本页 = 设计评审出口**；代码落地排 Week 3–8，名义始终 P0，不与 L1 问卷绑死。

## 1. 问题（仓内已证）

| 风险 | 现状（核对口径） | 目标 |
|------|------------------|------|
| 审批人可伪造 | `approved_by` 可取自请求体默认 `"admin"` | 仅认证身份 / 服务端会话 |
| 工具自持闭环 | `_auto_approve` / `_approval_reviewer` 可经 `tool_args` 传入 | 生产默认关；仅显式运维开关 + 审计 |
| 业务红线缺规则 | EXTERNAL 族零规则 / browser click\|submit 曾 LOW | **已接线** G1：browser HIGH + email/slack/notifier HIGH + EXTERNAL 默认 ASK |
| RBAC 偏软 | 默认 `warn` 等需核生产取值 | 见 §2.4 勘察表 + 生产硬拦矩阵 |

## 2. 设计决议（建议拍板）

### 2.1 审批人可信源（唯一）

```
优先级（高→低，缺则拒绝，不得默认 admin）：
1. 网关/HTTP 注入的 authenticated actor（JWT / API key principal）
2. 服务端会话绑定的 operator_id（不可由 body 覆盖）
3. （禁止）request body / tool_args / headers 客户端自报 approved_by
```

实现要点：

- `approve(...)` / PolicyGate 审批回调：**忽略** body 内 `approved_by`，或仅当与会话 actor **全等**时接受  
- 审计字段写入 **resolved_actor**，与请求原文分列  

### 2.2 `_auto_approve` / reviewer 自持

| 环境 | 行为 |
|------|------|
| production / staging | 忽略 tool_args 中 `_auto_approve`；除非 `AIPLAT_APPROVAL_REVIEWER=1` **且** 运维 allowlist 命中，并写审计事件 |
| local / test | 允许，但日志标 `dev_auto_approve` |

禁止：模型在 tool JSON 里带 `_auto_approve: true` 完成生产侧闭环。

### 2.3 与 G1 默认策略衔接

- 未枚举 A3 动作 → `REQUIRE_APPROVAL`（G1）  
- 豁免 → 具名审批人 + 到期复核日；到期收回  
- 金额阈值 → 配置化多币种，禁全球写死单币种  

### 2.4 生产开关勘察（仓内默认 + 生产待填）

> **口径**：本表「仓内默认」来自代码 / `.env.example`（2026-12-23 核对）。  
> 「生产实值」须运维在部署环境填；未探活前不得宣称生产已硬拦。  
> 健康漂移：`audit_policy_fail_mode_config()` → `drift_fail_open_in_prodish` 进值班板  
> （`collect_p0g_switch_posture` → `duty_board.p0g_switches`；Governance 页可见）。  
> 探活：`python3 scripts/p0g_prod_switch_probe.py`（部署机；输出贴回本表「生产实值」列）。

| 开关 | 作用 | 仓内默认（证据） | 生产实值 | 建议 |
|------|------|------------------|----------|------|
| `AIPLAT_RBAC_MODE` | RBAC `warn` / `enforced` | **`warn`**（`core/security/rbac.py` `mode()`；`.env.example`） | _运维填_ | 生产 → `enforced` |
| `AIPLAT_APPROVAL_REVIEWER` | 第二模型自动评审 | **关**（未设 / 非 truthy） | _运维填_ | 生产保持 `0`；开则须有审计 |
| `AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS` | 生产是否信 tool_args 自持 | **关**（G2 `approval_trust`） | _运维填_ | 生产保持 `0` |
| `AIPLAT_APPROVALS_DISABLED` | 软关 ApprovalGate（hard floor 仍在） | **`false`** | _运维填_ | 生产禁止 `1` |
| `AIPLAT_PROFILE` / `AIPLAT_ENV` | 部署档（驱动 fail-mode / G2） | **unset** → 兼容空档 | _运维填_ | 生产显式 `production` |
| `AIPLAT_POLICY_FAIL_MODE` | Policy 降级 open\|ask\|closed | unset → **按 profile**：prod/staging=`closed`，dev=`ask`，其余=`open`（`default_fail_mode_for_profile`） | _运维填_ | 生产勿裸 `open` |
| `AIPLAT_POLICY_FAIL_OPEN_UNTIL` | prod/staging 显式 open 的截止窗 | unset → **不荣誉** open 覆盖（`fail_open_override_honored`） | _运维填_ | 临时 open 必须带未来 ISO 截止 |
| `AIPLAT_POLICY_FAIL_CRITICAL_MODE` | 关键路径 fail 模式覆盖 | unset → 跟 `resolve_policy_fail_mode` | _运维填_ | 生产趋向 `closed` |
| `AIPLAT_HARNESS_CHANGE_HARD` | `harness_change` 非法/≥3 层硬拒 | **关**（默认 warn-only；`harness_change_hard_enabled`） | _运维填_ | 生产建议 `1`（变更窗；值班板 prodish 未开→watch） |

**探活命令（部署机）**：

```bash
# 首选（与值班板同一 collect_p0g_switch_posture）
PYTHONPATH=aiPlat-core python3 scripts/p0g_prod_switch_probe.py
# 可贴回「生产实值」列：加 --markdown（本机实测，不发明）
# 机器可读：加 --json；预发门：加 --strict（severity=block → exit 1）
```

等价手写片段（脚本不可用时）：

```bash
python3 - <<'PY'
import os
from core.harness.infrastructure.gates.policy_gate import (
    audit_policy_fail_mode_config,
    resolve_runtime_profile,
)
from core.security.rbac import mode as rbac_mode
keys = [
    "AIPLAT_PROFILE","AIPLAT_ENV","AIPLAT_RBAC_MODE",
    "AIPLAT_APPROVAL_REVIEWER","AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS",
    "AIPLAT_APPROVALS_DISABLED","AIPLAT_POLICY_FAIL_MODE",
    "AIPLAT_POLICY_FAIL_OPEN_UNTIL","AIPLAT_POLICY_FAIL_CRITICAL_MODE",
    "AIPLAT_HARNESS_CHANGE_HARD",
]
print("profile=", resolve_runtime_profile(), "rbac=", rbac_mode())
for k in keys:
    print(f"{k}={os.getenv(k)!r}")
print(audit_policy_fail_mode_config())
PY
```

## 3. 验收用例（落地时）

1. body 带 `approved_by=admin`、会话无身份 → **拒绝** — ✅ G2  
2. tool_args `_auto_approve=true` 于 production → **忽略** — ✅ G2  
3. EXTERNAL 工具无规则 → **REQUIRE_APPROVAL** 非 ALLOW — ✅ G1 EXTERNAL  
4. browser `click`/`submit` → 非 LOW 直通 — ✅ Phase 1 / G1  

## 4. 非目标

- 不重写整套 PolicyGate  
- 不把工厂 HITL 与工具审批混为一谈（正交，语义对齐即可）  
- 本勘察表**不替代**生产探活回填；豁免台账 YAML/HTTP/管理端已接线  

## 5. Phase 0 出口勾选

- [x] G1 默认策略成文  
- [x] G2 签批可信源设计要点成文（本页）  
- [x] 生产开关勘察表（仓内默认已填；生产实值用 `--markdown` 回填，见 §5.1 O1）  
- [x] 实现 PR：G2 签批可信源 + G1 EXTERNAL/browser  
- [x] **工程侧收口**（值班板 / ops `--strict` / harness_change 姿态 / 豁免台账 UI / probe `--markdown`）— 2026-12-24  

### 5.1 运维变更窗待办（非工程默认可翻）

| # | 项 | 怎么做 |
|---|----|--------|
| O1 | §2.4「生产实值」回填 | 部署机 `PYTHONPATH=aiPlat-core python3 scripts/p0g_prod_switch_probe.py --markdown` → 贴表 |
| O2 | `AIPLAT_RBAC_MODE=enforced` | 变更窗；破坏性；值班板 prodish+warn→watch |
| O3 | `AIPLAT_HARNESS_CHANGE_HARD=1` | 变更窗；值班板 prodish 未开→watch |

## 6. 建议实现顺序（后续 PR）

1. ~~签批可信源硬拦（G2.1）~~ — **已接线**  
2. ~~禁 tool_args 自持（G2.2）~~ — **已接线**  
3. ~~G1 规则目录接线 EXTERNAL + browser~~ — **已接线**（#1161 / #1163）  
4. ~~豁免台账数据结构 + 到期收回~~ — **已接线** `approval_exemption` + PolicyGate `_allow_if_exemption`（YAML 台账）  
5. ~~`drift_fail_open_in_prodish` 值班板联动~~ — **已接线** `collect_p0g_switch_posture` + Governance `p0g_switches`；生产实值用 `--markdown` 回填（§5.1 O1）  
6. 生产 `AIPLAT_RBAC_MODE=enforced` 切换（破坏性，需变更窗）— **§5.1 O2**  
7. ~~豁免台账 HTTP CRUD + 管理端~~ — **已接线** `GET/POST /platform/approvals/exemptions` + `POST …/revoke` + `/core/approvals` 台账面板（可信签批人）  
8. ~~发布习惯门硬拦 block~~ — **已接线** `ops_harness_ready_check.sh` → `p0g_prod_switch_probe.py --strict`（CI contracts-guard）  
9. ~~`AIPLAT_HARNESS_CHANGE_HARD` 值班板姿态~~ — **已接线** prodish 未开→watch；生产开硬拒 **§5.1 O3**  
10. ~~探活 markdown 粘贴~~ — **已接线** `p0g_prod_switch_probe.py --markdown`  


