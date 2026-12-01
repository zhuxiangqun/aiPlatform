---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F2_77_KPIPE_FACT_LEDGER_KEEP_OBSERVE_KICKOFF
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F2-77——knowledge_pipeline 余核 fact_ledger 决议 keep-observe（结评测/产品面子模块迁出波）
scope_in: 标注 fact_ledger 留内核；更新 F1 allowlist/BOUNDARY；不物理迁出
scope_out: 不拆 fact_ledger 子模块；不宣称 N24/整包 relocate-done；不做满季 F5
owner: 朱向群
version: 1.0
---

# Phase F2-77 启动纪要 — fact_ledger keep-observe（结 kpipe 产品面迁出波）

> 规划：F2-49..76 已将 knowledge_pipeline 评测/运维/查询/抽取/解析/检索等产品面子模块迁入 `apps/evaluation`（harness 留 shim）。  
> 本切片决议：**唯一余厚核 `fact_ledger` 保持 keep-observe**，不整文件大爆炸迁出。

## 1. 本切片决议

| 项 | 决议 |
|----|------|
| 目标 | `fact_ledger` → **keep-observe**（留 `harness/knowledge_pipeline`） |
| 理由 | ~8k 行事实账本 + 多套 suite/gate 嵌入；属知识运行时权威存储，非整块 Eval 产品面；拆子模块需另立项 |
| 兼容 | 现有 Facade/shim 消费者路径不变 |
| 包级 | `knowledge_pipeline/` 仍 **keep-observe（partial）**；产品面子模块迁出波 **F2-49..76 收口** |

**验收**：F1 yaml/md + BOUNDARY 标注 F2-77；无代码物理迁出；`fact_ledger.py` 仍厚核在 harness。

## 2. 非本切片

- 拆分 fact_ledger 内嵌 suite/gate 到 apps/evaluation  
- evo_compute / knowledge / ontology_engine 厚包迁出  
- 满季 F5 / Q3 退出判定  

## 3. 签字

| 角色 | 姓名 | 日期 |
|------|------|------|
| 规划作者 | 朱向群 | 2026-12-01 |
| 架构 Owner | 朱向群 | 2026-12-01 |
