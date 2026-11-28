---
doc_type: Changelog
doc_id: EVO_SYS_V10_CHANGELOG
status: draft
version: 1.0.0-draft
---

# 进化系统标准包 Changelog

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

