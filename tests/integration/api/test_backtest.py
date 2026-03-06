"""Integration test for backtest execution (T056)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def test_backtest_run(client: TestClient) -> None:
    """Backtest returns WFA results for specified strategy."""
    mock_agg = MagicMock()
    mock_agg.total_return = 0.15
    mock_agg.sharpe_ratio = 1.2
    mock_agg.max_drawdown = -0.08
    mock_agg.win_rate = 0.55
    mock_agg.profit_factor = 1.8
    mock_agg.num_trades = 42

    mock_result = MagicMock()
    mock_result.aggregate = mock_agg

    with (
        patch("src.backtest.engine.BacktestEngine") as MockEngine,
        patch("src.clients.yfinance_client.YFinanceClient") as MockYF,
    ):
        mock_yf = MockYF.return_value
        mock_df = MagicMock()
        mock_yf.fetch_candles.return_value = mock_df
        mock_df.__getitem__ = MagicMock(return_value=mock_df)
        mock_df.__ge__ = MagicMock(return_value=mock_df)
        mock_df.__le__ = MagicMock(return_value=mock_df)

        engine = MockEngine.return_value
        engine.run_wfa.return_value = mock_result

        response = client.post(
            "/api/backtest/run",
            json={"strategies": ["A"]},
        )

    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) == 1
    assert data["results"][0]["num_trades"] == 42


def test_backtest_concurrent_409(client: TestClient) -> None:
    """Concurrent backtest returns 409."""
    import asyncio

    from src.api.routers.backtest import _backtest_lock

    async def lock_it():
        await _backtest_lock.acquire()

    loop = asyncio.new_event_loop()
    loop.run_until_complete(lock_it())

    try:
        response = client.post(
            "/api/backtest/run",
            json={"strategies": ["A"]},
        )
        assert response.status_code == 409
    finally:
        _backtest_lock.release()
        loop.close()


def test_backtest_import_error(client: TestClient) -> None:
    """Handles missing BacktestEngine gracefully."""
    with patch("src.backtest.engine.BacktestEngine", side_effect=ImportError):
        response = client.post(
            "/api/backtest/run",
            json={"strategies": ["A"]},
        )
    # Should still return 200 with empty results per the ImportError catch
    assert response.status_code == 200
    assert len(response.json()["results"]) == 1
    assert response.json()["results"][0]["num_trades"] == 0
