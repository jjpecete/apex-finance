# New API Endpoints Contract

## GET /api/llm/status

Returns the LLM pipeline results from the most recent pipeline cycle.

### Response 200

```json
{
  "cb_classification": {
    "label": "hawkish",
    "score": 0.35,
    "confidence": 0.82,
    "sentences": [
      {
        "sentence": "The Committee decided to maintain the target range...",
        "label": "neutral",
        "confidence": 0.91
      },
      {
        "sentence": "Inflation remains elevated above our 2 percent objective...",
        "label": "hawkish",
        "confidence": 0.87
      }
    ]
  },
  "sentiment_details": [
    {
      "headline": "Oil jumps above $78 helped by reported attack on Bahrain facility",
      "score": 0.6334,
      "label": "positive"
    }
  ],
  "sentiment_aggregate": 0.6334,
  "self_consistency": {
    "label": "hawkish",
    "score": 0.35,
    "confidence": 1.0,
    "agreement": 1.0,
    "n_runs": 3,
    "passed": true
  },
  "confidence_modulation": {
    "base_confidence": 0.65,
    "adjustment": 0.045,
    "final_confidence": 0.695,
    "cb_contribution": 0.021,
    "sentiment_contribution": 0.028,
    "consistency_contribution": 0.045,
    "skipped": false,
    "skip_reason": null
  },
  "models_loaded": ["FOMC-RoBERTa", "FinBERT"],
  "timestamp": "2026-03-05T17:28:10Z"
}
```

### Response 200 (no LLM data available)

```json
{
  "cb_classification": null,
  "sentiment_details": [],
  "sentiment_aggregate": null,
  "self_consistency": null,
  "confidence_modulation": null,
  "models_loaded": [],
  "timestamp": null
}
```

---

## GET /api/pipeline/last-cycle

Returns the full pipeline stage breakdown from the most recent cycle.

### Response 200

```json
{
  "timestamp": "2026-03-05T17:28:00Z",
  "duration_seconds": 10.28,
  "signals_generated": 0,
  "stages": [
    {
      "name": "data_ingestion",
      "status": "completed",
      "duration_ms": 5230,
      "outputs": {
        "candles_h1": 500,
        "candles_h4": 127,
        "candles_d": 500,
        "headlines_fetched": 1,
        "calendar_events": 118,
        "macro_indicators": 6,
        "cross_asset_prices": 6,
        "cot_report": true
      },
      "filter_reason": null
    },
    {
      "name": "regime_detection",
      "status": "completed",
      "duration_ms": 150,
      "outputs": {
        "regime": "uncertain",
        "confidence": 0.50,
        "adx": 46.55,
        "di_spread": 35.29,
        "bb_width_pct": 72.22,
        "hmm_state": null,
        "detectors_agree": true
      },
      "filter_reason": null
    },
    {
      "name": "strategy_selection",
      "status": "completed",
      "duration_ms": 1,
      "outputs": {
        "active": ["event_driven"],
        "excluded": [
          {
            "strategy": "trend_following",
            "reason": "Regime is UNCERTAIN, requires TRENDING"
          },
          {
            "strategy": "mean_reversion",
            "reason": "Regime is UNCERTAIN, requires RANGING"
          }
        ]
      },
      "filter_reason": null
    },
    {
      "name": "signal_generation",
      "status": "filtered",
      "duration_ms": 2,
      "outputs": {
        "candidates_evaluated": 1,
        "candidates_produced": 0,
        "details": [
          {
            "strategy": "event_driven",
            "result": "no_pending_event"
          }
        ]
      },
      "filter_reason": "No strategies produced candidates"
    },
    {
      "name": "meta_labeling",
      "status": "skipped",
      "duration_ms": 0,
      "outputs": {},
      "filter_reason": "No candidates to evaluate"
    },
    {
      "name": "llm_modulation",
      "status": "skipped",
      "duration_ms": 0,
      "outputs": {},
      "filter_reason": "No candidates to modulate"
    },
    {
      "name": "position_sizing",
      "status": "skipped",
      "duration_ms": 0,
      "outputs": {},
      "filter_reason": "No candidates to size"
    }
  ]
}
```

### Response 200 (no cycle run yet)

```json
{
  "timestamp": null,
  "duration_seconds": null,
  "signals_generated": 0,
  "stages": []
}
```

---

## Existing Endpoints Used (no changes needed)

| Endpoint | Method | Used By |
|----------|--------|---------|
| /api/health | GET | Connection status |
| /api/portfolio/status | GET | Portfolio card |
| /api/signals | GET | Signal list |
| /api/signals/{id} | GET | Signal detail |
| /api/signals/{id}/approve | POST | Signal actions |
| /api/signals/{id}/reject | POST | Signal actions |
| /api/market/regime | GET | Regime indicator |
| /api/market/candles | GET | Price chart |
| /api/market/indicators | GET | Chart overlays |
| /api/macro/context | GET | Macro panel |
| /api/macro/calendar | GET | Calendar (DB) |
| /api/macro/calendar/live | GET | Calendar (live) |
| /api/macro/news | GET | News feed |
| /api/macro/sentiment | GET | Sentiment panel |
| /api/macro/cot | GET | COT display |
| /api/cross-asset | GET | Cross-asset grid |
| /api/config/strategies | GET | Strategy list |
| /api/config/trust-weights | GET | Trust weights |
| /api/pipeline/trigger | POST | Pipeline control |
| /api/stream | GET (SSE) | Real-time updates |
