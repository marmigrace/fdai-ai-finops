from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from conftest import usage
from fdai_finops.errors import CurrencyMismatchError, PriceCardError, ValidationError
from fdai_finops.models import parse_date, parse_outcome, parse_usage, parse_utc
from fdai_finops.pricing import PriceCard, parse_price_entry


def _entry(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "model": "m",
        "input_per_million": "1",
        "output_per_million": "2",
        "cached_per_million": "0.1",
        "effective_from": "2026-01-01",
        "effective_to": None,
        "source": "synthetic: test",
        "source_date": "2026-12-25",
        "synthetic": True,
    }
    base.update(over)
    return base


@pytest.mark.parametrize(
    "over",
    [
        {"input_tokens": -1},
        {"input_tokens": True},
        {"input_tokens": 1.5},
        {"event_time": "2026-11-10T10:00:00"},
        {"event_time": "nope"},
        {"event_time": None},
        {"event_id": ""},
        {"model": None},
    ],
)
def test_usage_validation_rejects_bad_records(over: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        parse_usage({**usage("u"), **over})


def test_usage_normalises_to_utc_and_blank_team_is_none() -> None:
    rec = parse_usage(usage("u", event_time="2026-11-10T12:00:00+02:00", team_id="  "))
    assert rec.event_time.isoformat() == "2026-11-10T10:00:00+00:00"
    assert rec.team_id is None


def test_outcome_validation() -> None:
    with pytest.raises(ValidationError):
        parse_outcome({"outcome_id": "o", "trace_id": "t", "status": "maybe"})
    with pytest.raises(ValidationError):
        parse_outcome(
            {"outcome_id": "o", "trace_id": "t", "status": "success", "human_review_minutes": "-1"}
        )


def test_price_boundary_uses_effective_dates(card: PriceCard) -> None:
    old = card.lookup("model-large", date(2026, 11, 15))
    new = card.lookup("model-large", date(2026, 11, 16))
    assert old is not None and old.input_per_million == Decimal("10.00")
    assert new is not None and new.input_per_million == Decimal("8.00")


def test_unknown_model_or_date_has_no_price_not_a_guess(card: PriceCard) -> None:
    assert card.lookup("model-unknown", date(2026, 11, 1)) is None
    assert card.lookup("model-small", date(2025, 12, 31)) is None
    assert card.cost(parse_usage(usage("u", model="model-unknown"))) is None


def test_cost_formula_input_output_cached(card: PriceCard) -> None:
    rec = parse_usage(
        usage("u", input_tokens=1_000_000, output_tokens=200_000, cached_tokens=4_000_000)
    )
    result = card.cost(rec)
    assert result is not None and result[0] == Decimal("1.00")  # 0.50 + 0.30 + 0.20


def test_overlapping_periods_rejected() -> None:
    entries = [
        parse_price_entry(_entry(effective_to="2026-06-01")),
        parse_price_entry(_entry(effective_from="2026-05-01")),
    ]
    with pytest.raises(PriceCardError):
        PriceCard("USD", entries)


@pytest.mark.parametrize(
    "over",
    [
        {"source": ""},
        {"source": None},
        {"synthetic": "yes"},
        {"input_per_million": "-1"},
        {"input_per_million": 1.5},
        {"effective_to": "2025-01-01"},
        {"model": ""},
    ],
)
def test_unsourced_or_bad_price_rejected(over: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        parse_price_entry(_entry(**over))


def test_price_card_currency_must_match_config() -> None:
    with pytest.raises(CurrencyMismatchError):
        PriceCard.from_dict({"currency": "EUR", "entries": []}, "USD")


def test_token_cap_and_control_characters_rejected() -> None:
    for over in (
        {"input_tokens": 10**12 + 1},
        {"team_id": "a\nb"},
        {"model": "m\x00"},
        {"application_id": "a\u200bb"},
        {"application_id": "x" * 201},
    ):
        with pytest.raises(ValidationError):
            parse_usage({**usage("u"), **over})
    assert parse_usage({**usage("u"), "input_tokens": 10**12}).input_tokens == 10**12


@pytest.mark.parametrize(
    "period", ["2026-1", "2026-13", "2026-00", "2026-11 ", "26-11", "2026-11-01"]
)
def test_config_period_is_strict(period: str) -> None:
    import json

    from conftest import FIXTURES
    from fdai_finops.config import parse_config

    raw = json.loads((FIXTURES / "config.json").read_text())
    raw["period"] = period
    with pytest.raises(ValidationError):
        parse_config(raw)


def test_reserved_model_name_rejected_everywhere() -> None:
    from fdai_finops.models import parse_export_line

    for name in ("TOTAL", "total", " Total "):
        with pytest.raises(ValidationError, match="reserved"):
            parse_usage({**usage("u"), "model": name})
        with pytest.raises(ValidationError, match="reserved"):
            parse_export_line(
                {
                    "line_id": "x",
                    "period": "2026-11",
                    "model": name,
                    "amount": "1",
                    "currency": "USD",
                }
            )
        with pytest.raises(ValidationError, match="reserved"):
            parse_price_entry(_entry(model=name))


@pytest.mark.parametrize(
    "over",
    [
        {"model": "m" * 201},
        {"source": "s" * 201},
        {"model": "m\nx"},
        {"source": "a\x00b"},
        {"source": "a\u200bb"},
    ],
)
def test_price_text_is_bounded_and_free_of_control_characters(over: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        parse_price_entry(_entry(**over))


@pytest.mark.parametrize("entries", ["x", [1], [[]], {"a": 1}])
def test_price_card_entries_must_be_a_list_of_objects(entries: Any) -> None:
    with pytest.raises(ValidationError):
        PriceCard.from_dict({"currency": "USD", "entries": entries}, "USD")


@pytest.mark.parametrize(
    "value", ["0001-01-01T00:00:00+23:59", "9999-12-31T23:59:59-23:59"]
)
def test_timestamp_that_overflows_utc_is_a_validation_error(value: str) -> None:
    with pytest.raises(ValidationError, match="bad timestamp"):
        parse_utc(value, "event_time")


def test_type_error_messages_have_no_stray_comma() -> None:
    with pytest.raises(ValidationError) as ts:
        parse_utc(5, "t")
    with pytest.raises(ValidationError) as day:
        parse_date(5, "d")
    assert str(ts.value).endswith("timestamp")
    assert str(day.value).endswith("YYYY-MM-DD")
