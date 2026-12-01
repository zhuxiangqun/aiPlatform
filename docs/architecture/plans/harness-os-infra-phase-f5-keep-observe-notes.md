---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_PHASE_F5_KEEP_OBSERVE_NOTES
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: F5 checklist #6——真核 keep-observe 观察笔记（非整季退出）
scope_in: knowledge / evo_compute / knowledge_pipeline / ontology_engine 观察记录
scope_out: 物理迁出；F1 overturn；season_day≥90 退出
owner: 朱向群
version: 1.0
---

# F5 keep-observe 笔记（2026-12-01）

季起算约 day≈1；本笔记只防 keep-observe 漂移，**不**宣称 Q3 退出。

| 真核包 | 现状 | 为何仍 keep-observe | 下次观察 |
|--------|------|---------------------|----------|
| `core/harness/knowledge` | 厚；F2 已剥外围到 apps/evaluation | F1 allowlist keep；FactLedger I/O 与检索耦合 | 新 consumer 是否回流 harness |
| `core/harness/evo_compute` | 夜跑编排仍在 harness | 演进调度与内核 syscall 边界未拆清 | BOUNDARY.yaml 新增嫌疑点计数 |
| `core/harness/knowledge_pipeline` | extractor/resolver 仍居 harness | 与 ontology 引擎共享实体图 | F2-177 suite-split observe 有无新 ledger 绑定 |
| `core/harness/ontology_engine` | 状态机 + 域加载 | 域 YAML 驱动，物理迁出无 F1 批准 | DomainRouter 新硬编码域名 grep=0 |

验证锚点（不替代满季复测）：

```bash
python3 scripts/check_f4_layer_guards.py
# F2-177 observe：见 …-f2-177-*-kickoff.md
```
