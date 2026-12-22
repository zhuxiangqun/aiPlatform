"""
LLM Manager

Manages Language Model services including configuration, rate limiting, and cost tracking.
"""

from typing import Dict, Any, List, Optional
from ..base import ManagementBase, Status, HealthStatus, Metrics
from ..schemas import CostBreakdown, BudgetStatus
from datetime import datetime, timezone


class LLMManager(ManagementBase):
    """
    Manager for Language Model services.
    
    Responsible for managing LLM providers, rate limiting, and cost tracking.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """初始化。

        Args:
            config: config 参数。
        """
        super().__init__(config)
        self._models: Dict[str, Dict] = {}
        self._cost_cache: Dict[str, float] = {}
    
    async def get_status(self) -> Status:
        """Get LLM module status."""
        try:
            # Check if models are configured
            if not self._models:
                return Status.DISABLED
            
            # Check model availability
            available_count = sum(1 for model in self._models.values() if model.get("enabled", False))
            total_count = len(self._models)
            
            if available_count == total_count:
                return Status.HEALTHY
            elif available_count > 0:
                return Status.DEGRADED
            else:
                return Status.UNHEALTHY
        
        except Exception:
            return Status.UNKNOWN
    
    async def get_metrics(self) -> List[Metrics]:
        """Get LLM metrics.

        Placeholder fiction removed: until real counters are wired, emit zeros
        marked ``synthetic=true`` so dashboards do not treat them as telemetry.
        """
        timestamp = datetime.now(timezone.utc).timestamp()
        labels = {"module": "llm", "synthetic": "true"}
        return [
            Metrics(name="llm.requests_total", value=0, unit="count", timestamp=timestamp, labels=labels),
            Metrics(name="llm.requests_success", value=0, unit="count", timestamp=timestamp, labels=labels),
            Metrics(name="llm.requests_error", value=0, unit="count", timestamp=timestamp, labels=labels),
            Metrics(name="llm.latency_ms", value=0, unit="ms", timestamp=timestamp, labels={**labels, "quantile": "0.95"}),
            Metrics(name="llm.tokens_input_total", value=0, unit="count", timestamp=timestamp, labels=labels),
            Metrics(name="llm.tokens_output_total", value=0, unit="count", timestamp=timestamp, labels=labels),
            Metrics(name="llm.cost_total", value=0.0, unit="USD", timestamp=timestamp, labels={**labels, "period": "daily"}),
            Metrics(name="llm.rate_limit_hits", value=0, unit="count", timestamp=timestamp, labels=labels),
            Metrics(name="llm.fallback_count", value=0, unit="count", timestamp=timestamp, labels=labels),
        ]
    
    async def health_check(self) -> HealthStatus:
        """Perform LLM health check."""
        try:
            status = await self.get_status()
            if status == Status.DISABLED:
                return HealthStatus(
                    status=status,
                    message="LLM services not configured (disabled)",
                    details={"models": 0, "api": "not_configured"}
                )
            # HEALTHY without a connectivity probe is not "connected".
            if status == Status.HEALTHY:
                status = Status.DEGRADED
            return HealthStatus(
                status=status,
                message="LLM API connectivity not probed; refusing to report connected",
                details={"models": len(self._models), "api": "unprobed"},
            )
        
        except Exception as e:
            return HealthStatus(
                status=Status.UNHEALTHY,
                message=f"Health check failed: {str(e)}",
                details={"error": str(e)}
            )
    
    async def get_config(self) -> Dict[str, Any]:
        """Get current configuration."""
        return self.config
    
    async def update_config(self, config: Dict[str, Any]) -> None:
        """Update configuration.

        Args:
            config: config 参数。
        """
        self.config.update(config)
    
    # LLM specific methods
    
    async def list_models(self) -> List[Dict[str, Any]]:
        """
        List available models.
        
        Returns:
            List of model configurations
        """
        return list(self._models.values())
    
    async def get_model_config(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Get model configuration.
        
        Args:
            name: Model name
        
        Returns:
            Model configuration or None
        """
        return self._models.get(name)
    
    async def get_cost(self, period: str = "daily", date: str = None) -> CostBreakdown:
        """
        Get cost statistics.
        
        Args:
            period: Period (daily, monthly)
            date: Specific date
        
        Returns:
            Cost breakdown
        """
        # No fabricated costs — zeros until a real ledger is wired.
        return CostBreakdown(
            date=date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            total=0.0,
            by_model={},
            by_user={},
        )
    
    async def get_budget_status(self) -> BudgetStatus:
        """
        Get budget status.
        
        Returns:
            Budget status
        """
        daily_limit = float(self._get_config_value("budget.daily_limit", 100) or 100)
        monthly_limit = float(self._get_config_value("budget.monthly_limit", 3000) or 3000)
        
        return BudgetStatus(
            daily_used=0.0,
            daily_limit=daily_limit,
            daily_percentage=0.0,
            monthly_used=0.0,
            monthly_limit=monthly_limit,
            monthly_percentage=0.0,
            alerts=["synthetic: cost ledger not wired; usage reported as zero"],
        )
    
    async def update_rate_limit(self, model: str, config: Dict[str, Any]) -> None:
        """
        Update rate limit configuration.
        
        Args:
            model: Model name
            config: Rate limit configuration
        """
        if model in self._models:
            self._models[model]["rate_limit"] = config
    
    async def get_model_stats(self, model: str) -> Dict[str, Any]:
        """按模型返回用量统计；无真实计数器时诚实不可用（禁假数）。

        Args:
            model: 模型名

        Returns:
            含 ``available`` 的统计字典；不可用时数值字段为 ``None``。
        """
        # Why: 曾硬编码 1000/990/850 等假指标，least_latency 会当成真实延迟。
        known = model in self._models
        return {
            "model": model,
            "available": False,
            "reason": "llm_model_stats_unavailable" if known else "model_not_registered",
            "requests_total": None,
            "requests_success": None,
            "requests_error": None,
            "avg_latency_ms": None,
            "tokens_input": None,
            "tokens_output": None,
            "cost_total": None,
        }
    
    # Request routing and load balancing
    
    async def select_model(self, request: Dict[str, Any]) -> str:
        """
        Select best model for request based on routing strategy.
        
        Args:
            request: Request details (prompt, max_tokens, etc.)
        
        Returns:
            Selected model name
        """
        strategy = self._get_config_value("routing.strategy", "round_robin")
        models = await self.list_models()
        enabled_models = [m for m in models if m.get("enabled", False)]
        
        if not enabled_models:
            raise ValueError("No enabled models available")
        
        if strategy == "round_robin":
            return await self._round_robin_select(enabled_models)
        elif strategy == "least_latency":
            return await self._least_latency_select(enabled_models)
        elif strategy == "cost_optimized":
            return await self._cost_optimized_select(request, enabled_models)
        elif strategy == "random":
            return await self._random_select(enabled_models)
        else:
            return enabled_models[0]["name"]
    
    async def _round_robin_select(self, models: List[Dict]) -> str:
        """Round-robin model selection."""
        if not hasattr(self, '_rr_index'):
            self._rr_index = 0
        
        model = models[self._rr_index % len(models)]
        self._rr_index += 1
        return model["name"]
    
    async def _least_latency_select(self, models: List[Dict]) -> str:
        """按测得延迟选模；无真实 latency 时回退 round_robin（禁假延迟）。

        Args:
            models: 已启用模型列表（含 name）

        Returns:
            选中的模型名
        """
        best_model = None
        best_latency = float("inf")

        for model in models:
            stats = await self.get_model_stats(model["name"])
            latency = stats.get("avg_latency_ms")
            if latency is None:
                continue
            try:
                latency_f = float(latency)
            except (TypeError, ValueError):
                continue
            if latency_f < best_latency:
                best_latency = latency_f
                best_model = model

        if best_model is None:
            # Why: 无测得延迟时不得用假数决胜；与默认 strategy 一致走 round_robin。
            return await self._round_robin_select(models)
        return best_model["name"]
    
    async def _cost_optimized_select(self, request: Dict, models: List[Dict]) -> str:
        """Select most cost-effective model for request."""
        max_tokens = request.get("max_tokens", 100)
        best_model = None
        best_cost = float('inf')
        
        for model in models:
            model_config = model.get("config", {})
            cost_per_1k_tokens = model_config.get("cost_per_1k_tokens", 0.01)
            estimated_cost = (max_tokens / 1000) * cost_per_1k_tokens
            
            if estimated_cost < best_cost:
                best_cost = estimated_cost
                best_model = model
        
        return best_model["name"] if best_model else models[0]["name"]
    
    async def _random_select(self, models: List[Dict]) -> str:
        """Random model selection."""
        import random
        model = random.choice(models)
        return model["name"]
    
    async def register_model(self, name: str, config: Dict[str, Any]) -> None:
        """
        Register a new model or update existing one.
        
        Args:
            name: Model name
            config: Model configuration
        """
        self._models[name] = {
            "name": name,
            "enabled": config.get("enabled", True),
            "config": config,
            "rate_limit": config.get("rate_limit", {}),
            "cost_per_1k_tokens": config.get("cost_per_1k_tokens", 0.01)
        }
    
    async def enable_model(self, name: str) -> bool:
        """
        Enable a model.
        
        Args:
            name: Model name
        
        Returns:
            True if successful
        """
        if name in self._models:
            self._models[name]["enabled"] = True
            return True
        return False
    
    async def disable_model(self, name: str) -> bool:
        """
        Disable a model.
        
        Args:
            name: Model name
        
        Returns:
            True if successful
        """
        if name in self._models:
            self._models[name]["enabled"] = False
            return True
        return False
    
    async def route_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Route request to appropriate model with fallback.
        
        Args:
            request: Request details
        
        Returns:
            Routing result with model selection
        """
        try:
            selected_model = await self.select_model(request)
            
            return {
                "success": True,
                "model": selected_model,
                "fallback_models": await self._get_fallback_models(selected_model),
                "routing_strategy": self._get_config_value("routing.strategy", "round_robin")
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "fallback_models": []
            }
    
    async def _get_fallback_models(self, primary_model: str) -> List[str]:
        """Get fallback models for a primary model."""
        models = await self.list_models()
        fallback_models = []
        
        for model in models:
            if model["name"] != primary_model and model.get("enabled", False):
                fallback_models.append(model["name"])
        
        return fallback_models
    
    async def get_routing_stats(self) -> Dict[str, Any]:
        """返回路由配置与模型计数；请求计数无探针时诚实不可用。

        Returns:
            路由统计；请求类字段在无计数器时为 ``None`` 且 ``available=false``。
        """
        # Why: 曾硬编码 15234/12/5 假吞吐，仪表盘会当成真实路由量。
        return {
            "strategy": self._get_config_value("routing.strategy", "round_robin"),
            "total_models": len(self._models),
            "enabled_models": sum(1 for m in self._models.values() if m.get("enabled", False)),
            "available": False,
            "reason": "llm_routing_counters_unavailable",
            "total_requests_routed": None,
            "routing_errors": None,
            "fallback_activations": None,
        }