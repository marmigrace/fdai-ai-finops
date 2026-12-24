"""Local STUB contract for FDAI-01 usage metadata and FDAI-02 outcomes. See docs/architecture.

This is not the published contracts/usage-event.schema.json (protected). It is the smallest
shape this slice needs, validated here, and is replaced when FDAI-01/02 land.
"""

import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal

from .errors import ValidationError
from .money import parse_decimal

RESERVED_MODEL_NAMES = {"TOTAL"}  # TOTAL is the summary row in reconciliation
MAX_TEXT = 200
MAX_TOKENS = 10**12
OutcomeStatus = Literal["success", "failed", "unknown"]


def optional_text(raw: dict[str, Any], field: str, *, required: bool = True) -> str | None:
    value = raw.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ValidationError(f"{field}: required")
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field}: expected a string")
    value = value.strip()
    if len(value) > MAX_TEXT or any(unicodedata.category(c).startswith("C") for c in value):
        raise ValidationError(f"{field}: too long or contains control characters")
    return value


def require_text(raw: dict[str, Any], field: str) -> str:
    value = optional_text(raw, field)
    assert value is not None
    return value


def require_model(raw: dict[str, Any], field: str = "model") -> str:
    value = require_text(raw, field)
    if value.upper() in RESERVED_MODEL_NAMES:
        raise ValidationError(f"{field}: name is reserved")
    return value


def _count(raw: dict[str, Any], field: str, *, default: int | None = None) -> int:
    value = raw.get(field, default)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_TOKENS:
        raise ValidationError(f"{field}: expected an integer from 0 to {MAX_TOKENS}")
    return value


def parse_utc(value: Any, field: str) -> datetime:
    """Parse an ISO timestamp that carries a UTC offset (Z or +00:00). Naive times are refused."""
    if not isinstance(value, str):
        raise ValidationError(f"{field}: expected an ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"{field}: bad timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValidationError(f"{field}: timestamp needs a UTC offset")
    try:
        return parsed.astimezone(UTC)
    except OverflowError as exc:  # e.g. year 0001 with a +23:59 offset
        raise ValidationError(f"{field}: bad timestamp") from exc


def parse_date(value: Any, field: str) -> date:
    if not isinstance(value, str):
        raise ValidationError(f"{field}: expected YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"{field}: bad date") from exc


@dataclass(frozen=True)
class UsageRecord:
    """One gateway request's metered usage. input_tokens EXCLUDES cached_tokens."""

    event_id: str
    trace_id: str
    application_id: str
    team_id: str | None  # None = not attributable; reported as unallocated
    model: str
    deployment: str
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    event_time: datetime
    ingested_at: datetime
    evaluation_run_id: str | None


def parse_usage(raw: dict[str, Any]) -> UsageRecord:
    return UsageRecord(
        event_id=require_text(raw, "event_id"),
        trace_id=require_text(raw, "trace_id"),
        application_id=require_text(raw, "application_id"),
        team_id=optional_text(raw, "team_id", required=False),
        model=require_model(raw),
        deployment=require_text(raw, "deployment"),
        input_tokens=_count(raw, "input_tokens"),
        output_tokens=_count(raw, "output_tokens"),
        cached_tokens=_count(raw, "cached_tokens", default=0),
        event_time=parse_utc(raw.get("event_time"), "event_time"),
        ingested_at=parse_utc(raw.get("ingested_at"), "ingested_at"),
        evaluation_run_id=optional_text(raw, "evaluation_run_id", required=False),
    )


@dataclass(frozen=True)
class OutcomeRecord:
    """Result of one task. Joined to usage by trace_id."""

    outcome_id: str
    trace_id: str
    evaluation_run_id: str | None
    status: OutcomeStatus
    human_review_minutes: Decimal  # SYNTHETIC assumption input, 0 when absent


def parse_outcome(raw: dict[str, Any]) -> OutcomeRecord:
    status = raw.get("status")
    if status not in ("success", "failed", "unknown"):
        raise ValidationError("status: expected success, failed or unknown")
    minutes = parse_decimal(raw.get("human_review_minutes", "0"), "human_review_minutes")
    if minutes < 0:
        raise ValidationError("human_review_minutes: must not be negative")
    return OutcomeRecord(
        outcome_id=require_text(raw, "outcome_id"),
        trace_id=require_text(raw, "trace_id"),
        evaluation_run_id=optional_text(raw, "evaluation_run_id", required=False),
        status=status,
        human_review_minutes=minutes,
    )


@dataclass(frozen=True)
class ExportLine:
    """One invoice-like line from the (mock) billing export."""

    line_id: str
    period: str  # YYYY-MM
    model: str
    amount: Decimal
    currency: str


def parse_export_line(raw: dict[str, Any]) -> ExportLine:
    return ExportLine(
        line_id=require_text(raw, "line_id"),
        period=require_text(raw, "period"),
        model=require_model(raw),
        amount=parse_decimal(raw.get("amount"), "amount"),
        currency=require_text(raw, "currency").upper(),
    )
