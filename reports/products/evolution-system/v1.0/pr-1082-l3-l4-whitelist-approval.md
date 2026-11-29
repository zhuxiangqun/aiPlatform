---
doc_type: Reference
doc_id: EVO_SYS_V10_PR1082_APPROVAL
status: approved
authority: supporting
created: 2026-11-29
last_reviewed: 2026-11-29
purpose: PR #1082 L3/L4 只读对照白名单 Architecture（朱莹）+ Product（朱向群）批准记录；≠ certified / E5
---

# PR #1082 — L3/L4 只读对照白名单批准记录

| 字段 | 值 |
|---|---|
| PR | [#1082](https://github.com/zhuxiangqun/aiPlatform/pull/1082) |
| 分支 | `feat/l3-l4-receipt-whitelist` |
| decision | `architecture_and_product_approved` |
| 实现作者 | 朱向群（`zhuxiangqun`） |
| 录入方式 | **按当事人指示录入** |

## 批准人

| 角色 | 姓名 | actor | 与作者关系 | 日期 | 结论 |
|---|---|---|---|---|---|
| Architecture（非作者） | **朱莹** | `zhu-ying` | 非作者 | 2026-11-29 | `architecture_approved` |
| Product（会签） | **朱向群** | `zhuxiangqun` | 作者兼任 Product | 2026-11-29 | `product_approved` |

说明：Product 会签 ≠ 唯一批准人；须维持 Architecture 非作者（朱莹）有效（对齐 RACI / core 批准职责分离豁免模式）。

## 范围（同意）

- L3 `probe_persona_receipt_whitelist` / Facade `probe_evo_l3_persona_receipt_whitelist`（只读对照）  
- L4 `probe_factory_receipt_whitelist` / Facade `probe_evo_l4_factory_receipt_whitelist`（只读对照）  
- 物理合并豁免 `ex-2026-11-29-b5-b10-lifeform-genomes` 延期至 **2026-12-13**  
- 矩阵 §5.1 L3/L4 只读白名单收口；L7–L10 保持密封/禁热改  

## 附条件

1. 不宣称 E5 / certified / 真实第二宿主 / 生产 AIS。  
2. 不默改全局 `best_model_for_purpose`。  
3. L3/L4 仅对照白名单；不写 ControlProfile；不热更生成物运行时。  
4. 合并仍须 required CI 绿；本批准 ≠ 套件 `core_ready` 自动翻转。  
5. Product 会签不替代 Architecture 非作者批准。  

## 机读副本

见同目录 [`pr-1082-l3-l4-whitelist-approval.json`](./pr-1082-l3-l4-whitelist-approval.json)。
