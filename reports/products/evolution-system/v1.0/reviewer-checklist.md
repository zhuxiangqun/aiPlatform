---
doc_type: Checklist
doc_id: EVO_SYS_V10_REVIEWER
status: draft
purpose: 标准包评审人检查清单（批准 ADR 前）
last_reviewed: 2026-11-28
---

# 进化系统 v1.0 草案 — 评审检查清单

> 供 Architecture / Security / Product。勾选不产生 `certified`。

## A. 概念

- [ ] 生命体 / 系统进化域 / Genome / Health / 器官 五者区分清楚  
- [ ] 明确「数字人七目标 = Health 切片，不是域全集」  
- [ ] 明确业务 ontology domain ≠ `D.*`  
- [ ] 非 E5；`e5_claimed` 默认 false  

## B. 域表

- [ ] `system-evolution-domains.md` + `domains/catalog.yaml` 域集合可接受  
- [ ] `D.constitution` sealed、`D.security` 策略 sealed 可接受  
- [ ] open/gated/sealed 策略可接受  
- [ ] 增减域的版本规则可接受（附录 K）  

## C. 协处理器与三端口

- [ ] Genome / Evaluate / Apply 足以表达「辅助任意宿主」  
- [ ] 拒绝「无适配黑盒进化」  
- [ ] 状态机附录 C 与 `status-mapping.md` 无矛盾  

## D. 安全

- [ ] Security 评审人非作者  
- [ ] 生产写 / Canary / 人批分离可接受（G.0：一切生产表达须 HG）  
- [ ] 租户与 PolicyGate 条款可接受  

## E. 诚实与证据

- [ ] 附录 N：`core_ready`=EV01–EV07+N.2.1；N.2.2 不阻塞 core_ready  
- [ ] 测量目录存在且标明非认证  
- [ ] 实施计划写明「文档先于程序 / 另批才改码」可接受  

## E2. 进化管理

- [ ] 白皮书 §11 / 附录 L / `evolution-management.md` 可接受  
- [ ] 实验对象、预算、HG 队列、冻结窗、回滚演练要求可接受  
- [ ] RACI（Owner ≠ 唯一 Approver；Security veto）可接受  
- [ ] 明确：管理进化 ≠ 关闭 HUMAN_GATE / 宪法  
- [ ] EV16–EV19 作为管理符合项可接受  

## E3. 文档包完整性（作者已勾；评审复核）

- [x] `DOC_COMPLETE.md` 存在且边界声明清楚  
- [x] `CHANGELOG.md` / `open-decisions.md` / conformance README 存在  
- [x] `management-gap-evidence.md` + `experiment.example.json` 存在  
- [x] `validate_schemas_v1.0.py` 依赖见 schemas/README（需 `jsonschema`）  

## E4. 批准前修复（2026-11-28）

- [x] Schema 根契约可校验；诚实锁 5 字段；`D.exce` 被拒；`honesty_locks` 根校验含 `schema_kind`  
- [x] G.0 + EV 级别统一；N.2 拆 Core/Extended  
- [x] C.3 / C.4 / 实施计划 EV15–19 + RACI + Gate 验收物  
- [ ] 评审人确认上述修复可接受（再谈 ADR Accepted）  

## F. 批准

- [x] ADR 批准人栏已填（Architecture/Product 作者；Security/DG 非作者）  
- [x] 生效日 **2026-12-12**  
- [x] `approval-record-v1.0.approved.json` 已写入  
- [x] OD7（生效日）已关闭  
- [x] 实施计划 §1.1 EvolutionStatus 演进已写入程序批范围  
- [x] 实施计划 §7 RACI 名册已填（2026-11-28；Owner 朱向群 / Approver 朱莹 / Security 朱鸿林）  
      → `raci-roster.yaml` + `core-approval-record.md`（`CORE-EVO-SYS-v1.0-20261128`）  


