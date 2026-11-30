"""
基础设施层异常定义

遵循文档中定义的错误处理规范：
- 使用自定义异常类
- 错误处理转换为层级别异常
- 禁止暴露底层异常到上层
"""

from enum import Enum
from typing import Any, Optional


class InfraErrorCode(str, Enum):
    """Structured error codes for infra layer — single source of truth.
    
    Usage:
        raise InfraError(InfraErrorCode.DB_CONNECTION, database="mydb", message="timeout")
    
    Backward compat: all legacy subclass names remain (e.g., DatabaseConnectionError).
    """
    # ── Database ──
    DB_BASE = "DB000"
    DB_CONNECTION = "DB001"
    DB_TIMEOUT = "DB002"
    DB_QUERY = "DB003"
    DB_POOL = "DB004"

    # ── LLM ──
    LLM_BASE = "LLM000"
    LLM_CONNECTION = "LLM001"
    LLM_TIMEOUT = "LLM002"
    LLM_RATE_LIMIT = "LLM003"
    LLM_AUTH = "LLM004"
    LLM_MODEL_NOT_FOUND = "LLM005"

    # ── Vector Store ──
    VECTOR_BASE = "VS000"
    VECTOR_CONNECTION = "VS001"
    VECTOR_TIMEOUT = "VS002"
    VECTOR_INDEX = "VS003"
    VECTOR_DIMENSION = "VS004"

    # ── Cache ──
    CACHE_BASE = "CH000"
    CACHE_CONNECTION = "CH001"
    CACHE_TIMEOUT = "CH002"
    CACHE_KEY = "CH003"

    # ── Messaging ──
    MSG_BASE = "MSG000"
    MSG_CONNECTION = "MSG001"
    MSG_PUBLISH = "MSG002"
    MSG_CONSUME = "MSG003"

    # ── Storage ──
    STORAGE_BASE = "ST000"
    STORAGE_CONNECTION = "ST001"
    STORAGE_NOT_FOUND = "ST002"
    STORAGE_PERMISSION = "ST003"

    # ── Config ──
    CONFIG_BASE = "CFG000"
    CONFIG_NOT_FOUND = "CFG001"
    CONFIG_VALIDATION = "CFG002"
    CONFIG_PARSE = "CFG003"

    # ── Network ──
    NETWORK_BASE = "NET000"
    NETWORK_CONNECTION = "NET001"
    NETWORK_TIMEOUT = "NET002"

    # ── Compute ──
    COMPUTE_BASE = "CPU000"
    COMPUTE_RESOURCE = "CPU001"
    COMPUTE_QUOTA = "CPU002"

    # ── OS Memory ──
    OS_MEMORY_BASE = "MEM000"
    OS_MEMORY_ALLOCATION = "MEM001"
    OS_MEMORY_OOM = "MEM002"

    # ── Monitoring ──
    MONITOR_BASE = "MON000"
    MONITOR_METRICS = "MON001"

    # ── Logging ──
    LOG_BASE = "LOG000"
    LOG_WRITE = "LOG001"

    # ── DI ──
    DI_BASE = "DI000"
    DI_NAVIGATION = "DI001"
    DI_RUNTIME = "DI002"

    # ── MCP ──
    MCP_BASE = "MCP000"
    MCP_CONNECTION = "MCP001"
    MCP_TOOL_NOT_FOUND = "MCP002"

    # ── Exec Environment (Phase C) ──
    EXEC_BASE = "EXEC000"
    EXEC_PROVISION = "EXEC001"
    EXEC_SANDBOX_DEAD = "EXEC002"
    EXEC_EXECUTE = "EXEC003"


class InfraError(Exception):
    """基础设施层基础异常"""
    
    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        """初始化。

        Args:
            message: message 参数。
            details: details 参数。
        """
        self.message = message
        self.details = details or {}
        super().__init__(self.message)
    
    def __str__(self) -> str:
        if self.details:
            return f"{self.message} - {self.details}"
        return self.message


# ============================================================
# 数据库异常
# ============================================================

class DatabaseError(InfraError):
    """数据库基础异常"""
    pass


class DatabaseConnectionError(DatabaseError):
    """数据库连接错误"""
    
    def __init__(self, database: str, message: str):
        """初始化。

        Args:
            database: database 参数。
            message: message 参数。
        """
        super().__init__(
            f"Database connection error: {database}",
            {"database": database, "message": message}
        )


class DatabaseTimeoutError(DatabaseError):
    """数据库超时错误"""
    
    def __init__(self, database: str, timeout: float):
        """初始化。

        Args:
            database: database 参数。
            timeout: 超时秒数。
        """
        super().__init__(
            f"Database timeout: {database}",
            {"database": database, "timeout": timeout}
        )


class DatabaseQueryError(DatabaseError):
    """数据库查询错误"""
    
    def __init__(self, message: str, query: Optional[str] = None):
        """初始化。

        Args:
            message: message 参数。
            query: 查询。
        """
        super().__init__(
            message,
            {"query": query} if query else {}
        )


class DatabasePoolError(DatabaseError):
    """数据库连接池错误"""
    
    def __init__(self, message: str, pool_stats: Optional[dict] = None):
        """初始化。

        Args:
            message: message 参数。
            pool_stats: pool_stats 参数。
        """
        super().__init__(
            message,
            {"pool_stats": pool_stats} if pool_stats else {}
        )


# ============================================================
# LLM 异常
# ============================================================

class LLMError(InfraError):
    """LLM 基础异常"""
    pass


class LLMConnectionError(LLMError):
    """LLM 连接错误"""
    
    def __init__(self, provider: str, message: str):
        """初始化。

        Args:
            provider: provider 参数。
            message: message 参数。
        """
        super().__init__(
            f"LLM connection error: {provider}",
            {"provider": provider, "message": message}
        )


class LLMTimeoutError(LLMError):
    """LLM 超时错误"""
    
    def __init__(self, provider: str, timeout: float):
        """初始化。

        Args:
            provider: provider 参数。
            timeout: 超时秒数。
        """
        super().__init__(
            f"LLM timeout: {provider}",
            {"provider": provider, "timeout": timeout}
        )


class LLMRateLimitError(LLMError):
    """LLM 限流错误"""
    
    def __init__(self, provider: str, retry_after: Optional[float] = None):
        """初始化。

        Args:
            provider: provider 参数。
            retry_after: retry_after 参数。
        """
        super().__init__(
            f"LLM rate limit exceeded: {provider}",
            {"provider": provider, "retry_after": retry_after}
        )


class LLMAuthError(LLMError):
    """LLM 认证错误"""
    
    def __init__(self, provider: str, message: str = "Authentication failed"):
        """初始化。

        Args:
            provider: provider 参数。
            message: message 参数。
        """
        super().__init__(
            f"LLM authentication error: {provider}",
            {"provider": provider, "message": message}
        )


class LLMModelNotFoundError(LLMError):
    """LLM 模型不存在错误"""
    
    def __init__(self, model: str):
        """初始化。

        Args:
            model: 模型名。
        """
        super().__init__(
            f"Model not found: {model}",
            {"model": model}
        )


# ============================================================
# 向量存储异常
# ============================================================

class VectorStoreError(InfraError):
    """向量存储基础异常"""
    pass


class VectorStoreConnectionError(VectorStoreError):
    """向量存储连接错误"""
    
    def __init__(self, backend: str, message: str):
        """初始化。

        Args:
            backend: backend 参数。
            message: message 参数。
        """
        super().__init__(
            f"Vector store connection error: {backend}",
            {"backend": backend, "message": message}
        )


class VectorStoreTimeoutError(VectorStoreError):
    """向量存储超时错误"""
    
    def __init__(self, backend: str, timeout: float):
        """初始化。

        Args:
            backend: backend 参数。
            timeout: 超时秒数。
        """
        super().__init__(
            f"Vector store timeout: {backend}",
            {"backend": backend, "timeout": timeout}
        )


class VectorStoreIndexError(VectorStoreError):
    """向量存储索引错误"""
    
    def __init__(self, index_name: str, message: str):
        """初始化。

        Args:
            index_name: index_name 参数。
            message: message 参数。
        """
        super().__init__(
            f"Vector store index error: {index_name}",
            {"index_name": index_name, "message": message}
        )


class VectorStoreDimensionError(VectorStoreError):
    """向量维度不匹配错误"""
    
    def __init__(self, expected: int, actual: int):
        """初始化。

        Args:
            expected: expected 参数。
            actual: actual 参数。
        """
        super().__init__(
            f"Dimension mismatch: expected {expected}, got {actual}",
            {"expected": expected, "actual": actual}
        )


# ============================================================
# 缓存异常
# ============================================================

class CacheError(InfraError):
    """缓存基础异常"""
    pass


class CacheConnectionError(CacheError):
    """缓存连接错误"""
    
    def __init__(self, backend: str, message: str):
        """初始化。

        Args:
            backend: backend 参数。
            message: message 参数。
        """
        super().__init__(
            f"Cache connection error: {backend}",
            {"backend": backend, "message": message}
        )


class CacheTimeoutError(CacheError):
    """缓存超时错误"""
    
    def __init__(self, backend: str, timeout: float):
        """初始化。

        Args:
            backend: backend 参数。
            timeout: 超时秒数。
        """
        super().__init__(
            f"Cache timeout: {backend}",
            {"backend": backend, "timeout": timeout}
        )


class CacheKeyError(CacheError):
    """缓存键错误"""
    
    def __init__(self, key: str, message: str = "Key not found"):
        """初始化。

        Args:
            key: key 参数。
            message: message 参数。
        """
        super().__init__(
            f"Cache key error: {key}",
            {"key": key, "message": message}
        )


# ============================================================
# 消息队列异常
# ============================================================

class MessagingError(InfraError):
    """消息队列基础异常"""
    pass


class MessagingConnectionError(MessagingError):
    """消息队列连接错误"""
    
    def __init__(self, backend: str, message: str):
        """初始化。

        Args:
            backend: backend 参数。
            message: message 参数。
        """
        super().__init__(
            f"Messaging connection error: {backend}",
            {"backend": backend, "message": message}
        )


class MessagingPublishError(MessagingError):
    """消息发布错误"""
    
    def __init__(self, topic: str, message: str):
        """初始化。

        Args:
            topic: topic 参数。
            message: message 参数。
        """
        super().__init__(
            f"Failed to publish message to topic: {topic}",
            {"topic": topic, "message": message}
        )


class MessagingConsumeError(MessagingError):
    """消息消费错误"""
    
    def __init__(self, topic: str, message: str):
        """初始化。

        Args:
            topic: topic 参数。
            message: message 参数。
        """
        super().__init__(
            f"Failed to consume message from topic: {topic}",
            {"topic": topic, "message": message}
        )


# ============================================================
# 存储异常
# ============================================================

class StorageError(InfraError):
    """存储基础异常"""
    pass


class StorageConnectionError(StorageError):
    """存储连接错误"""
    
    def __init__(self, backend: str, message: str):
        """初始化。

        Args:
            backend: backend 参数。
            message: message 参数。
        """
        super().__init__(
            f"Storage connection error: {backend}",
            {"backend": backend, "message": message}
        )


class StorageNotFoundError(StorageError):
    """存储资源不存在错误"""
    
    def __init__(self, path: str):
        """初始化。

        Args:
            path: 路径。
        """
        super().__init__(
            f"Storage resource not found: {path}",
            {"path": path}
        )


class StoragePermissionError(StorageError):
    """存储权限错误"""
    
    def __init__(self, path: str, operation: str):
        """初始化。

        Args:
            path: 路径。
            operation: operation 参数。
        """
        super().__init__(
            f"Storage permission denied: {operation} on {path}",
            {"path": path, "operation": operation}
        )


# ============================================================
# 配置异常
# ============================================================

class ConfigError(InfraError):
    """配置基础异常"""
    pass


class ConfigNotFoundError(ConfigError):
    """配置不存在错误"""
    
    def __init__(self, key: str):
        """初始化。

        Args:
            key: key 参数。
        """
        super().__init__(
            f"Config not found: {key}",
            {"key": key}
        )


class ConfigValidationError(ConfigError):
    """配置验证错误"""
    
    def __init__(self, key: str, value: Any, reason: str):
        """初始化。

        Args:
            key: key 参数。
            value: value 参数。
            reason: reason 参数。
        """
        super().__init__(
            f"Config validation failed: {key}",
            {"key": key, "value": str(value), "reason": reason}
        )


class ConfigParseError(ConfigError):
    """配置解析错误"""
    
    def __init__(self, source: str, message: str):
        """初始化。

        Args:
            source: source 参数。
            message: message 参数。
        """
        super().__init__(
            f"Failed to parse config from {source}",
            {"source": source, "message": message}
        )


# ============================================================
# 网络异常
# ============================================================

class NetworkError(InfraError):
    """网络基础异常"""
    pass


class NetworkConnectionError(NetworkError):
    """网络连接错误"""
    
    def __init__(self, host: str, port: int, message: str):
        """初始化。

        Args:
            host: host 参数。
            port: port 参数。
            message: message 参数。
        """
        super().__init__(
            f"Network connection error: {host}:{port}",
            {"host": host, "port": port, "message": message}
        )


class NetworkTimeoutError(NetworkError):
    """网络超时错误"""
    
    def __init__(self, host: str, timeout: float):
        """初始化。

        Args:
            host: host 参数。
            timeout: 超时秒数。
        """
        super().__init__(
            f"Network timeout: {host}",
            {"host": host, "timeout": timeout}
        )


# ============================================================
# 计算资源异常
# ============================================================

class ComputeError(InfraError):
    """计算资源基础异常"""
    pass


class ComputeResourceError(ComputeError):
    """计算资源不足错误"""
    
    def __init__(self, resource_type: str, requested: Any, available: Any):
        """初始化。

        Args:
            resource_type: resource_type 参数。
            requested: requested 参数。
            available: available 参数。
        """
        super().__init__(
            f"Insufficient compute resource: {resource_type}",
            {"type": resource_type, "requested": str(requested), "available": str(available)}
        )


class ComputeQuotaError(ComputeError):
    """计算配额超限错误"""
    
    def __init__(self, quota: str, usage: Any, limit: Any):
        """初始化。

        Args:
            quota: quota 参数。
            usage: usage 参数。
            limit: 返回条数上限。
        """
        super().__init__(
            f"Compute quota exceeded: {quota}",
            {"quota": quota, "usage": str(usage), "limit": str(limit)}
        )


# ============================================================
# 内存异常
# ============================================================

class InfraMemoryError(InfraError):
    """OS-level memory error"""
    pass


class MemoryAllocationError(InfraMemoryError):
    """内存分配错误"""
    
    def __init__(self, size: int, available: int):
        """初始化。

        Args:
            size: size 参数。
            available: available 参数。
        """
        super().__init__(
            f"Memory allocation failed",
            {"requested_size": size, "available": available}
        )


class MemoryOOMError(InfraMemoryError):
    """内存溢出错误"""
    
    def __init__(self, usage_percent: float):
        """初始化。

        Args:
            usage_percent: usage_percent 参数。
        """
        super().__init__(
            f"Memory OOM protection triggered",
            {"usage_percent": usage_percent}
        )


# Backward-compatible alias (renamed to avoid name collision with core's agent MemoryError)
MemoryError = InfraMemoryError


# ============================================================
# 监控异常
# ============================================================

class MonitoringError(InfraError):
    """监控基础异常"""
    pass


class MetricsCollectionError(MonitoringError):
    """指标收集错误"""
    
    def __init__(self, metric_name: str, message: str):
        """初始化。

        Args:
            metric_name: metric_name 参数。
            message: message 参数。
        """
        super().__init__(
            f"Failed to collect metric: {metric_name}",
            {"metric_name": metric_name, "message": message}
        )


# ============================================================
# 日志异常
# ============================================================

class LoggingError(InfraError):
    """日志基础异常"""
    pass


class LogWriteError(LoggingError):
    """日志写入错误"""
    
    def __init__(self, path: str, message: str):
        """初始化。

        Args:
            path: 路径。
            message: message 参数。
        """
        super().__init__(
            f"Failed to write log: {path}",
            {"path": path, "message": message}
        )


# ============================================================
# 依赖注入异常
# ============================================================

class DIError(InfraError):
    """依赖注入基础异常"""
    pass


class DINavigationError(DIError):
    """DI 注册错误"""
    
    def __init__(self, service_name: str, message: str):
        """初始化。

        Args:
            service_name: service_name 参数。
            message: message 参数。
        """
        super().__init__(
            f"Service registration error: {service_name}",
            {"service_name": service_name, "message": message}
        )


class DIRuntimeError(DIError):
    """DI 运行时错误"""
    
    def __init__(self, message: str, details: Optional[dict] = None):
        """初始化。

        Args:
            message: message 参数。
            details: details 参数。
        """
        super().__init__(f"DI runtime error: {message}", details)


# ============================================================
# MCP 异常
# ============================================================

class MCPError(InfraError):
    """MCP 基础异常"""
    pass


class MCPConnectionError(MCPError):
    """MCP 连接错误"""
    
    def __init__(self, server_name: str, message: str):
        """初始化。

        Args:
            server_name: server_name 参数。
            message: message 参数。
        """
        super().__init__(
            f"MCP connection error: {server_name}",
            {"server_name": server_name, "message": message}
        )


class MCPToolNotFoundError(MCPError):
    """MCP 工具不存在错误"""
    
    def __init__(self, tool_name: str):
        """初始化。

        Args:
            tool_name: tool_name 参数。
        """
        super().__init__(
            f"MCP tool not found: {tool_name}",
            {"tool_name": tool_name}
        )