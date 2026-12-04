---
doc_type: Report
doc_id: EVO_SYS_V10_CHANGELOG
status: draft
version: 1.0.0-draft
---
# 进化系统标准包 Changelog

## 1.0.0+freeze1 (2026-12-04) — 程序切片停刀（等 P4 Gate）

### Frozen

- 已合入停点：EV20 **P-prog-1…3** + EV04 **P4-min** + **P4-bridge-min**（`dd80f926a` 一带）  
- **`production_eval_bridged` 保持 false**；禁止自行翻旗冒充生产评测已桥接  
- **不**宣称 P4 Gate / certified / E5；解冻须非作者 Gate 签字物  
- 并行：harness-os Q 残差冻结见 `ARCHITECTURE_STATUS.md`「残差冻结（2026-12-04）」  

## 1.0.0+prog4 (2026-12-04) — EV04 P4-bridge-min 评测桥草稿

### Added

- `probe_fitness_eval_bridge`：fitness↔`compare_holdout` / `resolve_claim_eligible` 只读草稿  
- EvolutionStatus 展示 `eval_bridge.status`；**`production_eval_bridged` 仍恒 false**  
- **不**宣称 P4 Gate / 生产评测已桥接  

## 1.0.0+prog3 (2026-12-04) — EV04 P4-min 硬约束运营面

### Added

- `fitness_ops_summary` 进 evolution status（契约 + 夹具自检）  
- `production_eval_bridged` 恒 false；不宣称 P4 Gate 通过  

## 1.0.0+prog2 (2026-12-04) — EV20 P-prog-3 表达人批桥

### Added

- `behavior_lesson` 提案 kind：promote_draft → HUMAN_GATE  
- `propose_behavior_lesson_expression` + EvolutionStatus「送表达人批」  
- 批准仅 `expression_hg_status=APPLIED` 台账确认；**不**改写 SKILL.md  

## 1.0.0+prog1 (2026-12-04) — EV20 程序切片 P-prog-1/2

### Added

- P-prog-1：`behavior_lessons` 进 evolution status + EvolutionStatus「行为资产」Tab  
- P-prog-2：`behavior_validate.py` + D.exec 样例 + `POST .../behavior-validate`  
- 不改 SKILL.md；不宣称 certified / E5  

## 1.0.0+doc4 (2026-12-04) — ADR 1.1 Accepted

### Approved

- Security：**朱鸿林 approved**；Data Governance：**朱莹 approved**  
- ADR 1.1 **Accepted**；**生效日期 2026-12-18**  
- 附录 N 增 **EV20**；附录 L.5 行为资产话术；实施计划 §12 **P-doc-3 完成**  

### Not changed

- 程序 P-prog-*：**未授权**；须另开任务  
- 生效前（至 2026-12-17）符合性审计仍可按 v1.0  

## 1.0.0+doc3 (2026-12-04) — ADR 1.1 DG 已批

### Sign-off

- Data Governance：**朱莹 approved**（ADR 1.1）  
- Security：当时仍 pending（已由 +doc4 关闭）  

## 1.0.0+doc2 (2026-12-04) — OD11–OD13 拍板 · ADR 1.1 Proposed

### Decided

- OD11–OD13 **关闭**（建议默认全盘采纳）  
- ADR Proposed：`ADR-EVO-SYS-v1.1-behavior-asset-2026-12-04.md`（EV20 / 话术 / 禁自动改 SKILL.md）  
- 模板：`reports/products/evolution-system/v1.0/behavior-validate-template.md`  
- 实施计划 §5 增 EV20 映射行；§12 P-doc-2 完成  

### Not yet

- ADR 1.1 **未 Accepted**；v1.0 MUST **未改写**；非作者 Security 待签  
- 程序优化仍须另开任务  

## 1.0.0+doc (2026-12-04) — 行为资产闭环文档轨（未改 MUST）

### Added（非规范正文）

- 测量：`reports/products/evolution-system/v1.0/behavior-asset-loop-gap.md`  
- 实施计划 §12：文档 Phase P-doc-1… + backlog B0–B4（**不授权改码**）  
- 开放决策 OD11–OD13（是否纳入附录 N / 沉淀话术 / 禁止自动改 SKILL.md）  

### Not changed

- ADR Accepted 正文与附录 MUST：**未修订**；若 OD 关闭后需改规范 → 另开 ADR 1.1  

## 1.0.0 (2026-11-28) — ADR Accepted · 生效 2026-12-12

### Approved

- ADR Accepted；Architecture（作者）/ Security·Data Governance（非作者）/ Product（作者）  
- 实施计划 §1.1：**EvolutionStatus → 人批 + 实验运营面** 写入另批程序范围  
- 标准批准 ≠ core_ready ≠ certified；程序改造另开任务  

## 1.0.0-draft (2026-11-28)

### Added

- 标准包：白皮书、规范性附录、schemas、ADR Proposed、实施方案  
- 全系统进化域 `D.*`（叙述 + `domains/catalog.yaml`）；七目标降为 Health 切片  
- 进化管理（元治理）：白皮书 §11、附录 L、`evolution-management.md`、EV16–EV19  
- 测量与模板：差距证据、生命体边界、宿主模板/stub、状态映射、入口盘点、交叉表、FAQ、评审清单  
- 示例：Genome / Candidate / Domain / Experiment  
- `DOC_COMPLETE.md`：文档可评审完成声明  

### Changed（批准前最小修复 · 同日）

- Schema：根 `schema_kind` + `$ref`；`honesty_locks` 五字段全 required；`domain_id` 枚举；`genes` 支持结构化；`SAFETY_REJECTED`/`HUMAN_REJECTED`/`EXPIRED`/`SUPERSEDED`；`approval_record.author`/`evidence_pack_refs`  
- `validate_schemas_v1.0.py`：jsonschema 校验示例 + 拒绝 `D.exce`  
- 附录 G.0：任何生产表达 MUST HUMAN_GATE；统一 EV05/EV07/EV12/EV13/EV18/EV19 级别  
- 附录 C.3–C.4：迁移表 + 批准时效；N.2 负向用例；checklist 测量对齐 N.1  
- 实施计划：EV15–19 映射、RACI 名册、Phase Gate 验收物；澄清「另批才改码」

### Changed（评审复核修补 · 同日）

- `honesty_locks` 允许根级 `schema_kind`（修 additionalProperties 冲突）  
- N.2 拆 Core（HG/PL/E5）与 Extended（PW/AIS/UM）；`core_ready` 仅绑 N.2.1  
- 白皮书：八类痛点；§15 路线图 holdout 归 Core  
- schemas/README 声明 `jsonschema` 依赖；评审清单去重 E3；「本轮文档未改程序」措辞澄清

### Honesty

- 草案 ≠ 批准 ≠ certified  
- 文档完成 ≠ 程序符合  
- 非 E5  
- 本修复后仍维持「草案可评审」，**不**进入 ADR Accepted  

