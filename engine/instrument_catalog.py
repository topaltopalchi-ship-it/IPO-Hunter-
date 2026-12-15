"""Versioned instrument catalogue with an auditable change history."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from enum import Enum
import json
from pathlib import Path
import sqlite3
from typing import Iterable

from .market_data import Market, MarketDataError


class InstrumentStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class CatalogInstrument:
    instrument_id: str
    symbol: str
    market: Market
    status: InstrumentStatus = InstrumentStatus.UNKNOWN
    sector: str | None = None
    ins_code: str | None = None
    isin: str | None = None
    display_name: str | None = None
    valid_from: date | None = None

    def validate(self) -> None:
        for field in ("instrument_id", "symbol"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise MarketDataError(f"{field} is required")
        if not isinstance(self.market, Market):
            raise MarketDataError("market must be a supported Market value")
        if not isinstance(self.status, InstrumentStatus):
            raise MarketDataError("status must be a supported InstrumentStatus value")
        if self.ins_code is not None and (
            not isinstance(self.ins_code, str) or not self.ins_code.isdigit()
        ):
            raise MarketDataError("ins_code must contain digits only")
        if self.valid_from is not None and (
            not isinstance(self.valid_from, date) or isinstance(self.valid_from, datetime)
        ):
            raise MarketDataError("valid_from must be a date")


class InstrumentCatalog:
    """SQLite current-state catalogue plus append-only change events."""

    _FIELDS = (
        "symbol", "market", "status", "sector", "ins_code", "isin",
        "display_name", "valid_from",
    )

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database_path)
        db.row_factory = sqlite3.Row
        return db

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS instrument_catalog (
                    instrument_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    market TEXT NOT NULL,
                    status TEXT NOT NULL,
                    sector TEXT,
                    ins_code TEXT UNIQUE,
                    isin TEXT,
                    display_name TEXT,
                    valid_from TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_catalog_symbol
                    ON instrument_catalog(symbol);
                CREATE INDEX IF NOT EXISTS idx_catalog_market_status
                    ON instrument_catalog(market, status);
                CREATE TABLE IF NOT EXISTS instrument_history (
                    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    instrument_id TEXT NOT NULL,
                    changed_at TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    changed_fields TEXT NOT NULL,
                    before_json TEXT,
                    after_json TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    source_reference TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_instrument_history_id
                    ON instrument_history(instrument_id, history_id);
            """)

    @staticmethod
    def _serialize(item: CatalogInstrument) -> dict[str, str | None]:
        return {
            "symbol": item.symbol.strip(),
            "market": item.market.value,
            "status": item.status.value,
            "sector": item.sector,
            "ins_code": item.ins_code,
            "isin": item.isin,
            "display_name": item.display_name,
            "valid_from": item.valid_from.isoformat() if item.valid_from else None,
        }

    def upsert_many(
        self,
        instruments: Iterable[CatalogInstrument],
        *,
        source_name: str,
        source_reference: str,
        observed_at: datetime | None = None,
    ) -> dict[str, int]:
        if not isinstance(source_name, str) or not source_name.strip():
            raise MarketDataError("source_name is required")
        if not isinstance(source_reference, str) or not source_reference.strip():
            raise MarketDataError("source_reference is required")
        when = observed_at or datetime.now(timezone.utc)
        if when.tzinfo is None or when.utcoffset() is None:
            raise MarketDataError("observed_at must be timezone-aware")
        stamp = when.astimezone(timezone.utc).isoformat()
        items = list(instruments)
        seen_ids: set[str] = set()
        seen_codes: set[str] = set()
        for item in items:
            item.validate()
            if item.instrument_id in seen_ids:
                raise MarketDataError("duplicate instrument_id in catalogue batch")
            seen_ids.add(item.instrument_id)
            if item.ins_code:
                if item.ins_code in seen_codes:
                    raise MarketDataError("duplicate ins_code in catalogue batch")
                seen_codes.add(item.ins_code)

        counts = {"inserted": 0, "updated": 0, "unchanged": 0}
        with self._connect() as db:
            for item in items:
                after = self._serialize(item)
                previous_row = db.execute(
                    "SELECT * FROM instrument_catalog WHERE instrument_id=?",
                    (item.instrument_id,),
                ).fetchone()
                before = None
                if previous_row is not None:
                    before = {field: previous_row[field] for field in self._FIELDS}
                if before == after:
                    counts["unchanged"] += 1
                    continue
                change_type = "created" if before is None else "updated"
                changed_fields = (
                    list(after) if before is None
                    else [key for key in after if before[key] != after[key]]
                )
                db.execute(
                    """INSERT INTO instrument_catalog
                    (instrument_id,symbol,market,status,sector,ins_code,isin,
                     display_name,valid_from,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(instrument_id) DO UPDATE SET
                    symbol=excluded.symbol, market=excluded.market,
                    status=excluded.status, sector=excluded.sector,
                    ins_code=excluded.ins_code, isin=excluded.isin,
                    display_name=excluded.display_name,
                    valid_from=excluded.valid_from, updated_at=excluded.updated_at""",
                    (item.instrument_id, after["symbol"], after["market"],
                     after["status"], after["sector"], after["ins_code"],
                     after["isin"], after["display_name"], after["valid_from"], stamp),
                )
                db.execute(
                    """INSERT INTO instrument_history
                    (instrument_id,changed_at,change_type,changed_fields,
                     before_json,after_json,source_name,source_reference)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (item.instrument_id, stamp, change_type,
                     json.dumps(changed_fields, ensure_ascii=False),
                     json.dumps(before, ensure_ascii=False, sort_keys=True) if before else None,
                     json.dumps(after, ensure_ascii=False, sort_keys=True),
                     source_name.strip(), source_reference.strip()),
                )
                counts["inserted" if before is None else "updated"] += 1
        return counts

    def get(self, instrument_id: str) -> dict[str, str | None] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM instrument_catalog WHERE instrument_id=?",
                (instrument_id,),
            ).fetchone()
        if row is None:
            return None
        return {key: row[key] for key in (*self._FIELDS, "instrument_id", "updated_at")}

    def search(
        self, *, symbol_query: str | None = None, market: Market | None = None,
        status: InstrumentStatus | None = None, limit: int = 100,
    ) -> list[dict[str, str | None]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5000:
            raise MarketDataError("limit must be an integer between 1 and 5000")
        if market is not None and not isinstance(market, Market):
            raise MarketDataError("market must be a supported Market value")
        if status is not None and not isinstance(status, InstrumentStatus):
            raise MarketDataError("status must be a supported InstrumentStatus value")
        clauses, params = [], []
        if symbol_query:
            clauses.append("symbol LIKE ?")
            params.append("%" + symbol_query.strip() + "%")
        if market:
            clauses.append("market=?")
            params.append(market.value)
        if status:
            clauses.append("status=?")
            params.append(status.value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connect() as db:
            rows = db.execute(
                f"SELECT * FROM instrument_catalog{where} ORDER BY symbol LIMIT ?",
                (*params, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def history(self, instrument_id: str) -> list[dict[str, object]]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT history_id,instrument_id,changed_at,change_type,
                          changed_fields,before_json,after_json,source_name,source_reference
                   FROM instrument_history WHERE instrument_id=? ORDER BY history_id""",
                (instrument_id,),
            ).fetchall()
        return [dict(row) for row in rows]
