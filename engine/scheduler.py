"""Read-only schedule gate. It never submits or retries orders."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

from engine.clock_sync import ClockEstimate, ClockSyncError


class ScheduleDecision(str, Enum):
    CLOCK_UNAVAILABLE = "CLOCK_UNAVAILABLE"
    WAITING = "WAITING"
    READY_FOR_HUMAN_REVIEW = "READY_FOR_HUMAN_REVIEW"
    MISSED = "MISSED"
    OUTSIDE_ALLOWED_WINDOW = "OUTSIDE_ALLOWED_WINDOW"


@dataclass(frozen=True)
class ScheduleResult:
    decision: ScheduleDecision
    corrected_now: datetime | None
    seconds_until_target: float | None
    reason: str


def evaluate_schedule(
    *,
    target_at: datetime,
    estimate: ClockEstimate | None,
    allowed_window_start: datetime,
    allowed_window_end: datetime,
    max_clock_uncertainty: timedelta = timedelta(milliseconds=250),
    max_clock_age: timedelta = timedelta(seconds=30),
    late_tolerance: timedelta = timedelta(seconds=1),
    local_now: datetime | None = None,
) -> ScheduleResult:
    """Evaluate whether a prepared intent is in its allowed time window.

    READY_FOR_HUMAN_REVIEW is informational only; it is not authorization to
    submit. All datetimes must be timezone-aware and in a common timeline.
    """
    values = (target_at, allowed_window_start, allowed_window_end)
    if any(value.tzinfo is None or value.utcoffset() is None for value in values):
        raise ValueError("Target and window timestamps must be timezone-aware")
    if allowed_window_end <= allowed_window_start:
        raise ValueError("Allowed window end must be after its start")
    if max_clock_uncertainty.total_seconds() < 0 or late_tolerance.total_seconds() < 0:
        raise ValueError("Uncertainty and late tolerance cannot be negative")
    if estimate is None:
        return ScheduleResult(
            ScheduleDecision.CLOCK_UNAVAILABLE, None, None,
            "No trusted clock estimate is available",
        )
    try:
        corrected = estimate.corrected_now(local_now, max_age=max_clock_age)
    except ClockSyncError as exc:
        return ScheduleResult(
            ScheduleDecision.CLOCK_UNAVAILABLE, None, None, str(exc)
        )
    if estimate.uncertainty > max_clock_uncertainty:
        return ScheduleResult(
            ScheduleDecision.CLOCK_UNAVAILABLE, corrected, None,
            "Clock uncertainty exceeds the configured safety limit",
        )
    if corrected < allowed_window_start or corrected > allowed_window_end:
        return ScheduleResult(
            ScheduleDecision.OUTSIDE_ALLOWED_WINDOW, corrected, None,
            "Current corrected time is outside the permitted window",
        )
    seconds = (target_at - corrected).total_seconds()
    if seconds > 0:
        return ScheduleResult(
            ScheduleDecision.WAITING, corrected, seconds,
            "Target time has not arrived",
        )
    if seconds < -late_tolerance.total_seconds():
        return ScheduleResult(
            ScheduleDecision.MISSED, corrected, seconds,
            "Target time was missed; no catch-up submission is attempted",
        )
    return ScheduleResult(
        ScheduleDecision.READY_FOR_HUMAN_REVIEW, corrected, seconds,
        "Time gate passed; explicit human review and separate authorization are still required",
    )
