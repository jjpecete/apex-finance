"""Integration test for cross-asset data (T046)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def test_cross_asset_aggregated(client: TestClient) -> None:
    """Cross-asset returns aggregated multi-source data."""
    price = MagicMock()
    price.value = Decimal("104.25")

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
        patch("src.api.routers.cross_asset.get_cross_asset_prices", return_value=[price]),
        patch("src.api.routers.cross_asset.get_latest_vrp", return_value=vrp),
        patch("src.api.routers.cross_asset.get_latest_em_stress", return_value=em),
        patch("src.api.routers.cross_asset.get_latest_month_end_flow", return_value=flow),
    ):
        response = client.get("/api/cross-asset")
    assert response.status_code == 200
    data = response.json()
    assert data["dxy"] is not None
    assert "104" in data["dxy"]
    assert data["vrp_zscore"] is not None
    assert data["em_stress"]["stress_flag"] is False


def test_cross_asset_empty(client: TestClient) -> None:
    """Cross-asset handles all missing data."""
    with (
        patch("src.api.routers.cross_asset.get_cross_asset_prices", return_value=[]),
        patch("src.api.routers.cross_asset.get_latest_vrp", return_value=None),
        patch("src.api.routers.cross_asset.get_latest_em_stress", return_value=None),
        patch("src.api.routers.cross_asset.get_latest_month_end_flow", return_value=None),
    ):
        response = client.get("/api/cross-asset")
    assert response.status_code == 200
    data = response.json()
    assert data["dxy"] is None
    assert data["em_stress"] is None
    assert data["month_end_flow"] is None
