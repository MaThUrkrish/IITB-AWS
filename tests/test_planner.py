"""
PaySmart CFO — Planner test suite.
Run with:  pytest tests/test_planner.py -v
from the paysmart-cfo directory.
"""

from datetime import date, timedelta
import pytest

from engine.planner import (
    CashSnapshot,
    Invoice,
    PlannerResult,
    Vendor,
    discount_amount_paise,
    discount_apr,
    days_to_deadline,
    msme_payment_deadline,
    plan,
)

TODAY = date(2024, 6, 1)


# ---------------------------------------------------------------------------
# discount_apr
# ---------------------------------------------------------------------------

def test_discount_apr_classic_2_10_net30():
    result = discount_apr(pct=2.0, discount_days=10, net_days=30)
    # (2/98) * (365/20) * 100 = 37.2449...
    assert abs(result - 37.24) < 0.01


def test_discount_apr_zero_pct():
    result = discount_apr(pct=0.0, discount_days=10, net_days=30)
    assert result == 0.0


def test_discount_apr_net_equals_discount_days():
    result = discount_apr(pct=2.0, discount_days=30, net_days=30)
    assert result == 0.0


# ---------------------------------------------------------------------------
# msme_payment_deadline
# ---------------------------------------------------------------------------

def test_msme_deadline_micro_no_agreement():
    vendor = Vendor(
        vendor_id="V1",
        name="Micro Corp",
        msme_type="micro",
        has_written_agreement=False,
    )
    invoice = Invoice(
        invoice_id="I1",
        vendor_id="V1",
        invoice_no="INV-001",
        invoice_date=date(2024, 5, 1),
        due_date=date(2024, 6, 1),
        gross_paise=100_000,
        discount_pct=0.0,
        discount_days=0,
        net_days=31,
        msme_status="micro",
        status="pending",
    )
    deadline = msme_payment_deadline(invoice, vendor)
    assert deadline == date(2024, 5, 1) + timedelta(days=15)


def test_msme_deadline_small_with_agreement():
    vendor = Vendor(
        vendor_id="V2",
        name="Small Biz",
        msme_type="small",
        has_written_agreement=True,
    )
    invoice = Invoice(
        invoice_id="I2",
        vendor_id="V2",
        invoice_no="INV-002",
        invoice_date=date(2024, 5, 1),
        due_date=date(2024, 6, 15),
        gross_paise=200_000,
        discount_pct=0.0,
        discount_days=0,
        net_days=45,
        msme_status="small",
        status="pending",
    )
    deadline = msme_payment_deadline(invoice, vendor)
    assert deadline == date(2024, 5, 1) + timedelta(days=45)


def test_msme_deadline_non_msme():
    vendor = Vendor(
        vendor_id="V3",
        name="Large Corp",
        msme_type="none",
        has_written_agreement=False,
    )
    invoice = Invoice(
        invoice_id="I3",
        vendor_id="V3",
        invoice_no="INV-003",
        invoice_date=date(2024, 5, 1),
        due_date=date(2024, 6, 1),
        gross_paise=500_000,
        discount_pct=0.0,
        discount_days=0,
        net_days=31,
        msme_status="none",
        status="pending",
    )
    assert msme_payment_deadline(invoice, vendor) is None


# ---------------------------------------------------------------------------
# test_no_cash_no_discounts
# ---------------------------------------------------------------------------

def test_no_cash_no_discounts():
    """Available cash = 0; discount invoice must NOT get PAY_EARLY_DISCOUNT."""
    vendor = Vendor(vendor_id="V1", name="Acme Ltd", msme_type="none")
    invoice = Invoice(
        invoice_id="I1",
        vendor_id="V1",
        invoice_no="INV-001",
        invoice_date=TODAY - timedelta(days=5),
        due_date=TODAY + timedelta(days=25),
        gross_paise=10_000_00,   # ₹10,000
        discount_pct=2.0,
        discount_days=10,
        net_days=30,
        msme_status="none",
        status="pending",
    )
    cash = CashSnapshot(balance_paise=500_00, buffer_paise=500_00)  # available = 0
    result = plan([invoice], {"V1": vendor}, cash, TODAY)

    assert len(result.recommendations) == 1
    assert result.recommendations[0].action != "PAY_EARLY_DISCOUNT"


# ---------------------------------------------------------------------------
# test_msme_breach_jumps_queue
# ---------------------------------------------------------------------------

def test_msme_breach_jumps_queue():
    """MSME compliance invoice (deadline in 5 days) must rank ahead of a high-APR discount invoice."""
    vendor_msme = Vendor(vendor_id="V1", name="MSME Vendor", msme_type="micro", has_written_agreement=False)
    vendor_other = Vendor(vendor_id="V2", name="Regular Vendor", msme_type="none")

    # MSME invoice: invoice_date 10 days ago → deadline was TODAY - 10 + 15 = TODAY + 5
    msme_invoice_date = TODAY - timedelta(days=10)
    msme_invoice = Invoice(
        invoice_id="I_MSME",
        vendor_id="V1",
        invoice_no="INV-MSME",
        invoice_date=msme_invoice_date,
        due_date=msme_invoice_date + timedelta(days=30),
        gross_paise=5_000_00,
        discount_pct=0.0,
        discount_days=0,
        net_days=30,
        msme_status="micro",
        status="pending",
    )
    # Deadline = msme_invoice_date + 15 = TODAY + 5 → days_to_deadline = 5 ≤ 7

    # High-APR discount invoice
    discount_invoice = Invoice(
        invoice_id="I_DISC",
        vendor_id="V2",
        invoice_no="INV-DISC",
        invoice_date=TODAY - timedelta(days=2),
        due_date=TODAY + timedelta(days=28),
        gross_paise=8_000_00,
        discount_pct=3.0,
        discount_days=10,
        net_days=30,
        msme_status="none",
        status="pending",
    )

    cash = CashSnapshot(balance_paise=50_000_00, buffer_paise=5_000_00)  # plenty of cash
    result = plan([discount_invoice, msme_invoice], {"V1": vendor_msme, "V2": vendor_other}, cash, TODAY)

    # MSME invoice must come first
    assert result.recommendations[0].invoice_id == "I_MSME"
    assert result.recommendations[0].gate == 1
    assert result.recommendations[0].compliance_flag is True


# ---------------------------------------------------------------------------
# test_buffer_never_breached
# ---------------------------------------------------------------------------

def test_buffer_never_breached():
    """
    balance=20000_00, buffer=15000_00 → available=5000_00.
    3 invoices each gross=3000_00 with good discounts.
    Only those fitting within 5000_00 get PAY_EARLY_DISCOUNT; rest get PAY_SCHEDULED.
    """
    vendor = Vendor(vendor_id="V1", name="Vendor A", msme_type="none")

    def make_invoice(iid: str, ino: str) -> Invoice:
        return Invoice(
            invoice_id=iid,
            vendor_id="V1",
            invoice_no=ino,
            invoice_date=TODAY - timedelta(days=2),
            due_date=TODAY + timedelta(days=28),
            gross_paise=3_000_00,
            discount_pct=2.0,
            discount_days=10,
            net_days=30,
            msme_status="none",
            status="pending",
        )

    invoices = [
        make_invoice("I1", "INV-001"),
        make_invoice("I2", "INV-002"),
        make_invoice("I3", "INV-003"),
    ]
    cash = CashSnapshot(balance_paise=20_000_00, buffer_paise=15_000_00)
    result = plan(invoices, {"V1": vendor}, cash, TODAY)

    # Net cost per invoice after 2% discount = floor(300000 * 0.98) = 294000 paise
    # Available = 500000 paise
    # Invoice 1: 294000 ≤ 500000 → PAY_EARLY_DISCOUNT, remaining = 206000
    # Invoice 2: 294000 > 206000 → falls to PAY_SCHEDULED
    # Invoice 3: same → PAY_SCHEDULED
    actions = {r.invoice_id: r.action for r in result.recommendations}
    discount_count = sum(1 for a in actions.values() if a == "PAY_EARLY_DISCOUNT")
    scheduled_count = sum(1 for a in actions.values() if a == "PAY_SCHEDULED")

    assert discount_count == 1
    assert scheduled_count == 2

    # available_paise in result equals initial available (snapshot value, not residual)
    assert result.available_paise == 5_000_00


# ---------------------------------------------------------------------------
# discount_amount_paise — floor behaviour
# ---------------------------------------------------------------------------

def test_discount_amount_paise_floor():
    """gross=10001 paise, pct=2.0 → floor(10001 * 2 / 100) = floor(200.02) = 200."""
    result = discount_amount_paise(gross_paise=10001, pct=2.0)
    assert result == 200


# ---------------------------------------------------------------------------
# test_overdue_msme_still_flagged
# ---------------------------------------------------------------------------

def test_overdue_msme_still_flagged():
    """MSME deadline already past → compliance_flag=True, action=PAY_MSME_COMPLIANCE (or DEFER if no cash)."""
    vendor = Vendor(vendor_id="V1", name="Overdue MSME", msme_type="micro", has_written_agreement=False)
    # invoice_date 20 days ago → deadline = TODAY - 5 (overdue)
    invoice = Invoice(
        invoice_id="I1",
        vendor_id="V1",
        invoice_no="INV-001",
        invoice_date=TODAY - timedelta(days=20),
        due_date=TODAY + timedelta(days=10),
        gross_paise=1_000_00,
        discount_pct=0.0,
        discount_days=0,
        net_days=30,
        msme_status="micro",
        status="pending",
    )
    cash = CashSnapshot(balance_paise=5_000_00, buffer_paise=0)
    result = plan([invoice], {"V1": vendor}, cash, TODAY)

    assert len(result.recommendations) == 1
    rec = result.recommendations[0]
    assert rec.compliance_flag is True
    assert rec.action in ("PAY_MSME_COMPLIANCE", "DEFER")


# ---------------------------------------------------------------------------
# test_facts_dict_no_floats_except_apr
# ---------------------------------------------------------------------------

def test_facts_dict_no_floats_except_apr():
    """
    Every value in facts must be int, str, bool, list, or dict.
    The only floats allowed are inside recommendations[].apr.
    """
    vendor = Vendor(vendor_id="V1", name="Test Vendor", msme_type="none")
    invoice = Invoice(
        invoice_id="I1",
        vendor_id="V1",
        invoice_no="INV-001",
        invoice_date=TODAY - timedelta(days=2),
        due_date=TODAY + timedelta(days=28),
        gross_paise=5_000_00,
        discount_pct=2.0,
        discount_days=10,
        net_days=30,
        msme_status="none",
        status="pending",
    )
    cash = CashSnapshot(balance_paise=10_000_00, buffer_paise=1_000_00)
    result = plan([invoice], {"V1": vendor}, cash, TODAY)
    facts = result.facts

    allowed_top_level = (int, str, bool, list, dict)

    for key, value in facts.items():
        if key == "recommendations":
            assert isinstance(value, list)
            for rec_dict in value:
                for rec_key, rec_val in rec_dict.items():
                    if rec_key == "apr":
                        assert isinstance(rec_val, float), f"apr should be float, got {type(rec_val)}"
                    else:
                        assert isinstance(rec_val, allowed_top_level) or rec_val is None, (
                            f"recommendations[].{rec_key} has unexpected type {type(rec_val)}: {rec_val!r}"
                        )
        elif key == "hurdle_rate_pct":
            # Screening rate, like APR — float allowed at top level.
            assert isinstance(value, float), f"hurdle_rate_pct should be float, got {type(value)}"
        else:
            assert isinstance(value, allowed_top_level), (
                f"facts[{key!r}] has unexpected type {type(value)}: {value!r}"
            )


# ---------------------------------------------------------------------------
# Engine v2 additions — buffer in facts, closing cash, waterfall, savings states
# ---------------------------------------------------------------------------

def test_facts_include_buffer_and_closing_cash():
    """Engine v2: facts must expose buffer and residual cash after planned actions."""
    vendor = Vendor(vendor_id="V1", name="Vendor", msme_type="none")
    invoice = Invoice(
        invoice_id="I1", vendor_id="V1", invoice_no="INV-001",
        invoice_date=TODAY - timedelta(days=2), due_date=TODAY + timedelta(days=28),
        gross_paise=5_000_00, discount_pct=2.0, discount_days=10, net_days=30,
        msme_status="none", status="pending",
    )
    cash = CashSnapshot(balance_paise=10_000_00, buffer_paise=1_000_00)
    result = plan([invoice], {"V1": vendor}, cash, TODAY)
    facts = result.facts

    assert facts["buffer_rupees"] == 1_000_00 // 100
    assert facts["buffer_paise"] == 1_000_00
    assert facts["opening_available_rupees"] == 9_000_00 // 100
    # 2% of ₹500,000 = ₹10,000 → net ₹490,000 leaves cash
    assert result.closing_available_paise == 9_000_00 - 4_90_000
    assert facts["closing_available_rupees"] == (9_000_00 - 4_90_000) // 100


def test_waterfall_steps_are_complete_and_ordered():
    """Waterfall must cover opening → gate1 → gate2 → scheduled → buffer, in order."""
    vendor_msme = Vendor(vendor_id="V1", name="MSME", msme_type="micro", has_written_agreement=False)
    vendor_other = Vendor(vendor_id="V2", name="Other", msme_type="none")
    inv_msme = Invoice(
        invoice_id="I_MSME", vendor_id="V1", invoice_no="INV-M",
        invoice_date=TODAY - timedelta(days=10), due_date=TODAY + timedelta(days=20),
        gross_paise=2_00_000, discount_pct=0.0, discount_days=0, net_days=30,
        msme_status="micro", status="pending",
    )  # deadline = TODAY+5 → Gate 1
    inv_disc = Invoice(
        invoice_id="I_DISC", vendor_id="V2", invoice_no="INV-D",
        invoice_date=TODAY - timedelta(days=2), due_date=TODAY + timedelta(days=28),
        gross_paise=3_00_000, discount_pct=2.0, discount_days=10, net_days=30,
        msme_status="none", status="pending",
    )  # APR 37.24% → Gate 2
    inv_sched = Invoice(
        invoice_id="I_SCHED", vendor_id="V2", invoice_no="INV-S",
        invoice_date=TODAY - timedelta(days=5), due_date=TODAY + timedelta(days=25),
        gross_paise=1_00_000, discount_pct=0.0, discount_days=0, net_days=30,
        msme_status="none", status="pending",
    )  # Gate 3
    cash = CashSnapshot(balance_paise=20_00_000, buffer_paise=2_00_000)
    result = plan([inv_msme, inv_disc, inv_sched],
                  {"V1": vendor_msme, "V2": vendor_other}, cash, TODAY)

    steps = [w["step"] for w in result.waterfall]
    assert steps == ["opening_available", "msme_priority", "discount_payments",
                     "scheduled_commitments", "buffer_reference"]
    by_step = {w["step"]: w for w in result.waterfall}
    # Gate 1 pays full gross
    assert by_step["msme_priority"]["delta_paise"] == -2_00_000
    # Gate 2 pays net of 2% floor discount: 3_00_000 - 6_000 = 2_94_000
    assert by_step["discount_payments"]["delta_paise"] == -2_94_000
    # Gate 3 is a commitment, not today's outflow
    assert by_step["scheduled_commitments"]["delta_paise"] == -1_00_000
    assert by_step["buffer_reference"]["resulting_paise"] == 2_00_000
    # Closing = opening - gate1 - gate2
    assert result.closing_available_paise == 18_00_000 - 2_00_000 - 2_94_000


def test_savings_states_separated():
    """Potential ≥ eligible ≥ recommended; recommended counts only Gate-2 actions."""
    vendor = Vendor(vendor_id="V1", name="V", msme_type="none")
    in_window = Invoice(
        invoice_id="I1", vendor_id="V1", invoice_no="INV-1",
        invoice_date=TODAY - timedelta(days=2), due_date=TODAY + timedelta(days=28),
        gross_paise=10_00_000, discount_pct=2.0, discount_days=10, net_days=30,
        msme_status="none", status="pending",
    )  # eligible + recommended
    below_hurdle = Invoice(
        invoice_id="I2", vendor_id="V1", invoice_no="INV-2",
        invoice_date=TODAY - timedelta(days=2), due_date=TODAY + timedelta(days=28),
        gross_paise=10_00_000, discount_pct=0.5, discount_days=5, net_days=30,
        msme_status="none", status="pending",
    )  # APR ≈ 7.34% → potential only
    cash = CashSnapshot(balance_paise=50_00_000, buffer_paise=1_00_000)
    facts = plan([in_window, below_hurdle], {"V1": vendor}, cash, TODAY).facts

    # gross 10_00_000 paise = ₹10,000 → 2% = ₹200 ; 0.5% = ₹50
    assert facts["potential_savings_rupees"] == 250   # both invoices carry a discount
    assert facts["eligible_savings_rupees"] == 200    # only the 2% invoice clears the hurdle
    assert facts["recommended_savings_rupees"] == 200
    assert facts["total_savings_rupees"] == facts["recommended_savings_rupees"]


def test_every_recommendation_has_rule_and_reason():
    """Explainability contract: rule id + human reason + inputs on every recommendation."""
    vendor = Vendor(vendor_id="V1", name="V", msme_type="none")
    invoice = Invoice(
        invoice_id="I1", vendor_id="V1", invoice_no="INV-1",
        invoice_date=TODAY - timedelta(days=2), due_date=TODAY + timedelta(days=28),
        gross_paise=5_00_000, discount_pct=2.0, discount_days=10, net_days=30,
        msme_status="none", status="pending",
    )
    result = plan([invoice], {"V1": vendor}, CashSnapshot(20_00_000, 1_00_000), TODAY)
    for r in result.recommendations:
        assert r.rule, f"recommendation {r.invoice_id} missing rule"
        assert len(r.reason) > 20, f"recommendation {r.invoice_id} reason too thin"
        assert isinstance(r.inputs, dict) and r.inputs
    for rec in result.facts["recommendations"]:
        assert rec["rule"] and rec["reason"]


def test_whatif_overrides_change_outcome_and_record_assumptions():
    """Higher hurdle / bigger buffer must re-plan deterministically and be recorded."""
    vendor = Vendor(vendor_id="V1", name="V", msme_type="none")
    invoice = Invoice(
        invoice_id="I1", vendor_id="V1", invoice_no="INV-1",
        invoice_date=TODAY - timedelta(days=2), due_date=TODAY + timedelta(days=28),
        gross_paise=5_00_000, discount_pct=1.0, discount_days=10, net_days=30,
        msme_status="none", status="pending",
    )  # APR = (1/99)*(365/20)*100 ≈ 18.43% → taken at 15% hurdle, skipped at 20%
    cash = CashSnapshot(balance_paise=10_00_000, buffer_paise=1_00_000)

    base = plan([invoice], {"V1": vendor}, cash, TODAY, hurdle_rate_pct=15.0)
    strict = plan([invoice], {"V1": vendor}, cash, TODAY, hurdle_rate_pct=20.0)

    assert base.recommendations[0].action == "PAY_EARLY_DISCOUNT"
    assert strict.recommendations[0].action == "PAY_SCHEDULED"
    assert base.facts["hurdle_rate_pct"] == 15.0
    assert strict.facts["hurdle_rate_pct"] == 20.0

    # Buffer override shrinks available cash below the net payment → falls to scheduled
    tight = plan([invoice], {"V1": vendor}, cash, TODAY, buffer_paise_override=9_60_000)
    assert tight.recommendations[0].action == "PAY_SCHEDULED"
    assert tight.facts["buffer_paise"] == 9_60_000


def test_engine_version_stamped_in_facts():
    vendor = Vendor(vendor_id="V1", name="V", msme_type="none")
    invoice = Invoice(
        invoice_id="I1", vendor_id="V1", invoice_no="INV-1",
        invoice_date=TODAY, due_date=TODAY + timedelta(days=30),
        gross_paise=1_00_000, discount_pct=0.0, discount_days=0, net_days=30,
        msme_status="none", status="pending",
    )
    result = plan([invoice], {"V1": vendor}, CashSnapshot(10_00_000, 1_00_000), TODAY)
    assert result.facts["engine_version"].startswith("hisaab-engine-")
