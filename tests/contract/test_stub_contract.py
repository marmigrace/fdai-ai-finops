"""The local stub contract (src/fdai_finops/models.py) versus the published, protected schema.

contracts/usage-event.schema.json is read here, never written."""

import json
from pathlib import Path

from conftest import FIXTURES
from fdai_finops.models import parse_outcome, parse_usage

PUBLISHED = Path(__file__).resolve().parents[2] / "contracts" / "usage-event.schema.json"
SHARED_FIELDS = {
    "application_id",
    "model",
    "deployment",
    "input_tokens",
    "output_tokens",
    "cached_tokens",
    "event_time",
    "trace_id",
}
STUB_ONLY_FIELDS = {"event_id", "team_id", "ingested_at", "evaluation_run_id"}


def test_stub_shares_its_core_fields_with_the_published_schema() -> None:
    props = set(json.loads(PUBLISHED.read_text())["properties"])
    assert props >= SHARED_FIELDS
    assert not STUB_ONLY_FIELDS & props  # these are the gaps to raise as a contract amendment


def test_every_fixture_record_parses_under_the_stub() -> None:
    usage_lines = (FIXTURES / "usage_events.jsonl").read_text().splitlines()
    outcome_lines = (FIXTURES / "outcomes.jsonl").read_text().splitlines()
    assert len(usage_lines) == 10 and len(outcome_lines) == 8
    for line in usage_lines:
        parse_usage(json.loads(line))
    for line in outcome_lines:
        parse_outcome(json.loads(line))


def test_fixtures_contain_no_floats_for_money() -> None:
    for name in ("price_card.json", "config.json"):
        text = (FIXTURES / name).read_text()
        json.loads(text, parse_float=_fail)


def _fail(value: str) -> None:
    raise AssertionError(f"float literal {value} in fixtures")
