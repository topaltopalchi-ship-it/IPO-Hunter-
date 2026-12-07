from datetime import datetime, timedelta, timezone

from engine.clock_sync import ClockEstimate
from engine.scheduler import ScheduleDecision, evaluate_schedule


UTC = timezone.utc
BASE = datetime(2026, 12, 7, 9, 0, 0, tzinfo=UTC)


def estimate(offset=timedelta(0), uncertainty=timedelta(milliseconds=10)):
    return ClockEstimate(
        offset=offset,
        uncertainty=uncertainty,
        sampled_at=BASE,
        sample_count=3,
    )


def evaluate(now, target=BASE + timedelta(seconds=5), clock=None):
    return evaluate_schedule(
        target_at=target,
        allowed_window_start=BASE - timedelta(minutes=1),
        allowed_window_end=BASE + timedelta(minutes=10),
        estimate=clock or estimate(),
        local_now=now,
    )


def test_waits_until_target():
    result = evaluate(BASE)
    assert result.decision is ScheduleDecision.WAITING
    assert result.seconds_until_target == 5


def test_becomes_review_ready_near_target():
    result = evaluate(BASE + timedelta(seconds=4.5))
    assert result.decision is ScheduleDecision.READY_FOR_HUMAN_REVIEW


def test_missed_target_never_catches_up():
    result = evaluate(BASE + timedelta(seconds=8))
    assert result.decision is ScheduleDecision.MISSED


def test_clock_uncertainty_above_limit_fails_closed():
    result = evaluate(
        BASE,
        clock=estimate(uncertainty=timedelta(seconds=1)),
    )
    assert result.decision is ScheduleDecision.CLOCK_UNAVAILABLE


def test_corrected_time_outside_window_is_blocked():
    result = evaluate(BASE, clock=estimate(offset=-timedelta(minutes=2)))
    assert result.decision is ScheduleDecision.OUTSIDE_ALLOWED_WINDOW


def test_missing_clock_is_blocked():
    result = evaluate_schedule(
        target_at=BASE,
        allowed_window_start=BASE - timedelta(minutes=1),
        allowed_window_end=BASE + timedelta(minutes=1),
        estimate=None,
        local_now=BASE,
    )
    assert result.decision is ScheduleDecision.CLOCK_UNAVAILABLE


def test_timezone_naive_window_is_rejected():
    naive = datetime(2026, 12, 7, 9, 0, 0)
    try:
        evaluate_schedule(
            target_at=naive,
            allowed_window_start=BASE,
            allowed_window_end=BASE + timedelta(minutes=1),
            estimate=estimate(),
            local_now=BASE,
        )
    except ValueError as exc:
        assert "timezone-aware" in str(exc)
    else:
        raise AssertionError("Expected naive timestamp to fail")
