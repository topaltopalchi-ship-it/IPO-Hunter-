# Reviewed CSV import for the instrument catalogue

The importer accepts a strict UTF-8 CSV snapshot. Required columns:

- `instrument_id`
- `symbol`
- `market` (`bourse`, `farabourse`, or `other`)
- `status` (`active`, `suspended`, `inactive`, or `unknown`)

Optional columns: `sector`, `ins_code`, `isin`, `display_name`, `valid_from`
(`YYYY-MM-DD`).

## Safety behavior

- Rejects missing, duplicate, or unknown headers.
- Rejects invalid enums, dates, source codes, duplicate IDs/codes, and malformed rows.
- Validates the complete file before writing anything.
- Enforces a 50,000-record maximum.
- Persists source name and source reference into each history event.
- Uses the catalogue's SQLite transaction so a conflicting record rolls back the batch.

## Example

```python
from engine.instrument_catalog import InstrumentCatalog
from engine.instrument_catalog_import import import_catalog_csv

catalog = InstrumentCatalog("data/instruments.sqlite3")
with open("reviewed_symbols.csv", encoding="utf-8-sig", newline="") as file:
    content = file.read()

result = import_catalog_csv(
    catalog,
    content,
    source_name="reviewed-official-export",
    source_reference="publisher-snapshot-id-or-file-hash",
)
```

This feature imports a reviewed file; it does not download market data, verify
that a publisher is official, or establish that the dataset is complete/current.
Do not mark a snapshot as authoritative until its publisher, terms, timestamp,
coverage, and integrity have been independently checked.
