from decimal import Decimal

import pytest

from fdai_finops.errors import ValidationError
from fdai_finops.money import allocate_cents, parse_decimal, round_money


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0.125", "0.12"),
        ("0.135", "0.14"),
        ("0.005", "0.00"),
        ("0.015", "0.02"),
        ("-0.125", "-0.12"),
        ("5.333328", "5.33"),
        ("0", "0.00"),
    ],
)
def test_round_money_half_even(raw: str, expected: str) -> None:
    assert round_money(Decimal(raw)) == Decimal(expected)


@pytest.mark.parametrize("bad", [1.5, True, None, "abc", "NaN", "Infinity"])
def test_parse_decimal_refuses_floats_and_junk(bad: object) -> None:
    with pytest.raises(ValidationError):
        parse_decimal(bad, "amount")


def test_parse_decimal_accepts_strings_and_ints() -> None:
    assert parse_decimal("0.10", "x") == Decimal("0.10")
    assert parse_decimal(3, "x") == Decimal(3)


def test_allocate_cents_sums_to_rounded_total() -> None:
    third = Decimal(1) / Decimal(3)
    result = allocate_cents({"a": third, "b": third, "c": third})
    assert sum(result.values()) == Decimal("1.00")
    assert result == {"a": Decimal("0.34"), "b": Decimal("0.33"), "c": Decimal("0.33")}


def test_allocate_cents_is_independent_of_input_order() -> None:
    parts = {"x": Decimal("0.004"), "y": Decimal("0.004"), "z": Decimal("0.004")}
    one = allocate_cents(parts)
    two = allocate_cents(dict(reversed(list(parts.items()))))
    assert one == two
    assert sum(one.values()) == Decimal("0.01")


def test_allocate_cents_empty_and_zero() -> None:
    assert allocate_cents({}) == {}
    assert allocate_cents({"a": Decimal(0)}) == {"a": Decimal("0.00")}


def test_allocate_cents_many_parts_always_sum_exactly() -> None:
    parts = {f"k{i:03d}": Decimal(i) / Decimal(7) for i in range(1, 200)}
    assert sum(allocate_cents(parts).values()) == round_money(sum(parts.values(), Decimal(0)))


@pytest.mark.parametrize(
    "bad",
    [
        "1_000",
        "1e3",
        "1E-2",
        "+1",
        "0x10",
        "1,5",
        "",
        " ",
        "1" * 13,
        "0." + "1" * 13,
        "1000000001",
        "-1000000001",
        10**10,
        "1e999999999",
    ],
)
def test_parse_decimal_rejects_underscores_exponents_and_huge_values(bad: object) -> None:
    with pytest.raises(ValidationError):
        parse_decimal(bad, "amount")


def test_parse_decimal_boundaries() -> None:
    assert parse_decimal("1000000000", "x") == Decimal(10) ** 9
    assert parse_decimal(" -0.5 ", "x") == Decimal("-0.5")


@pytest.mark.parametrize("bad", ["\uff15", "1\uff15", "\u0665.5", "5.\u0665"])
def test_parse_decimal_rejects_unicode_digits(bad: str) -> None:
    with pytest.raises(ValidationError):
        parse_decimal(bad, "amount")
