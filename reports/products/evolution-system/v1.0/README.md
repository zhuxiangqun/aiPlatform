---
doc_type: Index
doc_id: EVO_SYS_V10_EVIDENCE_INDEX
status: measurement
authority: evidence
purpose: 进化系统 v1.0 测量证据目录入口
created: 2026-11-28
last_reviewed: 2026-12-04
---

# 进化系统 v1.0 — 测量证据目录

> **性质**：测量与证据。**实现 `core_ready`**：见 [core-approval-record.md](./core-approval-record.md)（2026-11-28）。**不是** `certified` / E5。  
> **标准包**：`docs/standards/evolution-system/v1.0/`（ADR Accepted；生效 2026-12-12）。  
> **第一宿主**：aiPlat。**真实第二宿主：尚无**（仅有 StubHost 切片）。  
> **既有实现证据（可引用、不可冒充 certified）**：`reports/architecture/evo-compute/`。

| 文件 | 内容 |
|---|---|
| [behavior-asset-loop-gap.md](./behavior-asset-loop-gap.md) | 行为资产闭环差距（OD11–OD13 已关） |
| [behavior-validate-template.md](./behavior-validate-template.md) | 最小对照验证证据模板 |
| [fixtures/behavior-validate-d-exec-sample.json](./fixtures/behavior-validate-d-exec-sample.json) | D.exec 对照复跑夹具样例（非认证） |

| [system-evolution-domains.md](./system-evolution-domains.md) | 全系统进化域表 |
| [evolution-management.md](./evolution-management.md) | 如何管理进化 |
| [domains/](./domains/) | `D.*` catalog |
| [health-goals-catalog.md](./health-goals-catalog.md) | 健康目标切片 |
| [core-gap-evidence.md](./core-gap-evidence.md) | EV01–EV07 |
| [extended-gap-evidence.md](./extended-gap-evidence.md) | EV07–EV17 / EV12–13 |
| [operational-gap-evidence.md](./operational-gap-evidence.md) | EV12–EV14 |
| [management-gap-evidence.md](./management-gap-evidence.md) | EV16–EV19 |
| [raci-roster.yaml](./raci-roster.yaml) | Owner·Approver 名册（已签；`signoff.filled=true`） |
| [core-approval-record.md](./core-approval-record.md) | 实现侧 `core_ready` 批准（人类可读） |
| [core-approval-record.json](./core-approval-record.json) | 同上机读权威；`get_evo_core_approval_status()` |
| [organism-boundary-aiplat.md](./organism-boundary-aiplat.md) | 第一宿主边界 |
| [lifeform-organ-genome-gate-matrix.md](./lifeform-organ-genome-gate-matrix.md) | 生命体×器官×基因座×人批（改善对照；P0=顾问/生成物 Genome） |
| [host-adapter-template.md](./host-adapter-template.md) | 第二宿主模板（待真实系统） |
| [host-adapter-example-stub.md](./host-adapter-example-stub.md) | 假宿主 ≠ EV14 certified |
| [drills/](./drills/) | EV19 演练证据目录 |
| [status-mapping.md](./status-mapping.md) | 状态映射 |
| [entrypoints-inventory.md](./entrypoints-inventory.md) | EV11 入口盘点 |
| [program-slices-status.md](./program-slices-status.md) | 程序切片完成度（非 Gate 签字） |
| [genome-fields-crosswalk.md](./genome-fields-crosswalk.md) | EV01 附录 B 字段对照 |
| [examples/](./examples/) | 示例 |

复核：

```bash
python3 docs/standards/evolution-system/v1.0/schemas/validate_schemas_v1.0.py
PYTHONPATH=aiPlat-core python3 -c \
  "from core.harness.evo_compute.negatives_suite import run_evo_system_negatives_suite as r; s=r(); print(s['passed'], s['total'], s['core_ready'])"
PYTHONPATH=aiPlat-core python3 -c \
  "from core.harness.evo_compute.core_approval import get_evo_core_approval_status as g; print(g()['core_ready'], g()['record_id'])"
```
