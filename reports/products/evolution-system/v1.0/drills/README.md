---
doc_type: Report
doc_id: EVO_SYS_V10_DRILLS
status: measurement
authority: evidence
created: 2026-11-28
purpose: EV19 回滚演练证据目录（非认证）
---

# EV19 回滚演练证据

本目录由 `run_and_record_rollback_drill` / `POST /digital-human/evolution/drills/run` 写入。

| 文件 | 含义 |
|---|---|
| `LATEST.json` | 最近一次演练指针 |
| `drill_*.json` | 单次演练回执副本 |

约束：

- `production_write` / `e5_claimed` / `certified` 恒 false
- 有记录 ≠ 周期性制度已产品化；SLA（30 天）仅为运营面 advisory
- 覆盖路径：`AIPLAT_EVO_DRILL_EVIDENCE_DIR`
