"""Money rules: Decimal only, 2 decimal places, round half to even, one rounding point."""

import re
from collections.abc import Hashable
from decimal import ROUND_FLOOR, ROUND_HALF_EVEN, Decimal
from typing import Any

from .errors import ValidationError

CENT = Decimal("0.01")
MILLION = Decimal(1_000_000)
MAX_DECIMAL = Decimal(10) ** 9  # largest accepted magnitude for any amount, rate or minutes
# Plain decimal text only: no sign other than "-", no exponent, no underscores, bounded digits.
_DECIMAL_TEXT = re.compile(r"-?[0-9]{1,12}(\.[0-9]{1,12})?")


def parse_decimal(value: Any, field: str) -> Decimal:
    """Accept plain decimal strings and ints. Floats, exponents and underscores are refused."""
    if isinstance(value, bool | float) or value is None:
        raise ValidationError(f"{field}: expected a decimal string")
    text = str(value).strip() if isinstance(value, str | int) else ""
    if not _DECIMAL_TEXT.fullmatch(text):
        raise ValidationError(f"{field}: not a plain decimal number")
    try:
        result = Decimal(text)
    except ArithmeticError as exc:  # includes decimal.InvalidOperation
        raise ValidationError(f"{field}: not a decimal") from exc
    if abs(result) > MAX_DECIMAL:
        raise ValidationError(f"{field}: magnitude above the allowed maximum")
    return result


def round_money(value: Decimal) -> Decimal:
    """Round to 2 decimal places, half to even (banker's rounding)."""
    return value.quantize(CENT, rounding=ROUND_HALF_EVEN)


def allocate_cents[K: Hashable](parts: dict[K, Decimal]) -> dict[K, Decimal]:
    """Round each part to cents so the rounded parts sum exactly to the rounded total.

    Each part is floored to a cent, then the missing cents go to the largest fractional
    remainders (ties broken by key order), so the result is deterministic.
    """
    total_cents = int(round_money(sum(parts.values(), Decimal(0))) / CENT)
    floors = {k: int((v / CENT).to_integral_value(rounding=ROUND_FLOOR)) for k, v in parts.items()}
    remainders = {k: v / CENT - floors[k] for k, v in parts.items()}
    missing = total_cents - sum(floors.values())
    for key in sorted(parts, key=lambda k: (-remainders[k], repr(k)))[: max(missing, 0)]:
        floors[key] += 1
    return {k: Decimal(c) * CENT for k, c in floors.items()}
