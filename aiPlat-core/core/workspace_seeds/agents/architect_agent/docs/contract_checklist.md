# 架构师生成完成前契约勾检

首稿即齐，勿等 HITL。细则由 `architecture_design` 技能与平台 `UPSTREAM_COVERAGE` 共同执法。

## 上游需求覆盖

- 读齐 `prd`/`prd_data` 全部 `FR-xxx`/`US-xxx`；正文与 BOM **原文照抄编号**，禁止重编号或漏覆盖。
- 每条至少一处可核对落点；技能侧含 `requirement_coverage`。

## 勾检清单

1. 上游 PRD 全部 `FR-xxx`/`US-xxx` 原文编号已覆盖，可 grep（平台会确定性核对并同阶段打回）
2. `capability_bom[]` 为唯一能力清单；create 名可被工程师同名落盘（禁止开不可落地的近义 invent）
3. 默认至多 1 个 agent create；多 Agent 须有豁免/team 契约，且 skill 填 `owner`
4. 终态聚合 skill 仅一个；`ui_bindings.progress_poller`（及结果面板）同名指向该 skill
5. `bind` 名为平台投影实名；不确定则 `create`，勿假 bind
