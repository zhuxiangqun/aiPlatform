---
doc_type: Reference
doc_id: EVO_SYS_V10_PR1086_APPROVAL
status: approved
authority: supporting
created: 2026-11-30
last_reviewed: 2026-11-30
purpose: PR #1086 小朱 Phase F Architecture（朱莹）批准记录；≠ certified / E5；≠ GitHub Approve
---

# PR #1086 — 小朱 Phase F 批准记录

| 字段 | 值 |
|---|---|
| PR | [#1086](https://github.com/zhuxiangqun/aiPlatform/pull/1086) |
| 分支 | `feat/xiaozhu-phase-f-caller-cutover` |
| decision | `architecture_approved` |
| 实现作者 | 朱向群（`zhuxiangqun`） |
| 录入方式 | **按当事人指示录入**（`recorded_by_request`） |

## 批准人

| 角色 | 姓名 | actor | 与作者关系 | 日期 | 结论 |
|---|---|---|---|---|---|
| Architecture（非作者） | **朱莹** | `zhu-ying` | 非作者 | 2026-11-30 | `architecture_approved` |

说明：本记录 **不是** GitHub Review `APPROVED`；不代作者自签。

## 范围（同意）

- 生产 / Facade / 单测 / 脚本直导 `core.apps.digital_human.service`  
- `evo_compute` 直导 apps；`harness/digital_human` shim 删尽  
- 目录仅保留 `BOUNDARY.yaml` + `XIAOZHU.md`  

## 附条件

1. 不宣称 E5 / certified / 真实第二宿主 / 生产 AIS。  
2. 不默改全局 `best_model_for_purpose`；genome apply 仍 HUMAN_GATE 回执-only。  
3. 不代发 GitHub 作者自签 Approve。  
4. CI required checks 须绿后方可合并。  
5. **本记录 ≠ 合并指令**；合并须另发「合并」。  
