"""Conservative clock-offset estimation from externally supplied time samples.

This module performs no network requests. A caller must obtain samples from a
trusted, permitted time source and pass the send/server/receive timestamps in.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


class ClockSyncError(ValueError):
    """Raised when a time sample or synchronization request is invalid."""


@dataclass(frozen=True)
class ClockSample:
    sent_at: datetime
    server_at: datetime
    received_at: datetime

    def __post_init__(self) -> None:
        for value in (self.sent_at, self.server_at, self.received_at):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ClockSyncError("All timestamps must be timezone-aware")
        if self.received_at < self.sent_at:
            raise ClockSyncError("Receive time cannot precede send time")
        if self.server_at < self.sent_at - timedelta(days=1):
            raise ClockSyncError("Server timestamp is implausibly old")
        if self.server_at > self.received_at + timedelta(days=1):
            raise ClockSyncError("Server timestamp is implausibly far in the future")

    @property
    def round_trip(self) -> timedelta:
        return self.received_at - self.sent_at

    @property
    def midpoint(self) -> datetime:
        return self.sent_at + self.round_trip / 2

    @property
    def offset(self) -> timedelta:
        return self.server_at - self.midpoint

    @property
    def uncertainty(self) -> timedelta:
        return self.round_trip / 2


@dataclass(frozen=True)
class ClockEstimate:
    offset: timedelta
    uncertainty: timedelta
    sampled_at: datetime
    sample_count: int

    def corrected_now(
        self,
        local_now: datetime | None = None,
        *,
        max_age: timedelta = timedelta(seconds=30),
    ) -> datetime:
        local_now = local_now or datetime.now(timezone.utc)
        if local_now.tzinfo is None or local_now.utcoffset() is None:
            raise ClockSyncError("Local time must be timezone-aware")
        if max_age.total_seconds() <= 0:
            raise ClockSyncError("max_age must be positive")
        age = local_now - self.sampled_at
        if age < timedelta(seconds=-2) or age > max_age:
            raise ClockSyncError("Clock estimate is stale or local clock moved backwards")
        return (local_now + self.offset).astimezone(timezone.utc)


class ClockSynchronizer:
    """Select the lowest-RTT recent sample and expose its conservative uncertainty."""

    def __init__(
        self,
        *,
        max_samples: int = 9,
        max_sample_age: timedelta = timedelta(seconds=30),
    ) -> None:
        if max_samples < 1:
            raise ClockSyncError("max_samples must be at least one")
        if max_sample_age.total_seconds() <= 0:
            raise ClockSyncError("max_sample_age must be positive")
        self.max_samples = max_samples
        self.max_sample_age = max_sample_age
        self._samples: list[ClockSample] = []

    def add_sample(self, sample: ClockSample) -> None:
        if self._samples and sample.received_at < self._samples[-1].received_at:
            raise ClockSyncError("Samples must be added in chronological order")
        self._samples.append(sample)
        self._samples = self._samples[-self.max_samples:]

    def estimate(self, *, now: datetime | None = None) -> ClockEstimate:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None or now.utcoffset() is None:
            raise ClockSyncError("Estimate time must be timezone-aware")
        fresh = [
            sample for sample in self._samples
            if timedelta(0) <= now - sample.received_at <= self.max_sample_age
        ]
        if not fresh:
            raise ClockSyncError("No fresh clock samples are available")
        best = min(fresh, key=lambda sample: sample.round_trip)
        return ClockEstimate(
            offset=best.offset,
            uncertainty=best.uncertainty,
            sampled_at=best.received_at,
            sample_count=len(fresh),
        )
