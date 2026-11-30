---
doc_type: Report
doc_id: EVO_SYS_V10_MGMT_GAP
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: EV16–EV19 进化管理项差距（测量）；非认证
---

# 进化管理差距证据（EV16–EV19）

> 规范：附录 L + `evolution-management.md`。  
> **不得**宣称进化管理已产品化 / E5 / certified / core_ready。

| ID | 状态 | 文档证据 | 程序现状（2026-11-28） |
|---|---|---|---|
| EV16 实验+预算 | **partial** | L.1 | jsonl + Neg-UM；**Facade 默认 require 实验**；harness/套件仍 opt-in；pilot 自动挂实验 |
| EV17 HG 队列运营 | **partial** | L.3 | 拒绝原因 + TTL + 账龄 + RACI Owner≠Approver。缺口：真人签字、SLA KPI |
| EV18 冻结窗 | **partial** | L.4 | freeze 开关+审计+Canary 拦；**OD4** Owner∨Security 操作人门禁；UI 提示允许角色。缺口：变更日历联动、真人权限系统 |
| EV19 回滚演练 | **partial** | L.4；`drills/` | `evolution_drills.py` 执行+落本地台账+标准证据目录；status/UI「跑回滚演练」；30d SLA advisory。缺口：组织级周期性制度签字 |

**结论**：EV16–19 均有可运行切片；RACI 已签（2026-11-28）；实现 `core_ready` 见 `core-approval-record.md`；**仍不得**宣称 `certified` / E5 / 管理产品化完毕。

## 交叉验证

```bash
grep -n 'run_and_record_rollback_drill\|EV19' \
  aiPlat-core/core/apps/digital_human/service/evolution_drills.py
grep -n 'allow_unmanaged_search: bool = False' \
  aiPlat-core/core/api/core_facade.py
grep -n 'assert_partition_role\|evo.partition_leak' \
  aiPlat-core/core/harness/evo_compute/partition_guard.py
ls reports/products/evolution-system/v1.0/drills/
```
