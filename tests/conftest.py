"""Shared builders. Every test makes its own store: no shared state between tests."""

import json
from pathlib import Path
from typing import Any

import pytest

from fdai_finops.config import Config, parse_config
from fdai_finops.pricing import PriceCard
from fdai_finops.store import Store

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture
def cfg() -> Config:
    return parse_config(json.loads((FIXTURES / "config.json").read_text()))


@pytest.fixture
def card(cfg: Config) -> PriceCard:
    return PriceCard.from_dict(json.loads((FIXTURES / "price_card.json").read_text()), cfg.currency)


def usage(event_id: str, **over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "event_id": event_id,
        "trace_id": f"t-{event_id}",
        "application_id": "app-x",
        "team_id": "team-x",
        "model": "model-small",
        "deployment": "dep",
        "input_tokens": 1_000_000,
        "output_tokens": 0,
        "cached_tokens": 0,
        "event_time": "2026-11-10T10:00:00Z",
        "ingested_at": "2026-11-10T10:00:01Z",
        "evaluation_run_id": None,
    }
    base.update(over)
    return base


def outcome(oid: str, trace: str, status: str = "success", **over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "outcome_id": oid,
        "trace_id": trace,
        "evaluation_run_id": None,
        "status": status,
        "human_review_minutes": "0",
    }
    base.update(over)
    return base


def export(
    line_id: str, model: str, amount: str, currency: str = "USD", period: str = "2026-11"
) -> dict[str, Any]:
    return {
        "line_id": line_id,
        "period": period,
        "model": model,
        "amount": amount,
        "currency": currency,
    }


def make_store(
    usages: list[dict[str, Any]] | None = None,
    outcomes: list[dict[str, Any]] | None = None,
    exports: list[dict[str, Any]] | None = None,
) -> Store:
    store = Store()
    store.ingest("usage", "event_id", usages or [], "t")
    store.ingest("outcome", "outcome_id", outcomes or [], "t")
    store.ingest("export", "line_id", exports or [], "t")
    return store
