"""进化三端口契约（EV03）— Protocol 形态，供宿主适配器对齐。

非目标：不强制运行时 duck-type 检查；不宣称跨宿主 certified。
实现参考：``stub_host``（假宿主）+ aiPlat 内嵌 Facade/Canary。
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Protocol, runtime_checkable


@runtime_checkable
class GenomePort(Protocol):
    """Genome 登记/查询端口。"""

    def register(self, genome: Dict[str, Any], *, persist: bool = True) -> Dict[str, Any]:
        """登记 Genome（附录 B）。

        Args:
            genome: Genome 契约字典。
            persist: 是否持久化。
        """
        ...

    def get(self, genome_id: str) -> Dict[str, Any]:
        """按 id 取 Genome。

        Args:
            genome_id: Genome id。
        """
        ...

    def list(self, *, limit: int = 100) -> Dict[str, Any]:
        """列出已登记 Genome。

        Args:
            limit: 条数上限。
        """
        ...


@runtime_checkable
class EvaluatePort(Protocol):
    """适应度评估端口。"""

    def evaluate(
        self,
        *,
        candidate: Dict[str, Any],
        partition: str = "validate",
    ) -> Dict[str, Any]:
        """评估候选；失败 fail-closed。

        Args:
            candidate: 候选（含 genes/fitness 等）。
            partition: 数据分区（validate|holdout 等）。
        """
        ...


@runtime_checkable
class ApplyPort(Protocol):
    """表达/回滚端口。"""

    def express(
        self,
        *,
        candidate_id: str,
        env: str = "sandbox",
        production_auth_id: str = "",
    ) -> Dict[str, Any]:
        """express 到 sandbox|canary|production。

        Args:
            candidate_id: 候选 id。
            env: 目标环境。
            production_auth_id: 生产写授权 id。
        """
        ...

    def rollback(self, *, candidate_id: str) -> Dict[str, Any]:
        """回滚表达。

        Args:
            candidate_id: 候选 id。
        """
        ...


def ports_contract_summary() -> Dict[str, Any]:
    """三端口契约摘要（文档/运营只读）。

    Returns:
        端口方法表；``ev14_certified`` 恒 false。
    """
    return {
        "ok": True,
        "ports": {
            "GenomePort": ["register", "get", "list"],
            "EvaluatePort": ["evaluate"],
            "ApplyPort": ["express", "rollback"],
        },
        "reference_impl": {
            "stub": "core.harness.evo_compute.stub_host",
            "aiplat_genome": "core.harness.evo_compute.genome_registry",
            "aiplat_apply": "core.harness.evo_compute.canary_bridge",
        },
        "ev14_certified": False,
        "e5_claimed": False,
        "certified": False,
        "note": "Protocol contract only; StubHost ≠ real second-host certification",
    }
