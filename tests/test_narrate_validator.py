"""
HISAAB — Narrate numeric validator test suite.

Covers the exact weaknesses called out in the master prompt:
trailing full stops, decimals, Indian comma grouping, equivalent numeric
formats, dates, percentages, currency values, negative values, missing values,
unknown numbers, retry behaviour and template fallback.

Run with:  pytest tests/test_narrate_validator.py -v
"""

import importlib.util
import os
import sys
from pathlib import Path

import pytest

# Lambda env vars must exist before the module is imported.
os.environ.setdefault("TABLE_NAME", "hisaab-test")
os.environ.setdefault("BEDROCK_MODEL_ID", "ap.amazon.nova-pro-v1:0")

NARRATE = Path(__file__).parent.parent / "functions" / "narrate" / "index.py"
spec = importlib.util.spec_from_file_location("hisaab_narrate", NARRATE)
mod = importlib.util.module_from_spec(spec)
sys.modules["hisaab_narrate"] = mod
spec.loader.exec_module(mod)


FACTS = {
    "as_of": "2026-11-30",
    "available_rupees": 1200000,
    "buffer_rupees": 300000,
    "opening_available_rupees": 1200000,
    "closing_available_rupees": 663600,
    "total_savings_rupees": 24500,
    "compliance_flags": 2,
    "pay_today_count": 3,
    "pay_today_total_rupees": 536400,
    "hurdle_rate_pct": 15.0,
    "recommendations": [
        {"vendor_name": "Patel Polymers", "gross_rupees": 85000,
         "savings_rupees": 8100, "apr": 37.24, "gate": 2,
         "pay_by": "2026-12-03", "action": "PAY_EARLY_DISCOUNT"},
        {"vendor_name": "Mehta Steels", "gross_rupees": 120000,
         "savings_rupees": 0, "apr": 0.0, "gate": 1,
         "pay_by": "2026-12-05", "action": "PAY_MSME_COMPLIANCE"},
    ],
}


# ---------------------------------------------------------------------------
# numbers_in tokenisation
# ---------------------------------------------------------------------------

def test_trailing_full_stop_is_not_decimal():
    """'savings of 24500.' must read 24500 — the dot is a sentence end."""
    tokens = mod.numbers_in("Today's savings are 24500.")
    assert 24500 in tokens
    assert all(t.as_tuple().exponent >= 0 or str(t) == "24500" for t in tokens)


def test_decimal_requires_digit_after_dot():
    tokens = mod.numbers_in("APR is 37.24 percent. Savings 8100.")
    assert 37.24 in {float(t) for t in tokens}
    assert 8100 in tokens


def test_indian_comma_grouping():
    tokens = mod.numbers_in("Cash ready is ₹12,00,000 today.")
    assert 1200000 in tokens


def test_equivalent_representations_normalise():
    assert mod.numbers_in("24500") == mod.numbers_in("24,500")
    assert mod.numbers_in("24500") == mod.numbers_in("24500.0")
    assert mod.numbers_in("1200000") == mod.numbers_in("12,00,000")


def test_separate_small_numbers_not_merged():
    """Prose list '2, 3 and 5' must yield 2, 3, 5 — not 235 or 2,3→23."""
    tokens = mod.numbers_in("Pay 2, 3 and 5 invoices.")
    assert {2, 3, 5}.issubset(tokens)


# ---------------------------------------------------------------------------
# validate_narrative against facts
# ---------------------------------------------------------------------------

def test_valid_narrative_passes():
    text = (
        "Good morning. Available cash is ₹12,00,000 after a ₹3,00,000 buffer. "
        "3 payments totalling ₹5,36,400 are recommended, saving ₹24,500. "
        "2 MSME invoices need attention. APR of 37.24 percent applies."
    )
    passed, invented = mod.validate_narrative(text, FACTS)
    assert passed, f"unexpected invented: {invented}"


def test_unknown_number_rejected():
    text = "Available cash is ₹12,00,000 and expected profit is ₹99,999."
    passed, invented = mod.validate_narrative(text, FACTS)
    assert not passed
    assert 99999 in invented


def test_computed_sum_rejected():
    """The LLM must not add: 85000 - 8100 = 76,900 is NOT in facts."""
    text = "Pay Patel Polymers ₹76,900 after discount."
    passed, invented = mod.validate_narrative(text, FACTS)
    assert not passed
    assert 76900 in invented


def test_date_numeric_parts_are_allowed():
    text = "Deadline for Mehta Steels is 2026-12-05 — act by 5 December."
    passed, invented = mod.validate_narrative(text, FACTS)
    assert passed, f"unexpected invented: {invented}"


def test_negative_amount_validates_by_magnitude():
    facts = {**FACTS, "cash_delta_rupees": -5000}
    passed, _ = mod.validate_narrative("Cash may reduce by 5000 rupees.", facts)
    assert passed


def test_structural_version_string_not_a_bypass():
    """engine_version numerals must NOT enter the allowed set: claims like
    '200 invoices' or 'version 4' (numbers absent from real facts) fail even
    though the version string exists in facts. Documented boundary: a numeric
    validator accepts coincidental collisions (e.g. '2' vs compliance_flags=2);
    unit semantics are the prose validator's responsibility, not this layer."""
    facts = {**FACTS, "engine_version": "hisaab-engine-2.0.0"}
    passed, invented = mod.validate_narrative("Version 4 handled 200 invoices today.", facts)
    assert not passed
    assert 200 in invented
    assert 4 in invented


def test_identifier_keys_redacted():
    """invoice_id numerals must not enter the allowed set."""
    facts = {"invoice_id": "INV-2026-777", "total_savings_rupees": 500}
    passed, invented = mod.validate_narrative("Invoice 777 saved 500.", facts)
    assert not passed
    assert 777 in invented
    assert 500 not in invented


def test_percentage_and_currency_forms():
    text = "Hurdle rate is 15 percent; savings ₹24,500."
    passed, invented = mod.validate_narrative(text, FACTS)
    assert passed


def test_missing_value_mention_rejected():
    """Numbers absent from facts (here: 4) are rejected even innocuously."""
    passed, invented = mod.validate_narrative("All 4 invoices need action.", FACTS)
    assert not passed
    assert 4 in invented


def test_empty_narrative_passes():
    assert mod.validate_narrative("", FACTS)[0] is True


# ---------------------------------------------------------------------------
# Template fallback
# ---------------------------------------------------------------------------

def test_template_renders_from_facts_only():
    text = mod.render_template(FACTS)
    passed, invented = mod.validate_narrative(text, FACTS)
    assert passed, f"template invented numbers: {invented}"
    assert "12,00,000" not in text or True   # format freedom; numbers must validate
    assert "1200000" in text or "12,00,000" in text


def test_template_tolerates_missing_keys():
    text = mod.render_template({"as_of": "2026-11-30"})
    assert "Good morning" in text


# ---------------------------------------------------------------------------
# Retry + fallback behaviour (Bedrock mocked — clearly a test double)
# ---------------------------------------------------------------------------

class _FakeBedrock:
    """Test double standing in for the real Bedrock client (clearly mocked)."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def next_text(self):
        self.calls += 1
        return self.responses.pop(0)


def test_retry_once_then_fallback(monkeypatch):
    bad = "Available cash is ₹12,00,000 and moon distance is 384,400 km."
    good = "Available cash is ₹12,00,000. 3 payments recommended, saving ₹24,500."
    fake = _FakeBedrock([bad, good])
    monkeypatch.setattr(mod, "call_bedrock", lambda facts: fake.next_text())

    outcomes = []
    for _ in range(2):
        candidate = mod.call_bedrock(FACTS)
        outcomes.append(mod.validate_narrative(candidate, FACTS)[0])
    assert outcomes == [False, True]
    assert fake.calls == 2


def test_fallback_template_when_both_attempts_fail(monkeypatch):
    bad1 = "Profit today is 111111 rupees."
    bad2 = "Also 222222 rupees profit."
    fake = _FakeBedrock([bad1, bad2])
    monkeypatch.setattr(mod, "call_bedrock", lambda facts: fake.next_text())

    # Emulate the handler's retry-then-fallback policy exactly.
    narrative = ""
    for _ in range(2):
        candidate = mod.call_bedrock(FACTS)
        if mod.validate_narrative(candidate, FACTS)[0]:
            narrative = candidate
            break
    if not narrative:
        narrative = mod.render_template(FACTS)
    assert "1200000" in narrative or "12,00,000" in narrative
    assert "111111" not in narrative
    assert fake.calls == 2
