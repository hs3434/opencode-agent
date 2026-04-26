# Real-Life Hedging Recommendation API

## Base URL

```
ws://{host}:8000/ws/{customer_id}
```

本服务是一个基于 WebSocket 的多智能体推荐系统，用于将用户的职业/生活风险映射到 Polymarket 预测市场，实现现实风险对冲。

---

## 连接

### WebSocket Endpoint

```
WS /ws/{customer_id}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `customer_id` | string | 是 | 客户唯一标识，用于路由和会话隔离 |

连接建立后，双方通过 JSON 消息进行通信。

---

## 客户端 → 服务端 消息

### 1. 推荐请求（推荐）

```json
{
  "type": "recommend",
  "request_id": "req-abc123",
  "profile": {
    "occupation": "Uber司机",
    "income_source": "每天接单收入",
    "cost_structure": ["油费", "车辆维护"],
    "concerns": ["油价上涨", "订单减少"],
    "risk_preference": "保守"
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | string | 是 | 固定为 `"recommend"` |
| `request_id` | string | 否 | 请求唯一标识，不提供则自动生成 |
| `profile` | object | 是* | 结构化用户画像（推荐） |
| `user_profile` | string | 是* | 自由文本用户画像（二选一） |

**`profile` 字段说明：**

| 子字段 | 类型 | 说明 |
|--------|------|------|
| `occupation` | string | 职业 |
| `income_source` | string | 收入来源 |
| `cost_structure` | string[] | 成本结构（如 ["油费", "车辆维护"]） |
| `concerns` | string[] | 关注的风险（如 ["油价上涨", "订单减少"]） |
| `risk_preference` | string | 风险偏好（如 "保守"、"激进"、"平衡"） |

**兼容旧格式（`user_profile` 自由文本）：**

```json
{
  "type": "recommend",
  "request_id": "req-abc123",
  "user_profile": "我是Uber司机，主要担心油价上涨和订单减少"
}
```

### 2. Ping

```json
{ "type": "ping" }
```

服务端将回复 `{ "type": "pong" }`。

---

## 服务端 → 客户端 消息

### 1. 步骤开始

```json
{
  "type": "step_start",
  "step": "analyzer",
  "request_id": "req-abc123"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `step` | string | 阶段名称：`analyzer` / `searcher` / `recommender` |
| `request_id` | string | 对应原始请求 ID |

### 2. 步骤完成

```json
{
  "type": "step_complete",
  "step": "analyzer",
  "result": "{...JSON 字符串...}",
  "request_id": "req-abc123"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `step` | string | 阶段名称 |
| `result` | string | 该阶段原始输出（JSON 字符串，需自行 JSON.parse） |

**各阶段 `result` 内容：**

#### `analyzer` (风险画像分析)

```json
{
  "risk_topics": [
    {
      "name": "油费成本上涨风险",
      "severity": "high",
      "why_it_matters": "油费是Uber司机最大的可变成本...",
      "hedge_directions": ["选择新能源车降低油耗", "参加平台油费补贴活动", "办理加油信用卡获取返现", "建立油价波动储备金"]
    }
  ]
}
```

#### `searcher` (市场标的搜索)

```json
{
  "risk_topics": [
    {
      "name": "油费成本上涨风险",
      "direct_hedges": [
        {
          "market_id": "1712297",
          "title": "Will WTI Crude Oil (WTI) hit (HIGH) $120 in April?",
          "hedge_type": "direct",
          "correlation_strength": "strong",
          "hedge_reason": "油价上涨直接增加司机油费成本..."
        }
      ],
      "indirect_hedges": []
    }
  ]
}
```

#### `recommender` (分组推荐)

```json
{
  "risk_topics": [
    {
      "name": "油费成本上涨风险",
      "recommendation_summary": "油价期货看涨市场可直接对冲油价飙升风险...",
      "recommended_direct_hedges": [
        {
          "market_id": "1712297",
          "question": "Will WTI Crude Oil (WTI) hit (HIGH) $120 in April?",
          "price_YES": "0.077",
          "price_NO": "0.923",
          "correlation_strength": "strong",
          "hedge_reason": "油价每上涨1元/升，月度油费支出增加数百元...",
          "recommended_position": "小额买入Yes（保守仓位，不超过总对冲预算的30%）",
          "liquidity": "118871.99"
        }
      ],
      "recommended_indirect_hedges": [],
      "rejected_candidates_reason": "更高油价门槛（$140-$200）的概率过低..."
    }
  ],
  "overall_notes": "1. 总对冲预算建议：保守型投资者将对冲支出控制在..."
}
```

### 3. 推荐结果（最终）

```json
{
  "type": "recommendation",
  "request_id": "req-abc123",
  "preferences": "{...analyzer JSON...}",
  "recommendations": "{...searcher JSON...}",
  "reasoning": "{...recommender JSON...}",
  "grouped": {
    "risk_profile": {...},
    "risk_topics": [...],
    "overall_notes": "..."
  },
  "db_record_id": "uuid-string"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `preferences` | string | analyzer 输出（JSON 字符串） |
| `recommendations` | string | searcher 输出（JSON 字符串） |
| `reasoning` | string | recommender 输出（JSON 字符串） |
| `grouped` | object | 解析后的结构化数据（方便前端直接使用） |
| `db_record_id` | string | 数据库记录 ID |

### 4. 错误

```json
{
  "type": "error",
  "request_id": "req-abc123",
  "message": "错误描述"
}
```

---

## 数据结构

### Risk Topic（风险主题）

```typescript
interface RiskTopic {
  name: string;              // 风险名称，如 "油费成本上涨风险"
  severity: string;          // 严重程度：high / medium / low
  why_it_matters: string;    // 为什么这个风险重要
  hedge_directions: string[];// 可采取的对冲方向列表
}
```

### Hedge Market（对冲市场）

```typescript
interface HedgeMarket {
  market_id: string;              // Polymarket 市场 ID
  title: string;                  // 市场问题标题
  question: string;               // 市场问题（完整文本）
  hedge_type: "direct" | "indirect";  // 直接/间接对冲
  correlation_strength: "strong" | "medium" | "weak";
  hedge_reason: string;           // 为什么这个市场能对冲该风险
  price_YES: string;              // YES 价格（概率）
  price_NO: string;               // NO 价格
  liquidity: string;              // 流动性
  recommended_position?: string;  // 推荐仓位（仅 recommender 输出）
  rejected_candidates_reason?: string; // 拒绝原因（仅 recommender 输出）
}
```

### Recommendation Result（推荐结果）

```typescript
interface RecommendationResult {
  name: string;
  recommendation_summary: string;
  recommended_direct_hedges: HedgeMarket[];
  recommended_indirect_hedges: HedgeMarket[];
  rejected_candidates_reason?: string;
}
```

---

## 完整事件流示例

```
客户端 → 服务端: {"type": "recommend", "request_id": "req-abc123", "profile": {...}}
服务端 → 客户端: {"type": "step_start", "step": "analyzer", "request_id": "req-abc123"}
服务端 → 客户端: {"type": "step_complete", "step": "analyzer", "result": "{...}", "request_id": "req-abc123"}
服务端 → 客户端: {"type": "step_start", "step": "searcher", "request_id": "req-abc123"}
服务端 → 客户端: {"type": "step_complete", "step": "searcher", "result": "{...}", "request_id": "req-abc123"}
服务端 → 客户端: {"type": "step_start", "step": "recommender", "request_id": "req-abc123"}
服务端 → 客户端: {"type": "step_complete", "step": "recommender", "result": "{...}", "request_id": "req-abc123"}
服务端 → 客户端: {"type": "recommendation", "request_id": "req-abc123", "preferences": "...", "recommendations": "...", "reasoning": "...", "grouped": {...}, "db_record_id": "..."}
```

---

## 三个阶段说明

| 阶段 | Agent | 耗时 | 输出 |
|------|-------|------|------|
| 风险分析 | risk-profiler (analyzer) | ~10-15s | 用户面临的风险主题列表 |
| 市场搜索 | hedge-searcher (searcher) | ~40-60s | 每个风险主题对应哪些 Polymarket 市场 |
| 推荐生成 | hedge-recommender (recommender) | ~40-60s | 结构化分组推荐，含仓位建议 |

总流程预计 **90-120 秒**。

---

## HTTP REST API

### 健康检查

```
GET /health
```

响应：
```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

---

## 前端集成提示

### WebSocket 连接示例（JavaScript）

```javascript
const customerId = 'user-123';
const ws = new WebSocket(`ws://localhost:8000/ws/${customerId}`);

ws.onopen = () => {
  ws.send(JSON.stringify({
    type: 'recommend',
    request_id: 'req-' + Math.random().toString(36).slice(2),
    profile: {
      occupation: 'Uber司机',
      income_source: '每天接单收入',
      cost_structure: ['油费', '车辆维护'],
      concerns: ['油价上涨', '订单减少'],
      risk_preference: '保守'
    }
  }));
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Event:', data.type, data.step || '', data.request_id);

  if (data.type === 'step_complete') {
    const parsed = JSON.parse(data.result);
    console.log('Step result:', parsed);
  }

  if (data.type === 'recommendation') {
    console.log('Final grouped result:', data.grouped);
    ws.close();
  }

  if (data.type === 'error') {
    console.error('Error:', data.message);
    ws.close();
  }
};
```

### 解析 `grouped` 字段（推荐）

`recommendation` 事件的 `grouped` 字段已解析为可直接使用的 JS 对象：

```javascript
data.grouped.risk_topics[0].recommendation_summary
data.grouped.risk_topics[0].recommended_direct_hedges[0].market_id
data.grouped.risk_topics[0].recommended_direct_hedges[0].price_YES
```

### 进度展示

可根据 `step_start` / `step_complete` 事件计算进度：

| 步骤 | step 名称 | 进度 |
|------|-----------|------|
| 1/4 | analyzer | 25% |
| 2/4 | searcher | 50% |
| 3/4 | recommender | 75% |
| 4/4 | recommendation | 100% |

---

## 测试方法

### 前置确认：服务运行状态

```bash
curl http://127.0.0.1:8000/health
```

正常响应：
```json
{"status": "healthy", "version": "0.1.0"}
```

---

### 方式 1：wscat（推荐）

```bash
# 安装
npm install -g wscat

# 连接
wscat -c ws://127.0.0.1:8000/ws/test-user-001
```

连接成功后，粘贴以下 JSON（单行），按回车发送：

```json
{"type": "recommend", "request_id": "req-test-001", "profile": {"occupation": "Uber司机", "income_source": "每天接单收入", "cost_structure": ["油费", "车辆维护"], "concerns": ["油价上涨", "订单减少"], "risk_preference": "保守"}}
```

---

### 方式 2：Python（uv 环境）

```bash
uv run python - <<'PY'
import asyncio, json, websockets

async def main():
    async with websockets.connect("ws://127.0.0.1:8000/ws/test-user-001") as ws:
        await ws.send(json.dumps({
            "type": "recommend",
            "request_id": "req-test-001",
            "profile": {
                "occupation": "Uber司机",
                "income_source": "每天接单收入",
                "cost_structure": ["油费", "车辆维护"],
                "concerns": ["油价上涨", "订单减少"],
                "risk_preference": "保守"
            }
        }))
        async for msg in ws:
            data = json.loads(msg)
            print(json.dumps(data, ensure_ascii=False, indent=2))
            if data.get("type") == "recommendation":
                break

asyncio.run(main())
PY
```

---

### 方式 3：Node.js 原生 WebSocket

```javascript
// 保存为 test-ws.js 后运行: node test-ws.js
const WebSocket = require('ws');

const ws = new WebSocket('ws://127.0.0.1:8000/ws/test-user-001');

ws.on('open', () => {
  ws.send(JSON.stringify({
    type: 'recommend',
    request_id: 'req-test-001',
    profile: {
      occupation: 'Uber司机',
      income_source: '每天接单收入',
      cost_structure: ['油费', '车辆维护'],
      concerns: ['油价上涨', '订单减少'],
      risk_preference: '保守'
    }
  }));
});

ws.on('message', (data) => {
  const msg = JSON.parse(data.toString());
  console.log('[' + msg.type + '] ' + (msg.step || '') + ' - ' + msg.request_id);
  if (msg.type === 'recommendation') {
    console.log(JSON.stringify(msg.grouped, null, 2));
    ws.close();
  }
  if (msg.type === 'error') {
    console.error('Error:', msg.message);
    ws.close();
  }
});
```

---

### 方式 4：curl（仅 HTTP 健康检查）

WebSocket 协议不支持标准 curl，但可以用 curl 确认服务存活：

```bash
curl http://127.0.0.1:8000/health
```
