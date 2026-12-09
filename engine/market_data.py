"""Canonical, provenance-aware market-data contracts and local SQLite store.

This module is deliberately offline-first. It does not scrape or call upstream
services. Live provider adapters must be reviewed and connected separately.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterable, Mapping


class MarketDataError(ValueError):
    """Invalid market-data input or persistence operation."""


class Market(str, Enum):
    BORSE = "bourse"
    FARABOURSE = "farabourse"
    OTHER = "other"


class PriceUnit(str, Enum):
    IRR = "IRR"
    IRT = "IRT"


class QualitySeverity(str, Enum):
    INFO = "info"
    WARN = "warn"
    ERROR = "error"


def _decimal(value: Any, field: str, *, allow_zero: bool = False) -> Decimal:
    if isinstance(value, bool):
        raise MarketDataError(f"{field} must be a decimal value")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise MarketDataError(f"{field} must be a decimal value") from exc
    if not result.is_finite() or (result < 0 if allow_zero else result <= 0):
        qualifier = "non-negative" if allow_zero else "positive"
        raise MarketDataError(f"{field} must be finite and {qualifier}")
    return result


def _timestamp(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise MarketDataError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class SourceProvenance:
    source_name: str
    source_reference: str
    retrieved_at: datetime
    published_at: datetime | None = None
    parser_version: str = "1"

    def validate(self) -> None:
        if not self.source_name.strip() or not self.source_reference.strip():
            raise MarketDataError("Source name and reference are required")
        retrieved = _timestamp(self.retrieved_at, "retrieved_at")
        if self.published_at is not None:
            published = _timestamp(self.published_at, "published_at")
            if retrieved < published:
                raise MarketDataError("retrieved_at cannot precede published_at")
        if not self.parser_version.strip():
            raise MarketDataError("parser_version is required")


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    symbol: str
    market: Market
    ins_code: str | None = None
    isin: str | None = None
    sector: str | None = None
    active: bool = True

    def validate(self) -> None:
        if not isinstance(self.instrument_id, str) or not self.instrument_id.strip():
            raise MarketDataError("Instrument ID is required")
        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise MarketDataError("Symbol is required")
        if not isinstance(self.market, Market):
            raise MarketDataError("market must be a supported Market value")
        if self.ins_code is not None and (
            not isinstance(self.ins_code, str) or not self.ins_code.isdigit()
        ):
            raise MarketDataError("ins_code must contain digits only")


@dataclass(frozen=True)
class DailyBar:
    instrument_id: str
    trading_day: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    traded_value: Decimal | None
    price_unit: PriceUnit
    source: SourceProvenance

    def validate(self) -> None:
        if not isinstance(self.instrument_id, str) or not self.instrument_id.strip():
            raise MarketDataError("instrument_id is required")
        if not isinstance(self.trading_day, date) or isinstance(self.trading_day, datetime):
            raise MarketDataError("trading_day must be a date")
        if not isinstance(self.price_unit, PriceUnit):
            raise MarketDataError("price_unit must be IRR or IRT")
        if not isinstance(self.source, SourceProvenance):
            raise MarketDataError("source provenance is required")
        prices = {
            "open": _decimal(self.open, "open"),
            "high": _decimal(self.high, "high"),
            "low": _decimal(self.low, "low"),
            "close": _decimal(self.close, "close"),
        }
        if prices["high"] < max(prices.values()):
            raise MarketDataError("high is inconsistent with OHLC")
        if prices["low"] > min(prices.values()):
            raise MarketDataError("low is inconsistent with OHLC")
        if isinstance(self.volume, bool) or not isinstance(self.volume, int) or self.volume < 0:
            raise MarketDataError("volume must be a non-negative integer")
        if self.traded_value is not None:
            _decimal(self.traded_value, "traded_value", allow_zero=True)
        self.source.validate()


@dataclass(frozen=True)
class QualityIssue:
    severity: QualitySeverity
    code: str
    message: str
    instrument_id: str | None = None
    trading_day: date | None = None


@dataclass(frozen=True)
class IngestResult:
    snapshot_id: int
    payload_sha256: str
    inserted_bars: int
    updated_bars: int
    unchanged_bars: int
    issues: tuple[QualityIssue, ...]


class MarketDataStore:
    """SQLite raw-snapshot ledger and idempotent canonical daily-bar store."""

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS instruments (
                    instrument_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    market TEXT NOT NULL,
                    ins_code TEXT UNIQUE,
                    isin TEXT,
                    sector TEXT,
                    active INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS raw_snapshots (
                    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_name TEXT NOT NULL,
                    source_reference TEXT NOT NULL,
                    retrieved_at TEXT NOT NULL,
                    published_at TEXT,
                    parser_version TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    raw_payload TEXT NOT NULL,
                    UNIQUE(source_name, source_reference, payload_sha256)
                );
                CREATE TABLE IF NOT EXISTS daily_bars (
                    instrument_id TEXT NOT NULL REFERENCES instruments(instrument_id),
                    trading_day TEXT NOT NULL,
                    open TEXT NOT NULL,
                    high TEXT NOT NULL,
                    low TEXT NOT NULL,
                    close TEXT NOT NULL,
                    volume INTEGER NOT NULL,
                    traded_value TEXT,
                    price_unit TEXT NOT NULL,
                    source_snapshot_id INTEGER NOT NULL REFERENCES raw_snapshots(snapshot_id),
                    PRIMARY KEY(instrument_id, trading_day)
                );
                CREATE TABLE IF NOT EXISTS data_quality_log (
                    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_id INTEGER REFERENCES raw_snapshots(snapshot_id),
                    severity TEXT NOT NULL,
                    code TEXT NOT NULL,
                    message TEXT NOT NULL,
                    instrument_id TEXT,
                    trading_day TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def upsert_instruments(self, instruments: Iterable[Instrument]) -> int:
        rows = list(instruments)
        for row in rows:
            row.validate()
        with self._connect() as db:
            for row in rows:
                db.execute(
                    """INSERT INTO instruments
                    (instrument_id,symbol,market,ins_code,isin,sector,active)
                    VALUES (?,?,?,?,?,?,?)
                    ON CONFLICT(instrument_id) DO UPDATE SET
                    symbol=excluded.symbol, market=excluded.market,
                    ins_code=excluded.ins_code, isin=excluded.isin,
                    sector=excluded.sector, active=excluded.active""",
                    (row.instrument_id, row.symbol.strip(), row.market.value,
                     row.ins_code, row.isin, row.sector, int(row.active)),
                )
        return len(rows)

    def get_instrument(self, instrument_id: str) -> dict[str, Any] | None:
        """Return the canonical instrument record used to validate analysis identity."""
        with self._connect() as db:
            row = db.execute(
                """SELECT instrument_id,symbol,market,ins_code,isin,sector,active
                   FROM instruments WHERE instrument_id=?""",
                (instrument_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def ingest_daily_bars(
        self,
        bars: Iterable[DailyBar],
        *,
        raw_payload: Mapping[str, Any] | list[Any],
        source: SourceProvenance,
    ) -> IngestResult:
        source.validate()
        rows = list(bars)
        for row in rows:
            row.validate()
            if row.source != source:
                raise MarketDataError("All bars must carry the batch source provenance")
        canonical = json.dumps(raw_payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False, default=str)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        retrieved = _timestamp(source.retrieved_at, "retrieved_at").isoformat()
        published = (_timestamp(source.published_at, "published_at").isoformat()
                     if source.published_at else None)
        inserted = updated = unchanged = 0
        issues: list[QualityIssue] = []
        with self._connect() as db:
            existing_snapshot = db.execute(
                """SELECT snapshot_id FROM raw_snapshots
                   WHERE source_name=? AND source_reference=? AND payload_sha256=?""",
                (source.source_name, source.source_reference, digest),
            ).fetchone()
            if existing_snapshot:
                snapshot_id = int(existing_snapshot["snapshot_id"])
            else:
                cursor = db.execute(
                    """INSERT INTO raw_snapshots
                    (source_name,source_reference,retrieved_at,published_at,
                     parser_version,payload_sha256,raw_payload)
                    VALUES (?,?,?,?,?,?,?)""",
                    (source.source_name, source.source_reference, retrieved,
                     published, source.parser_version, digest, canonical),
                )
                snapshot_id = int(cursor.lastrowid)

            for bar in rows:
                if not db.execute(
                    "SELECT 1 FROM instruments WHERE instrument_id=?",
                    (bar.instrument_id,),
                ).fetchone():
                    raise MarketDataError(f"Unknown instrument: {bar.instrument_id}")
                day = bar.trading_day.isoformat()
                values = (str(bar.open), str(bar.high), str(bar.low), str(bar.close),
                          bar.volume, str(bar.traded_value) if bar.traded_value is not None else None,
                          bar.price_unit.value)
                previous = db.execute(
                    """SELECT open,high,low,close,volume,traded_value,price_unit
                       FROM daily_bars WHERE instrument_id=? AND trading_day=?""",
                    (bar.instrument_id, day),
                ).fetchone()
                if previous is None:
                    db.execute(
                        """INSERT INTO daily_bars
                        (instrument_id,trading_day,open,high,low,close,volume,
                         traded_value,price_unit,source_snapshot_id)
                        VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (bar.instrument_id, day, *values, snapshot_id),
                    )
                    inserted += 1
                elif tuple(previous) == values:
                    unchanged += 1
                else:
                    db.execute(
                        """UPDATE daily_bars SET open=?,high=?,low=?,close=?,volume=?,
                        traded_value=?,price_unit=?,source_snapshot_id=?
                        WHERE instrument_id=? AND trading_day=?""",
                        (*values, snapshot_id, bar.instrument_id, day),
                    )
                    updated += 1
                    issues.append(QualityIssue(
                        QualitySeverity.WARN, "historical_value_revised",
                        "A previously stored daily bar was revised by the source.",
                        bar.instrument_id, bar.trading_day,
                    ))
            now = datetime.now(timezone.utc).isoformat()
            for issue in issues:
                db.execute(
                    """INSERT INTO data_quality_log
                    (snapshot_id,severity,code,message,instrument_id,trading_day,created_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (snapshot_id, issue.severity.value, issue.code, issue.message,
                     issue.instrument_id, issue.trading_day.isoformat(), now),
                )
        return IngestResult(snapshot_id, digest, inserted, updated, unchanged, tuple(issues))

    def get_daily_bars(self, instrument_id: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT instrument_id,trading_day,open,high,low,close,volume,
                traded_value,price_unit,source_snapshot_id FROM daily_bars
                WHERE instrument_id=? ORDER BY trading_day""",
                (instrument_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def snapshot_count(self) -> int:
        with self._connect() as db:
            return int(db.execute("SELECT COUNT(*) FROM raw_snapshots").fetchone()[0])

    def get_data_status(
        self,
        instrument_id: str,
        *,
        as_of: datetime,
        max_age: timedelta,
    ) -> dict[str, Any] | None:
        """Return retrieval freshness for the newest stored bar.

        Freshness measures how recently the source snapshot was retrieved,
        not whether the exchange has published a newer trading session.
        The caller must choose a source- and market-appropriate max_age.
        """
        checked_at = _timestamp(as_of, "as_of")
        if not isinstance(max_age, timedelta) or max_age <= timedelta(0):
            raise MarketDataError("max_age must be a positive timedelta")
        with self._connect() as db:
            row = db.execute(
                """SELECT b.instrument_id,b.trading_day,b.source_snapshot_id,
                          s.source_name,s.source_reference,s.retrieved_at,
                          s.published_at,s.parser_version,s.payload_sha256
                   FROM daily_bars AS b
                   JOIN raw_snapshots AS s ON s.snapshot_id=b.source_snapshot_id
                   WHERE b.instrument_id=?
                   ORDER BY b.trading_day DESC LIMIT 1""",
                (instrument_id,),
            ).fetchone()
        if row is None:
            return None
        retrieved_at = datetime.fromisoformat(row["retrieved_at"])
        age = checked_at - _timestamp(retrieved_at, "retrieved_at")
        age_seconds = age.total_seconds()
        return {
            "instrument_id": row["instrument_id"],
            "trading_day": row["trading_day"],
            "source_snapshot_id": row["source_snapshot_id"],
            "source_name": row["source_name"],
            "source_reference": row["source_reference"],
            "retrieved_at": row["retrieved_at"],
            "published_at": row["published_at"],
            "parser_version": row["parser_version"],
            "payload_sha256": row["payload_sha256"],
            "age_seconds": age_seconds,
            "is_fresh": timedelta(0) <= age <= max_age,
            "status": (
                "future_timestamp" if age < timedelta(0)
                else "fresh" if age <= max_age
                else "stale"
            ),
        }

    def require_fresh_data(
        self,
        instrument_id: str,
        *,
        as_of: datetime,
        max_age: timedelta,
    ) -> dict[str, Any]:
        """Fail closed unless a recent source snapshot exists for the symbol."""
        status = self.get_data_status(
            instrument_id, as_of=as_of, max_age=max_age
        )
        if status is None:
            raise MarketDataError(
                f"No market data is available for instrument {instrument_id}"
            )
        if not status["is_fresh"]:
            raise MarketDataError(
                f"Market data for {instrument_id} is not fresh: {status['status']}"
            )
        return status

    def get_quality_issues(self, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return recent persisted data-quality warnings and errors."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise MarketDataError("limit must be a positive integer")
        with self._connect() as db:
            rows = db.execute(
                """SELECT issue_id,snapshot_id,severity,code,message,
                          instrument_id,trading_day,created_at
                   FROM data_quality_log ORDER BY issue_id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
