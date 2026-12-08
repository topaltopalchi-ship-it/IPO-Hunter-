from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from server.api import create_app


API_KEY = "test-api-key-that-is-at-least-32-characters-long"


def make_client(tmp_path, api_key=API_KEY):
    app = create_app(
        api_key=api_key,
        database_path=str(tmp_path / "api.sqlite3"),
    )
    return TestClient(app)


def valid_payload(intent_id="api-ipo1-20261207"):
    now = datetime.now(timezone.utc)
    return {
        "intent_id": intent_id,
        "offer": {
            "symbol": "IPO1",
            "offer_price": "12500",
            "max_quantity_per_person": 300,
            "minimum_quantity": 10,
            "currency_unit": "IRR",
            "source": {
                "source_name": "Official announcement",
                "source_reference": "official-notice-1",
                "published_at": (now - timedelta(seconds=30)).isoformat(),
                "retrieved_at": (now - timedelta(seconds=10)).isoformat(),
                "source_kind": "official",
                "verification_status": "verified",
                "reviewer_reference": "review-123",
            },
        },
        "available_capital": "1000000",
        "user_capital_limit": "500000",
        "buying_power": "400000",
        "capital_currency_unit": "IRR",
        "max_source_age_seconds": 3600,
        "risk_limits": {
            "max_capital": "400000",
            "max_quantity": 100,
            "min_price": "10000",
            "max_price": "15000",
        },
    }


def headers(key=API_KEY):
    return {"X-API-Key": key}


def test_health_is_public_and_reports_broker_disabled(tmp_path):
    response = make_client(tmp_path).get("/health")
    assert response.status_code == 200
    assert response.json()["broker_connection"] == "disabled"


def test_protected_route_rejects_missing_or_wrong_key(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload()
    assert client.post("/v1/orders/drafts", json=payload).status_code == 401
    assert client.post(
        "/v1/orders/drafts", json=payload, headers=headers("wrong-key")
    ).status_code == 401


def test_unconfigured_short_key_disables_protected_routes(tmp_path):
    client = make_client(tmp_path, api_key="short")
    response = client.get("/v1/orders/does-not-exist", headers=headers("short"))
    assert response.status_code == 503


def test_create_draft_and_read_it_back(tmp_path):
    client = make_client(tmp_path)
    response = client.post(
        "/v1/orders/drafts", json=valid_payload(), headers=headers()
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["analysis"]["status"] == "ready_for_human_review"
    assert data["order"]["status"] == "VALIDATED"
    assert data["order"]["quantity"] == 32
    assert data["next_action"] == "human_review_required"

    fetched = client.get(
        "/v1/orders/api-ipo1-20261207", headers=headers()
    )
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "VALIDATED"


def test_history_endpoint_returns_audit_events(tmp_path):
    client = make_client(tmp_path)
    client.post("/v1/orders/drafts", json=valid_payload(), headers=headers())
    response = client.get(
        "/v1/orders/api-ipo1-20261207/history", headers=headers()
    )
    assert response.status_code == 200
    assert [event["to_status"] for event in response.json()["events"]] == [
        "DRAFT", "VALIDATED"
    ]


def test_stale_offer_is_blocked_without_persisting_order(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("stale-offer")
    payload["max_source_age_seconds"] = 1
    payload["offer"]["source"]["published_at"] = "2020-01-01T00:00:00Z"
    payload["offer"]["source"]["retrieved_at"] = "2020-01-01T00:00:00Z"
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "ipo_analysis_blocked"
    assert client.get("/v1/orders/stale-offer", headers=headers()).status_code == 404


def test_identical_replay_returns_existing_order_without_duplicate(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload()
    first = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert first.status_code == 200
    assert first.json()["idempotent_replay"] is False

    replay = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert replay.status_code == 200
    assert replay.json()["idempotent_replay"] is True
    assert replay.json()["order"]["intent_id"] == first.json()["order"]["intent_id"]
    assert replay.json()["order"]["status"] == "VALIDATED"
    history = client.get(
        "/v1/orders/api-ipo1-20261207/history", headers=headers()
    ).json()["events"]
    assert [event["to_status"] for event in history] == ["DRAFT", "VALIDATED"]


def test_reusing_intent_id_with_different_payload_returns_conflict(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload()
    assert client.post("/v1/orders/drafts", json=payload, headers=headers()).status_code == 200

    changed = valid_payload()
    changed["user_capital_limit"] = "450000"
    response = client.post("/v1/orders/drafts", json=changed, headers=headers())
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "intent_id_conflict"
    history = client.get(
        "/v1/orders/api-ipo1-20261207/history", headers=headers()
    ).json()["events"]
    assert [event["to_status"] for event in history] == ["DRAFT", "VALIDATED"]


def test_currency_mismatch_is_blocked(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("currency-mismatch")
    payload["capital_currency_unit"] = "IRT"
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert "currency_unit_mismatch" in response.json()["detail"]["reasons"]


def test_risk_limits_are_rechecked_before_storage(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("risk-limit-fail")
    payload["risk_limits"]["max_capital"] = "100000"
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert client.get("/v1/orders/risk-limit-fail", headers=headers()).status_code == 404


def test_missing_reviewer_reference_is_rejected(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("no-reviewer")
    del payload["offer"]["source"]["reviewer_reference"]
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert "reviewer_reference is required" in response.json()["detail"]
    assert client.get("/v1/orders/no-reviewer", headers=headers()).status_code == 404


def test_monetary_json_numbers_are_rejected_instead_of_coerced(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("numeric-money")
    payload["available_capital"] = 1000000
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert client.get("/v1/orders/numeric-money", headers=headers()).status_code == 404


def test_numeric_risk_limit_money_is_rejected(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("numeric-risk-money")
    payload["risk_limits"]["max_capital"] = 400000
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert client.get("/v1/orders/numeric-risk-money", headers=headers()).status_code == 404


def test_invalid_price_range_is_rejected_before_order_storage(tmp_path):
    client = make_client(tmp_path)
    payload = valid_payload("invalid-price-range")
    payload["risk_limits"]["min_price"] = "16000"
    payload["risk_limits"]["max_price"] = "15000"
    response = client.post("/v1/orders/drafts", json=payload, headers=headers())
    assert response.status_code == 422
    assert client.get("/v1/orders/invalid-price-range", headers=headers()).status_code == 404
