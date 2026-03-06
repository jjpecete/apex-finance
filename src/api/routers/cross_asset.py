"""Cross-asset data endpoint."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.deps import get_db_session
from src.api.schemas.cross_asset import (
    CrossAssetResponse,
    EMStressResponse,
    MonthEndFlowResponse,
)
from src.data.repository import (
    get_cross_asset_prices,
    get_latest_em_stress,
    get_latest_month_end_flow,
    get_latest_vrp,
)

router = APIRouter(prefix="/api", tags=["cross-asset"])


def _latest_price(session: Session, asset: str) -> str | None:
    prices = get_cross_asset_prices(session, asset, days=1)
    if prices:
        return str(prices[0].value)
    return None


@router.get("/cross-asset", response_model=CrossAssetResponse)
async def get_cross_asset(
    session: Session = Depends(get_db_session),
) -> CrossAssetResponse:
    """Return cross-asset context data."""
    dxy = _latest_price(session, "dxy")
    us10y = _latest_price(session, "us10y")
    de10y = _latest_price(session, "de10y")
    xau = _latest_price(session, "xau_usd")

    vrp = get_latest_vrp(session)
    em = get_latest_em_stress(session)
    flow = get_latest_month_end_flow(session)

    em_stress = None
    if em:
        em_stress = EMStressResponse(
            composite_zscore=str(em.composite_zscore) if em.composite_zscore is not None else None,
            stress_flag=em.stress_flag,
        )

    month_end = None
    if flow:
        month_end = MonthEndFlowResponse(
            flow_signal=str(flow.flow_signal) if flow.flow_signal is not None else None,
            sp500_return_mtd=str(flow.sp500_return_mtd) if flow.sp500_return_mtd is not None else None,
            stoxx600_return_mtd=str(flow.stoxx600_return_mtd) if flow.stoxx600_return_mtd is not None else None,
        )

    sp500 = _latest_price(session, "sp500_return_mtd")
    stoxx600 = _latest_price(session, "stoxx600_return_mtd")

    updated = None
    if vrp:
        updated = datetime.combine(vrp.date, datetime.min.time())
    elif dxy:
        updated = datetime.now()

    return CrossAssetResponse(
        dxy=dxy,
        us10y=us10y,
        de10y=de10y,
        xau_usd=xau,
        sp500_return_mtd=sp500 if sp500 else (str(flow.sp500_return_mtd) if flow and flow.sp500_return_mtd else None),
        stoxx600_return_mtd=stoxx600 if stoxx600 else (str(flow.stoxx600_return_mtd) if flow and flow.stoxx600_return_mtd else None),
        vrp_zscore=str(vrp.vrp_zscore) if vrp and vrp.vrp_zscore is not None else None,
        em_stress=em_stress,
        month_end_flow=month_end,
        updated_at=updated,
    )
