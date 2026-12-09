"""Strict CSV import and validation for reviewed instrument catalogue snapshots."""
from __future__ import annotations

import csv
from datetime import date, datetime
from io import StringIO
from typing import Iterable

from .instrument_catalog import (
    CatalogInstrument,
    InstrumentCatalog,
    InstrumentStatus,
)
from .market_data import Market, MarketDataError


class CatalogImportError(MarketDataError):
    """CSV catalogue input failed validation; no rows were persisted."""


REQUIRED_COLUMNS = {"instrument_id", "symbol", "market", "status"}
OPTIONAL_COLUMNS = {
    "sector", "ins_code", "isin", "display_name", "valid_from",
}
ALLOWED_COLUMNS = REQUIRED_COLUMNS | OPTIONAL_COLUMNS
MAX_IMPORT_ROWS = 50000


def parse_catalog_csv(csv_text: str) -> list[CatalogInstrument]:
    """Parse and validate the entire CSV before any database write."""
    if not isinstance(csv_text, str) or not csv_text.strip():
        raise CatalogImportError("CSV content is empty")
    try:
        reader = csv.DictReader(StringIO(csv_text))
        headers = reader.fieldnames
        if not headers:
            raise CatalogImportError("CSV header row is missing")
        if len(headers) != len(set(headers)):
            raise CatalogImportError("CSV contains duplicate column names")
        missing = REQUIRED_COLUMNS - set(headers)
        unknown = set(headers) - ALLOWED_COLUMNS
        if missing:
            raise CatalogImportError(
                "Missing required columns: " + ", ".join(sorted(missing))
            )
        if unknown:
            raise CatalogImportError(
                "Unsupported columns: " + ", ".join(sorted(unknown))
            )

        parsed: list[CatalogInstrument] = []
        seen_ids: set[str] = set()
        seen_codes: set[str] = set()
        for line_number, row in enumerate(reader, start=2):
            if line_number > MAX_IMPORT_ROWS + 1:
                raise CatalogImportError(
                    f"CSV exceeds the {MAX_IMPORT_ROWS} row import limit"
                )
            if None in row:
                raise CatalogImportError(f"Row {line_number}: too many fields")
            if not any((value or "").strip() for value in row.values()):
                continue
            values = {key: (value or "").strip() for key, value in row.items()}
            try:
                market = Market(values["market"])
                status = InstrumentStatus(values["status"])
                valid_from = (
                    date.fromisoformat(values["valid_from"])
                    if values.get("valid_from") else None
                )
                item = CatalogInstrument(
                    instrument_id=values["instrument_id"],
                    symbol=values["symbol"],
                    market=market,
                    status=status,
                    sector=values.get("sector") or None,
                    ins_code=values.get("ins_code") or None,
                    isin=values.get("isin") or None,
                    display_name=values.get("display_name") or None,
                    valid_from=valid_from,
                )
                item.validate()
            except (ValueError, TypeError) as exc:
                raise CatalogImportError(
                    f"Row {line_number}: invalid value ({exc})"
                ) from exc
            if item.instrument_id in seen_ids:
                raise CatalogImportError(
                    f"Row {line_number}: duplicate instrument_id {item.instrument_id}"
                )
            seen_ids.add(item.instrument_id)
            if item.ins_code:
                if item.ins_code in seen_codes:
                    raise CatalogImportError(
                        f"Row {line_number}: duplicate ins_code {item.ins_code}"
                    )
                seen_codes.add(item.ins_code)
            parsed.append(item)

        if not parsed:
            raise CatalogImportError("CSV contains no instrument records")
        return parsed
    except csv.Error as exc:
        raise CatalogImportError(f"Malformed CSV: {exc}") from exc


def import_catalog_csv(
    catalog: InstrumentCatalog,
    csv_text: str,
    *,
    source_name: str,
    source_reference: str,
    observed_at: datetime | None = None,
) -> dict[str, int]:
    """Validate the whole file, then atomically upsert it into the catalogue."""
    instruments = parse_catalog_csv(csv_text)
    try:
        return catalog.upsert_many(
            instruments,
            source_name=source_name,
            source_reference=source_reference,
            observed_at=observed_at,
        )
    except MarketDataError:
        # InstrumentCatalog uses a single SQLite transaction for this batch.
        raise
