---
doc_type: Report
doc_id: EVO_SYS_V10_CORE_GAP
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化系统 v1.0 附录 N Core（EV01–EV06）文档盘点；非 certified / 非 core_ready 正式徽章
---

# 进化系统 v1.0 — Core 差距证据（测量）

> **性质**：测量报告。`exists` / `partial` ≠ `certified`。  
> **标准包**：draft。未完成非作者复核前 **不得** 宣称 `core_ready`。  
> **方法**：对照附录 N + 仓库路径（2026-11-28）。程序批已接 Neg-HG/PL/E5 等夹具；**仍不得**宣称 `core_ready`。

## 总判定

| 问题 | 结论 |
|---|---|
| 能否宣称 `core_ready`？ | **否**（缺正式非作者复核；EV03 通用三端口契约未成独立可测面） |
| 能否宣称 `certified`？ | **否** |
| `e5_claimed` | 多处回执恒 false；仍须保持默认 |

## EV01–EV06

| ID | 状态 | 证据（路径） | 缺口 |
|---|---|---|---|
| EV01 Genome Registry | **partial→偏 exists** | `genome_registry.py`：`_validate_genome` L32、`register_genome` L58；`pilots.py` 三试点含 fields/owner/evaluation_profile/rollback/mutable；Facade `register_evo_genome` L20829 | 附录 B 全字段与 schema 双向闭合测试证据包未挂到本目录；跨宿主 Registry 未抽象 |
| EV02 状态机 | **partial→偏 exists** | `status.py`：`CANDIDATE_STATUSES` L10–25；禁 `evaluated` L43/`abolished_status_evaluated`；`advance_candidate_status` L82；架构 §6 对齐注释 | 对外文档曾用 UPPERCASE；须以 [status-mapping.md](./status-mapping.md) 为映射 SSOT；数字人台账是子集，须显式映射表（已建） |
| EV03 三端口 | **partial** | Evaluate：`evaluate_evo_candidate_offline` Facade L20908；Apply 沙箱/Canary：`canary_bridge.request_evo_canary_cutover` / `rollback_evo_canary`；Genome：Registry+Facade | **缺**：标准级 `GenomePort/EvaluatePort/ApplyPort` 接口说明与「第二宿主」可复制适配器；当前为 aiPlat 内嵌而非可插拔端口契约测试 |
| EV04 Fitness 硬约束 | **partial→偏 exists** | `fitness.py`：`hard_max_safety_violations/policy` L28–29；`rank_candidates` L99；硬约束拒绝 L130–131 | 多目标向量字段与附录 D 示例的对外契约文档/示例已补；生产评测桥接证据仍引用 evo-compute 报告 |
| EV05 HUMAN_GATE + 非 E5 | **partial** | 台账 HUMAN_GATE；Canary 全局路径 Neg-HG/E5；`negatives_suite` Neg-HG/E5；拒绝须原因 | 诚实锁未统一到全部 Facade 回执；非作者复核未做 |
| EV06 血缘/预算/回滚 | **partial→偏 exists** | 预算 `budget.check_budget` L169 / `approve_budget`；DE/GA/PSO `parent_ids`+`lineage_completeness`；Canary `rollback_evo_canary`；G1 drill | 血缘 Store 作为独立 Lineage 产品面仍弱；回滚「对任意 Genome」的统一契约示例不足 |

## 与既有 evo-compute 证据的引用关系

可引用（不得改写冒充本标准认证）：

- `reports/architecture/evo-compute/phase0-g0-*.md`
- `reports/architecture/evo-compute/phase1-g1-*.md`
- `reports/architecture/evo-compute/phase3-g3-hitl-l4-slice3-evidence.md`
- `reports/architecture/evo-compute/production-deepen-d3-evidence.md`

## 复现（只读）

```bash
rg -n "def register_genome|def _validate_genome" aiPlat-core/core/harness/evo_compute/genome_registry.py
rg -n "CANDIDATE_STATUSES|_ABOLISHED|abolished_status" aiPlat-core/core/harness/evo_compute/status.py
rg -n "hard_max_safety|def rank_candidates" aiPlat-core/core/harness/evo_compute/fitness.py
rg -n "e5_claimed|STATUS_HUMAN_GATE" aiPlat-core/core/harness/digital_human/evolution_status.py \
  aiPlat-core/core/harness/digital_human/evolution_proposals.py
```

## 下一步（治理，非再堆切片）

1. 非作者复核 + RACI 真人签字 → 才可写 `core-approval-record`；  
2. 真实第二宿主适配包（EV14 MAY）；  
3. **禁止**用套件绿宣称 `core_ready` / `certified`。
