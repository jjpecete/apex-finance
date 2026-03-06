"""Pydantic settings loaded from YAML config + environment variables."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings

# Load .env into process environment so nested BaseSettings subclasses
# (OandaSettings, DatabaseSettings, etc.) can read their values.
load_dotenv()


def _load_yaml_config(path: Path | None = None) -> dict[str, Any]:
    """Load strategy and system configuration from YAML file."""
    if path is None:
        path = Path(__file__).parent.parent.parent / "config" / "default.yaml"
    if not path.exists():
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


class OandaSettings(BaseSettings):
    """OANDA API configuration."""

    api_key: str = Field(alias="OANDA_API_KEY", default="")
    account_id: str = Field(alias="OANDA_ACCOUNT_ID", default="")
    base_url: str = "https://api-fxpractice.oanda.com/v3"
    rate_limit: int = 100  # requests per second


class DatabaseSettings(BaseSettings):
    """Database configuration."""

    url: str = Field(alias="DATABASE_URL", default="postgresql://apex:apex@localhost:5432/apex")


class ApiKeySettings(BaseSettings):
    """External API keys."""

    fred_api_key: str = Field(alias="FRED_API_KEY", default="")
    finnhub_api_key: str = Field(alias="FINNHUB_API_KEY", default="")
    nasdaq_data_link_api_key: str = Field(alias="NASDAQ_DATA_LINK_API_KEY", default="")
    myfxbook_email: str = Field(alias="MYFXBOOK_EMAIL", default="")
    myfxbook_password: str = Field(alias="MYFXBOOK_PASSWORD", default="")
    cftc_app_token: str = Field(alias="CFTC_APP_TOKEN", default="")


class StrategyAConfig(BaseSettings):
    """Strategy A (Trend-Following) parameters."""

    donchian_period: int = 20
    adx_threshold: int = 25
    adx_period: int = 14
    atr_period: int = 14
    sl_atr_multiplier: float = 2.0
    tp_atr_multiplier: float = 4.0
    time_stop_days: int = 5
    trailing_stop_atr: float = 1.0
    trailing_trigger_atr: float = 2.0
    vol_target: float = 0.04  # 4% annualized
    min_rr: float = 2.0


class StrategyBConfig(BaseSettings):
    """Strategy B (Mean-Reversion) parameters."""

    bb_period: int = 20
    bb_std: float = 2.0
    rsi_period: int = 14
    rsi_oversold: int = 30
    rsi_overbought: int = 70
    stochastic_period: int = 14
    stochastic_smooth_k: int = 3
    stochastic_smooth_d: int = 3
    sl_atr_multiplier: float = 1.0
    time_stop_days: int = 2
    vol_target: float = 0.03  # 3% annualized
    min_rr: float = 1.5


class StrategyCConfig(BaseSettings):
    """Strategy C (Event-Driven) parameters."""

    tier1_threshold: float = 0.75  # SD for FOMC, NFP, ECB
    tier2_threshold: float = 1.0  # SD for CPI, PMI, Retail Sales
    window_min_minutes: int = 5
    window_max_hours: int = 3
    negative_surprise_boost: float = 1.20  # +20% for negative surprises
    sl_atr_multiplier: float = 1.5
    tp_atr_multiplier: float = 3.0
    time_stop_hours: int = 3
    vol_target: float = 0.03  # 3% annualized
    min_rr: float = 2.0


class RiskConfig(BaseSettings):
    """Risk management parameters."""

    max_risk_per_trade: Decimal = Decimal("0.015")  # 1.5%
    max_aggregate_risk: Decimal = Decimal("0.03")  # 3%
    max_concurrent_trades: int = 3
    portfolio_vol_target: float = 0.10  # 10% annualized
    ewma_lambda: float = 0.94
    kelly_min: float = 0.25
    kelly_max: float = 0.50

    # CPPI graduated drawdown levels
    cppi_level_1_dd: float = 0.03  # 3% → 75% capacity
    cppi_level_1_mult: float = 0.75
    cppi_level_2_dd: float = 0.05  # 5% → 50% capacity
    cppi_level_2_mult: float = 0.50
    cppi_level_3_dd: float = 0.10  # 10% → 25% capacity
    cppi_level_3_mult: float = 0.25
    cppi_halt_dd: float = 0.15  # 15% → halt trading

    # Correlation circuit breaker
    correlation_pairwise_threshold: float = 0.70
    correlation_pairwise_reduction: float = 0.30
    correlation_pca_threshold: float = 0.50
    correlation_pca_reduction: float = 0.40

    # Carry overlay
    carry_overlay_min: float = 0.80
    carry_overlay_max: float = 1.20

    @field_validator("max_risk_per_trade", "max_aggregate_risk", mode="before")
    @classmethod
    def _coerce_decimal(cls, v: Any) -> Decimal:
        return Decimal(str(v))


class LLMConfig(BaseSettings):
    """LLM and model configuration."""

    self_consistency_runs: int = 3
    self_consistency_temperature: float = 0.3
    self_consistency_min_agreement: float = 0.60
    max_modulation: float = 0.15
    meta_label_threshold: float = 0.50
    fomc_roberta_model: str = "gtfintechlab/FOMC-RoBERTa"
    finbert_model: str = "ProsusAI/finbert"
    fin_e5_model: str = "intfloat/e5-large-v2"


class TrustWeightsConfig(BaseSettings):
    """Analyst trust weight configuration."""

    technical: float = 0.25
    macro: float = 0.35
    cross_asset: float = 0.20
    sentiment: float = 0.20
    adjustment_step: float = 0.10  # ±10% per trade


class ApiSettings(BaseSettings):
    """API server configuration."""

    host: str = Field(alias="API_HOST", default="0.0.0.0")
    port: int = Field(alias="API_PORT", default=8000)
    cors_origins: str = Field(alias="CORS_ORIGINS", default="http://localhost:3000")


class TwelveDataSettings(BaseSettings):
    """Twelve Data API configuration."""

    api_key: str = Field(alias="TWELVE_DATA_API_KEY", default="")
    poll_interval: int = Field(alias="TWELVE_DATA_POLL_INTERVAL", default=8)
    daily_limit: int = Field(alias="TWELVE_DATA_DAILY_LIMIT", default=800)


class SchedulerConfig(BaseSettings):
    """Scheduler configuration."""

    # 4H candle close times (UTC hours)
    scheduled_hours: list[int] = [0, 4, 8, 12, 16, 20]
    event_poll_interval_minutes: int = 5
    # Weekend exclusion (Friday 22:00 UTC to Sunday 22:00 UTC)
    weekend_start_day: int = 4  # Friday
    weekend_start_hour: int = 22
    weekend_end_day: int = 6  # Sunday
    weekend_end_hour: int = 22


class Settings(BaseSettings):
    """Root settings container."""

    oanda: OandaSettings = Field(default_factory=OandaSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    api_keys: ApiKeySettings = Field(default_factory=ApiKeySettings)
    strategy_a: StrategyAConfig = Field(default_factory=StrategyAConfig)
    strategy_b: StrategyBConfig = Field(default_factory=StrategyBConfig)
    strategy_c: StrategyCConfig = Field(default_factory=StrategyCConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    trust_weights: TrustWeightsConfig = Field(default_factory=TrustWeightsConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
    api: ApiSettings = Field(default_factory=ApiSettings)
    twelve_data: TwelveDataSettings = Field(default_factory=TwelveDataSettings)

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @classmethod
    def from_yaml(cls, path: Path | None = None) -> Settings:
        """Load settings from YAML config, with env vars taking precedence."""
        yaml_config = _load_yaml_config(path)
        # Filter to only known fields to avoid pydantic validation errors
        known = set(cls.model_fields.keys())
        filtered = {k: v for k, v in yaml_config.items() if k in known}
        return cls(**filtered)
