from typing import Any

from conftest import export, make_store, usage
from fdai_finops.config import Config
from fdai_finops.engine import analyse
from fdai_finops.pricing import PriceCard
from fdai_finops.report import esc, to_markdown


def test_esc_collapses_control_characters_and_escapes_markdown() -> None:
    assert esc("a\r\nb\tc\x00d") == "a b c d"
    assert esc("a|b") == "a\\|b"
    assert esc("`x` [l](u) ![i] <b>&") == "\\`x\\` \\[l\\](u) \\!\\[i\\] \\<b\\>\\&"
    assert esc("back\\slash") == "back\\\\slash"


def test_hostile_names_cannot_break_the_markdown_table(cfg: Config, card: PriceCard) -> None:
    hostile = "x | [click](http://e.example) ![i](u) <script>alert(1)</script> `c`"
    store = make_store(
        [usage("a", team_id=hostile, application_id=hostile)],
        exports=[export("x", "model-small", "0.50")],
    )
    md = to_markdown(analyse(store, cfg, card))
    row = next(line for line in md.splitlines() if "script" in line)
    assert "<script>" not in md and "![" not in md.replace("\\![", "")
    assert "\\|" in row and "\\[click\\]" in row and "\\<script\\>" in row
    # unescaped pipes only separate the 4 columns: 5 separators
    assert row.replace("\\|", "").count("|") == 5


def test_control_characters_in_report_data_cannot_add_lines() -> None:
    report: dict[str, Any] = {
        "period": "2026-11\n# injected",
        "currency": "USD",
        "status": "pass",
        "failure_reasons": ["bad\r\n- injected item"],
        "rounding": "r",
        "totals": {
            "estimated_cost": "0",
            "allocated_sum": "0",
            "unallocated": "0",
            "unpriced_events": 0,
        },
        "allocations": [],
        "late_arrivals": ["l\n# h"],
        "out_of_period": [],
        "unpriced": [],
        "reconciliation": {"tolerance": "0.05", "lines": []},
        "cost_per_outcome": {
            "outcomes_without_usage": 0,
            "denominator": "d",
            "numerator": "n",
            "counts": {},
            "measured_cost": "0",
            "cost_per_successful_task": None,
            "reason": "no_x",
            "assumptions": {"label": "l", "human_review_cost": "0", "infra_cost_per_period": "0"},
            "scenarios": [],
        },
        "provenance": {"prices_used": []},
    }
    lines = to_markdown(report).splitlines()
    assert not any(x.startswith("# injected") or x.startswith("- injected") for x in lines)
    assert not any(x.startswith("# h") for x in lines)
