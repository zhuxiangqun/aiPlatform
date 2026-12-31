# norm_index schema（P0）

`scripts/norm_index.yaml` 是规范条款 ↔ 可执行投影的**唯一挂接点**。  
**只存引用与投影元数据，禁止复制规范正文**（防第三真相源）。裁决仍以 `source` 指向的 CLAUDE.md / docs 为准。

## 冲突与裁决（执行）

权威正文：`docs/architecture/system-architecture-contract.md` §0。摘要：

1. 架构边界 / 跨层契约：以 `docs/` 为准；执行细则：子仓 `CLAUDE.md` > 根 `CLAUDE.md`
2. 代码现状**只用于发现文档漂移**，**不构成新违规豁免**；须先 `clause-sync`
3. 审计「能力有无」以代码搜索为准（防文档推断缺失）
4. `norm_index` **不裁决**正文冲突，只引用已裁决条款
5. `enforce=guard` 占比 KPI **仅**统计 `class=hard_invariant`；禁止为冲指标把 process/intent 改弱 guard

## 顶层结构

```yaml
version: 1
norms:
  - id: NORM-AREA-001
    ...
```

## 字段

| 字段 | 必填 | 说明 |
|------|:----:|------|
| `id` | 是 | 稳定 `NORM-AREA-NNN` |
| `title` | 是 | 短标题，非裁决全文 |
| `source` | 是 | 指向 CLAUDE.md / docs 的锚点路径列表 |
| `class` | 是 | `hard_invariant` \| `process` \| `intent` |
| `enforce` | 是 | `guard` \| `agent_checklist` \| `evidence` \| `none` |
| `guards` | 条件 | `enforce=guard` 必填；`arch_guard:<rule_id>` 或 `script:<path>` |
| `evidence` | 条件 | `enforce=evidence` 必填；`script:<path>` 或 `cmd:` |
| `agent_checks` | 条件 | `enforce=agent_checklist` 必填；短 bullet |
| `touch_globs` | 否 | 改动面路由 |
| `owner` | 条件 | `enforce=none` 必填；注入 `pending` 亦必填 |
| `review_cycle` 或 `review_by` | 条件 | `enforce=none` 必填 |
| `notes` | 否 | 一句备注，禁止粘贴规范段落 |

## enforce 取值

| enforce | 含义 | 额外必填 |
|---------|------|----------|
| `guard` | 有机械可拦投影 | `guards` |
| `agent_checklist` | 改动面短清单（执行前置软/完成门） | `agent_checks` |
| `evidence` | 文档证据/路径校验类 | `evidence` |
| `none` | 不可机械、暂不投影 | `owner` + `review_cycle`/`review_by` |

## 守卫定位

- 主键：`arch_guard:<rule_id>`（来自 `arch_guard_rules.yaml` 的稳定 `- id:`）
- **禁止**用 `§40.x` 作主键；`section` 仅注释
- 旁路全覆盖：`scripts/arch_guard_norm_map.yaml` 必须包含全部 `rule_id`，值为 `norm_id` 或 `legacy_unmapped`

## 注入 pending（P3）

[`architecture/boundary_rules.yaml`](../architecture/boundary_rules.yaml) 为 **LLM 注入语料**，不是 CI SSOT。  
每个 `owns` / `forbidden_in` / `global_rules` 节点须挂：

| 字段 | 说明 |
|------|------|
| `norm_id` | 已有 `NORM-*`，或 `pending` |
| `owner` | `norm_id=pending` 时**必填** |
| `expires_on` | `YYYY-MM-DD`；`pending` 时**必填**；过期 → drift WARNING |

禁止无主 pending；禁止注入冒充 CI（守卫仍以 `arch_guard_rules.yaml` 为准）。  
报表：`scripts/baselines/norm_guard_p0/inject_only.yaml`（由 `check_norm_guard_drift.py` 写入）。
