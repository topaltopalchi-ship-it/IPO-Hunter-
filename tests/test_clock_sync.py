from datetime import datetime, timedelta, timezone

import pytest

from engine.clock_sync import (
    ClockSample,
    ClockSyncError,
    ClockSynchronizer,
)


UTC = timezone.utc


def dt(seconds):
    return datetime(2026, 12, 7, 9, 0, 0, tzinfo=UTC) + timedelta(seconds=seconds)


def test_offset_uses_midpoint_and_round_trip_uncertainty():
    sample = ClockSample(dt(0), dt(0.8), dt(1))
    assert sample.offset == timedelta(seconds=0.3)
    assert sample.uncertainty == timedelta(seconds=0.5)


def test_lowest_latency_sample_is_selected():
    sync = ClockSynchronizer()
    sync.add_sample(ClockSample(dt(0), dt(1.5), dt(2)))
    sync.add_sample(ClockSample(dt(3), dt(3.15), dt(3.2)))
    estimate = sync.estimate(now=dt(4))
    assert estimate.offset == timedelta(seconds=0.05)
    assert estimate.uncertainty == timedelta(seconds=0.1)
    assert estimate.sample_count == 2


def test_stale_samples_are_rejected():
    sync = ClockSynchronizer(max_sample_age=timedelta(seconds=5))
    sync.add_sample(ClockSample(dt(0), dt(0), dt(1)))
    with pytest.raises(ClockSyncError, match="No fresh"):
        sync.estimate(now=dt(10))


def test_naive_timestamp_is_rejected():
    naive = datetime(2026, 12, 7, 9, 0, 0)
    with pytest.raises(ClockSyncError, match="timezone-aware"):
        ClockSample(naive, dt(0), dt(1))


def test_samples_must_be_chronological():
    sync = ClockSynchronizer()
    sync.add_sample(ClockSample(dt(2), dt(2), dt(3)))
    with pytest.raises(ClockSyncError, match="chronological"):
        sync.add_sample(ClockSample(dt(0), dt(0), dt(1)))


def test_corrected_now_applies_offset():
    estimate = ClockSynchronizer()
    estimate.add_sample(ClockSample(dt(0), dt(0.8), dt(1)))
    result = estimate.estimate(now=dt(1))
    assert result.corrected_now(dt(2)) == dt(2.3)
