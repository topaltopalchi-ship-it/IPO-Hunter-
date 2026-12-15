from datetime import datetime, timezone

import pytest

from engine.instrument_catalog import InstrumentCatalog, InstrumentStatus
from engine.instrument_catalog_import import (
    CatalogImportError, import_catalog_csv, parse_catalog_csv,
)
from engine.market_data import Market


HEADER = (
    "instrument_id,symbol,market,status,sector,ins_code,isin,"
    "display_name,valid_from\n"
)


def csv_row(
    instrument_id="id-1", symbol="نماد", market="bourse",
    status="active", ins_code="123456", valid_from="2025-01-01",
):
    return (
        f"{instrument_id},{symbol},{market},{status},industry,"
        f"{ins_code},IR0000000000,Sample Company,{valid_from}\n"
    )


def test_parse_and_validate_csv_rows():
    items = parse_catalog_csv(HEADER + csv_row())
    assert len(items) == 1
    assert items[0].market == Market.BORSE
    assert items[0].status == InstrumentStatus.ACTIVE


def test_import_commits_valid_snapshot_with_source_provenance(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    result = import_catalog_csv(
        catalog, HEADER + csv_row(),
        source_name="reviewed-file",
        source_reference="sha256:fixture-snapshot",
        observed_at=datetime(2026, 12, 9, tzinfo=timezone.utc),
    )
    assert result["inserted"] == 1
    history = catalog.history("id-1")
    assert history[0]["source_name"] == "reviewed-file"
    assert history[0]["source_reference"] == "sha256:fixture-snapshot"


@pytest.mark.parametrize("bad_csv, message", [
    ("", "empty"),
    ("", "empty"),
    ("instrument_id,symbol\nid-1,نماد\n", "Missing required"),
    (HEADER + csv_row(market="unknown-market"), "Row 2"),
    (HEADER + csv_row(valid_from="not-a-date"), "Row 2"),
    (HEADER + csv_row(ins_code="12X"), "Row 2"),
    (HEADER + csv_row() + csv_row(instrument_id="id-1", ins_code="654321"),
     "duplicate instrument_id"),
    (HEADER + csv_row() + csv_row(instrument_id="id-2"),
     "duplicate ins_code"),
    (HEADER.replace("symbol", "symbol,symbol", 1) + "id-1,نماد,نماد,bourse,active\n",
     "duplicate column"),
    (HEADER.replace("valid_from", "valid_from,unexpected") + 
     "id-1,نماد,bourse,active,industry,123456,ISIN,Name,2025-01-01,x\n",
     "Unsupported columns"),
])
def test_invalid_csv_is_rejected(bad_csv, message):
    with pytest.raises(CatalogImportError, match=message):
        parse_catalog_csv(bad_csv)


def test_invalid_later_row_does_not_partially_write(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    invalid = HEADER + csv_row() + csv_row(
        instrument_id="id-2", symbol="دوم", ins_code="12X"
    )
    with pytest.raises(CatalogImportError):
        import_catalog_csv(
            catalog, invalid, source_name="fixture",
            source_reference="fixture://invalid",
        )
    assert catalog.search() == []


def test_blank_rows_are_ignored_but_empty_dataset_is_rejected():
    with pytest.raises(CatalogImportError, match="no instrument"):
        parse_catalog_csv(HEADER + "\n \n")


def test_extra_csv_fields_are_rejected():
    with pytest.raises(CatalogImportError, match="too many fields"):
        parse_catalog_csv(HEADER + csv_row().strip() + ",unexpected\n")
