---
doc_type: Index
doc_id: README_71FC6D
last_reviewed: 2026-11-30
status: active
authority: supporting
purpose: 五产品 / 产品能力面总索引（六能力一览）
scope_in: 模块入口、契约/证据指针、与平台架构读序的交叉
scope_out: 跨层硬约束正文、plans 非现状长文
owner: 朱向群
version: 1.1
review_cycle: on-change
---

# Five Products — 产品定义（总索引）

> **六能力一览**在此；平台四层契约见 [`docs/architecture/README.md`](../../architecture/README.md)「架构读序」。  
> `architecture/plans/` 同名大稿为 **非现状**，勿当已实现说明书。

## 六能力一览

| 能力 | 模块 / 标准入口 | 说明 |
|------|-----------------|------|
| **Pi** | [`modules/pi/MODULE.md`](./modules/pi/MODULE.md) · [`packages/aiplat-pi-runtime/README.md`](../../../packages/aiplat-pi-runtime/README.md) | 现行 Thin Runtime 交付 |
| **评测** | [`modules/evaluation/README.md`](./modules/evaluation/README.md) | 产品导航 + 协议 |
| **知识**（含本体） | [`../../guides/knowledge/knowledge-system.md`](../../guides/knowledge/knowledge-system.md) · [`modules/ontology/MODULE.md`](./modules/ontology/MODULE.md) · 标准 [`../../standards/knowledge-system/v4.3.1/`](../../standards/knowledge-system/v4.3.1/) | 指南 + 本体模块 + 规范包 |
| **进化** | [`../../standards/evolution-system/v1.0/README.md`](../../standards/evolution-system/v1.0/README.md) | **标准草案 ≠ certified**；非 `modules/` 下独立五产品目录 |
| **FDE** | [`modules/fde/MODULE.md`](./modules/fde/MODULE.md) · [`../../guides/fde/`](../../guides/fde/) | 产品边界 + 交付手册 |
| **外源 / 诊断** | [`modules/diagnosis/MODULE.md`](./modules/diagnosis/MODULE.md) | 诊断互操作；外源落地方案多在 `architecture/plans/external-interop-*`（非现状） |
| （控制面）**aiPlat** | [`modules/aiplat/MODULE.md`](./modules/aiplat/MODULE.md) | 与四层平台交叉 |

完整交叉读序（含 As-Is vs plans 标注）：[`docs/architecture/README.md` §产品能力面读序](../../architecture/README.md)。

## 相关路径

- [模块定义目录](./modules/) — 产品边界、模块协议、模块清单  
- 叙事契约 → [`docs/contracts/products/five-products/`](../../contracts/products/five-products/)  
- 运行证据/收口 → `reports/products/five-products/ops/`  
- 产品 ADR/方案过程材料 → 以 `reports/products/five-products/` / `docs/decisions/products/five-products/` 为准（旧 `reports/five-products/` 多为 stub）  
