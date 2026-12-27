"""
Built-in action contracts + YAML auto-loader (v3, 2026-07-29).

6 contracts: 2 business-domain + 4 legacy bridge actions.
register_all() also scans ~/.aiplat/actions/*.yaml and workspace_seeds/actions/.
"""
from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import glob
import logging
import os
from typing import List

from core.harness.infrastructure.action_contract import (
    ActionContractModel,
    ActionScope,
    ActionCategory,
    FailureStrategy,
    RiskLevel,
)
# Production import anchors for YAML-resolved handlers (method_verify wiring).
from core.harness.ontology_engine.builtin_handlers import (  # noqa: F401
    accept_order,
    assign_work_order,
    assert_inferred_edge,
    assert_inferred_edges,
    confirm_extraction,
    set_entity_state,
)

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════
# Generic bridge actions (infrastructure-level, domain-agnostic)
# Business-domain actions belong in ~/.aiplat/actions/*.yaml
# ═══════════════════════════════════════════════════════════

BUILTIN_CONTRACTS: List[ActionContractModel] = [
    ActionContractModel(
        action_id="platform_action:knowledge:confirm_extraction",
        label="确认知识抽取",
        description="K1 信号 + Graph/Fact 投影；须经 ActionRegistry L1（kb:write）",
        category=ActionCategory.MUTATION,
        scope=ActionScope.GLOBAL,
        domain_id="platform",
        risk_level=RiskLevel.MEDIUM,
        require_approval=False,
        throttle_limit=0,
        failure_strategy=FailureStrategy.LOG_ONLY,
        action_namespace="platform_action",
        # 知识工厂写路径：与 Identity 默认 kb:write 对齐；admin/* 由 L1 通配放行
        required_permissions=["kb:write"],
        handler="core.harness.ontology_engine.builtin_handlers:confirm_extraction",
        input_schema={
            "type": "object",
            "required": ["extraction_id"],
            "properties": {
                "extraction_id": {"type": "string"},
            },
        },
    ),
    ActionContractModel(
        action_id="platform_action:graph:assert_inferred_edge",
        label="确认推断边",
        description="将推理建议层的一条边写入 GraphIndex（inferred=true，须经 Action 审计）",
        category=ActionCategory.MUTATION,
        scope=ActionScope.GLOBAL,
        domain_id="platform",
        risk_level=RiskLevel.MEDIUM,
        require_approval=False,
        throttle_limit=0,
        failure_strategy=FailureStrategy.LOG_ONLY,
        action_namespace="platform_action",
        handler="core.harness.ontology_engine.builtin_handlers:assert_inferred_edge",
        input_schema={
            "type": "object",
            "required": ["source_id", "target_id", "relation_name"],
            "properties": {
                "source_id": {"type": "string"},
                "target_id": {"type": "string"},
                "relation_name": {"type": "string"},
                "relation_label": {"type": "string"},
                "confidence": {"type": "number"},
                "rule_name": {"type": "string"},
                "inferred": {"type": "boolean", "const": True},
            },
        },
    ),
    ActionContractModel(
        action_id="platform_action:graph:assert_inferred_edges",
        label="批量确认推断边",
        description="批量将推理建议写入 GraphIndex（单次 Action 审计，inferred=true）",
        category=ActionCategory.MUTATION,
        scope=ActionScope.GLOBAL,
        domain_id="platform",
        risk_level=RiskLevel.MEDIUM,
        require_approval=False,
        throttle_limit=0,
        failure_strategy=FailureStrategy.LOG_ONLY,
        action_namespace="platform_action",
        handler="core.harness.ontology_engine.builtin_handlers:assert_inferred_edges",
        input_schema={
            "type": "object",
            "required": ["edges"],
            "properties": {
                "edges": {"type": "array"},
                "inferred": {"type": "boolean", "const": True},
            },
        },
    ),
    # ── Legacy bridge actions (for StateMachine backward compat) ──
    ActionContractModel(
        action_id="builtin_webhook_executor",
        label="Webhook 回调（兼容）",
        description="向后兼容：将旧 call_webhook 映射到 ActionRegistry",
        category=ActionCategory.NOTIFICATION,
        scope=ActionScope.GLOBAL,
        risk_level=RiskLevel.LOW,
        failure_strategy=FailureStrategy.LOG_ONLY,
        handler="core.harness.ontology_engine.builtin_handlers:webhook_forward",
    ),
    ActionContractModel(
        action_id="builtin_add_tag",
        label="添加标签（兼容）",
        description="向后兼容：将旧 add_tag 映射到 ActionRegistry",
        category=ActionCategory.MUTATION,
        scope=ActionScope.GLOBAL,
        risk_level=RiskLevel.LOW,
        failure_strategy=FailureStrategy.LOG_ONLY,
    ),
    ActionContractModel(
        action_id="builtin_mark_review",
        label="标记复审（兼容）",
        description="向后兼容：将旧 mark_related_for_review 映射到 ActionRegistry",
        category=ActionCategory.REVIEW,
        scope=ActionScope.GLOBAL,
        risk_level=RiskLevel.LOW,
        failure_strategy=FailureStrategy.LOG_ONLY,
    ),
    ActionContractModel(
        action_id="builtin_case_study",
        label="注入案例（兼容）",
        description="向后兼容：将旧 inject_case_study 映射到 ActionRegistry",
        category=ActionCategory.CASE_STUDY,
        scope=ActionScope.GLOBAL,
        risk_level=RiskLevel.LOW,
        failure_strategy=FailureStrategy.LOG_ONLY,
    ),
]


# ═══════════════════════════════════════════════════════════
# Registration entry point
# ═══════════════════════════════════════════════════════════

def register_all(registry) -> int:
    """Register all built-in contracts + scan action YAML dirs.

    Args:
        registry: registry 参数。
    """
    count = 0

    # 1. Register hard-coded built-in contracts
    for contract in BUILTIN_CONTRACTS:
        registry.register(contract)
        count += 1

    # 2. Scan YAML：$AIPLAT_HOME/actions 始终扫；仓内垂直种子可关
    # ``AIPLAT_VERTICAL_ACTION_SEEDS=0`` → 跳过 workspace_seeds/actions（行业 Action 可选安装）
    home = get_aiplat_home()
    scan_dirs = [os.path.join(home, "actions")]
    _seed_on = (os.environ.get("AIPLAT_VERTICAL_ACTION_SEEDS") or "1").strip().lower() not in (
        "0",
        "false",
        "off",
        "no",
        "",
    )
    if _seed_on:
        scan_dirs.append(
            os.path.abspath(
                os.path.join(
                    os.path.dirname(__file__), "..", "..", "workspace_seeds", "actions"
                )
            )
        )
    for yaml_dir in scan_dirs:
        if not os.path.isdir(yaml_dir):
            continue
        for yaml_path in glob.glob(os.path.join(yaml_dir, "*.yaml")):
            try:
                contracts = ActionContractModel.from_yaml_batch(yaml_path)
                for contract in contracts:
                    registry.register(contract)
                    count += 1
            except Exception as e:
                logger.warning("Failed to load %s: %s", yaml_path, e)

    logger.info("ActionRegistry: %d actions registered", count)
    return count
