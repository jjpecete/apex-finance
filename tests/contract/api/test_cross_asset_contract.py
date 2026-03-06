"""Contract test for GET /api/cross-asset (T045)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def test_cross_asset_shape(client: TestClient) -> None:
    """Response has dxy, us10y, de10y, xau_usd, vrp, em_stress, month_end_flow."""
    price_obj = MagicMock()
    price_obj.value = Decimal("104.25")

    vrp = MagicMock()
    vrp.vrp_zscore = Decimal("0.45")
    vrp.date = date(2026, 3, 1)

    em = MagicMock()
    em.composite_zscore = Decimal("0.80")
    em.stress_flag = False

    flow = MagicMock()
    flow.flow_signal = Decimal("0.15")
    flow.sp500_return_mtd = Decimal("0.012")
    flow.stoxx600_return_mtd = Decimal("0.008")

    with (
        patch("src.api.routers.cross_asset.get_cross_asset_prices", return_value=[price_obj]),
        patch("src.api.routers.cross_asset.get_latest_vrp", return_value=vrp),
        patch("src.api.routers.cross_asset.get_latest_em_stress", return_value=em),
        patch("src.api.routers.cross_asset.get_latest_month_end_flow", return_value=flow),
    ):
        response = client.get("/api/cross-asset")
    assert response.status_code == 200
    data = response.json()

    for field in ("dxy", "us10y", "de10y", "xau_usd", "vrp_zscore"):
        assert field in data, f"Missing: {field}"

    assert "em_stress" in data
    assert "month_end_flow" in data
    assert "composite_zscore" in data["em_stress"]
    assert "flow_signal" in data["month_end_flow"]
