"""Effective-dated price card. Every rate carries its source and date; none are guessed."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from .errors import CurrencyMismatchError, PriceCardError, ValidationError
from .models import UsageRecord, parse_date, require_model, require_text
from .money import MILLION, parse_decimal


@dataclass(frozen=True)
class PriceEntry:
    model: str
    input_per_million: Decimal
    output_per_million: Decimal
    cached_per_million: Decimal
    effective_from: date
    effective_to: date | None  # exclusive; None = open ended
    source: str
    source_date: date
    synthetic: bool

    @property
    def ref(self) -> str:
        return f"{self.model}@{self.effective_from.isoformat()}"


def parse_price_entry(raw: dict[str, Any]) -> PriceEntry:
    source = require_text(raw, "source")  # no unsourced prices; bounded, no control characters
    if not isinstance(raw.get("synthetic"), bool):
        raise ValidationError("price synthetic: must be true or false")
    end = raw.get("effective_to")
    entry = PriceEntry(
        model=require_model(raw),
        input_per_million=parse_decimal(raw.get("input_per_million"), "input_per_million"),
        output_per_million=parse_decimal(raw.get("output_per_million"), "output_per_million"),
        cached_per_million=parse_decimal(raw.get("cached_per_million"), "cached_per_million"),
        effective_from=parse_date(raw.get("effective_from"), "effective_from"),
        effective_to=None if end is None else parse_date(end, "effective_to"),
        source=source,
        source_date=parse_date(raw.get("source_date"), "source_date"),
        synthetic=raw["synthetic"],
    )
    rates = (entry.input_per_million, entry.output_per_million, entry.cached_per_million)
    if any(rate < 0 for rate in rates):
        raise ValidationError(f"{entry.ref}: negative rate")
    if entry.effective_to is not None and entry.effective_to <= entry.effective_from:
        raise ValidationError(f"{entry.ref}: effective_to must be after effective_from")
    return entry


class PriceCard:
    """Single-currency card. Overlapping periods for one model are an error, not a tie-break."""

    def __init__(self, currency: str, entries: list[PriceEntry]) -> None:
        self.currency = currency.upper()
        self.entries = sorted(entries, key=lambda e: (e.model, e.effective_from))
        for a, b in zip(self.entries, self.entries[1:], strict=False):
            if a.model == b.model and (a.effective_to is None or a.effective_to > b.effective_from):
                raise PriceCardError(f"overlapping effective periods: {a.ref} and {b.ref}")

    @classmethod
    def from_dict(cls, raw: dict[str, Any], expected_currency: str) -> "PriceCard":
        currency = str(raw.get("currency", "")).upper()
        if currency != expected_currency.upper():
            raise CurrencyMismatchError(
                f"price card currency {currency!r} != configured {expected_currency!r}"
            )
        entries = raw.get("entries", [])
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
            raise ValidationError("price card entries: expected a list of objects")
        return cls(currency, [parse_price_entry(e) for e in entries])

    def lookup(self, model: str, day: date) -> PriceEntry | None:
        for e in self.entries:
            if (
                e.model == model
                and e.effective_from <= day
                and (e.effective_to is None or day < e.effective_to)
            ):
                return e
        return None

    def cost(self, usage: UsageRecord) -> tuple[Decimal, PriceEntry] | None:
        """Unrounded cost and the price used, or None when no price applies (never guessed)."""
        entry = self.lookup(usage.model, usage.event_time.date())
        if entry is None:
            return None
        amount = (
            usage.input_tokens * entry.input_per_million
            + usage.output_tokens * entry.output_per_million
            + usage.cached_tokens * entry.cached_per_million
        ) / MILLION
        return amount, entry
