/* ------------------------------------------------------------------ */
/*  APEX Command Center — API response types                          */
/* ------------------------------------------------------------------ */

// Portfolio
export interface PortfolioSnapshot {
  balance: string;
  nav: string;
  unrealized_pl: string;
  drawdown_pct: string;
  max_drawdown_pct: string;
  open_trade_count: number;
  cppi_multiplier: string;
  aggregate_risk_pct: string;
  updated_at: string;
}

// Signals
export interface ComponentScores {
  technical: string;
  macro: string;
  sentiment: string;
  cross_asset: string;
  meta_label: string;
  llm_modulation: string;
}

export interface Signal {
  id: string;
  timestamp: string;
  direction: "LONG" | "SHORT";
  entry_price: string;
  stop_loss: string;
  take_profit: string;
  confidence: string;
  regime: string;
  status: "generated" | "approved" | "rejected";
  strategy_id: string;
  timeframe: string;
  risk_reward_ratio: string;
  expected_value: string;
  component_scores: ComponentScores;
  expiry: string | null;
}

// Market regime
export interface MarketRegime {
  pair: string;
  regime: "trending" | "ranging" | "volatile" | "uncertain";
  confidence: string;
  adx_value: string;
  hmm_state: number | null;
  detectors_agree: boolean;
  updated_at: string;
}

// Candle / OHLCV
export interface Candle {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
}

// Technical indicators
export interface TechnicalIndicators {
  rsi_14: string;
  macd_line: string;
  macd_signal: string;
  macd_histogram: string;
  ema_50: string;
  ema_200: string;
  bb_upper: string;
  bb_middle: string;
  bb_lower: string;
  bb_width: string;
  atr_14: string;
  adx_14: string;
  stoch_k: string;
  stoch_d: string;
  donchian_high: string | null;
  donchian_low: string | null;
}

// Macro
export interface MacroContext {
  fed_funds_rate: string | null;
  ecb_deposit_rate: string | null;
  rate_differential: string | null;
  us_cpi_yoy: string | null;
  eu_cpi_yoy: string | null;
  us_gdp_qoq: string | null;
  eu_gdp_qoq: string | null;
  updated_at: string | null;
}

// Calendar
export interface CalendarEvent {
  event_time: string;
  country: string;
  event_name: string;
  impact: "High" | "Medium" | "Low";
  actual: string | null;
  forecast: string | null;
  previous: string | null;
}

export interface LiveCalendarEvent {
  title: string;
  country: string;
  date: string;
  impact: string;
  forecast: string;
  previous: string;
}

// News & sentiment
export interface NewsArticle {
  published_at: string;
  headline: string;
  summary: string | null;
  source: string | null;
  sentiment_score: string | null;
}

export interface SentimentSummary {
  pair: string;
  long_pct: string | null;
  short_pct: string | null;
  total_positions: number | null;
  news_sentiment: string | null;
  news_sentiment_label: string | null;
  cot_net_speculative: number | null;
  cot_pct_52w: string | null;
  updated_at: string | null;
}

export interface COTReport {
  instrument: string;
  report_date: string;
  net_speculative: number | null;
  net_spec_pct_52w: string | null;
  long_positions: number | null;
  short_positions: number | null;
}

// Cross-asset
export interface CrossAssetData {
  dxy: string | null;
  us10y: string | null;
  de10y: string | null;
  xau_usd: string | null;
  sp500_return_mtd: string | null;
  stoxx600_return_mtd: string | null;
  vrp_zscore: string | null;
  updated_at: string;
}

// Strategy configuration
export interface StrategyConfig {
  id: string;
  name: string;
  type: string;
  parameters: Record<string, unknown>;
  regime_filter: string[];
}

export interface TrustWeightsConfig {
  technical: number;
  macro: number;
  cross_asset: number;
  sentiment: number;
}

// LLM pipeline
export interface CBClassification {
  label: "hawkish" | "dovish" | "neutral";
  score: number;
  confidence: number;
  sentences: { sentence: string; label: string; confidence: number }[];
}

export interface SentimentDetail {
  headline: string;
  score: number;
  label: "positive" | "negative" | "neutral";
}

export interface SelfConsistencyResult {
  label: string;
  score: number;
  confidence: number;
  agreement: number;
  n_runs: number;
  passed: boolean;
}

export interface ConfidenceModulation {
  base_confidence: number;
  adjustment: number;
  final_confidence: number;
  cb_contribution: number;
  sentiment_contribution: number;
  consistency_contribution: number;
  skipped: boolean;
  skip_reason: string | null;
}

export interface LLMPipelineStatus {
  cb_classification: CBClassification | null;
  sentiment_details: SentimentDetail[];
  sentiment_aggregate: number | null;
  self_consistency: SelfConsistencyResult | null;
  confidence_modulation: ConfidenceModulation | null;
  models_loaded: string[];
  timestamp: string | null;
}

// Pipeline cycle
export type PipelineStageOutputs = Record<string, unknown>;

export interface PipelineStage {
  name: string;
  status: "completed" | "filtered" | "skipped" | "error";
  duration_ms: number;
  outputs: PipelineStageOutputs;
  filter_reason: string | null;
}

export interface PipelineCycleReport {
  timestamp: string | null;
  duration_seconds: number | null;
  signals_generated: number;
  stages: PipelineStage[];
}

// Health
export interface HealthStatus {
  status: string;
  database: string;
  scheduler: string;
}

// Backtest
export interface BacktestTrade {
  entry_time: string;
  exit_time: string;
  direction: string;
  entry_price: string;
  exit_price: string;
  pnl_pips: string;
  duration_hours: number;
}

export interface BacktestEquityPoint {
  time: string;
  pnl: number;
}

export interface BacktestStrategyResult {
  strategy_id: string;
  total_return: string | null;
  sharpe_ratio: string | null;
  max_drawdown: string | null;
  win_rate: string | null;
  profit_factor: string | null;
  num_trades: number;
  avg_trade_duration_hours: number;
  windows: BacktestWindowResult[];
  trades: BacktestTrade[];
  equity_curve: BacktestEquityPoint[];
}

export interface BacktestWindowResult {
  window_id: number;
  train_start: string;
  train_end: string;
  test_start: string;
  test_end: string;
  sharpe_ratio: string | null;
  max_drawdown: string | null;
  num_trades: number;
}

export interface BacktestCandleData {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface BacktestResponse {
  status: string;
  duration_seconds: number;
  results: BacktestStrategyResult[];
  candles: BacktestCandleData[];
}
