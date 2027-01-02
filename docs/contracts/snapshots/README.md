---
doc_type: Index
doc_id: CONTRACT_SNAPSHOTS_INDEX
status: active
authority: index
purpose: A2 D4 离线契约快照目录（OpenAPI/路由等）；不写入图谱节点
owner: 朱向群
version: 1.0
last_reviewed: 2027-01-02
---

# 契约层离线快照（A2 D4）

本目录存放**外挂**契约快照：可机读、可 diff，**禁止**塞进 capability/code 图谱节点。

| 文件 | 生成 / 校验 | 说明 |
|------|-------------|------|
| [`api-routes.snapshot.json`](./api-routes.snapshot.json) | `python3 scripts/api_routes_snapshot.py --write` / `--check` | 后端路由 AST 库存；抽取口径= `guard_frontend._extract_backend_routes` |
| [`openapi-routes.snapshot.json`](./openapi-routes.snapshot.json) | `python3 scripts/openapi_routes_snapshot.py --write` / `--check` | OpenAPI 3 **paths 骨架**（无 schema；**不** `app.openapi()`）；由 api-routes 库存投影 |
| [`deploy-units.snapshot.json`](./deploy-units.snapshot.json) | `python3 scripts/deploy_units_snapshot.py --write` / `--check` | docker-compose services + 稳定 path_prefix→service；供 join_map v3 `deploy_unit` |
| [`eval-cases.snapshot.json`](./eval-cases.snapshot.json) | `python3 scripts/eval_cases_snapshot.py --write` / `--check` | workspace_seeds/eval packs + gold 实现路径；供 join_map v4 `eval_case`（**不**读 `~/.aiplat`） |
| [`span-surfaces.snapshot.json`](./span-surfaces.snapshot.json) | `python3 scripts/span_surfaces_snapshot.py --write` / `--check` | TraceGate/OTEL/trace_service 生产面 + path_prefix→surface；供 join_map v5 `span` |

漂移时先确认是否为有意改路由/compose/eval seeds/span 面，再 `--write` 刷新快照。架构守卫 §99v / §99x / §99y / §99z / §99aa 默认 STRICT。
