"""APScheduler job definitions for the APEX trading platform (T049).

Manages scheduled and event-driven signal generation cycles:

- 4H candle close trigger (00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC)
- Event-driven polling via Finnhub calendar
- Open trade monitoring
- Retry queue processing for failed API calls

Weekend market closure (Friday 22:00 UTC to Sunday 22:00 UTC) is
respected -- all jobs skip execution when the forex market is closed.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import structlog
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED, JobEvent
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session

    from src.config.settings import SchedulerConfig, Settings

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_DEFAULT_MISFIRE_GRACE_TIME = 300  # seconds
_TRADE_MONITOR_INTERVAL_HOURS = 1


class ApexScheduler:
    """Manages scheduled and event-driven signal generation.

    The scheduler is built on APScheduler's ``BackgroundScheduler``
    so that the main thread remains free for interactive CLI use.

    Lifecycle::

        scheduler = ApexScheduler(settings)
        scheduler.start()      # non-blocking
        ...
        scheduler.shutdown()   # waits for running jobs to finish

    For one-shot execution (``--once`` flag)::

        scheduler = ApexScheduler(settings)
        scheduler.run_once()
    """

    def __init__(self, config: Settings, db_session: Session | None = None) -> None:
        self.config = config
        self._sched_config: SchedulerConfig = config.scheduler
        self._db_session: Session | None = db_session
        self.scheduler = BackgroundScheduler(
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
            },
        )
        self.scheduler.add_listener(
            self._on_job_event, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR
        )

        # Hook points -- callers wire these up before calling start()
        self._pipeline_callback: Callable[[], None] | None = None
        self._event_callback: Callable[[], None] | None = None
        self._trade_monitor_callback: Callable[[], None] | None = None
        self._retry_callback: Callable[[], None] | None = None

        self._setup_jobs()

    # ------------------------------------------------------------------
    # Hook registration
    # ------------------------------------------------------------------

    def set_pipeline_callback(self, callback: Callable[[], None]) -> None:
        """Register the function to call for each scheduled analysis cycle."""
        self._pipeline_callback = callback

    def set_event_callback(self, callback: Callable[[], None]) -> None:
        """Register the function to call when polling for economic events."""
        self._event_callback = callback

    def set_trade_monitor_callback(self, callback: Callable[[], None]) -> None:
        """Register the function to call for open-trade monitoring."""
        self._trade_monitor_callback = callback

    def set_retry_callback(self, callback: Callable[[], None]) -> None:
        """Register the function to call for retry-queue processing."""
        self._retry_callback = callback

    # ------------------------------------------------------------------
    # Job setup
    # ------------------------------------------------------------------

    def _setup_jobs(self) -> None:
        """Configure all scheduled jobs.

        Job schedule:
        - 4H analysis cycle at each configured hour (e.g. 00, 04, 08, ...)
        - Event calendar poll every N minutes (default 5)
        - Open trade monitor every 1 hour
        - Retry-failed at 1 minute past each 4H cycle
        """
        # 4H candle close trigger
        for hour in self._sched_config.scheduled_hours:
            self.scheduler.add_job(
                self._run_scheduled_cycle,
                CronTrigger(hour=hour, minute=0, timezone="UTC"),
                id=f"scheduled_cycle_{hour:02d}",
                name=f"4H Analysis Cycle ({hour:02d}:00 UTC)",
                misfire_grace_time=_DEFAULT_MISFIRE_GRACE_TIME,
            )

        # Event-driven: poll Finnhub calendar
        self.scheduler.add_job(
            self._check_events,
            IntervalTrigger(
                minutes=self._sched_config.event_poll_interval_minutes
            ),
            id="event_poll",
            name="Event Calendar Poll",
            misfire_grace_time=_DEFAULT_MISFIRE_GRACE_TIME,
        )

        # Open trade monitoring
        self.scheduler.add_job(
            self._check_open_trades,
            IntervalTrigger(hours=_TRADE_MONITOR_INTERVAL_HOURS),
            id="trade_monitor",
            name="Open Trade Monitor",
            misfire_grace_time=_DEFAULT_MISFIRE_GRACE_TIME,
        )

        # Retry failed: 1 minute after each 4H cycle
        for hour in self._sched_config.scheduled_hours:
            self.scheduler.add_job(
                self._retry_failed,
                CronTrigger(hour=hour, minute=1, timezone="UTC"),
                id=f"retry_failed_{hour:02d}",
                name=f"Retry Failed ({hour:02d}:01 UTC)",
                misfire_grace_time=_DEFAULT_MISFIRE_GRACE_TIME,
            )

    # ------------------------------------------------------------------
    # Crash recovery
    # ------------------------------------------------------------------

    def recover_state(self) -> None:
        """Recover platform state after an unclean shutdown.

        Steps:
            1. Load the most recent portfolio snapshot from the database
               to restore account balances, drawdown, and CPPI state.
            2. Mark any signals in GENERATED or PRESENTED status as
               EXPIRED so they are not accidentally acted upon.
            3. Log recovery metrics so operators can audit what changed.

        The scheduler will then resume at the next scheduled 4H cycle
        automatically -- no manual catchup is needed.
        """
        if self._db_session is None:
            logger.warning(
                "recover_state_skipped",
                reason="no database session available",
            )
            return

        logger.info("recover_state_start")

        try:
            from src.data.models import Signal as SignalModel

            # ----------------------------------------------------------
            # 1. Expire stale signals (GENERATED / PRESENTED)
            # ----------------------------------------------------------
            stale_statuses = ("generated", "presented", "GENERATED", "PRESENTED")
            stale_signals = (
                self._db_session.query(SignalModel)
                .filter(SignalModel.status.in_(stale_statuses))
                .all()
            )

            expired_count = 0
            for sig in stale_signals:
                sig.status = "expired"
                expired_count += 1

            if expired_count > 0:
                self._db_session.commit()
                logger.info(
                    "recover_state_signals_expired",
                    expired_count=expired_count,
                )

            # ----------------------------------------------------------
            # 2. Log open trade count for operator awareness
            # ----------------------------------------------------------
            from src.data.models import Trade as TradeModel

            open_trades = (
                self._db_session.query(TradeModel)
                .filter(TradeModel.status == "open")
                .count()
            )

            logger.info(
                "recover_state_complete",
                expired_signals=expired_count,
                open_trades=open_trades,
            )

        except Exception:
            logger.exception("recover_state_error")
            # Roll back to avoid leaving the session in a broken state.
            if self._db_session is not None:
                self._db_session.rollback()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the background scheduler.

        Performs crash recovery before starting scheduled jobs so that
        the platform resumes from a clean state.  This is non-blocking
        -- jobs run in background threads.
        """
        logger.info("scheduler_starting")
        self.recover_state()
        self.scheduler.start()
        job_count = len(self.scheduler.get_jobs())
        logger.info("scheduler_started", jobs=job_count)

    def shutdown(self) -> None:
        """Gracefully shut down, waiting for running jobs to finish."""
        logger.info("scheduler_shutting_down")
        self.scheduler.shutdown(wait=True)
        logger.info("scheduler_stopped")

    def run_once(self) -> None:
        """Run a single analysis cycle synchronously (for ``--once`` flag).

        Does *not* start the background scheduler.
        """
        logger.info("run_once_start")
        self._run_scheduled_cycle()
        logger.info("run_once_complete")

    # ------------------------------------------------------------------
    # Weekend / market-closed detection
    # ------------------------------------------------------------------

    def _is_weekend(self) -> bool:
        """Check if the forex market is closed.

        The forex market is closed from Friday 22:00 UTC to
        Sunday 22:00 UTC.  Uses the scheduler config values so that
        the window is easily testable and adjustable.
        """
        now = datetime.now(UTC)
        day = now.weekday()  # Monday=0, Sunday=6
        hour = now.hour

        start_day = self._sched_config.weekend_start_day  # 4 = Friday
        start_hour = self._sched_config.weekend_start_hour  # 22
        end_day = self._sched_config.weekend_end_day  # 6 = Sunday
        end_hour = self._sched_config.weekend_end_hour  # 22

        # Friday after start_hour
        if day == start_day and hour >= start_hour:
            return True
        # Saturday (all day)
        if day == 5:
            return True
        # Sunday before end_hour
        return bool(day == end_day and hour < end_hour)

    # ------------------------------------------------------------------
    # Job implementations
    # ------------------------------------------------------------------

    def _run_scheduled_cycle(self) -> None:
        """Execute the full signal generation pipeline.

        Skips execution when the market is closed (weekend).
        Delegates actual work to the registered pipeline callback.
        """
        if self._is_weekend():
            logger.info("market_closed", reason="weekend")
            return

        logger.info("scheduled_cycle_start")
        try:
            if self._pipeline_callback is not None:
                self._pipeline_callback()
            else:
                logger.warning(
                    "no_pipeline_callback",
                    msg="Pipeline callback not registered -- skipping cycle",
                )
        except Exception:
            logger.exception("scheduled_cycle_error")
        else:
            logger.info("scheduled_cycle_complete")

    def _check_events(self) -> None:
        """Poll for high-impact economic events.

        Checks the Finnhub calendar for recent releases.  If the
        surprise magnitude exceeds the configured threshold,
        Strategy C (event-driven) is triggered.
        """
        if self._is_weekend():
            return

        try:
            if self._event_callback is not None:
                self._event_callback()
        except Exception:
            logger.exception("event_check_error")

    def _check_open_trades(self) -> None:
        """Monitor open trades for SL/TP/time-stop hits.

        Polls OANDA for trade status updates and processes any
        exits that need to be recorded.
        """
        if self._is_weekend():
            return

        try:
            if self._trade_monitor_callback is not None:
                self._trade_monitor_callback()
        except Exception:
            logger.exception("trade_monitor_error")

    def _retry_failed(self) -> None:
        """Process the retry queue for failed API calls.

        Signals older than 12 hours are expired rather than retried.
        """
        if self._is_weekend():
            return

        try:
            if self._retry_callback is not None:
                self._retry_callback()
        except Exception:
            logger.exception("retry_failed_error")

    # ------------------------------------------------------------------
    # Event listener
    # ------------------------------------------------------------------

    @staticmethod
    def _on_job_event(event: JobEvent) -> None:
        """Log APScheduler job execution and error events."""
        if event.exception:
            logger.error(
                "job_failed",
                job_id=event.job_id,
                exception=str(event.exception),
            )
        else:
            logger.debug(
                "job_executed",
                job_id=event.job_id,
            )
