"""Money rules: Decimal only, 2 decimal places, round half to even, one rounding point."""

from decimal import ROUND_FLOOR, ROUND_HALF_EVEN, Decimal
from typing import Any

from .errors import ValidationError

CENT = Decimal("0.01")
MILLION = Decimal(1_000_000)


def parse_decimal(value: Any, field: str) -> Decimal:
    """Accept str/int/Decimal only. Floats are refused: they cannot hold money exactly."""
    if isinstance(value, bool | float) or value is None:
        raise ValidationError(f"{field}: expected a decimal string, got {value!r}")
    try:
        result = Decimal(str(value).strip())
    except ArithmeticError as exc:
        raise ValidationError(f"{field}: not a decimal: {value!r}") from exc
    if not result.is_finite():
        raise ValidationError(f"{field}: not finite: {value!r}")
    return result


def round_money(value: Decimal) -> Decimal:
    """Round to 2 decimal places, half to even (banker's rounding)."""
    return value.quantize(CENT, rounding=ROUND_HALF_EVEN)


def allocate_cents(parts: dict[str, Decimal]) -> dict[str, Decimal]:
    """Round each part to cents so the rounded parts sum exactly to the rounded total.

    Each part is floored to a cent, then the missing cents go to the largest fractional
    remainders (ties broken by key order), so the result is deterministic.
    """
    total_cents = int(round_money(sum(parts.values(), Decimal(0))) / CENT)
    floors = {k: int((v / CENT).to_integral_value(rounding=ROUND_FLOOR)) for k, v in parts.items()}
    remainders = {k: v / CENT - floors[k] for k, v in parts.items()}
    missing = total_cents - sum(floors.values())
    for key in sorted(parts, key=lambda k: (-remainders[k], k))[: max(missing, 0)]:
        floors[key] += 1
    return {k: Decimal(c) * CENT for k, c in floors.items()}
