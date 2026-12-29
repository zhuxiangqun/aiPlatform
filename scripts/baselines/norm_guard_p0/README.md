# Norm↔Guard P0 报表

由 `python3 scripts/report_norm_guard_p0.py --write-map` 生成。

| 文件 | 含义 |
|------|------|
| `coverage.yaml` | map 全覆盖摘要；`set_diff_rules_minus_map` 应为 0 |
| `gap.yaml` | 规范有、守卫/投影断 |
| `orphan_guard.yaml` | map 内 `legacy_unmapped`（P0 不删，见 baseline） |
| `unmapped_guard.yaml` | rules 有、map 无（应为空） |
| `broken_evidence.yaml` | evidence/script 路径或 schema 字段断 |
| `inject_only.yaml` | 注入语料缺 norm_id / 坏 id / pending（含过期）；由 drift 写入 |

配套：

- [`scripts/norm_index.schema.md`](../../norm_index.schema.md)
- [`scripts/norm_index.yaml`](../../norm_index.yaml)
- [`scripts/arch_guard_norm_map.yaml`](../../arch_guard_norm_map.yaml)
- [`scripts/baselines/arch_guard_legacy_unmapped.txt`](../arch_guard_legacy_unmapped.txt)
- [`scripts/baselines/arch_guard_rule_ids.txt`](../arch_guard_rule_ids.txt)

**MODEL 抽样**：`NORM-MODEL-001` 挂稳定 rule_id；`NORM-MODEL-002` 仅 `agent_checklist`（禁 purpose 分叉新 grep）。
