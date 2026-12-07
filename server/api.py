"""Authenticated, non-broker HTTP API for IPO-Hunter.

Run locally with:
    IPO_HUNTER_API_KEY='<32+ character secret>' uvicorn server.api:app --host 127.0.0.1 --port 8000
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

from engine.ipo_analysis import analyze_ipo_offer
from engine.ipo_data import CurrencyUnit, IPOOfferRecord
from engine.order_intent import RiskLimits
from engine.order_preparation import OrderPreparationError, prepare_order_draft
from engine.order_store import LifecycleStatus, OrderStoreError, SQLiteOrderLedger


class RiskLimitsInput(BaseModel):
    max_capital: Decimal = Field(gt=0)
    max_quantity: int = Field(gt=0)
    min_price: Decimal = Field(gt=0)
    max_price: Decimal = Field(gt=0)

    @field_validator("max_capital", "min_price", "max_price", mode="before")
    @classmethod
    def require_decimal_strings(cls, value: Any) -> Any:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Monetary values must be decimal strings")
        return value

    @model_validator(mode="after")
    def validate_price_range(self) -> "RiskLimitsInput":
        if self.max_price < self.min_price:
            raise ValueError("max_price must be greater than or equal to min_price")
        return self


class DraftRequest(BaseModel):
    intent_id: str = Field(min_length=1, max_length=128)
    offer: dict[str, Any]
    available_capital: Decimal = Field(ge=0)
    user_capital_limit: Decimal = Field(gt=0)
    buying_power: Decimal = Field(ge=0)
    capital_currency_unit: CurrencyUnit
    max_source_age_seconds: int = Field(default=7200, gt=0, le=604800)
    risk_limits: RiskLimitsInput

    @field_validator("available_capital", "user_capital_limit", "buying_power", mode="before")
    @classmethod
    def require_decimal_strings(cls, value: Any) -> Any:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Monetary values must be decimal strings")
        return value


def _request_fingerprint(payload: DraftRequest) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _stored_order_payload(order: Any) -> dict[str, Any]:
    return {
        "intent_id": order.intent_id,
        "symbol": order.symbol,
        "quantity": order.quantity,
        "limit_price": str(order.limit_price),
        "status": order.status.value,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


def create_app(
    *,
    api_key: str | None = None,
    database_path: str | None = None,
) -> FastAPI:
    configured_key = api_key if api_key is not None else os.getenv("IPO_HUNTER_API_KEY", "")
    db_path = database_path or os.getenv(
        "IPO_HUNTER_DATABASE_PATH", "./data/ipo_hunter.sqlite3"
    )
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    ledger = SQLiteOrderLedger(db_path)

    app = FastAPI(
        title="IPO-Hunter API",
        version="0.1.0",
        description=(
            "Authenticated analysis and order-draft API. This service does not "
            "connect to a broker or submit live orders."
        ),
    )
    app.state.order_ledger = ledger
    app.state.api_key_configured = len(configured_key) >= 32

    def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
        if not app.state.api_key_configured:
            raise HTTPException(
                status_code=503,
                detail="Server API key is not configured; protected operations are disabled",
            )
        if x_api_key is None or not hmac.compare_digest(x_api_key, configured_key):
            raise HTTPException(status_code=401, detail="Invalid or missing API key")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "ipo-hunter-api",
            "broker_connection": "disabled",
        }

    @app.post("/v1/orders/drafts", dependencies=[Depends(require_api_key)])
    def create_order_draft(payload: DraftRequest) -> dict[str, Any]:
        fingerprint = _request_fingerprint(payload)
        try:
            offer = IPOOfferRecord.from_mapping(payload.offer)
            if not offer.source.reviewer_reference or not offer.source.reviewer_reference.strip():
                raise HTTPException(
                    status_code=422,
                    detail="A reviewer_reference is required for server-side draft preparation",
                )
            now = datetime.now(timezone.utc)
            analysis = analyze_ipo_offer(
                offer,
                available_capital=payload.available_capital,
                user_capital_limit=payload.user_capital_limit,
                buying_power=payload.buying_power,
                capital_currency_unit=payload.capital_currency_unit,
                now=now,
                max_source_age=timedelta(seconds=payload.max_source_age_seconds),
            )
            if not analysis.is_ready_for_human_review:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "ipo_analysis_blocked",
                        "status": analysis.status.value,
                        "reasons": list(analysis.reasons),
                        "suggested_quantity": analysis.suggested_quantity,
                    },
                )
            limits = RiskLimits(
                max_capital=payload.risk_limits.max_capital,
                max_quantity=payload.risk_limits.max_quantity,
                min_price=payload.risk_limits.min_price,
                max_price=payload.risk_limits.max_price,
            )
            stored = prepare_order_draft(
                analysis,
                offer,
                intent_id=payload.intent_id,
                risk_limits=limits,
                buying_power=payload.buying_power,
                ledger=ledger,
                actor="authenticated-api-client",
                audit_details={"request_fingerprint": fingerprint},
            )
            return {
                "analysis": {
                    "status": analysis.status.value,
                    "symbol": analysis.symbol,
                    "currency_unit": analysis.currency_unit.value,
                    "suggested_quantity": analysis.suggested_quantity,
                    "estimated_order_value": str(analysis.estimated_order_value),
                    "effective_budget": str(analysis.effective_budget),
                    "reasons": list(analysis.reasons),
                },
                "order": _stored_order_payload(stored),
                "next_action": "human_review_required",
                "idempotent_replay": False,
            }
        except OrderStoreError as exc:
            existing = ledger.get(payload.intent_id)
            if existing is not None:
                events = ledger.history(payload.intent_id)
                stored_fingerprint = next(
                    (
                        event.details.get("request_fingerprint")
                        for event in reversed(events)
                        if event.details.get("request_fingerprint")
                    ),
                    None,
                )
                if stored_fingerprint == fingerprint:
                    return {
                        "analysis": {
                            "status": analysis.status.value,
                            "symbol": analysis.symbol,
                            "currency_unit": analysis.currency_unit.value,
                            "suggested_quantity": analysis.suggested_quantity,
                            "estimated_order_value": str(analysis.estimated_order_value),
                            "effective_budget": str(analysis.effective_budget),
                            "reasons": list(analysis.reasons),
                        },
                        "order": _stored_order_payload(existing),
                        "next_action": "human_review_required",
                        "idempotent_replay": True,
                    }
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "intent_id_conflict",
                        "message": (
                            "This intent_id already belongs to a different or "
                            "legacy request; read its status instead of replacing it."
                        ),
                    },
                ) from exc
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/v1/orders/{intent_id}", dependencies=[Depends(require_api_key)])
    def get_order(intent_id: str) -> dict[str, Any]:
        order = ledger.get(intent_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order intent not found")
        return _stored_order_payload(order)

    @app.get(
        "/v1/orders/{intent_id}/history",
        dependencies=[Depends(require_api_key)],
    )
    def get_order_history(intent_id: str) -> dict[str, Any]:
        if ledger.get(intent_id) is None:
            raise HTTPException(status_code=404, detail="Order intent not found")
        events = ledger.history(intent_id)
        return {
            "intent_id": intent_id,
            "events": [
                {
                    "event_id": event.event_id,
                    "from_status": (
                        event.from_status.value if event.from_status else None
                    ),
                    "to_status": event.to_status.value,
                    "actor": event.actor,
                    "reason": event.reason,
                    "occurred_at": event.occurred_at,
                    "details": event.details,
                }
                for event in events
            ],
        }

    return app


app = create_app()
