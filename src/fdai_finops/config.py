"""Run configuration: period, currency, tolerance and the labelled assumptions."""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from .errors import ValidationError
from .models import parse_utc
from .money import parse_decimal


@dataclass(frozen=True)
class Config:
    period: str  # YYYY-MM, UTC calendar month
    currency: str
    abs_tolerance: Decimal  # largest accepted |export - estimate|, in currency, per line and total
    late_cutoff: datetime  # usage ingested after this is "late" (still counted, flagged)
    human_review_rate_per_hour: Decimal  # ASSUMPTION (synthetic)
    infra_cost_per_period: Decimal  # ASSUMPTION (synthetic)
    sensitivity_multipliers: tuple[Decimal, ...]  # scale the two assumptions above

    @property
    def start(self) -> date:
        year, month = self.period.split("-")
        return date(int(year), int(month), 1)

    @property
    def end(self) -> date:
        """First day after the period (exclusive)."""
        s = self.start
        return date(s.year + (s.month == 12), s.month % 12 + 1, 1)

    @property
    def late_cutoff_utc(self) -> datetime:
        return self.late_cutoff.astimezone(UTC)


def parse_config(raw: dict[str, Any]) -> Config:
    period = str(raw.get("period", ""))
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
        raise ValidationError("period: expected YYYY-MM")
    tolerance = parse_decimal(raw.get("abs_tolerance"), "abs_tolerance")
    if tolerance < 0:
        raise ValidationError("abs_tolerance: must not be negative")
    assumptions = raw.get("assumptions", {})
    if not isinstance(assumptions, dict):
        raise ValidationError("assumptions: expected an object")
    raw_multipliers = assumptions.get("sensitivity_multipliers", ["1"])
    if not isinstance(raw_multipliers, list):
        raise ValidationError("sensitivity_multipliers: expected a list")
    multipliers = tuple(parse_decimal(m, "sensitivity_multipliers") for m in raw_multipliers)
    if any(m < 0 for m in multipliers):
        raise ValidationError("sensitivity_multipliers: must not be negative")
    return Config(
        period=period,
        currency=str(raw.get("currency", "")).upper() or _missing("currency"),
        abs_tolerance=tolerance,
        late_cutoff=parse_utc(raw.get("late_cutoff"), "late_cutoff"),
        human_review_rate_per_hour=parse_decimal(
            assumptions.get("human_review_rate_per_hour", "0"), "human_review_rate_per_hour"
        ),
        infra_cost_per_period=parse_decimal(
            assumptions.get("infra_cost_per_period", "0"), "infra_cost_per_period"
        ),
        sensitivity_multipliers=multipliers,
    )


def _missing(field: str) -> str:
    raise ValidationError(f"{field}: required")
