from datetime import date, datetime, timezone
import json

import pytest

from engine.instrument_catalog import (
    CatalogInstrument, InstrumentCatalog, InstrumentStatus,
)
from engine.market_data import Market, MarketDataError


def sample(**changes):
    values = dict(
        instrument_id="ins-100", symbol="نماد", market=Market.BORSE,
        status=InstrumentStatus.ACTIVE, sector="فلزات", ins_code="100100",
        isin="IR0000000000", display_name="شرکت نمونه",
        valid_from=date(2025, 1, 1),
    )
    values.update(changes)
    return CatalogInstrument(**values)


def observed():
    return datetime(2026, 12, 8, 10, tzinfo=timezone.utc)


def test_insert_and_read_catalogue_item(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    result = catalog.upsert_many(
        [sample()], source_name="fixture", source_reference="fixture://symbols",
        observed_at=observed(),
    )
    assert result == {"inserted": 1, "updated": 0, "unchanged": 0}
    assert catalog.get("ins-100")["symbol"] == "نماد"
    assert catalog.get("ins-100")["status"] == "active"


def test_changes_are_audited_and_old_values_preserved(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    catalog.upsert_many(
        [sample()], source_name="fixture", source_reference="fixture://v1",
        observed_at=observed(),
    )
    changed = sample(
        symbol="نمادجدید", status=InstrumentStatus.SUSPENDED,
        display_name="نام تازه",
    )
    result = catalog.upsert_many(
        [changed], source_name="fixture", source_reference="fixture://v2",
        observed_at=observed(),
    )
    assert result["updated"] == 1
    history = catalog.history("ins-100")
    assert len(history) == 2
    assert history[1]["change_type"] == "updated"
    assert json.loads(history[1]["before_json"])["symbol"] == "نماد"
    assert set(json.loads(history[1]["changed_fields"])) == {
        "symbol", "status", "display_name"
    }


def test_identical_replay_does_not_create_duplicate_history(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    for _ in range(2):
        result = catalog.upsert_many(
            [sample()], source_name="fixture", source_reference="fixture://symbols",
            observed_at=observed(),
        )
    assert result == {"inserted": 0, "updated": 0, "unchanged": 1}
    assert len(catalog.history("ins-100")) == 1


def test_search_filters_by_market_status_and_symbol(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    catalog.upsert_many(
        [
            sample(),
            sample(
                instrument_id="ins-200", symbol="نماد دوم",
                market=Market.FARABOURSE, status=InstrumentStatus.SUSPENDED,
                ins_code="200200",
            ),
        ],
        source_name="fixture", source_reference="fixture://symbols",
        observed_at=observed(),
    )
    assert len(catalog.search(market=Market.BORSE, status=InstrumentStatus.ACTIVE)) == 1
    assert len(catalog.search(symbol_query="دوم")) == 1


@pytest.mark.parametrize("bad", [
    sample(instrument_id=""), sample(symbol=" "),
    sample(status="active"), sample(market="بورس"),
    sample(ins_code="12X"),
])
def test_invalid_catalogue_records_are_rejected(bad):
    with pytest.raises(MarketDataError):
        bad.validate()


def test_duplicate_ids_and_codes_in_batch_are_rejected(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    with pytest.raises(MarketDataError, match="duplicate instrument_id"):
        catalog.upsert_many(
            [sample(), sample()], source_name="fixture",
            source_reference="fixture://dup", observed_at=observed(),
        )
    with pytest.raises(MarketDataError, match="duplicate ins_code"):
        catalog.upsert_many(
            [sample(), sample(instrument_id="ins-200")],
            source_name="fixture", source_reference="fixture://dup",
            observed_at=observed(),
        )


def test_unique_instrument_code_conflict_does_not_overwrite_other_symbol(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    catalog.upsert_many(
        [sample()], source_name="fixture", source_reference="fixture://v1",
        observed_at=observed(),
    )
    with pytest.raises(Exception):
        catalog.upsert_many(
            [sample(instrument_id="ins-200", symbol="دیگر")],
            source_name="fixture", source_reference="fixture://v2",
            observed_at=observed(),
        )
    assert catalog.get("ins-100")["symbol"] == "نماد"
    assert catalog.get("ins-200") is None


def test_naive_observation_time_and_invalid_limit_are_rejected(tmp_path):
    catalog = InstrumentCatalog(tmp_path / "catalog.sqlite3")
    with pytest.raises(MarketDataError, match="timezone-aware"):
        catalog.upsert_many(
            [sample()], source_name="fixture", source_reference="fixture://x",
            observed_at=datetime(2026, 12, 8),
        )
    with pytest.raises(MarketDataError, match="limit"):
        catalog.search(limit=0)
