"""
HISAAB — Deterministic Payment Planner
=======================================
Every number produced here feeds the CFO briefing. The LLM never computes anything.
"Hamari AI numbers nahi banati, sirf samjhati hai."

Money rules:
  * All monetary amounts are integer paise. No float arithmetic on money.
  * Discount amounts use floor, never round.
  * APR is a float used ONLY as a screening rate against the hurdle — never for money.

Engine version is embedded in every facts payload for traceability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional
import math

ENGINE_VERSION = "hisaab-engine-2.0.0"


@dataclass
class Vendor:
    vendor_id: str
    name: str
    msme_type: str          # "micro" | "small" | "medium" | "none"
    has_written_agreement: bool = False
    activity_type: str = ""  # "manufacturer" | "service" | "trader" (informational)


@dataclass
class Invoice:
    invoice_id: str
    vendor_id: str
    invoice_no: str
    invoice_date: date
    due_date: date
    gross_paise: int        # integer paise, NO floats
    discount_pct: float     # e.g. 2.0 for 2%
    discount_days: int      # e.g. 10 for "2/10 net 30"
    net_days: int           # e.g. 30
    msme_status: str        # "micro" | "small" | "medium" | "none"
    status: str             # "pending" | "approved" | "paid"


@dataclass
class CashSnapshot:
    balance_paise: int
    buffer_paise: int       # never touch this cash


@dataclass
class PaymentRecommendation:
    invoice_id: str
    vendor_id: str
    vendor_name: str
    invoice_no: str
    gross_paise: int
    net_payable_paise: int  # what leaves the bank if this action executes
    action: str             # "PAY_EARLY_DISCOUNT" | "PAY_MSME_COMPLIANCE" | "PAY_SCHEDULED" | "DEFER"
    pay_by: date
    savings_paise: int      # 0 if no discount
    apr: float              # annualised screening rate %, 0.0 if no discount
    msme_deadline: Optional[date]
    compliance_flag: bool   # True if MSME deadline inside flag window (or overdue)
    gate: int               # 1=compliance, 2=discount, 3=scheduled
    rule: str               # machine-readable rule id, e.g. "GATE2_APR_ABOVE_HURDLE"
    reason: str             # human-readable, generated ONLY from input facts
    inputs: dict = field(default_factory=dict)   # every input used by the rule


@dataclass
class PlannerResult:
    as_of: date
    available_paise: int        # opening available cash (balance - buffer used)
    closing_available_paise: int  # available cash remaining after today's planned actions
    recommendations: list[PaymentRecommendation]
    total_savings_paise: int    # recommended savings (Gate 2 actions only)
    compliance_flags: int       # count of MSME at-risk invoices
    waterfall: list[dict] = field(default_factory=list)  # cashflow waterfall steps
    # facts dict for the LLM — every number the briefing can use
    facts: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Pure computation helpers
# ---------------------------------------------------------------------------

def discount_apr(pct: float, discount_days: int, net_days: int) -> float:
    """
    Annualised screening rate of taking an early-payment discount.
    Formula: (pct / (100 - pct)) * (365 / (net_days - discount_days)) * 100
    Returns 0.0 if net_days <= discount_days or pct <= 0.
    Example: 2/10 net30 → (2/98) * (365/20) = 37.24%
    """
    if pct <= 0 or net_days <= discount_days:
        return 0.0
    rate = (pct / (100.0 - pct)) * (365.0 / (net_days - discount_days)) * 100.0
    return round(rate, 2)


def msme_payment_deadline(invoice: Invoice, vendor: Vendor) -> Optional[date]:
    """
    MSMED Act deadline (indicative — verify classification with your CA).
    - vendor.msme_type not in ("micro","small") → None
    - has_written_agreement=True → invoice_date + 45 days
    - has_written_agreement=False → invoice_date + 15 days
    """
    if vendor.msme_type not in ("micro", "small"):
        return None
    days = 45 if vendor.has_written_agreement else 15
    return invoice.invoice_date + timedelta(days=days)


def days_to_deadline(deadline: date, as_of: date) -> int:
    """Returns (deadline - as_of).days. Negative = overdue."""
    return (deadline - as_of).days


def discount_amount_paise(gross_paise: int, pct: float) -> int:
    """Returns floor(gross_paise * pct / 100). Integer paise, no floats in output."""
    return math.floor(gross_paise * pct / 100)


def discount_window_end(invoice: Invoice) -> date:
    """Last date on which the early-payment discount is still available."""
    return invoice.invoice_date + timedelta(days=invoice.discount_days)


# ---------------------------------------------------------------------------
# Main planner
# ---------------------------------------------------------------------------

def plan(
    invoices: list[Invoice],
    vendors: dict[str, Vendor],   # vendor_id → Vendor
    cash: CashSnapshot,
    as_of: date,
    hurdle_rate_pct: float = 15.0,
    msme_flag_days: int = 7,
    buffer_paise_override: Optional[int] = None,
) -> PlannerResult:
    """
    Three-gate ranking (deterministic; same inputs → same outputs):

    GATE 1 — MSME Compliance (non-negotiable):
      MSME invoices whose statutory deadline falls within `msme_flag_days`
      (overdue included). Earliest deadline first. Pay if available cash
      allows, else DEFER (still flagged).

    GATE 2 — Early Payment Discount:
      Remaining invoices where discount_pct > 0 AND as_of <= window end
      AND APR >= hurdle_rate_pct AND cash after buffer supports the net
      payment. Sorted by APR descending.

    GATE 3 — Scheduled:
      Everything else rides to its due date, with an explanation of why no
      early action was taken.

    What-if simulation: override `hurdle_rate_pct` and/or
    `buffer_paise_override`; the same source facts are re-planned.

    The facts dict carries: opening/closing cash, buffer, waterfall steps,
    savings-state separation (potential / eligible / recommended), and a
    fully explainable recommendation list. Engine version is embedded.
    """
    used_buffer = cash.buffer_paise if buffer_paise_override is None else int(buffer_paise_override)
    opening_available = cash.balance_paise - used_buffer

    # Only process pending invoices; approved/paid invoices are decided history.
    active = [inv for inv in invoices if inv.status == "pending"]

    recommendations: list[PaymentRecommendation] = []
    processed_ids: set[str] = set()
    skip_notes: dict[str, str] = {}   # invoice_id → why Gate 2 did not take it

    # ---------------------------------------------------------------
    # Savings-state pre-scan (deterministic, from source facts only)
    # ---------------------------------------------------------------
    potential_savings_paise = 0
    eligible_savings_paise = 0
    for inv in active:
        if inv.discount_pct > 0 and inv.discount_days > 0 and inv.net_days > inv.discount_days:
            potential_savings_paise += discount_amount_paise(inv.gross_paise, inv.discount_pct)
            window_end = discount_window_end(inv)
            apr = discount_apr(inv.discount_pct, inv.discount_days, inv.net_days)
            if as_of <= window_end and apr >= hurdle_rate_pct:
                eligible_savings_paise += discount_amount_paise(inv.gross_paise, inv.discount_pct)

    # ---------------------------------------------------------------
    # GATE 1 — Compliance
    # ---------------------------------------------------------------
    gate1_candidates: list[tuple[date, Invoice, Vendor, int]] = []
    for inv in active:
        vendor = vendors.get(inv.vendor_id)
        if vendor is None:
            continue
        deadline = msme_payment_deadline(inv, vendor)
        if deadline is None:
            continue
        dtd = days_to_deadline(deadline, as_of)
        if dtd <= msme_flag_days:
            gate1_candidates.append((deadline, inv, vendor, dtd))

    gate1_candidates.sort(key=lambda t: (t[0], t[1].invoice_id))

    for deadline, inv, vendor, dtd in gate1_candidates:
        can_pay = opening_available >= inv.gross_paise
        if can_pay:
            action = "PAY_MSME_COMPLIANCE"
            opening_available -= inv.gross_paise
            rule = "GATE1_MSME_DEADLINE"
            agreement = (
                f"written agreement → 45-day window"
                if vendor.has_written_agreement
                else f"no written agreement → 15-day window"
            )
            reason = (
                f"{vendor.name} is an MSME {vendor.msme_type} enterprise ({agreement}). "
                f"Statutory payment deadline is {deadline.isoformat()} "
                f"({'overdue by ' + str(-dtd) + ' days' if dtd < 0 else str(dtd) + ' days remaining'}), "
                f"inside the {msme_flag_days}-day compliance window."
            )
        else:
            action = "DEFER"
            rule = "GATE1_INSUFFICIENT_CASH"
            reason = (
                f"MSME deadline {deadline.isoformat()} is inside the {msme_flag_days}-day window, "
                f"but available cash after the buffer cannot cover ₹{inv.gross_paise // 100}. "
                f"Fund this first — deferred compliance risk."
            )

        recommendations.append(PaymentRecommendation(
            invoice_id=inv.invoice_id,
            vendor_id=inv.vendor_id,
            vendor_name=vendor.name,
            invoice_no=inv.invoice_no,
            gross_paise=inv.gross_paise,
            net_payable_paise=inv.gross_paise,
            action=action,
            pay_by=deadline,
            savings_paise=0,
            apr=0.0,
            msme_deadline=deadline,
            compliance_flag=True,
            gate=1,
            rule=rule,
            reason=reason,
            inputs={
                "msme_type": vendor.msme_type,
                "has_written_agreement": vendor.has_written_agreement,
                "msme_deadline": deadline.isoformat(),
                "days_to_deadline": dtd,
                "flag_window_days": msme_flag_days,
                "gross_paise": inv.gross_paise,
            },
        ))
        processed_ids.add(inv.invoice_id)

    # ---------------------------------------------------------------
    # GATE 2 — Discount
    # ---------------------------------------------------------------
    gate2_candidates: list[tuple[float, Invoice, Vendor]] = []
    for inv in active:
        if inv.invoice_id in processed_ids:
            continue
        if inv.discount_pct <= 0:
            continue
        window_end = discount_window_end(inv)
        apr = discount_apr(inv.discount_pct, inv.discount_days, inv.net_days)
        if as_of > window_end:
            skip_notes[inv.invoice_id] = (
                f"Discount window closed on {window_end.isoformat()} — discount no longer available."
            )
            continue
        if apr < hurdle_rate_pct:
            skip_notes[inv.invoice_id] = (
                f"Discount APR {apr:.2f}% is below the {hurdle_rate_pct:.0f}% hurdle rate — "
                f"early payment does not earn enough."
            )
            continue
        gate2_candidates.append((apr, inv, vendors[inv.vendor_id]))

    gate2_candidates.sort(key=lambda t: (-t[0], t[1].invoice_id))

    for apr, inv, vendor in gate2_candidates:
        savings = discount_amount_paise(inv.gross_paise, inv.discount_pct)
        net_paise = inv.gross_paise - savings
        window_end = discount_window_end(inv)
        if opening_available >= net_paise:
            action = "PAY_EARLY_DISCOUNT"
            opening_available -= net_paise
            rule = "GATE2_APR_ABOVE_HURDLE"
            reason = (
                f"Terms {inv.discount_pct:g}%/{inv.discount_days} net {inv.net_days} give an annualised "
                f"return of {apr:.2f}% (≥ {hurdle_rate_pct:g}% hurdle). Window closes "
                f"{window_end.isoformat()}; paying ₹{net_paise // 100} (after floor discount of "
                f"₹{savings // 100}) keeps the cash buffer intact."
            )
            recommendations.append(PaymentRecommendation(
                invoice_id=inv.invoice_id,
                vendor_id=inv.vendor_id,
                vendor_name=vendor.name,
                invoice_no=inv.invoice_no,
                gross_paise=inv.gross_paise,
                net_payable_paise=net_paise,
                action=action,
                pay_by=window_end,
                savings_paise=savings,
                apr=apr,
                msme_deadline=msme_payment_deadline(inv, vendor),
                compliance_flag=False,
                gate=2,
                rule=rule,
                reason=reason,
                inputs={
                    "discount_pct": inv.discount_pct,
                    "discount_days": inv.discount_days,
                    "net_days": inv.net_days,
                    "discount_window_end": window_end.isoformat(),
                    "apr_pct": apr,
                    "hurdle_rate_pct": hurdle_rate_pct,
                    "savings_paise": savings,
                    "net_payable_paise": net_paise,
                },
            ))
            processed_ids.add(inv.invoice_id)
        else:
            skip_notes[inv.invoice_id] = (
                f"Discount worth ₹{savings // 100} is inside its window (till "
                f"{window_end.isoformat()}, APR {apr:.2f}%) but cash after the buffer "
                f"cannot cover the net ₹{net_paise // 100} today."
            )

    # ---------------------------------------------------------------
    # GATE 3 — Scheduled
    # ---------------------------------------------------------------
    for inv in active:
        if inv.invoice_id in processed_ids:
            continue
        vendor = vendors.get(inv.vendor_id)
        if vendor is None:
            continue
        note = skip_notes.get(inv.invoice_id, "No compliance deadline or qualifying discount — normal due-date scheduling.")
        reason = (
            f"Scheduled to the invoice due date {inv.due_date.isoformat()}. {note}"
        )
        recommendations.append(PaymentRecommendation(
            invoice_id=inv.invoice_id,
            vendor_id=inv.vendor_id,
            vendor_name=vendor.name,
            invoice_no=inv.invoice_no,
            gross_paise=inv.gross_paise,
            net_payable_paise=inv.gross_paise,
            action="PAY_SCHEDULED",
            pay_by=inv.due_date,
            savings_paise=0,
            apr=0.0,
            msme_deadline=msme_payment_deadline(inv, vendor),
            compliance_flag=False,
            gate=3,
            rule="GATE3_SCHEDULED_BY_DUE_DATE",
            reason=reason,
            inputs={
                "due_date": inv.due_date.isoformat(),
                "discount_pct": inv.discount_pct,
                "apr_pct": discount_apr(inv.discount_pct, inv.discount_days, inv.net_days),
                "hurdle_rate_pct": hurdle_rate_pct,
            },
        ))
        processed_ids.add(inv.invoice_id)

    # ---------------------------------------------------------------
    # Aggregates and waterfall
    # ---------------------------------------------------------------
    gate1_outflow = sum(r.net_payable_paise for r in recommendations if r.action == "PAY_MSME_COMPLIANCE")
    gate2_outflow = sum(r.net_payable_paise for r in recommendations if r.action == "PAY_EARLY_DISCOUNT")
    scheduled_outflow = sum(r.net_payable_paise for r in recommendations if r.action == "PAY_SCHEDULED")

    total_savings_paise = sum(r.savings_paise for r in recommendations)
    compliance_flags = sum(1 for r in recommendations if r.compliance_flag)

    pay_today = [
        r for r in recommendations
        if r.action in ("PAY_EARLY_DISCOUNT", "PAY_MSME_COMPLIANCE")
    ]
    pay_today_total_paise = sum(r.net_payable_paise for r in pay_today)

    opening_available_reset = cash.balance_paise - used_buffer
    closing_available = opening_available_reset - gate1_outflow - gate2_outflow

    waterfall = [
        {"step": "opening_available", "label": "Opening available cash",
         "delta_paise": 0, "resulting_paise": opening_available_reset},
        {"step": "msme_priority", "label": "MSME-priority payments (Gate 1)",
         "delta_paise": -gate1_outflow, "resulting_paise": opening_available_reset - gate1_outflow},
        {"step": "discount_payments", "label": "Early-payment discounts (Gate 2)",
         "delta_paise": -gate2_outflow, "resulting_paise": opening_available_reset - gate1_outflow - gate2_outflow},
        {"step": "scheduled_commitments", "label": "Scheduled payments committed to due dates (Gate 3)",
         "delta_paise": -scheduled_outflow,
         "resulting_paise": opening_available_reset - gate1_outflow - gate2_outflow - scheduled_outflow},
        {"step": "buffer_reference", "label": "Minimum cash buffer (protected)",
         "delta_paise": 0, "resulting_paise": used_buffer},
    ]

    # ---------------------------------------------------------------
    # Facts dict (LLM-ready; every number originates here)
    # ---------------------------------------------------------------
    facts: dict = {
        "engine_version": ENGINE_VERSION,
        "as_of": as_of.isoformat(),
        "hurdle_rate_pct": hurdle_rate_pct,
        "buffer_paise": used_buffer,
        "buffer_rupees": used_buffer // 100,
        "cash_balance_paise": cash.balance_paise,
        "cash_balance_rupees": cash.balance_paise // 100,
        "opening_available_paise": opening_available_reset,
        "opening_available_rupees": opening_available_reset // 100,
        "closing_available_paise": closing_available,
        "closing_available_rupees": closing_available // 100,
        "gate1_outflow_rupees": gate1_outflow // 100,
        "gate2_outflow_rupees": gate2_outflow // 100,
        "scheduled_outflow_rupees": scheduled_outflow // 100,
        "total_savings_paise": total_savings_paise,
        "total_savings_rupees": total_savings_paise // 100,
        "potential_savings_rupees": potential_savings_paise // 100,
        "eligible_savings_rupees": eligible_savings_paise // 100,
        "recommended_savings_rupees": total_savings_paise // 100,
        "compliance_flags": compliance_flags,
        "pay_today_count": len(pay_today),
        "pay_today_total_paise": pay_today_total_paise,
        "pay_today_total_rupees": pay_today_total_paise // 100,
        "pending_invoice_count": len(active),
        "recommendations": [
            {
                "invoice_id": r.invoice_id,
                "vendor_id": r.vendor_id,
                "vendor_name": r.vendor_name,
                "invoice_no": r.invoice_no,
                "gross_rupees": r.gross_paise // 100,
                "net_payable_rupees": r.net_payable_paise // 100,
                "action": r.action,
                "pay_by": r.pay_by.isoformat(),
                "savings_rupees": r.savings_paise // 100,
                "apr": round(r.apr, 2),
                "compliance_flag": r.compliance_flag,
                "gate": r.gate,
                "gate_name": {1: "MSME compliance", 2: "Early-payment discount", 3: "Scheduled"}[r.gate],
                "rule": r.rule,
                "reason": r.reason,
                "msme_deadline": r.msme_deadline.isoformat() if r.msme_deadline else None,
            }
            for r in recommendations
        ],
        "waterfall": [
            {
                "step": w["step"],
                "label": w["label"],
                "delta_rupees": w["delta_paise"] // 100,
                "resulting_rupees": w["resulting_paise"] // 100,
            }
            for w in waterfall
        ],
    }

    return PlannerResult(
        as_of=as_of,
        available_paise=opening_available_reset,
        closing_available_paise=closing_available,
        recommendations=recommendations,
        total_savings_paise=total_savings_paise,
        compliance_flags=compliance_flags,
        waterfall=waterfall,
        facts=facts,
    )
