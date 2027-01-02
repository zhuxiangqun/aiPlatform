---
doc_type: Index
doc_id: CAPABILITIES_MASTER_INDEX
status: active
authority: index
purpose: A2 D3/CAP-5 能力主数据（机读 YAML + join_map 覆盖率）；不写入图谱节点
owner: 朱向群
version: 1.0
last_reviewed: 2027-01-02
---

# 能力主数据（A2 D3 / CAP-5）

本目录存放**外挂**能力主数据：可机读、可 diff，**禁止**塞进 capability/code 图谱节点。

| 文件 | 生成 / 校验 | 说明 |
|------|-------------|------|
| [`capabilities.yaml`](./capabilities.yaml) | `python3 scripts/capabilities_master.py --write` / `--check` | 自 `AIPLAT_CAPABILITIES.md`(+回执) 导出；位置列尽量规范为 `file::line` |
| [`join_map.coverage.json`](./join_map.coverage.json) | 同上 `--write` | ID 轴覆盖率；**v2** 回填行邻近 `route`（源=`api-routes.snapshot.json`）+ 离线 `cap_graph_node`（仓库内 agent/skill/tool/workflow；**不**调 `build_capability_graph`）；`deploy_unit` / `span` 仍后续 |

本切片仍以 md 为作者面（auto_sync）；YAML 为机读主数据与口径对账。漂移时先改 CAPS / 路由快照，再 `--write`。架构守卫 §99w 默认 STRICT。
