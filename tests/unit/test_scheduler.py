"""Unit tests for the ApexScheduler (scheduler/jobs.py).

Tests initialization, crash recovery, start/stop lifecycle, weekend
detection, and job callback dispatch using mocked APScheduler and DB.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.config.settings import Settings
from src.scheduler.jobs import ApexScheduler

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_settings(**overrides) -> Settings:
    """Create a Settings instance with env vars mocked out."""
    with patch.dict("os.environ", {
        "OANDA_API_KEY": "test-key",
        "OANDA_ACCOUNT_ID": "test-account",
    }):
        return Settings(**overrides)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def settings() -> Settings:
    return _make_settings()


@pytest.fixture()
def mock_db_session():
    """Create a mock SQLAlchemy Session."""
    session = MagicMock()
    return session


# ---------------------------------------------------------------------------
# Tests: Initialization
# ---------------------------------------------------------------------------


class TestApexSchedulerInit:
    """Tests for ApexScheduler initialization."""

    def test_creates_scheduler(self, settings: Settings) -> None:
        """ApexScheduler should initialize with a BackgroundScheduler."""
        scheduler = ApexScheduler(settings)
        assert scheduler.scheduler is not None
        assert scheduler.config is settings

    def test_registers_jobs(self, settings: Settings) -> None:
        """Jobs should be set up during __init__."""
        scheduler = ApexScheduler(settings)
        jobs = scheduler.scheduler.get_jobs()
        # Should have: 6 scheduled_cycle + 1 event_poll + 1 trade_monitor + 6 retry_failed = 14
        assert len(jobs) == 14

    def test_callbacks_initially_none(self, settings: Settings) -> None:
        """All callback hooks should be None initially."""
        scheduler = ApexScheduler(settings)
        assert scheduler._pipeline_callback is None
        assert scheduler._event_callback is None
        assert scheduler._trade_monitor_callback is None
        assert scheduler._retry_callback is None

    def test_set_pipeline_callback(self, settings: Settings) -> None:
        """set_pipeline_callback should register the callback."""
        scheduler = ApexScheduler(settings)
        cb = MagicMock()
        scheduler.set_pipeline_callback(cb)
        assert scheduler._pipeline_callback is cb

    def test_set_event_callback(self, settings: Settings) -> None:
        """set_event_callback should register the callback."""
        scheduler = ApexScheduler(settings)
        cb = MagicMock()
        scheduler.set_event_callback(cb)
        assert scheduler._event_callback is cb

    def test_set_trade_monitor_callback(self, settings: Settings) -> None:
        """set_trade_monitor_callback should register the callback."""
        scheduler = ApexScheduler(settings)
        cb = MagicMock()
        scheduler.set_trade_monitor_callback(cb)
        assert scheduler._trade_monitor_callback is cb

    def test_set_retry_callback(self, settings: Settings) -> None:
        """set_retry_callback should register the callback."""
        scheduler = ApexScheduler(settings)
        cb = MagicMock()
        scheduler.set_retry_callback(cb)
        assert scheduler._retry_callback is cb


# ---------------------------------------------------------------------------
# Tests: Crash recovery
# ---------------------------------------------------------------------------


class TestRecoverState:
    """Tests for recover_state method."""

    def test_recover_state_no_db_session(self, settings: Settings) -> None:
        """recover_state should skip gracefully when no DB session available."""
        scheduler = ApexScheduler(settings, db_session=None)
        # Should not raise
        scheduler.recover_state()

    def test_recover_state_expires_stale_signals(
        self, settings: Settings, mock_db_session: MagicMock
    ) -> None:
        """recover_state should mark GENERATED/PRESENTED signals as expired."""
        # Create mock stale signals
        stale_signal_1 = MagicMock()
        stale_signal_1.status = "generated"
        stale_signal_2 = MagicMock()
        stale_signal_2.status = "PRESENTED"

        # Set up query chain
        mock_query = MagicMock()
        mock_filter = MagicMock()
        mock_filter.all.return_value = [stale_signal_1, stale_signal_2]
        mock_query.filter.return_value = mock_filter
        mock_db_session.query.return_value = mock_query

        scheduler = ApexScheduler(settings, db_session=mock_db_session)
        scheduler.recover_state()

        # Both signals should have status changed to "expired"
        assert stale_signal_1.status == "expired"
        assert stale_signal_2.status == "expired"
        mock_db_session.commit.assert_called()

    def test_recover_state_no_stale_signals(
        self, settings: Settings, mock_db_session: MagicMock
    ) -> None:
        """recover_state with no stale signals should not commit."""
        mock_query = MagicMock()
        mock_filter = MagicMock()
        mock_filter.all.return_value = []
        mock_query.filter.return_value = mock_filter
        # For both Signal and Trade queries
        trade_query = MagicMock()
        trade_filter = MagicMock()
        trade_filter.count.return_value = 0
        trade_query.filter.return_value = trade_filter

        mock_db_session.query.side_effect = [mock_query, trade_query]

        scheduler = ApexScheduler(settings, db_session=mock_db_session)
        scheduler.recover_state()

    def test_recover_state_handles_exception(
        self, settings: Settings, mock_db_session: MagicMock
    ) -> None:
        """recover_state should catch exceptions and rollback."""
        mock_db_session.query.side_effect = Exception("DB error")

        scheduler = ApexScheduler(settings, db_session=mock_db_session)
        # Should not raise
        scheduler.recover_state()
        mock_db_session.rollback.assert_called()


# ---------------------------------------------------------------------------
# Tests: Lifecycle
# ---------------------------------------------------------------------------


class TestLifecycle:
    """Tests for start/shutdown/run_once."""

    def test_start_and_shutdown(self, settings: Settings) -> None:
        """start() and shutdown() should not raise."""
        scheduler = ApexScheduler(settings, db_session=None)
        scheduler.start()
        assert scheduler.scheduler.running is True
        scheduler.shutdown()
        assert scheduler.scheduler.running is False

    def test_run_once_calls_pipeline(self, settings: Settings) -> None:
        """run_once should call _run_scheduled_cycle."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_pipeline_callback(cb)
        # Mock weekend check to return False
        with patch.object(scheduler, '_is_weekend', return_value=False):
            scheduler.run_once()
        cb.assert_called_once()

    def test_run_once_skips_on_weekend(self, settings: Settings) -> None:
        """run_once should skip when market is closed."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_pipeline_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=True):
            scheduler.run_once()
        cb.assert_not_called()


# ---------------------------------------------------------------------------
# Tests: Weekend detection
# ---------------------------------------------------------------------------


class TestWeekendDetection:
    """Tests for _is_weekend method."""

    def test_monday_is_not_weekend(self, settings: Settings) -> None:
        """Monday should not be detected as weekend."""
        scheduler = ApexScheduler(settings, db_session=None)
        # Monday = 0
        with patch("src.scheduler.jobs.datetime") as mock_dt:
            mock_now = MagicMock()
            mock_now.weekday.return_value = 0
            mock_now.hour = 12
            mock_dt.now.return_value = mock_now
            assert scheduler._is_weekend() is False

    def test_saturday_is_weekend(self, settings: Settings) -> None:
        """Saturday should be weekend."""
        scheduler = ApexScheduler(settings, db_session=None)
        with patch("src.scheduler.jobs.datetime") as mock_dt:
            mock_now = MagicMock()
            mock_now.weekday.return_value = 5  # Saturday
            mock_now.hour = 12
            mock_dt.now.return_value = mock_now
            assert scheduler._is_weekend() is True

    def test_friday_before_close(self, settings: Settings) -> None:
        """Friday before 22:00 UTC should not be weekend."""
        scheduler = ApexScheduler(settings, db_session=None)
        with patch("src.scheduler.jobs.datetime") as mock_dt:
            mock_now = MagicMock()
            mock_now.weekday.return_value = 4  # Friday
            mock_now.hour = 10
            mock_dt.now.return_value = mock_now
            assert scheduler._is_weekend() is False

    def test_friday_after_close(self, settings: Settings) -> None:
        """Friday at 22:00 UTC should be weekend."""
        scheduler = ApexScheduler(settings, db_session=None)
        with patch("src.scheduler.jobs.datetime") as mock_dt:
            mock_now = MagicMock()
            mock_now.weekday.return_value = 4  # Friday
            mock_now.hour = 22
            mock_dt.now.return_value = mock_now
            assert scheduler._is_weekend() is True

    def test_sunday_before_open(self, settings: Settings) -> None:
        """Sunday before 22:00 UTC should be weekend."""
        scheduler = ApexScheduler(settings, db_session=None)
        with patch("src.scheduler.jobs.datetime") as mock_dt:
            mock_now = MagicMock()
            mock_now.weekday.return_value = 6  # Sunday
            mock_now.hour = 18
            mock_dt.now.return_value = mock_now
            assert scheduler._is_weekend() is True

    def test_sunday_after_open(self, settings: Settings) -> None:
        """Sunday at 22:00 UTC should not be weekend (market opens)."""
        scheduler = ApexScheduler(settings, db_session=None)
        with patch("src.scheduler.jobs.datetime") as mock_dt:
            mock_now = MagicMock()
            mock_now.weekday.return_value = 6  # Sunday
            mock_now.hour = 22
            mock_dt.now.return_value = mock_now
            assert scheduler._is_weekend() is False


# ---------------------------------------------------------------------------
# Tests: Job callbacks
# ---------------------------------------------------------------------------


class TestJobCallbacks:
    """Tests for internal job callback dispatch."""

    def test_scheduled_cycle_calls_pipeline(self, settings: Settings) -> None:
        """_run_scheduled_cycle should call the pipeline callback."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_pipeline_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=False):
            scheduler._run_scheduled_cycle()
        cb.assert_called_once()

    def test_scheduled_cycle_no_callback_warning(self, settings: Settings) -> None:
        """_run_scheduled_cycle with no callback should log warning (not crash)."""
        scheduler = ApexScheduler(settings, db_session=None)
        with patch.object(scheduler, '_is_weekend', return_value=False):
            # Should not raise
            scheduler._run_scheduled_cycle()

    def test_check_events_calls_callback(self, settings: Settings) -> None:
        """_check_events should call event callback."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_event_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=False):
            scheduler._check_events()
        cb.assert_called_once()

    def test_check_open_trades_calls_callback(self, settings: Settings) -> None:
        """_check_open_trades should call trade monitor callback."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_trade_monitor_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=False):
            scheduler._check_open_trades()
        cb.assert_called_once()

    def test_retry_failed_calls_callback(self, settings: Settings) -> None:
        """_retry_failed should call retry callback."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_retry_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=False):
            scheduler._retry_failed()
        cb.assert_called_once()

    def test_check_events_skips_on_weekend(self, settings: Settings) -> None:
        """_check_events should skip when weekend."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock()
        scheduler.set_event_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=True):
            scheduler._check_events()
        cb.assert_not_called()

    def test_callback_exception_handled(self, settings: Settings) -> None:
        """Exception in pipeline callback should be caught, not crash."""
        scheduler = ApexScheduler(settings, db_session=None)
        cb = MagicMock(side_effect=RuntimeError("Boom"))
        scheduler.set_pipeline_callback(cb)
        with patch.object(scheduler, '_is_weekend', return_value=False):
            # Should not raise
            scheduler._run_scheduled_cycle()
        cb.assert_called_once()


# ---------------------------------------------------------------------------
# Tests: Job event listener
# ---------------------------------------------------------------------------


class TestOnJobEvent:
    """Tests for _on_job_event static method."""

    def test_on_job_event_success(self) -> None:
        """Successful job events should be logged without error."""
        event = MagicMock()
        event.exception = None
        event.job_id = "test_job"
        # Should not raise
        ApexScheduler._on_job_event(event)

    def test_on_job_event_error(self) -> None:
        """Failed job events should be logged with error details."""
        event = MagicMock()
        event.exception = RuntimeError("Job failed")
        event.job_id = "test_job"
        # Should not raise
        ApexScheduler._on_job_event(event)
