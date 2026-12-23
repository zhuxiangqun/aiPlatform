---
doc_type: Architecture
doc_id: DOC_P0G_A3_APPROVAL_TRUST
last_reviewed: 2026-12-23
status: active
authority: engineering
---

# P0-G G2：签批可信源设计评审（Phase 0 硬出口）

> 配套：[`p0g-a3-redline-rules-draft.md`](./p0g-a3-redline-rules-draft.md)（G1 默认 `REQUIRE_APPROVAL`）  
> **本页 = 设计评审出口**；代码落地排 Week 3–8，名义始终 P0，不与 L1 问卷绑死。

## 1. 问题（仓内已证）

| 风险 | 现状（核对口径） | 目标 |
|------|------------------|------|
| 审批人可伪造 | `approved_by` 可取自请求体默认 `"admin"` | 仅认证身份 / 服务端会话 |
| 工具自持闭环 | `_auto_approve` / `_approval_reviewer` 可经 `tool_args` 传入 | 生产默认关；仅显式运维开关 + 审计 |
| 业务红线缺规则 | EXTERNAL 族零规则 / browser click\|submit 曾 LOW | 见 G1：未枚举默认 `REQUIRE_APPROVAL` |
| RBAC 偏软 | 默认 `warn` 等需核生产取值 | 勘察表 + 生产硬拦矩阵 |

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

### 2.4 生产开关勘察（落地前必填）

| 开关 | 作用 | 生产实值（待填） | 建议 |
|------|------|------------------|------|
| `AIPLAT_RBAC_MODE` | RBAC warn/block | _TBD_ | 生产趋向 block |
| `AIPLAT_APPROVAL_REVIEWER` | 自动评审器 | _TBD_ | 生产默认 0 |
| fail-open 相关 | PolicyGate 开放窗口 | 见 `fail_open_override_honored` | 漂移进值班板 |

## 3. 验收用例（落地时）

1. body 带 `approved_by=admin`、会话无身份 → **拒绝**  
2. tool_args `_auto_approve=true` 于 production → **忽略/拒绝**，审计有记录  
3. EXTERNAL 工具无规则 → **REQUIRE_APPROVAL** 非 ALLOW  
4. browser `click`/`submit` → 非 LOW 直通  

## 4. 非目标

- 不重写整套 PolicyGate  
- 不把工厂 HITL 与工具审批混为一谈（正交，语义对齐即可）  
- 不在本评审稿改码（改码属后续 PR）  

## 5. Phase 0 出口勾选

- [x] G1 默认策略成文  
- [x] G2 签批可信源设计要点成文（本页）  
- [ ] 生产开关实值勘察表填完  
- [x] 实现 PR：`approval_trust` + PolicyGate + `/platform/approvals` 签批人硬拦（G2.1/G2.2 最小切片）  

## 6. 建议实现顺序（后续 PR）

1. ~~签批可信源硬拦（G2.1）~~ — **已接线** `require_trusted_approver_or_reject`  
2. ~~禁 tool_args 自持（G2.2）~~ — **已接线** `resolve_tool_approve_flags`（`AIPLAT_APPROVAL_REVIEWER_ALLOW_TOOL_ARGS`）  
3. G1 规则目录接线 EXTERNAL（browser 高后果已在 Phase 1）  
4. 豁免台账数据结构 + 到期收回  
5. 生产开关实值勘察表（§2.4）填完后值班板联动  
