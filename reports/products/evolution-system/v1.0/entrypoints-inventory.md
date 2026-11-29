---
doc_type: Report
doc_id: EVO_SYS_V10_ENTRYPOINTS
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化相关入口盘点（EV11）；标明 canonical vs 宿主面；非认证
---

# 进化相关入口盘点（测量）

> 目标：唯一**语义**（附录 C/E），允许多个**薄入口**，禁止第二套状态机/适应度语义。  
> **无真实第二宿主**；StubHost 仅为演练切片。

| 入口 | 类型 | 角色 | 备注 |
|---|---|---|---|
| `core_facade` `register_evo_*` / `run_evo_*` / `evaluate_evo_*` / `request_evo_canary_*` | API | **Canonical 协处理器门面** | 平台/脚本优先；DE/ES/GA/PSO Facade 默认 Neg-UM |
| `core_facade` `*_digital_human_evolution_*` / `issue_*_production_write_auth` / `run_evo_stub_host_journey` / `run_evo_system_negatives_suite_facade` | API | Canonical 运营/门禁 | 实验/冻结/演练/授权/负向/假宿主 |
| `core/harness/evo_compute/*` | 内核 | 仅 Facade/测试 | 禁止 platform 直导 |
| `digital_human/evolution_*.py` | 第一宿主社会选择面 | 台账 / 实验 / 冻结 / RACI / 演练 | 状态子集；映射附录 C |
| `digital_human_evolution` HTTP router | HTTP | 管理端 | 委托 Facade：`/status` `/core-approval` `/experiments` `/freeze` `/raci` `/drills` `/production-auth` `/stub-host/journey` `/negatives/run` `/proposals/{id}/decide\|rollback` |
| 管理端 `/diagnostics/evolution-status` | UX | 人批+实验+冻结+负向+假宿主按钮 | 健康切片 ≠ 域全集 ≠ E5 ≠ 生产选模 |
| 口令「批准第N条」等 | UX | 宿主交互 | 写台账，不另造引擎 |
| `stub_host.run_stub_host_journey` | 演练 | EV14 假宿主 | **≠** 真实第二宿主 |
| `negatives_suite` | 测量 | N.2 夹具 | 绿 ≠ 套件 `core_ready` 字段；文书见 `get_evo_core_approval_status` |
| `core_approval` | 测量/门禁 | 文书徽章只读 | JSON/MD SSOT；HTTP `GET .../core-approval` |
| `reports/architecture/evo-compute/*` 套件 | 测量 | CI/诊断 | 套件绿 ≠ certified |

## 纪律

1. 新能力 MUST 挂 Canonical 门面或显式本表行；  
2. 数字人台账 MUST NOT 实现第二套 DE/GA；  
3. UI 不得把「曲线上升」宣称为生产进化完成；  
4. 无第二真实宿主前，禁止宣称「已支持任意系统」。
