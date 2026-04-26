# Real-Life Hedging Recommendation Design

## Overview

This project is a real-life hedging recommendation service built on OpenCode Server and Polymarket. The system accepts a user's occupation, income source, cost structure, and daily concerns, identifies the user's real-world risk exposures, maps those exposures to hedgeable event categories, and recommends prediction market positions that may act as direct or indirect hedges.

This is not an interest-based recommendation engine. The core question is not "what markets might the user like," but "what real-world events could financially hurt this user, and what prediction markets could offset that risk?"

Examples:

- Uber driver worried about gasoline prices rising
- Restaurant owner worried about food inflation and weaker consumer demand
- Cross-border seller worried about tariffs, FX moves, and shipping disruption
- Freelancer worried about recession reducing incoming work

## Product Goal

The system should help users answer four questions:

1. What are my main real-life risk exposures?
2. Which risk themes matter most to my work and daily life?
3. What prediction markets could serve as direct hedges or substitute hedges?
4. Why does each recommended market help offset my real-world downside?

The product should support multiple simultaneous concerns and output recommendations grouped by risk theme, not as a single undifferentiated market list.

## Input Model

The service should support both structured and freeform input.

### Preferred structured input

```json
{
  "customer_id": "cust_001",
  "profile": {
    "occupation": "Uber司机",
    "income_source": "每天接单收入",
    "cost_structure": ["油费", "车辆维护"],
    "concerns": [
      "油价上涨导致利润下降",
      "订单减少导致收入不稳定"
    ],
    "risk_preference": "保守"
  }
}
```

### Supported freeform input

```text
我是 Uber 司机，平时靠接单赚钱，最担心油价上涨和订单减少。
我比较保守，希望找到能对冲这些风险的预测市场。
```

The first stage of the system may normalize freeform input into the structured model above.

## Core Product Concepts

### Real-life risk exposure

The system should derive risk exposures from the user's occupation, income dependence, cost base, and stated concerns. These exposures are the foundation for all later steps.

### Risk themes

A user may have multiple concerns at once. The system should split these into separate risk themes, such as:

- fuel cost increase
- customer demand decline
- regulation tightening
- supply chain disruption
- inflation-driven cost pressure

Recommendations should be grouped by these themes.

### Direct hedge

A direct hedge is a market whose payoff is relatively closely aligned with the user's downside risk.

Example:

- User risk: fuel prices rising
- Direct hedge candidate: a market tied to oil shocks, energy price spikes, or supply disruptions that are strongly linked to higher fuel costs

### Indirect hedge

An indirect hedge is a market that does not directly represent the user's loss source, but is still correlated with the underlying driver.

Example:

- User risk: fuel price increases hurting a rideshare driver
- Indirect hedge candidate: a geopolitical conflict market whose escalation could push oil prices higher

Every recommended market must be labeled as either `direct` or `indirect`, with an explicit correlation strength and explanation.

## Recommended System Shape

The current technical backbone can remain intact, but the business semantics should change.

### Recommended chain for MVP

```text
risk-profiler -> hedge-searcher -> hedge-recommender
```

This preserves the existing orchestrator pattern while changing the meaning of each stage.

### Stage 1: risk-profiler

Responsibility:

- read occupation, income source, cost structure, and concerns
- extract a set of risk themes
- explain why each risk matters financially
- generate hedge directions for each risk theme

Example output:

```json
{
  "risk_topics": [
    {
      "name": "燃油成本上涨",
      "severity": "high",
      "why_it_matters": "油价上涨会直接侵蚀接单利润",
      "hedge_directions": [
        "能源价格上涨",
        "地缘冲突导致原油供应紧张",
        "通胀上行"
      ]
    },
    {
      "name": "出行需求下降",
      "severity": "medium",
      "why_it_matters": "接单量下滑会降低日收入",
      "hedge_directions": [
        "经济衰退",
        "消费者支出下降",
        "失业率上升"
      ]
    }
  ]
}
```

### Stage 2: hedge-searcher

Responsibility:

- search Polymarket for each risk theme separately
- produce direct hedge candidates and indirect hedge candidates
- attach correlation strength and explanation for each market
- filter obviously unusable markets

This stage should not simply search broad interest keywords. It should derive search terms from hedge directions and risk logic.

Example output:

```json
{
  "risk_topic": "燃油成本上涨",
  "direct_hedges": [
    {
      "market_id": "...",
      "title": "...",
      "hedge_type": "direct",
      "correlation_strength": "strong",
      "reason": "该事件若发生，通常伴随能源价格上行"
    }
  ],
  "indirect_hedges": [
    {
      "market_id": "...",
      "title": "...",
      "hedge_type": "indirect",
      "correlation_strength": "medium",
      "reason": "该事件不直接代表油价，但与油价冲击来源高度相关"
    }
  ]
}
```

### Stage 3: hedge-recommender

Responsibility:

- present recommendations grouped by risk theme
- explain why each market can offset real-life downside
- explain why some candidates are not recommended
- produce overall user-facing guidance and warnings

The recommendation should not read like a generic investment summary. It should read like a hedging rationale tied to the user's actual life and work.

## Output Design

The final output should be grouped by risk theme, not merged into a single flat recommendation.

### Output structure

```json
{
  "customer_summary": {
    "occupation": "Uber司机",
    "primary_risk_style": "保守"
  },
  "risk_topics": [
    {
      "name": "燃油成本上涨",
      "severity": "high",
      "direct_hedges": [...],
      "indirect_hedges": [...],
      "recommendation_summary": "..."
    },
    {
      "name": "出行需求下降",
      "severity": "medium",
      "direct_hedges": [...],
      "indirect_hedges": [...],
      "recommendation_summary": "..."
    }
  ],
  "overall_notes": "...",
  "risk_warning": "..."
}
```

### User-facing format

```text
风险主题 1：燃油成本上涨
- 直接对冲标的
- 替代对冲标的
- 为什么它们相关
- 为什么适合/不适合该用户

风险主题 2：出行需求下降
- 直接对冲标的
- 替代对冲标的
- 注意事项
```

## Market Filtering and Scoring

The system should separate market discovery from market usefulness.

### First layer: market viability filtering

Filter out markets that are obviously poor hedging candidates:

- closed markets
- expired markets
- zero liquidity
- near-zero volume
- extreme prices that imply no meaningful uncertainty

### Second layer: hedge quality scoring

Each candidate should be scored on:

- risk relevance
- clarity of hedge logic
- liquidity
- tradability
- fit for the user's risk preference
- whether the market is direct or indirect

The system does not need a perfect quantitative model in MVP, but it should have a stable ranking logic.

## Data Model Changes

The current storage model centers on preference and recommendation text. The revised product should store hedge analysis data.

### Recommendation record should include

- occupation
- income_source
- cost_structure
- concerns
- normalized_risk_profile
- risk_topics
- direct_hedges
- indirect_hedges
- overall_recommendation
- hedge_reasoning

The durable object is no longer just a recommendation record. It is a full risk hedging analysis record.

## API and WebSocket Changes

The current WebSocket model is still suitable, but the payloads should become more structured.

### Input

```json
{
  "type": "recommend",
  "request_id": "uuid",
  "profile": {
    "occupation": "Uber司机",
    "income_source": "每天接单收入",
    "cost_structure": ["油费", "车辆维护"],
    "concerns": ["油价上涨", "订单减少"],
    "risk_preference": "保守"
  }
}
```

### Suggested output events

- `step_start` / `step_complete` may remain for transport compatibility
- payloads should include `risk_topics` and grouped hedge outputs where applicable

The important change is semantic, not transport-level.

## Architecture Impact

### Keep

- FastAPI
- WebSocket streaming
- OpenCode business server
- Polymarket MCP integration
- SQLite in development, PostgreSQL later
- sequential orchestrator pattern

### Change

- agent prompts and agent names
- intermediate data format between stages
- recommendation semantics
- database schema
- market filtering logic
- search strategy and hedge scoring logic

The system should move from:

```text
user interests -> market recommendation
```

to:

```text
real-life risk exposure -> risk themes -> hedge directions -> market mapping -> hedge recommendation
```

## MVP Scope

To keep the first implementation focused, MVP should only cover a small set of high-frequency real-world profiles.

### Initial user archetypes

- rideshare drivers
- delivery riders
- restaurant owners
- cross-border sellers
- freelancers

### Initial risk categories

- fuel and energy costs
- inflation and operating costs
- demand decline
- macro slowdown
- regulation and policy shifts
- geopolitical and supply chain disruption

## Success Criteria

Phase-one success should be judged by output quality, not by raw market count.

The MVP succeeds if:

1. the system can reliably extract multiple risk themes from user background
2. each risk theme can produce direct and indirect hedge slots
3. recommendations explain the hedge logic clearly
4. the system can responsibly say "no suitable market" when needed instead of forcing a bad recommendation

## Recommended Direction

This project should now be described as:

> A multi-agent real-life hedging recommendation system built on OpenCode Server. Users provide occupation background, income sources, cost structure, and daily concerns. The system identifies their real-world risk exposures, breaks those exposures into risk themes, and searches Polymarket for direct and indirect hedge candidates. It then returns grouped recommendations with explicit reasoning about how each market may offset real-life downside.

## Open Questions Deferred to Implementation Planning

- exact hedge scoring formula for direct vs indirect candidates
- minimum liquidity and volume thresholds per market type
- whether to persist raw MCP search output or only normalized candidates
- whether to add a dedicated `hedge-scorer` stage in a later iteration
