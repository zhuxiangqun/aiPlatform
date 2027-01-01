"""
LangGraph Node Registry

Central registry for all LangGraph nodes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Type
import asyncio


@dataclass
class NodeDefinition:
    """Node definition"""
    name: str
    description: str
    handler: Callable
    input_schema: Dict[str, Any] = field(default_factory=dict)
    output_schema: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class INodeRegistry(ABC):
    """
    Node registry interface
    """

    @abstractmethod
    def register(self, definition: NodeDefinition) -> None:
        """Register a node。

        Args:
            definition: definition 参数。
        """
        pass

    @abstractmethod
    def get(self, name: str) -> Optional[NodeDefinition]:
        """Get node by name。

        Args:
            name: name 参数。
        """
        pass

    @abstractmethod
    def list_nodes(self) -> List[str]:
        """List all node names"""
        pass


class NodeRegistry(INodeRegistry):
    """
    Default node registry implementation
    """

    def __init__(self):
        """初始化。
        """
        self._nodes: Dict[str, NodeDefinition] = {}

    def register(self, definition: NodeDefinition) -> None:
        """Register a node。

        Args:
            definition: definition 参数。
        """
        self._nodes[definition.name] = definition

    def get(self, name: str) -> Optional[NodeDefinition]:
        """Get node by name。

        Args:
            name: name 参数。
        """
        return self._nodes.get(name)

    def list_nodes(self) -> List[str]:
        """List all node names"""
        return list(self._nodes.keys())


def register_node(
    name: str,
    description: str,
    input_schema: Optional[Dict[str, Any]] = None,
    output_schema: Optional[Dict[str, Any]] = None
) -> Callable:
    """Decorator to register a node。

    Args:
        name: name 参数。
        description: description 参数。
        input_schema: input_schema 参数。
        output_schema: output_schema 参数。
    """
    def decorator(func: Callable) -> Callable:
        definition = NodeDefinition(
            name=name,
            description=description,
            handler=func,
            input_schema=input_schema or {},
            output_schema=output_schema or {},
        )
        # 为什么：harness→apps 禁止直导；经 CoreFacade.get_tool_registry（NORM-LAYER / F2）
        from core.api.core_facade import get_tool_registry
        get_tool_registry().register(definition)
        return func
    return decorator