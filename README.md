# OpenCode Real-Life Hedging Recommendation Service

基于 OpenCode Server 的现实风险对冲推荐系统。

用户输入职业背景、收入来源、成本结构和日常担忧，系统识别其现实风险暴露，拆分为多个风险主题，并在 Polymarket 中寻找可用于 **direct hedge** 和 **indirect hedge** 的预测市场标的。

## 核心能力

- 从职业与日常担忧中提取风险主题
- 为每个风险主题寻找 direct hedge / indirect hedge 市场
- 按风险主题分组输出推荐结果
- 用 WebSocket 实时推送分析和推荐过程

## 项目结构

```text
opencode-agent/
├── src/                         # FastAPI 服务源码
│   ├── main.py                  # 入口
│   ├── orchestrator.py          # 工作流编排
│   ├── opencode_client.py       # OpenCode API 封装
│   ├── ws_handler.py            # WebSocket 处理
│   ├── config.py                # 配置
│   ├── mcp_server/
│   │   └── polymarket.py        # Polymarket MCP 搜索与筛选
│   ├── db/
│   │   └── models.py            # 对冲分析记录模型
│   └── auth/
│       └── polymarket_oauth.py
├── tests/                       # 单元测试
├── opencode-server/             # 业务 OpenCode Server 配置
│   ├── opencode.json
│   └── .opencode/agents/
│       ├── analyzer.md          # 风险画像分析员
│       ├── searcher.md          # 对冲搜索员
│       └── recommender.md       # 对冲推荐员
└── docs/superpowers/
    ├── specs/
    └── plans/
```

## 架构

```text
FastAPI (:8000)
  -> WebSocket Handler
  -> Orchestrator
  -> Business OpenCode Server (:4097)
      -> analyzer (risk-profiler)
      -> searcher (hedge-searcher)
      -> recommender (hedge-recommender)
      -> polymarket MCP
```

## 启动顺序

### 1. 启动业务 OpenCode Server

```bash
cd /work/opencode-agent/opencode-server
opencode serve --port 4097
```

### 2. 启动 FastAPI 服务

```bash
cd /work/opencode-agent
uv run python -m src.main
```

## WebSocket 请求示例

```json
{
  "type": "recommend",
  "request_id": "req-001",
  "profile": {
    "occupation": "Uber司机",
    "income_source": "每天接单收入",
    "cost_structure": ["油费", "车辆维护"],
    "concerns": ["油价上涨", "订单减少"],
    "risk_preference": "保守"
  }
}
```

兼容旧格式：

```json
{
  "type": "recommend",
  "request_id": "req-002",
  "user_profile": "我是 Uber 司机，最担心油价上涨和订单减少。"
}
```

## WebSocket 返回事件

```json
{ "type": "step_start", "step": "analyzer", "request_id": "uuid" }
{ "type": "step_complete", "step": "searcher", "result": "...", "request_id": "uuid" }
{ "type": "recommendation", "request_id": "uuid", "grouped": { "risk_topics": [...] } }
{ "type": "error", "request_id": "uuid", "message": "..." }
```

## 设计文档

- 当前产品设计：`docs/superpowers/specs/2026-04-26-real-life-hedging-design.md`
- 当前实施计划：`docs/superpowers/plans/2026-04-26-real-life-hedging-implementation.md`

## 测试

```bash
uv run python -m pytest tests/ -q
uv run ruff check src/ tests/
```
