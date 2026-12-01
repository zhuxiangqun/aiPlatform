---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_M2_A06_CAPABILITIES_REVIEW
last_reviewed: 2026-12-01
status: active
authority: supporting
purpose: A0-6 M2 双 owner 复核——Harness×infra 质变符号升级 CAPABILITIES
scope_in: STATUS「内部符号」表中产品面符号双签升级；仍内部符号清单
scope_out: 宣称 Q1–Q7 达标；不扩非 harness-os 符号
owner: 朱向群
version: 1.0
---

# A0-6 / M2 双 owner 复核纪要（2026-12-01）

依据：`harness-os-infra-managed-agents.md` A0-6；`…-a0-review.md` §2.4（本仓 CAPABILITIES owner 与模块 owner 均由朱向群兼任 → **一人双签**合法）。

## 1. 复核结论

| 结论 | 说明 |
|------|------|
| **升级** | 下列符号具备夹具/诊断/生产调用方，允许进入 `AIPLAT_CAPABILITIES.md` 并视为已复核产品面 |
| **仍内部** | 纯 infra 构造/桥接辅助不升级；CAPABILITIES 若被 auto_sync 登入，说明列标注「内部符号；A0-6 未升级」——**登记 ≠ 产品宣称** |
| **不宣称** | 本复核**不**把 Q1–Q7 改为「达标」 |

## 2. 升级清单（CAPABILITIES 说明改为 M2 双签）

**Session / Q4 / Q7**：`emit_session_event` · `get_events` · `resume_session` · `SessionEvent` · `is_progress_event` · `classify_session_stall` · `stall_domain_for_error` · `spawn_child_session` · `record_child_summary` · `q7_gold_path_satisfied` · `child_session_resume_view` · `get_session_edges_diag`

**Exec / Q2 / Q6**：`ensure_exec_handle` · `execute_via_handle` · `wrap_os_sandbox_cmd` · `run_docker_cli` · `run_docker_cli_sync` · `kill_exec_hand` · `kill_hand` · `spawn_hand` · `session_ttft_markers` · `mark_session_first_token` · `map_sandbox_dead` · `default_exec_backend` · `teardown_handle` · `get_session_ttft_markers`

**Lease / Q1**：`acquire_session_writer` · `release_session_writer` · `renew_session_writer` · `session_writer_holder` · `lease_backend` · `SessionWriterConflict`

**G / 失败域**：`attribute_failure` · `aggregate_failure_domains` · `get_failure_domain_aggregate`

**D-min / D-vault**：`strip_credential_env` · `reject_sensitive_egress` · `SecretRef` · `parse_secret_ref` · `resolve_secret_ref` · `inject_git_remote_url` · `prepare_git_remote` · `redact_git_remote_url` · `classify_egress` · `plan_proxied_egress` · `plan_tool_egress` · `start_egress_forwarder_min` · `execute_proxied_http_get` · `start_egress_forwarder_daemon` · `stop_egress_forwarder_daemon` · `ensure_self_signed_pair`

## 3. 仍为内部符号（非产品宣称）

| 符号 | 原因 |
|------|------|
| `build_os_sandbox_cmd` / `sandbox_env_ready` | infra 构造辅助；生产入口是 `wrap_os_sandbox_cmd` |
| `create_exec_manager` / `ExecHandle` | infra 类型面；Harness 经 Adapter 消费 |
| `wire_secret_resolver` / `find_plaintext_secret_args` | bridge 接线辅助 |

## 4. 双 owner 签字

| 角色 | 姓名 | 签字 | 日期 |
|------|------|------|------|
| CAPABILITIES Owner | 朱向群 | 朱向群 | 2026-12-01 |
| 模块 Owner（Harness×infra） | 朱向群 | 朱向群 | 2026-12-01 |
