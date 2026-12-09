"""Explicit, provenance-aware exchange calendar and session-state gate.

No holidays or session hours are guessed. A date is actionable only when an
approved calendar record exists for the requested market and local date.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from enum import Enum
from pathlib import Path
import sqlite3
from typing import Iterable, Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .market_data import Market, MarketDataError


DEFAULT_TIMEZONE = "Asia/Tehran"


class SessionState(str, Enum):
    UNKNOWN = "unknown"
    HOLIDAY = "holiday"
    PRE_OPEN = "pre_open"
    OPEN = "open"
    CLOSED = "closed"


@dataclass(frozen=True)
class TradingSession:
    market: Market
    trading_day: date
    is_trading_day: bool
    timezone_name: str
    opens_at: time | None
    closes_at: time | None
    source_name: str
    source_reference: str
    observed_at: datetime

    def validate(self) -> None:
        if not isinstance(self.market, Market):
            raise MarketDataError("market must be a supported Market value")
        if not isinstance(self.trading_day, date) or isinstance(self.trading_day, datetime):
            raise MarketDataError("trading_day must be a date")
        if not isinstance(self.is_trading_day, bool):
            raise MarketDataError("is_trading_day must be boolean")
        try:
            ZoneInfo(self.timezone_name)
        except (ZoneInfoNotFoundError, TypeError) as exc:
            raise MarketDataError("timezone_name must be a valid IANA timezone") from exc
        if not self.source_name.strip() or not self.source_reference.strip():
            raise MarketDataError("calendar source name and reference are required")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise MarketDataError("observed_at must be timezone-aware")
        if self.is_trading_day:
            if not isinstance(self.opens_at, time) or not isinstance(self.closes_at, time):
                raise MarketDataError("trading sessions require open and close times")
            if self.opens_at.tzinfo is not None or self.closes_at.tzinfo is not None:
                raise MarketDataError("session times must be local wall-clock times")
            if self.opens_at >= self.closes_at:
                raise MarketDataError("session open must precede session close")
        elif self.opens_at is not None or self.closes_at is not None:
            raise MarketDataError("holiday records cannot contain session times")


class TradingCalendarStore:
    """SQLite calendar keyed by market/date; records require source provenance."""

    def __init__(
        self,
        database_path: str | Path,
        market_timezones: Mapping[Market, str] | None = None,
    ):
        self.database_path = str(database_path)
        configured = market_timezones or {market: DEFAULT_TIMEZONE for market in Market}
        if not configured:
            raise MarketDataError("at least one market timezone must be configured")
        self.market_timezones: dict[Market, str] = {}
        for market, timezone_name in configured.items():
            if not isinstance(market, Market):
                raise MarketDataError("timezone keys must be supported Market values")
            try:
                ZoneInfo(timezone_name)
            except (ZoneInfoNotFoundError, TypeError) as exc:
                raise MarketDataError("market timezone must be a valid IANA timezone") from exc
            self.market_timezones[market] = timezone_name
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database_path)
        db.row_factory = sqlite3.Row
        return db

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS trading_sessions (
                    market TEXT NOT NULL,
                    trading_day TEXT NOT NULL,
                    is_trading_day INTEGER NOT NULL,
                    timezone_name TEXT NOT NULL,
                    opens_at TEXT,
                    closes_at TEXT,
                    source_name TEXT NOT NULL,
                    source_reference TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    PRIMARY KEY (market, trading_day)
                )
            """)

    def upsert_many(self, sessions: Iterable[TradingSession]) -> dict[str, int]:
        rows = list(sessions)
        if not rows:
            raise MarketDataError("calendar batch cannot be empty")
        seen: set[tuple[str, str]] = set()
        for row in rows:
            row.validate()
            key = (row.market.value, row.trading_day.isoformat())
            if key in seen:
                raise MarketDataError("duplicate market/trading_day in calendar batch")
            seen.add(key)

        counts = {"inserted": 0, "updated": 0, "unchanged": 0}
        with self._connect() as db:
            for row in rows:
                values = (
                    int(row.is_trading_day), row.timezone_name,
                    row.opens_at.isoformat() if row.opens_at else None,
                    row.closes_at.isoformat() if row.closes_at else None,
                    row.source_name.strip(), row.source_reference.strip(),
                    row.observed_at.astimezone(timezone.utc).isoformat(),
                )
                old = db.execute(
                    "SELECT * FROM trading_sessions WHERE market=? AND trading_day=?",
                    (row.market.value, row.trading_day.isoformat()),
                ).fetchone()
                if old is None:
                    db.execute(
                        """INSERT INTO trading_sessions
                        (market,trading_day,is_trading_day,timezone_name,opens_at,
                         closes_at,source_name,source_reference,observed_at)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                        (row.market.value, row.trading_day.isoformat(), *values),
                    )
                    counts["inserted"] += 1
                elif tuple(old[k] for k in (
                    "is_trading_day", "timezone_name", "opens_at", "closes_at",
                    "source_name", "source_reference", "observed_at",
                )) == values:
                    counts["unchanged"] += 1
                else:
                    db.execute(
                        """UPDATE trading_sessions SET is_trading_day=?,timezone_name=?,
                        opens_at=?,closes_at=?,source_name=?,source_reference=?,observed_at=?
                        WHERE market=? AND trading_day=?""",
                        (*values, row.market.value, row.trading_day.isoformat()),
                    )
                    counts["updated"] += 1
        return counts

    def get(self, market: Market, trading_day: date) -> TradingSession | None:
        if not isinstance(market, Market):
            raise MarketDataError("market must be a supported Market value")
        if not isinstance(trading_day, date) or isinstance(trading_day, datetime):
            raise MarketDataError("trading_day must be a date")
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM trading_sessions WHERE market=? AND trading_day=?",
                (market.value, trading_day.isoformat()),
            ).fetchone()
        if row is None:
            return None
        return TradingSession(
            market=Market(row["market"]),
            trading_day=date.fromisoformat(row["trading_day"]),
            is_trading_day=bool(row["is_trading_day"]),
            timezone_name=row["timezone_name"],
            opens_at=time.fromisoformat(row["opens_at"]) if row["opens_at"] else None,
            closes_at=time.fromisoformat(row["closes_at"]) if row["closes_at"] else None,
            source_name=row["source_name"],
            source_reference=row["source_reference"],
            observed_at=datetime.fromisoformat(row["observed_at"]),
        )

    def classify(self, market: Market, now: datetime) -> dict[str, object]:
        """Classify a timestamp only against an explicit calendar row."""
        if now.tzinfo is None or now.utcoffset() is None:
            raise MarketDataError("now must be timezone-aware")
        if not isinstance(market, Market):
            raise MarketDataError("market must be a supported Market value")
        timezone_name = self.market_timezones.get(market)
        if timezone_name is None:
            return {"state": SessionState.UNKNOWN.value, "reason": "timezone_not_configured"}
        tz = ZoneInfo(timezone_name)
        local_now = now.astimezone(tz)
        session = self.get(market, local_now.date())
        if session is None:
            return {
                "state": SessionState.UNKNOWN.value,
                "local_date": local_now.date().isoformat(),
                "timezone": timezone_name,
                "reason": "no_verified_calendar_record",
            }
        if session.timezone_name != timezone_name:
            return {
                "state": SessionState.UNKNOWN.value,
                "local_date": local_now.date().isoformat(),
                "timezone": timezone_name,
                "reason": "calendar_timezone_mismatch",
            }
        if not session.is_trading_day:
            state = SessionState.HOLIDAY
        else:
            open_dt = datetime.combine(session.trading_day, session.opens_at, tzinfo=tz)
            close_dt = datetime.combine(session.trading_day, session.closes_at, tzinfo=tz)
            if local_now < open_dt:
                state = SessionState.PRE_OPEN
            elif local_now <= close_dt:
                state = SessionState.OPEN
            else:
                state = SessionState.CLOSED
        return {
            "state": state.value,
            "local_date": local_now.date().isoformat(),
            "timezone": session.timezone_name,
            "opens_at": session.opens_at.isoformat() if session.opens_at else None,
            "closes_at": session.closes_at.isoformat() if session.closes_at else None,
            "source_name": session.source_name,
            "source_reference": session.source_reference,
            "observed_at": session.observed_at.isoformat(),
        }

