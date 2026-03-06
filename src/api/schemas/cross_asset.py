"""Cross-asset data response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class EMStressResponse(BaseModel):
    """EM FX stress sub-response."""

    composite_zscore: str | None = None
    stress_flag: bool | None = None


class MonthEndFlowResponse(BaseModel):
    """Month-end flow sub-response."""

    flow_signal: str | None = None
    sp500_return_mtd: str | None = None
    stoxx600_return_mtd: str | None = None


class CrossAssetResponse(BaseModel):
    """Cross-asset context response."""

    dxy: str | None = None
    us10y: str | None = None
    de10y: str | None = None
    xau_usd: str | None = None
    sp500_return_mtd: str | None = None
    stoxx600_return_mtd: str | None = None
    vrp_zscore: str | None = None
    em_stress: EMStressResponse | None = None
    month_end_flow: MonthEndFlowResponse | None = None
    updated_at: datetime | None = None
