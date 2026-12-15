"""Durable local order-intent ledger; this module never contacts a broker."""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
import json
import sqlite3

from engine.order_intent import OrderIntent, OrderStatus


class OrderStoreError(RuntimeError):
    """Raised when an order-ledger operation cannot be completed safely."""


class LifecycleStatus(str, Enum):
    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    APPROVED = "APPROVED"
    ARMED = "ARMED"
    SUBMITTING = "SUBMITTING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    UNKNOWN = "UNKNOWN"
    RECONCILED = "RECONCILED"
    CANCELLED = "CANCELLED"


_ALLOWED_TRANSITIONS = {
    LifecycleStatus.DRAFT: {LifecycleStatus.VALIDATED, LifecycleStatus.CANCELLED},
    LifecycleStatus.VALIDATED: {LifecycleStatus.APPROVED, LifecycleStatus.CANCELLED},
    LifecycleStatus.APPROVED: {LifecycleStatus.ARMED, LifecycleStatus.CANCELLED},
    LifecycleStatus.ARMED: {LifecycleStatus.SUBMITTING, LifecycleStatus.CANCELLED},
    LifecycleStatus.SUBMITTING: {
        LifecycleStatus.ACCEPTED, LifecycleStatus.REJECTED, LifecycleStatus.UNKNOWN
    },
    LifecycleStatus.UNKNOWN: {LifecycleStatus.RECONCILED},
    LifecycleStatus.ACCEPTED: set(),
    LifecycleStatus.REJECTED: set(),
    LifecycleStatus.RECONCILED: set(),
    LifecycleStatus.CANCELLED: set(),
}


@dataclass(frozen=True)
class StoredOrderIntent:
    intent_id: str
    symbol: str
    quantity: int
    limit_price: Decimal
    status: LifecycleStatus
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class AuditEvent:
    event_id: int
    intent_id: str
    from_status: LifecycleStatus | None
    to_status: LifecycleStatus
    actor: str
    reason: str
    occurred_at: str
    details: dict


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteOrderLedger:
    """SQLite-backed intent ledger with atomic transitions and append-only events.

    This is persistence and bookkeeping only. It never submits, retries, or
    cancels broker orders. ARMED means approved and ready, not submitted.
    Callers must reconcile UNKNOWN outcomes before any new action.
    """

    def __init__(self, database_path: str) -> None:
        if not database_path or not database_path.strip():
            raise OrderStoreError("A database path is required")
        self.database_path = database_path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS order_intents (
                    intent_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity > 0),
                    limit_price TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    intent_id TEXT NOT NULL REFERENCES order_intents(intent_id),
                    from_status TEXT,
                    to_status TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_intent
                    ON audit_events(intent_id, event_id);
                """
            )
        finally:
            connection.close()

    def create(self, intent: OrderIntent, actor: str = "system") -> StoredOrderIntent:
        if intent.status is not OrderStatus.DRAFT:
            raise OrderStoreError("Only draft intents can be stored initially")
        if not intent.intent_id.strip() or not intent.symbol.strip():
            raise OrderStoreError("Intent ID and symbol are required")
        if intent.quantity <= 0 or intent.limit_price <= 0:
            raise OrderStoreError("Quantity and limit price must be positive")
        if not actor.strip():
            raise OrderStoreError("Actor is required")
        now = _utc_now()
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """INSERT INTO order_intents
                   (intent_id, symbol, quantity, limit_price, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (intent.intent_id, intent.symbol, intent.quantity,
                 str(intent.limit_price), LifecycleStatus.DRAFT.value, now, now),
            )
            connection.execute(
                """INSERT INTO audit_events
                   (intent_id, from_status, to_status, actor, reason, occurred_at, details_json)
                   VALUES (?, NULL, ?, ?, ?, ?, '{}')""",
                (intent.intent_id, LifecycleStatus.DRAFT.value, actor,
                 "intent_created", now),
            )
            connection.commit()
        except sqlite3.IntegrityError as exc:
            connection.rollback()
            raise OrderStoreError("Duplicate intent ID or invalid stored order") from exc
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        result = self.get(intent.intent_id)
        if result is None:
            raise OrderStoreError("Created intent could not be read back")
        return result

    def get(self, intent_id: str) -> StoredOrderIntent | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT * FROM order_intents WHERE intent_id = ?", (intent_id,)
            ).fetchone()
            if row is None:
                return None
            return StoredOrderIntent(
                intent_id=row["intent_id"],
                symbol=row["symbol"],
                quantity=row["quantity"],
                limit_price=Decimal(row["limit_price"]),
                status=LifecycleStatus(row["status"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        finally:
            connection.close()

    def transition(
        self,
        intent_id: str,
        expected_status: LifecycleStatus,
        new_status: LifecycleStatus,
        actor: str,
        reason: str,
        details: dict | None = None,
    ) -> StoredOrderIntent:
        if new_status not in _ALLOWED_TRANSITIONS[expected_status]:
            raise OrderStoreError(
                f"Transition {expected_status.value} -> {new_status.value} is not allowed"
            )
        if not actor.strip() or not reason.strip():
            raise OrderStoreError("Actor and reason are required")
        details_json = json.dumps(details or {}, sort_keys=True, separators=(",", ":"))
        now = _utc_now()
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """UPDATE order_intents SET status = ?, updated_at = ?
                   WHERE intent_id = ? AND status = ?""",
                (new_status.value, now, intent_id, expected_status.value),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                raise OrderStoreError("Intent not found or status changed concurrently")
            connection.execute(
                """INSERT INTO audit_events
                   (intent_id, from_status, to_status, actor, reason, occurred_at, details_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (intent_id, expected_status.value, new_status.value,
                 actor, reason, now, details_json),
            )
            connection.commit()
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
        finally:
            connection.close()
        result = self.get(intent_id)
        if result is None:
            raise OrderStoreError("Transitioned intent could not be read back")
        return result

    def history(self, intent_id: str) -> tuple[AuditEvent, ...]:
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT * FROM audit_events WHERE intent_id = ? ORDER BY event_id",
                (intent_id,),
            ).fetchall()
            return tuple(
                AuditEvent(
                    event_id=row["event_id"],
                    intent_id=row["intent_id"],
                    from_status=(
                        LifecycleStatus(row["from_status"])
                        if row["from_status"] else None
                    ),
                    to_status=LifecycleStatus(row["to_status"]),
                    actor=row["actor"],
                    reason=row["reason"],
                    occurred_at=row["occurred_at"],
                    details=json.loads(row["details_json"]),
                )
                for row in rows
            )
        finally:
            connection.close()
