---
doc_type: Reference
---

# 总览模块

> 平台健康状态总览、告警中心、快速导航入口

---

## 0. 文档性质说明（To‑Be）

本页面描述的是“总览模块”的**目标交互与信息结构**（To‑Be）。  
当前实现以代码 + `AIPLAT_CAPABILITIES.md` 为准；历史 As‑Is 对照见 `docs/IMPLEMENTATION_STATUS.md`（stub → `_archive/`）。

## 一、模块定位

总览模块是 AI 平台管理系统的入口，提供：

- **四层架构健康状态总览**
- **资源使用概览**
- **告警摘要与处理**
- **快速导航入口**

---

## 二、功能页面

### 2.1 平台总览

**路由**：`/overview`

**功能**：
- 四层架构健康状态卡片
- 资源使用概览（GPU、内存、存储）
- 告警摘要
- 快速入口导航

**界面元素**：

```
┌─────────────────────────────────────────────────────────────────────┐
│ AI 平台总览                                      🔔 3 告警  👤 Admin  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ │
│  │ 基础设施层   │ │ 核心能力层   │ │ 平台服务层   │ │ 应用接入层   │ │
│  │    🟢 健康   │ │    🟡 部分   │ │    ⚪ 预留   │ │    ⚪ 预留   │ │
│  │    98% 可用  │ │    85% 可用  │ │              │ │              │ │
│  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘ │
│                                                                      │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │ 资源概览                                                      │  │
│  │ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐             │  │
│  │ │ GPU 使用    │ │ 内存使用    │ │ 存储使用    │             │  │
│  │ │ 12/16 卡    │ │ 45/64 GB   │ │ 2.1/4 TB    │             │  │
│  │ │ ████████░░  │ │ ██████░░░░  │ │ ██████░░░░  │             │  │
│  │ └─────────────┘ └─────────────┘ └─────────────┘             │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │ 最近告警 (3)                                          查看全部 →│  │
│  │ ┌─────────────────────────────────────────────────────────┐   │  │
│  │ │ 🔴 GPU温度过高    node-03/GPU-0    85°C    2分钟前      │   │  │
│  │ │ 🟡 内存使用率高   node-01         92%     5分钟前      │   │  │
│  │ │ 🟡 服务Pending    self-llm        1/3     10分钟前     │   │  │
│  │ └─────────────────────────────────────────────────────────┘   │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │ 快速入口                                                      │  │
│  │ [节点管理] [服务管理] [算力调度] [监控告警]                    │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

**健康状态计算规则**：

| 状态 | 图标 | 含义 |
|------|------|------|
| 健康 | 🟢 | 所有组件正常 |
| 警告 | 🟡 | 部分组件异常，不影响核心功能 |
| 异常 | 🔴 | 关键组件异常，需要立即处理 |
| 预留 | ⚪ | 层级未启用 |

---

### 2.2 告警中心

**路由**：`/alerts`

**功能**：
- 告警列表展示
- 告警详情查看
- 告警确认与处理
- 告警历史查询

**界面元素**：

```
┌─────────────────────────────────────────────────────────────────────┐
│ 告警中心                                                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  过滤条件：[全部 ▼] [严重程度 ▼] [时间范围 ▼]    [刷新] [导出]      │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ 🔴 高 │ GPU温度过高      │ node-03/GPU-0      │ 2分钟前      │   │
│  │       │ GPU温度超过85°C  │ infra              │ [确认] [详情]│   │
│  ├─────────────────────────────────────────────────────────────┤   │
│  │ 🟡 中 │ 内存使用率高     │ node-01            │ 5分钟前      │   │
│  │       │ 内存使用率92%     │ infra              │ [确认] [详情]│   │
│  ├─────────────────────────────────────────────────────────────┤   │
│  │ 🟡 中 │ 服务Pending      │ self-llm服务       │ 10分钟前     │   │
│  │       │ 1/3副本运行中     │ infra/services     │ [确认] [详情]│   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  分页：[1] [2] [3] ... [10]                          共 25 条告警   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

**告警严重程度**：

| 级别 | 标识 | 含义 |
|------|------|------|
| Critical | 🔴 高 | 需要立即处理 |
| Warning | 🟡 中 | 需要关注 |
| Info | 🔵 低 | 信息通知 |

---

## 三、API 接口

### 3.1 总览 API

```http
GET /api/dashboard/status
GET /api/dashboard/metrics
```

**响应示例**：

```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "layers": {
    "infra": {
      "status": "healthy",
      "score": 100,
      "components": {
        "database": {"status": "healthy"},
        "cache": {"status": "healthy"},
        "vector": {"status": "healthy"}
      }
    },
    "core": {"status": "active", "score": 90},
    "platform": {"status": "active", "score": 85},
    "app": {"status": "partial", "score": 40}
  },
  "overall_status": "healthy"
}
```

**资源指标（来自真实系统）**：

```json
{
  "infra": {
    "memory": {
      "total_bytes": 17179869184,
      "used_bytes": 10737418240,
      "available_bytes": 6442450944,
      "usage_percent": 62.5
    },
    "storage": {
      "total_bytes": 494780232499,
      "used_bytes": 193273528320,
      "available_bytes": 301506704179,
      "usage_percent": 39.1
    },
    "compute": {
      "gpu": {
        "type": "unified",
        "total": 1,
        "available": 1,
        "used": 1,
        "utilization_percent": 73.5,
        "memory_shared": true,
        "total_memory_bytes": 17179869184,
        "used_memory_bytes": 12461547520
      },
      "cpu": {
        "count_physical": 8,
        "count_logical": 8,
        "usage_percent": 25.3
      }
    }
  }
}
```

### 3.2 告警 API

```http
GET /api/alerts?severity=critical&limit=20
```

**响应示例**：

```json
{
  "alerts": [
    {
      "id": "alert-001",
      "severity": "critical",
      "title": "GPU温度过高",
      "description": "GPU温度超过85°C",
      "source": "node-03/GPU-0",
      "layer": "infra",
      "component": "nodes",
      "timestamp": "2024-01-15T10:30:00Z",
      "status": "firing"
    }
  ],
  "total": 25,
  "page": 1,
  "pageSize": 20
}
```

---

## 四、适配器层

总览模块通过适配器层连接各层：

```
┌─────────────────────────────────────────────────────────────────────┐
│                         总览模块                                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                    DashboardAggregator                        │   │
│  │                    (聚合各层状态数据)                          │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                      │
│         ┌────────────────────┼────────────────────┐                │
│         │                    │                    │                │
│         ▼                    ▼                    ▼                │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐           │
│  │InfraAdapter │    │CoreAdapter  │    │PlatformAdapter│   ...     │
│  │(基础设施)   │    │(核心能力)   │    │(平台服务)   │           │
│  └─────────────┘    └─────────────┘    └─────────────┘           │
│         │                    │                    │                │
│         ▼                    ▼                    ▼                │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐           │
│  │aiPlat-infra │    │aiPlat-core │    │aiPlat-platform│   ...      │
│  │(Layer 0)   │    │(Layer 1)   │    │(Layer 2)   │           │
│  └─────────────┘    └─────────────┘    └─────────────┘           │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

**适配器职责**：

| 适配器 | 连接层级 | 职责 |
|--------|----------|------|
| InfraAdapter | Layer 0 | 获取基础设施层健康状态、资源指标 |
| CoreAdapter | Layer 1 | 获取核心能力层健康状态、Agent/Skill状态 |
| PlatformAdapter | Layer 2 | 获取平台服务层健康状态、API指标 |
| AppAdapter | Layer 3 | 获取应用接入层健康状态、渠道状态 |

---

## 五、实现文件

### 前端

| 文件 | 功能 |
|------|------|
| `frontend/src/pages/Overview/Overview.tsx` | 平台总览页面 |
| `frontend/src/pages/Alerts/Alerts.tsx` | 告警中心页面 |
| `frontend/src/services/apiClient.ts（dashboardApi）` | 总览 API 服务 |
| `frontend/src/services/apiClient.ts（alertingApi）` | 告警 API 服务 |

### 后端

| 文件 | 功能 |
|------|------|
| `management/api/dashboard.py` | Dashboard API 路由 |
| `management/api/alerting.py` | 告警 API 路由 |
| `management/dashboard/aggregator.py` | 状态聚合器 |
| `management/dashboard/infra_adapter.py` | 基础设施层适配器（真实数据） |
| `management/dashboard/core_adapter.py` | 核心能力层适配器 |
| `management/dashboard/platform_adapter.py` | 平台服务层适配器 |
| `management/dashboard/app_adapter.py` | 应用接入层适配器 |
| `management/dashboard/service_detector.py` | 服务检测器（检测PostgreSQL/Redis/Milvus/RabbitMQ/Ollama等） |
| `management/dashboard/system_info.py` | 系统信息采集（CPU/GPU/内存/存储） |

**InfraAdapter 真实数据检测**：

```
┌─────────────────────────────────────────────────────────────────────┐
│                         InfraAdapter                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐  │
│  │  PostgreSQL     │    │  Redis          │    │  Milvus        │  │
│  │  端口检测+连接  │    │  端口检测+INFO   │    │  端口检测       │  │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘  │
│                                                                      │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐  │
│  │  RabbitMQ       │    │  Ollama         │    │  Network        │  │
│  │  端口检测       │    │  端口检测+模型  │    │  psutil连接统计 │  │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘  │
│                                                                      │
│  ┌─────────────────┐    ┌─────────────────┐                         │
│  │  Storage        │    │  Memory/GPU     │                         │
│  │  shutil磁盘统计 │    │  psutil系统信息 │                         │
│  └─────────────────┘    └─────────────────┘                         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

**健康状态计算**：

各组件根据实际运行状态返回：
- `healthy`: 服务正常运行
- `degraded`: 服务部分功能受限（如GPU未检测到）
- `unhealthy`: 服务未运行或不可用

Dashboard分数基于所有组件状态计算平均值（healthy=100, degraded=50, unhealthy=0）。

---

## 六、配置说明

### 健康检查配置

```yaml
# config/management.yaml
management:
  layers:
    infra:
      endpoint: "http://localhost:8001"
      enabled: true
      health_check_interval: 60
    core:
      endpoint: "http://localhost:8002"
      enabled: true
    platform:
      endpoint: "http://localhost:8003"
      enabled: false
    app:
      endpoint: "http://localhost:8004"
      enabled: false
```

### 告警规则配置

```yaml
# config/alerts.yaml
alerts:
  rules:
    - name: gpu_temperature_high
      condition: "gpu_temperature > 85"
      severity: critical
      duration: 60
      
    - name: memory_usage_high
      condition: "memory_usage > 90"
      severity: warning
      duration: 300
      
    - name: service_pending
      condition: "service_ready_replicas < service_replicas"
      severity: warning
      duration: 120
```

---

## 七、相关文档

- [基础设施层管理](./infra/index.md)
- [节点管理](./infra/nodes.md)
- [服务管理](./infra/services.md)
- [监控告警](./infra/monitoring.md)

---

*最后更新:2026-04-13
**版本**：v2.1
