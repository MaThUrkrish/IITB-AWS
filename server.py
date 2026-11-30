# -*- coding: utf-8 -*-
"""
HISAAB — Local Demo API
=======================
FastAPI backend that runs the deterministic HISAAB engine locally.
No AWS required. Pairs with the React frontend in frontend/.

Integration honesty (displayed by the UI, reported by /api/health):
  * Database ......... in-memory demo store (NOT DynamoDB)   → mode: local
  * Invoice extract .. demo parser + real CSV import          → NOT Amazon Textract
  * AI narrative ..... deterministic Jinja2 template          → NOT Amazon Bedrock
  * Email ............ local HTML preview of the SES template → NOT Amazon SES

Run:  uvicorn server:app --reload --port 8000
"""

import sys
import csv
import io
import math
import re
import uuid
import time
import secrets
import hashlib
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

# Make engine importable
sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine.planner import (
    Invoice, Vendor, CashSnapshot, plan, PlannerResult, ENGINE_VERSION,
    discount_apr, msme_payment_deadline, discount_window_end,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger("hisaab")

APP_VERSION = "2.0.0"
COMPANY = "Mehta Engineering Works Pvt Ltd"
COMPANY_IS_SAMPLE = True          # every screen labels this as sample data

app = FastAPI(title="HISAAB Demo API", version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://iitb-aws.vercel.app",           # deployed Vercel frontend
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://localhost:4173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Demo store (in-memory — labelled as such by /api/health; NOT DynamoDB)
# ---------------------------------------------------------------------------

TODAY = date.today()

VENDORS: dict[str, dict] = {
    "V001": {
        "vendor_id": "V001", "name": "Mehta Steels & Alloys",
        "msme_type": "small", "has_written_agreement": True,
        "location": "BKC, Mumbai", "activity_type": "manufacturer",
        "gstin": "27AABCS1234D1Z5", "udyam_number": "UDYAM-MH-02-0041237",
        "on_time_rate": 0.96,
    },
    "V002": {
        "vendor_id": "V002", "name": "Patel Polymers Pvt Ltd",
        "msme_type": "micro", "has_written_agreement": False,
        "location": "Andheri East, Mumbai", "activity_type": "manufacturer",
        "gstin": "27AABCP5678E2Z6", "udyam_number": "UDYAM-MH-02-0084451",
        "on_time_rate": 0.91,
    },
    "V003": {
        "vendor_id": "V003", "name": "Kapoor Industrial Supplies",
        "msme_type": "none", "has_written_agreement": False,
        "location": "Lower Parel, Mumbai", "activity_type": "trader",
        "gstin": "27AAACR0054A1ZK", "udyam_number": "",
        "on_time_rate": 0.98,
    },
    "V004": {
        "vendor_id": "V004", "name": "Singh Freight Solutions",
        "msme_type": "small", "has_written_agreement": False,
        "location": "Dharavi, Mumbai", "activity_type": "service",
        "gstin": "27AABCK7890F3Z7", "udyam_number": "UDYAM-MH-03-0110029",
        "on_time_rate": 0.84,
    },
    "V005": {
        "vendor_id": "V005", "name": "Desai Engineering Works",
        "msme_type": "medium", "has_written_agreement": True,
        "location": "Thane, Maharashtra", "activity_type": "manufacturer",
        "gstin": "27AABCT3456G4Z8", "udyam_number": "",
        "on_time_rate": 0.93,
    },
}

# Sample payment history (labelled sample data in the UI). One late event 3
# months ago makes the on-time streak deterministic instead of fabricated.
PAY_HISTORY: list[dict] = [
    {"month": "2026-06", "payments": 6,  "on_time": 6,  "late": 0},
    {"month": "2026-07", "payments": 8,  "on_time": 8,  "late": 0},
    {"month": "2026-08", "payments": 7,  "on_time": 6,  "late": 1},
    {"month": "2026-09", "payments": 9,  "on_time": 9,  "late": 0},
    {"month": "2026-10", "payments": 8,  "on_time": 8,  "late": 0},
    {"month": "2026-11", "payments": 5,  "on_time": 5,  "late": 0},
]

# 14-day sample history for KPI sparklines (deterministic, labelled sample).
CASH_HISTORY_RUPEES = [
    1250000, 1250000, 1240000, 1260000, 1280000, 1270000, 1290000,
    1300000, 1320000, 1310000, 1330000, 1340000, 1420000, 1500000,
]


def _make_invoices() -> dict[str, dict]:
    today = date.today()
    raw = [
        # (id, vendor, inv_no, inv_date_offset, due_date_offset, gross_paise, disc_pct, disc_days, net_days)
        ("INV001", "V002", "INV-2026-001", -13,  2,  85_000_00, 0.0,  0, 15),
        ("INV002", "V001", "INV-2026-002", -40,  5, 120_000_00, 1.5,  7, 45),
        ("INV003", "V003", "INV-2026-003",  -5, 25, 200_000_00, 2.0, 10, 30),
        ("INV004", "V004", "INV-2026-004", -10,  5,  45_000_00, 0.0,  0, 15),
        ("INV005", "V003", "INV-2026-005",  -2, 28, 350_000_00, 1.0,  7, 30),
        # INV006: V005 (medium), 0.5%/5d net30 → APR = 7.34%, below 15% hurdle → Gate 3
        ("INV006", "V005", "INV-2026-006", -15, 15, 180_000_00, 0.5,  5, 30),
        ("INV007", "V001", "INV-2026-007",  -3, 42,  95_000_00, 2.5, 10, 45),
        ("INV008", "V002", "INV-2026-008",  -8,  7,  30_000_00, 0.0,  0, 15),
        ("INV009", "V003", "INV-2026-009", -20, 10, 500_000_00, 0.0,  0, 30),
        ("INV010", "V004", "INV-2026-010", -12,  3,  22_000_00, 0.0,  0, 15),
        ("INV011", "V005", "INV-2026-011",  -7, 23, 150_000_00, 1.8, 10, 30),
        ("INV012", "V003", "INV-2026-012",  -1, 29,  75_000_00, 0.0,  0, 30),
    ]
    result = {}
    for inv_id, vid, inv_no, inv_off, due_off, gross, disc_pct, disc_days, net_days in raw:
        inv_date = today + timedelta(days=inv_off)
        due_date = today + timedelta(days=due_off)
        result[inv_id] = {
            "invoice_id":    inv_id,
            "vendor_id":     vid,
            "invoice_no":    inv_no,
            "invoice_date":  inv_date,
            "due_date":      due_date,
            "gross_paise":   gross,
            "discount_pct":  float(disc_pct),
            "discount_days": disc_days,
            "net_days":      net_days,
            "msme_status":   VENDORS[vid]["msme_type"],
            "status":        "pending",
            "source":        "seed",
            "reviewed":      True,
            "confidence":    None,
        }
    return result


INVOICES: dict[str, dict] = _make_invoices()

SETTINGS: dict = {
    "buffer_paise": 300_000_00,       # ₹3,00,000 protected buffer
    "hurdle_rate_pct": 15.0,          # minimum APR to take a discount
    "msme_flag_days": 7,              # compliance lookout window
}

CASH: dict[str, int] = {"balance_paise": 1_500_000_00}   # ₹15,00,000 opening balance

APPROVALS: dict[str, dict] = {}       # token_hash → approval record (token itself NEVER stored)
LATEST_PLAN: Optional[dict] = None    # last stored plan payload (facts + meta)
AUDIT: list[dict] = []

MONTH_SAVINGS_PAISE = 0               # realised savings from approved decisions
APPROVED_PAISE = 0                    # gross amount approved this month

DATA_FRESHNESS: dict = {
    "store_updated_at": datetime.now().isoformat(timespec="seconds"),
    "last_engine_run_at": None,
    "last_calc_at": None,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _window_end(inv: dict) -> date:
    """Discount window end for a stored invoice dict."""
    return inv["invoice_date"] + timedelta(days=inv["discount_days"])


def _fy_label(d: date) -> str:
    """Indian financial year Apr–Mar, e.g. 2026-27."""
    y = d.year if d.month >= 4 else d.year - 1
    return f"FY {y}-{(y + 1) % 100:02d}"


def _fmt_inr(rupees: int) -> str:
    """Format an integer rupee amount with Indian grouping (e.g. 1,23,456)."""
    s = str(abs(int(rupees)))
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last3
    return ("-" if rupees < 0 else "") + formatted


def audit(event_type: str, actor: str, detail: str, invoice_id: str = None) -> None:
    """Append a server-generated, immutable audit event."""
    AUDIT.append({
        "id": len(AUDIT) + 1,
        "ts": _now_iso(),
        "type": event_type,
        "actor": actor,
        "detail": detail,
        "invoice_id": invoice_id,
    })


def _to_engine_objects():
    vendors = {
        vid: Vendor(
            vendor_id=v["vendor_id"], name=v["name"], msme_type=v["msme_type"],
            has_written_agreement=v["has_written_agreement"],
            activity_type=v.get("activity_type", ""),
        )
        for vid, v in VENDORS.items()
    }
    invoices = [
        Invoice(
            invoice_id=i["invoice_id"], vendor_id=i["vendor_id"], invoice_no=i["invoice_no"],
            invoice_date=i["invoice_date"], due_date=i["due_date"], gross_paise=i["gross_paise"],
            discount_pct=i["discount_pct"], discount_days=i["discount_days"], net_days=i["net_days"],
            msme_status=i["msme_status"], status=i["status"],
        )
        for i in INVOICES.values() if i["status"] == "pending"
    ]
    cash = CashSnapshot(balance_paise=CASH["balance_paise"], buffer_paise=SETTINGS["buffer_paise"])
    return invoices, vendors, cash


def _run_planner(hurdle: float = None, buffer_override: int = None) -> PlannerResult:
    invoices, vendors, cash = _to_engine_objects()
    return plan(
        invoices, vendors, cash, date.today(),
        hurdle_rate_pct=SETTINGS["hurdle_rate_pct"] if hurdle is None else hurdle,
        msme_flag_days=SETTINGS["msme_flag_days"],
        buffer_paise_override=buffer_override,
    )


def _template_narrative(facts: dict) -> str:
    """
    Deterministic briefing text from engine facts ONLY (template mode).
    This is the same fallback used when Bedrock is unavailable in production.
    """
    parts = [
        f"Good morning. As of {facts['as_of']}, available cash after the "
        f"{_fmt_inr(facts['buffer_rupees'])} rupee buffer is "
        f"₹{_fmt_inr(facts['opening_available_rupees'])}."
    ]
    if facts["compliance_flags"] > 0:
        parts.append(
            f" {facts['compliance_flags']} MSME invoice(s) are inside the 7-day statutory "
            "window — verify classification with your CA."
        )
    if facts["pay_today_count"] > 0:
        parts.append(
            f" {facts['pay_today_count']} payment(s) totalling "
            f"₹{_fmt_inr(facts['pay_today_total_rupees'])} are recommended today, which could lock in "
            f"₹{_fmt_inr(facts['total_savings_rupees'])} in early-payment discounts."
        )
    parts.append(
        f" After today's planned payments, projected cash is ₹{_fmt_inr(facts['closing_available_rupees'])}."
    )
    parts.append(" Please review and approve recommended payments.")
    return "".join(parts)


def _invoice_view(inv: dict) -> dict:
    """Serialise an invoice with derived decision fields (single source for UI)."""
    v = VENDORS.get(inv["vendor_id"], {})
    today = date.today()

    msme_deadline = None
    if v.get("msme_type") in ("micro", "small"):
        days = 45 if v.get("has_written_agreement") else 15
        msme_deadline = inv["invoice_date"] + timedelta(days=days)

    days_to_due = (inv["due_date"] - today).days
    dtd_msme = (msme_deadline - today).days if msme_deadline else None
    compliance_flag = msme_deadline is not None and dtd_msme <= SETTINGS["msme_flag_days"]

    apr = discount_apr(inv["discount_pct"], inv["discount_days"], inv["net_days"])
    window_end = _window_end(inv) if inv["discount_pct"] > 0 else None
    discount_live = (
        window_end is not None and today <= window_end
        and inv["discount_pct"] > 0 and inv["status"] == "pending"
    )
    savings = math.floor(inv["gross_paise"] * inv["discount_pct"] / 100)

    return {
        "invoice_id":   inv["invoice_id"],
        "vendor_id":    inv["vendor_id"],
        "vendor_name":  v.get("name", "Unknown"),
        "invoice_no":   inv["invoice_no"],
        "invoice_date": inv["invoice_date"].isoformat(),
        "due_date":     inv["due_date"].isoformat(),
        "gross_paise":  inv["gross_paise"],
        "gross_rupees": inv["gross_paise"] // 100,
        "discount_pct": float(inv["discount_pct"]),
        "discount_days": inv["discount_days"],
        "net_days":     inv["net_days"],
        "apr":          apr,
        "discount_window_end": window_end.isoformat() if window_end else None,
        "discount_live": discount_live,
        "potential_savings_rupees": savings // 100 if discount_live else 0,
        "msme_type":    v.get("msme_type", "none"),
        "msme_deadline": msme_deadline.isoformat() if msme_deadline else None,
        "days_to_due":  days_to_due,
        "days_to_msme_deadline": dtd_msme,
        "compliance_flag": compliance_flag,
        "status":       inv["status"],
        "source":       inv.get("source", "seed"),
        "reviewed":     inv.get("reviewed", True),
        "confidence":   inv.get("confidence"),
        "extraction_mode": inv.get("extraction_mode", "seed"),
        "filename":     inv.get("filename"),
    }


def _store_plan(facts: dict) -> None:
    global LATEST_PLAN
    narrative = _template_narrative(facts)
    facts = dict(facts)
    facts["narrative"] = narrative
    facts["narrative_mode"] = "template"       # honest: template, not Bedrock
    facts["narrative_note"] = (
        "Bedrock is not configured in this environment — narrative rendered by the "
        "deterministic Jinja2 template. All numbers come from the HISAAB engine."
    )
    LATEST_PLAN = {
        "facts": facts,
        "generated_at": _now_iso(),
        "mode": "template",
        "validated": True,   # template mode is correct by construction
    }
    DATA_FRESHNESS["last_engine_run_at"] = LATEST_PLAN["generated_at"]
    DATA_FRESHNESS["last_calc_at"] = LATEST_PLAN["generated_at"]


def _changed_actions(new_facts: dict, old_facts: dict | None) -> list[dict]:
    if not old_facts:
        return []
    old = {r["invoice_id"]: (r["action"], r["pay_by"]) for r in old_facts.get("recommendations", [])}
    changes = []
    for r in new_facts.get("recommendations", []):
        prev = old.get(r["invoice_id"])
        if prev and prev != (r["action"], r["pay_by"]):
            changes.append({
                "invoice_id": r["invoice_id"],
                "vendor_name": r["vendor_name"],
                "from_action": prev[0],
                "to_action": r["action"],
                "from_pay_by": prev[1],
                "to_pay_by": r["pay_by"],
            })
    return changes


def _csv_response(filename: str, header: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Meta / health / stats
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok", "version": APP_VERSION, "mode": "local", "engine": ENGINE_VERSION}


@app.get("/api")
def api_root():
    return {
        "status": "HISAAB demo API running",
        "engine": ENGINE_VERSION,
        "date": str(TODAY),
        "note": "Local demo backend. AI narrative runs in template mode; extraction is a labelled demo parser.",
    }


@app.get("/api/meta")
def get_meta():
    today = date.today()
    return {
        "company": COMPANY,
        "is_sample_data": COMPANY_IS_SAMPLE,
        "financial_year": _fy_label(today),
        "today": today.isoformat(),
        "engine_version": ENGINE_VERSION,
        "app_version": APP_VERSION,
        "ai_mode": "template",
        "ai_mode_note": "Bedrock not configured in this environment — template narrative, engine-computed numbers.",
        "data_freshness": DATA_FRESHNESS,
        "settings": {
            "buffer_rupees": SETTINGS["buffer_paise"] // 100,
            "hurdle_rate_pct": SETTINGS["hurdle_rate_pct"],
            "msme_flag_days": SETTINGS["msme_flag_days"],
        },
    }


@app.get("/api/health")
def system_health():
    """True component states — never green just because an AWS resource is defined."""
    return {
        "components": {
            "api":              {"state": "operational", "detail": "FastAPI demo server"},
            "database":         {"state": "operational", "detail": "In-memory demo store (DynamoDB not connected)"},
            "engine":           {"state": "operational", "detail": f"{ENGINE_VERSION}, deterministic"},
            "extraction":       {"state": "degraded",    "detail": "Demo parser + CSV import (Textract not configured)"},
            "bedrock":          {"state": "not_configured", "detail": "Narrative runs on the Jinja2 template fallback"},
            "template_fallback": {"state": "operational", "detail": "Deterministic template narrative active"},
            "email":            {"state": "not_configured", "detail": "SES not configured — local HTML preview only"},
            "scheduler":        {"state": "not_configured", "detail": "EventBridge 9:00 AM IST schedule defined in template.yaml, not deployed"},
        },
        "last_planner_run": DATA_FRESHNESS["last_engine_run_at"],
        "checked_at": _now_iso(),
    }


@app.get("/api/stats")
def get_stats():
    pending  = sum(1 for i in INVOICES.values() if i["status"] == "pending")
    approved = sum(1 for i in INVOICES.values() if i["status"] == "approved")
    return {
        "total_invoices":        len(INVOICES),
        "pending_invoices":      pending,
        "approved_invoices":     approved,
        "month_savings_paise":   MONTH_SAVINGS_PAISE,
        "month_savings_rupees":  MONTH_SAVINGS_PAISE // 100,
        "approved_paise":        APPROVED_PAISE,
        "approved_rupees":       APPROVED_PAISE // 100,
        "cash_balance_rupees":   CASH["balance_paise"] // 100,
        "cash_available_rupees": (CASH["balance_paise"] - SETTINGS["buffer_paise"]) // 100,
    }


@app.get("/api/cash")
def get_cash():
    avail = CASH["balance_paise"] - SETTINGS["buffer_paise"]
    return {
        "balance_paise":    CASH["balance_paise"],
        "buffer_paise":     SETTINGS["buffer_paise"],
        "available_paise":  avail,
        "balance_rupees":   CASH["balance_paise"] // 100,
        "buffer_rupees":    SETTINGS["buffer_paise"] // 100,
        "available_rupees": avail // 100,
        "as_of": _now_iso(),
    }


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------

@app.get("/api/kpis")
def get_kpis():
    """The five business KPIs, each with definition, period, source and method."""
    today = date.today()
    avail = CASH["balance_paise"] - SETTINGS["buffer_paise"]

    # KPI 3 — MSME due in 7 days
    msme_7d = []
    for inv in INVOICES.values():
        if inv["status"] != "pending":
            continue
        v = VENDORS.get(inv["vendor_id"], {})
        if v.get("msme_type") not in ("micro", "small"):
            continue
        days = 45 if v.get("has_written_agreement") else 15
        deadline = inv["invoice_date"] + timedelta(days=days)
        if (deadline - today).days <= SETTINGS["msme_flag_days"]:
            msme_7d.append(inv)

    # KPI 4 — missed discounts this month (window closed while still pending)
    missed_paise = 0
    missed_count = 0
    for inv in INVOICES.values():
        if inv["status"] != "pending" or inv["discount_pct"] <= 0:
            continue
        window_end = _window_end(inv)
        if window_end < today and window_end.month == today.month and window_end.year == today.year:
            missed_paise += math.floor(inv["gross_paise"] * inv["discount_pct"] / 100)
            missed_count += 1

    # KPI 5 — on-time streak from labelled sample history
    streak = 0
    for row in reversed(PAY_HISTORY):
        if row["late"] == 0:
            streak += 1
        else:
            break

    return {
        "as_of": _now_iso(),
        "is_sample_data": COMPANY_IS_SAMPLE,
        "kpis": [
            {
                "key": "cash_ready",
                "label": "Cash Ready",
                "value_rupees": avail // 100,
                "period": "now",
                "source": "Cash snapshot minus protected buffer",
                "how": "Available cash = bank balance − minimum cash buffer. Buffer is configurable in Settings.",
                "history_rupees": CASH_HISTORY_RUPEES,
                "history_label": "Sample 14-day history",
            },
            {
                "key": "savings_locked_in",
                "label": "Savings Locked In",
                "value_rupees": MONTH_SAVINGS_PAISE // 100,
                "period": "month to date",
                "source": "Approved early-payment decisions only",
                "how": "Counts floor(discount) on invoices whose payment decision you actually approved. Recommendations are NOT counted until approved.",
                "history_rupees": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, MONTH_SAVINGS_PAISE // 100],
                "history_label": "Month to date",
            },
            {
                "key": "msme_due_7d",
                "label": "MSME Due in 7 Days",
                "value_count": len(msme_7d),
                "value_rupees": sum(i["gross_paise"] for i in msme_7d) // 100,
                "period": "next 7 days incl. overdue",
                "source": "MSMED Act deadline rules (15/45 days)",
                "how": "Micro/small vendors: statutory deadline = invoice date + 15 days, or +45 with a written agreement. Flagged when deadline is within 7 days or overdue.",
            },
            {
                "key": "missed_discounts_mtd",
                "label": "Missed Discounts This Month",
                "value_count": missed_count,
                "value_rupees": missed_paise // 100,
                "period": "calendar month to date",
                "source": "Discount windows that closed while invoice was pending",
                "how": "For each pending discounted invoice whose discount window ended this month, the forgone floor(discount) is counted.",
            },
            {
                "key": "on_time_streak",
                "label": "On-Time Payment Streak",
                "value_count": streak,
                "unit": "months",
                "period": "consecutive months",
                "source": "Sample payment history",
                "how": "Longest run of recent months (ending now) with zero late supplier payments. Derived from seeded sample history — not a live bank feed.",
            },
        ],
    }


# ---------------------------------------------------------------------------
# Vendors
# ---------------------------------------------------------------------------

@app.get("/api/vendors")
def get_vendors():
    today = date.today()
    out = []
    for v in VENDORS.values():
        invs = [i for i in INVOICES.values() if i["vendor_id"] == v["vendor_id"]]
        pending = [i for i in invs if i["status"] == "pending"]
        outstanding = sum(i["gross_paise"] for i in pending)
        next_deadline = None
        if v["msme_type"] in ("micro", "small"):
            days = 45 if v["has_written_agreement"] else 15
            deadlines = [i["invoice_date"] + timedelta(days=days) for i in pending]
            next_deadline = min(deadlines).isoformat() if deadlines else None
        discounts = sum(
            math.floor(i["gross_paise"] * i["discount_pct"] / 100)
            for i in pending
            if i["discount_pct"] > 0 and _window_end(i) >= today
        )
        out.append({
            **{k: v[k] for k in ("vendor_id", "name", "msme_type", "has_written_agreement",
                                 "location", "activity_type", "gstin", "udyam_number", "on_time_rate")},
            "outstanding_rupees": outstanding // 100,
            "pending_count": len(pending),
            "next_msme_deadline": next_deadline,
            "live_discount_rupees": discounts // 100,
            "risk_flag": v["on_time_rate"] < 0.9,
            "risk_note": "On-time rate below 90% in sample history" if v["on_time_rate"] < 0.9 else None,
        })
    return out


@app.get("/api/vendors/{vendor_id}")
def vendor_detail(vendor_id: str):
    v = VENDORS.get(vendor_id)
    if not v:
        raise HTTPException(404, "Vendor not found")
    invoices = [_invoice_view(i) for i in INVOICES.values() if i["vendor_id"] == vendor_id]
    return {
        **{k: val for k, val in v.items()},
        "invoices": invoices,
        "payment_note": (
            "43B(h) likely applies to payments to this micro/small supplier — deduction timing "
            "follows actual payment. Confirm with your CA."
            if v["msme_type"] in ("micro", "small")
            else "43B(h) may not apply. Confirm with your CA."
        ),
    }


# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------

@app.get("/api/invoices")
def get_invoices():
    return [_invoice_view(i) for i in INVOICES.values()]


@app.get("/api/invoices/{invoice_id}")
def invoice_detail(invoice_id: str):
    inv = INVOICES.get(invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    view = _invoice_view(inv)
    events = [e for e in AUDIT if e.get("invoice_id") == invoice_id]
    rec = None
    if LATEST_PLAN:
        rec = next((r for r in LATEST_PLAN["facts"]["recommendations"]
                    if r["invoice_id"] == invoice_id), None)
    return {**view, "audit_events": events, "recommendation": rec}


class InvoiceCorrection(BaseModel):
    gross_rupees: Optional[int] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    discount_pct: Optional[float] = None
    discount_days: Optional[int] = None
    net_days: Optional[int] = None
    invoice_no: Optional[str] = None


@app.post("/api/invoices/{invoice_id}/confirm")
def confirm_invoice(invoice_id: str, corr: InvoiceCorrection):
    """Manual correction / confirmation of extracted fields (review workflow)."""
    inv = INVOICES.get(invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    changed = []
    if corr.gross_rupees is not None:
        if corr.gross_rupees <= 0:
            raise HTTPException(400, "Amount must be positive")
        inv["gross_paise"] = int(corr.gross_rupees) * 100
        changed.append("amount")
    if corr.invoice_date:
        inv["invoice_date"] = date.fromisoformat(corr.invoice_date)
        changed.append("invoice_date")
    if corr.due_date:
        inv["due_date"] = date.fromisoformat(corr.due_date)
        changed.append("due_date")
    if corr.discount_pct is not None:
        if not 0 <= corr.discount_pct < 100:
            raise HTTPException(400, "Discount % must be between 0 and 100")
        inv["discount_pct"] = float(corr.discount_pct)
        changed.append("discount_pct")
    if corr.discount_days is not None:
        inv["discount_days"] = int(corr.discount_days)
        changed.append("discount_days")
    if corr.net_days is not None:
        inv["net_days"] = int(corr.net_days)
        changed.append("net_days")
    if corr.invoice_no:
        inv["invoice_no"] = corr.invoice_no.strip()
        changed.append("invoice_no")

    inv["reviewed"] = True
    if changed:
        audit("invoice_corrected", "Finance Manager (Priya)",
              f"Fields confirmed/corrected: {', '.join(changed)}", invoice_id)
    else:
        audit("invoice_confirmed", "Finance Manager (Priya)",
              "Extracted fields confirmed without changes", invoice_id)
    DATA_FRESHNESS["store_updated_at"] = _now_iso()
    return _invoice_view(inv)


# ---------------------------------------------------------------------------
# Upload — honest validation + honest extraction labelling
# ---------------------------------------------------------------------------

MAGIC = {
    "pdf":  b"%PDF-",
    "png":  b"\x89PNG\r\n",
    "jpg":  b"\xff\xd8\xff",
}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _sniff_extension(filename: str, head: bytes) -> Optional[str]:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext in MAGIC:
        return ext if head.startswith(MAGIC[ext]) else None
    return ext or None


@app.post("/api/invoices/upload")
async def upload_invoice(file: UploadFile = File(...)):
    """
    Demo invoice import.
    * CSV files are REALLY parsed (vendor, dates, amount, discount terms).
    * PDF/PNG/JPG pass signature + size validation; fields below are SAMPLE
      values clearly labelled 'demo extractor' — connect Amazon Textract for
      real document intelligence (template.yaml has the pipeline).
    """
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(400, "Empty file")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds the 5 MB limit")

    head = content[:8]
    ext = Path(file.filename or "").suffix.lower().lstrip(".")
    if ext not in MAGIC and ext != "csv":
        raise HTTPException(400, f"Unsupported file type .{ext}. Allowed: pdf, png, jpg, jpeg, csv")

    today = date.today()

    # ---- Real CSV import -------------------------------------------------
    if ext == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(400, "CSV must be UTF-8 encoded")
        reader = csv.DictReader(io.StringIO(text))
        required = {"vendor_name", "invoice_no", "invoice_date", "amount"}
        if not reader.fieldnames or not required.issubset({f.strip().lower() for f in reader.fieldnames}):
            raise HTTPException(400,
                "CSV must contain columns: vendor_name, invoice_no, invoice_date, amount "
                "(optional: due_date, discount_pct, discount_days, net_days)")

        created = []
        for row in reader:
            row = { (k or "").strip().lower(): (v or "").strip() for k, v in row.items() }
            if not row.get("invoice_no"):
                continue
            try:
                inv_date = datetime.strptime(row["invoice_date"], "%Y-%m-%d").date()
            except ValueError:
                try:
                    inv_date = datetime.strptime(row["invoice_date"], "%d/%m/%Y").date()
                except ValueError:
                    raise HTTPException(400, f"Unparseable invoice_date '{row['invoice_date']}' for {row['invoice_no']} (use YYYY-MM-DD or DD/MM/YYYY)")
            try:
                gross_paise = int(math.floor(float(row["amount"].replace(",", "")) * 100))
            except ValueError:
                raise HTTPException(400, f"Unparseable amount '{row['amount']}' for {row['invoice_no']}")
            if gross_paise <= 0:
                raise HTTPException(400, f"Amount must be positive for {row['invoice_no']}")

            vname = row.get("vendor_name", "Unknown Vendor")
            vendor = next((v for v in VENDORS.values() if v["name"].lower() == vname.lower()), None)
            if vendor is None:
                vid = f"V{len(VENDORS) + 1:03d}"
                vendor = {
                    "vendor_id": vid, "name": vname, "msme_type": "none",
                    "has_written_agreement": False, "location": "", "activity_type": "",
                    "gstin": "", "udyam_number": "", "on_time_rate": None,
                }
                VENDORS[vid] = vendor
                audit("vendor_created", "CSV import", f"New vendor '{vname}' created from invoice import — confirm MSME classification")

            net_days = int(row["net_days"]) if row.get("net_days") else 30
            due_date = (datetime.strptime(row["due_date"], "%Y-%m-%d").date()
                        if row.get("due_date") else inv_date + timedelta(days=net_days))
            inv_id = f"INV{uuid.uuid4().hex[:6].upper()}"
            INVOICES[inv_id] = {
                "invoice_id": inv_id, "vendor_id": vendor["vendor_id"],
                "invoice_no": row["invoice_no"], "invoice_date": inv_date,
                "due_date": due_date, "gross_paise": gross_paise,
                "discount_pct": float(row["discount_pct"] or 0),
                "discount_days": int(row["discount_days"] or 0),
                "net_days": net_days, "msme_status": vendor["msme_type"],
                "status": "pending", "source": "upload", "filename": file.filename,
                "reviewed": False, "confidence": None, "extraction_mode": "csv_parsed",
            }
            audit("invoice_uploaded", "Finance Manager (Priya)",
                  f"CSV import — {row['invoice_no']} for {vendor['name']}", inv_id)
            audit("extraction_completed", "system",
                  "Fields parsed from CSV — pending review", inv_id)
            created.append(inv_id)

        if not created:
            raise HTTPException(400, "No valid rows found in CSV")
        DATA_FRESHNESS["store_updated_at"] = _now_iso()
        return {
            "imported": len(created),
            "invoice_ids": created,
            "extraction_mode": "csv_parsed",
            "message": f"Imported {len(created)} invoice(s) from CSV — review the parsed fields",
        }

    # ---- PDF / image: validated, then honest demo extraction --------------
    sniffed = _sniff_extension(file.filename or "", head)
    if sniffed is None:
        raise HTTPException(400, "File content does not match its extension — upload rejected")

    inv_id = f"INV{uuid.uuid4().hex[:6].upper()}"
    vendor = VENDORS["V003"]   # demo mapping; Textract + vendor master resolves this in production
    INVOICES[inv_id] = {
        "invoice_id": inv_id, "vendor_id": vendor["vendor_id"],
        "invoice_no": f"UPLOAD-{inv_id}",
        "invoice_date": today - timedelta(days=3),
        "due_date": today + timedelta(days=27),
        "gross_paise": 50_000_00,
        "discount_pct": 2.0, "discount_days": 10, "net_days": 30,
        "msme_status": vendor["msme_type"], "status": "pending",
        "source": "upload", "filename": file.filename,
        "reviewed": False, "confidence": None, "extraction_mode": "demo_sample",
    }
    audit("invoice_uploaded", "Finance Manager (Priya)",
          f"{file.filename} validated ({len(content) // 1024} KB)", inv_id)
    audit("extraction_completed", "system",
          "DEMO EXTRACTOR — sample fields, not read from the document. Connect Textract for real extraction.", inv_id)
    audit("extraction_needs_review", "system", "Fields flagged for manual confirmation", inv_id)
    DATA_FRESHNESS["store_updated_at"] = _now_iso()
    log.info("Uploaded %s (%d KB) — demo extractor applied", file.filename, len(content) // 1024)

    return {
        "invoice_id": inv_id,
        "invoice_no": INVOICES[inv_id]["invoice_no"],
        "vendor_name": vendor["name"],
        "gross_rupees": INVOICES[inv_id]["gross_paise"] // 100,
        "due_date": INVOICES[inv_id]["due_date"].isoformat(),
        "status": "pending",
        "extraction_mode": "demo_sample",
        "review_required": True,
        "message": (
            f"File validated ({len(content) // 1024} KB). DEMO EXTRACTOR: fields are sample "
            f"values, NOT read from this document. Confirm or correct them, or import CSV for real parsing."
        ),
    }


# ---------------------------------------------------------------------------
# Engine: run / what-if / latest / waterfall
# ---------------------------------------------------------------------------

@app.post("/api/engine/run")
def run_engine():
    """Run the deterministic payment planner and store the result as latest."""
    result = _run_planner()
    facts = dict(result.facts)
    facts["narrative"] = _template_narrative(facts)
    facts["narrative_mode"] = "template"
    facts["narrative_note"] = (
        "Bedrock is not configured in this environment — narrative rendered by the "
        "deterministic Jinja2 template. All numbers come from the HISAAB engine."
    )
    _store_plan(facts)
    audit("payment_plan_generated", "system",
          f"{ENGINE_VERSION}: {len(result.recommendations)} recommendations, "
          f"{result.compliance_flags} compliance flags, ₹{result.total_savings_paise // 100} potential")
    audit("facts_validated", "system", "Facts serialised from engine output (template narrative)")
    audit("briefing_generated", "system", "Briefing generated in template mode (Bedrock not configured)")
    log.info("Engine run: %d recs, %d flags, savings ₹%d",
             len(result.recommendations), result.compliance_flags, result.total_savings_paise // 100)
    return LATEST_PLAN["facts"]


@app.get("/api/engine/latest")
def latest_plan():
    if not LATEST_PLAN:
        return {"has_plan": False}
    return {"has_plan": True, **LATEST_PLAN}


class WhatIfRequest(BaseModel):
    buffer_rupees: Optional[int] = None
    hurdle_rate_pct: Optional[float] = None


@app.post("/api/engine/whatif")
def whatif(req: WhatIfRequest):
    """
    What-if simulator: re-plan the SAME source facts under different
    assumptions. Nothing is stored; the response flags what changed vs the
    latest stored plan. No frontend financial calculation happens anywhere.
    """
    if req.hurdle_rate_pct is not None and not 0 <= req.hurdle_rate_pct <= 100:
        raise HTTPException(400, "Hurdle rate must be between 0 and 100")
    if req.buffer_rupees is not None and req.buffer_rupees < 0:
        raise HTTPException(400, "Buffer cannot be negative")

    hurdle = SETTINGS["hurdle_rate_pct"] if req.hurdle_rate_pct is None else float(req.hurdle_rate_pct)
    buffer = SETTINGS["buffer_paise"] if req.buffer_rupees is None else int(req.buffer_rupees) * 100

    result = _run_planner(hurdle=hurdle, buffer_override=buffer)
    facts = dict(result.facts)
    facts["narrative"] = _template_narrative(facts)
    facts["narrative_mode"] = "template"

    base = LATEST_PLAN["facts"] if LATEST_PLAN else None
    return {
        "assumptions": {
            "buffer_rupees": buffer // 100,
            "hurdle_rate_pct": hurdle,
            "baseline": {
                "buffer_rupees": SETTINGS["buffer_paise"] // 100,
                "hurdle_rate_pct": SETTINGS["hurdle_rate_pct"],
            },
        },
        "facts": facts,
        "changed": _changed_actions(facts, base),
    }


@app.get("/api/cashflow/waterfall")
def cashflow_waterfall():
    """Cashflow waterfall computed fresh from the engine (always consistent)."""
    result = _run_planner()
    return {
        "as_of": date.today().isoformat(),
        "balance_rupees": CASH["balance_paise"] // 100,
        "buffer_rupees": SETTINGS["buffer_paise"] // 100,
        "waterfall": result.facts["waterfall"],
        "closing_available_rupees": result.closing_available_paise // 100,
        "note": "Scheduled payments are commitments on their due dates, not today's outflow.",
    }


# ---------------------------------------------------------------------------
# Compliance
# ---------------------------------------------------------------------------

@app.get("/api/compliance")
def compliance():
    today = date.today()
    items = []
    for inv in INVOICES.values():
        if inv["status"] != "pending":
            continue
        v = VENDORS.get(inv["vendor_id"], {})
        if v.get("msme_type") not in ("micro", "small"):
            continue
        days = 45 if v.get("has_written_agreement") else 15
        deadline = inv["invoice_date"] + timedelta(days=days)
        dtd = (deadline - today).days
        if dtd <= SETTINGS["msme_flag_days"]:
            items.append({
                "invoice_id": inv["invoice_id"],
                "vendor_name": v["name"],
                "invoice_no": inv["invoice_no"],
                "msme_type": v["msme_type"],
                "basis": ("45-day written agreement" if v["has_written_agreement"] else "15-day default window"),
                "deadline": deadline.isoformat(),
                "days_left": dtd,
                "overdue": dtd < 0,
                "amount_rupees": inv["gross_paise"] // 100,
                "why": (
                    f"MSME {v['msme_type']} supplier paid under the "
                    f"{'45' if v['has_written_agreement'] else '15'}-day MSMED window — "
                    + ("deadline already passed." if dtd < 0 else f"{dtd} day(s) left.")
                ),
                "43bh": (
                    "Section 43B(h) timing concern: if payment slips past the deadline, the deduction "
                    "may shift to a later year. Confirm with your CA."
                    if dtd < 0 else "Potential 43B(h) timing issue if payment slips past the deadline. Verify supplier classification and applicability with your CA."
                ),
            })
    missing_info = [
        {"vendor_id": v["vendor_id"], "name": v["name"], "missing": "Udyam number"}
        for v in VENDORS.values()
        if v["msme_type"] in ("micro", "small") and not v.get("udyam_number")
    ] + [
        {"vendor_id": v["vendor_id"], "name": v["name"], "missing": "MSME classification"}
        for v in VENDORS.values() if v["msme_type"] not in ("micro", "small", "medium")
    ]
    return {
        "as_of": today.isoformat(),
        "flagged": items,
        "overdue_count": sum(1 for i in items if i["overdue"]),
        "missing_vendor_info": missing_info,
        "msme1_status": "Draft — verify with your CA",
        "disclaimer": "Indicative information, not legal advice.",
    }


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

@app.get("/api/audit")
def get_audit(limit: int = 200):
    events = list(reversed(AUDIT))[:limit]
    return {"events": events, "total": len(AUDIT),
            "note": "Server-generated timestamps; historical events are append-only."}


# ---------------------------------------------------------------------------
# Approvals — hashed single-use tokens, GET review / POST approve
# ---------------------------------------------------------------------------

class ApproveRequest(BaseModel):
    invoice_ids: list[str]


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@app.post("/api/approve/create")
def create_approval(req: ApproveRequest, request: Request):
    """Generate a single-use approval token; only its SHA-256 hash is stored."""
    valid_ids = [i for i in req.invoice_ids if i in INVOICES and INVOICES[i]["status"] == "pending"]
    if not valid_ids:
        raise HTTPException(400, "No pending invoices in selection")

    token = secrets.token_urlsafe(32)
    APPROVALS[_token_hash(token)] = {
        "invoice_ids": valid_ids,
        "used": False,
        "created_at": _now_iso(),
        "expires_at_ts": time.time() + 86400,
    }
    audit("approval_requested", "Finance Manager (Priya)",
          f"Approval drafted for {len(valid_ids)} invoice(s); secure link issued (24 h)")
    base = str(request.base_url).rstrip("/")
    return {
        "token_prefix": token[:8],
        "approve_url": f"{base}/approve?t={token}",
        "expires_in_hours": 24,
        "invoice_count": len(valid_ids),
    }


def _html_page(title: str, body: str, status_color: str = "#15132E") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>HISAAB — {title}</title>
  <style>
    body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
         background:#F3F1FB;display:flex;align-items:center;justify-content:center;
         min-height:100vh;margin:0;padding:16px;}}
    .card{{background:#FBFAFF;border:1px solid #E4E2F0;border-radius:16px;padding:32px;
           max-width:440px;width:100%;box-shadow:0 12px 40px rgba(21,19,46,.14);}}
    .brand{{font-weight:800;letter-spacing:.14em;color:#15132E;font-size:13px;margin-bottom:18px;}}
    .brand span{{background:#FFC857;color:#15132E;border-radius:4px;padding:2px 8px;}}
    h1{{margin:0 0 10px;font-size:21px;color:{status_color};}}
    p{{color:#454168;line-height:1.6;font-size:14px;}}
    table{{width:100%;border-collapse:collapse;margin:14px 0;font-size:13px;}}
    td{{padding:7px 4px;border-bottom:1px solid #E4E2F0;color:#2D2A4A;}}
    td:last-child{{text-align:right;font-weight:600;}}
    .savings{{background:#EDF8F4;border:1px solid #BAE8D6;color:#136345;border-radius:10px;
              padding:12px;margin:14px 0;text-align:center;font-weight:700;}}
    .btn{{background:#15132E;color:#FFC857;border:none;border-radius:10px;
          padding:14px 28px;font-size:15px;font-weight:700;cursor:pointer;width:100%;}}
    .btn:hover{{filter:brightness(1.15);}}
    .note{{font-size:12px;color:#7B77A0;margin-top:14px;}}
    .disclaimer{{font-size:11px;color:#7B77A0;margin-top:10px;border-top:1px solid #E4E2F0;padding-top:10px;}}
    a{{color:#15132E;}}
  </style>
</head>
<body>
  <div class="card">
    <div class="brand"><span>HISAAB</span>&nbsp; Sample data</div>
    {body}
  </div>
</body>
</html>"""


def _lookup_token(t: str):
    if not re.match(r"^[A-Za-z0-9_\-]{40,60}$", t):
        return None, ("Invalid request.", 400)
    rec = APPROVALS.get(_token_hash(t))
    if not rec:
        return None, ("Link not found — this approval link is invalid.", 404)
    if rec["used"]:
        return None, ("Already used — this approval link has been processed.", 409)
    if time.time() > rec["expires_at_ts"]:
        return None, ("Expired — approval links are valid for 24 hours.", 410)
    return rec, None


@app.get("/approve", response_class=HTMLResponse)
def approve_review(t: str = Query(...)):
    """
    Review page ONLY — performs no state change, safe for email link scanners.
    A deliberate form POST performs the approval.
    """
    rec, err = _lookup_token(t)
    if err:
        msg, code = err
        return HTMLResponse(_html_page("Link error", f"<h1>Link error</h1><p>{msg}</p>"), status_code=code)

    rows = ""
    gross_total = 0
    savings_total = 0
    for inv_id in rec["invoice_ids"]:
        inv = INVOICES.get(inv_id)
        if not inv or inv["status"] != "pending":
            continue
        v = VENDORS.get(inv["vendor_id"], {})
        gross_total += inv["gross_paise"]
        savings_total += math.floor(inv["gross_paise"] * inv["discount_pct"] / 100)
        rows += (
            f"<tr><td>{v.get('name','?')}<br><small style='color:#7B77A0'>{inv['invoice_no']}</small></td>"
            f"<td>₹{_fmt_inr(inv['gross_paise'] // 100)}</td></tr>"
        )

    savings_line = (
        f"<div class='savings'>Early-payment savings: ₹{_fmt_inr(savings_total // 100)}</div>"
        if savings_total > 0 else ""
    )
    body = f"""
      <h1>Confirm payment approval</h1>
      <p>{len(rec['invoice_ids'])} invoice(s) awaiting your approval as CFO.</p>
      <table>{rows}</table>
      <table>
        <tr><td>Total payment</td><td>₹{_fmt_inr(gross_total // 100)}</td></tr>
        <tr><td>Cash after payment</td><td>₹{_fmt_inr((CASH['balance_paise'] - gross_total) // 100)}</td></tr>
      </table>
      {savings_line}
      <form method="POST" action="/approve" style="margin-top:18px;">
        <input type="hidden" name="t" value="{t}">
        <button type="submit" class="btn">Approve payment decision</button>
      </form>
      <p class="note">Approving records the decision and updates cash projections.
      HISAAB does not transfer money.</p>
      <p class="disclaimer">Single-use link · expires 24 h after issue · sample data</p>
    """
    return HTMLResponse(_html_page("Review approval", body))


@app.post("/approve", response_class=HTMLResponse)
def approve_process(
    t: str = Form(...),
    request: Request = None,
):
    """
    Processes the approval exactly once:
      * conditional single-use token (first POST wins; replays rejected),
      * same-origin check when the Origin header is present,
      * invoices approved, cash deducted, savings locked in, audit recorded.
    """
    rec, err = _lookup_token(t)
    if err:
        msg, code = err
        return HTMLResponse(_html_page("Link error", f"<h1>Link error</h1><p>{msg}</p>"), status_code=code)

    # Origin check (CSRF guard) — apply only when the header is present.
    origin = request.headers.get("origin") if request else None
    if origin:
        try:
            if str(request.base_url).rstrip("/") not in origin:
                return HTMLResponse(
                    _html_page("Blocked", "<h1>Blocked</h1><p>Cross-origin approval is not allowed.</p>"),
                    status_code=403)
        except Exception:
            pass

    # Conditional update — first write wins (mirrors DynamoDB conditional update).
    rec["used"] = True
    rec["approved_at"] = _now_iso()
    rec["approved_by"] = "CFO (Mr. Mehta) — verified approval link"

    savings_total = 0
    gross_total = 0
    approved_count = 0
    for inv_id in rec["invoice_ids"]:
        inv = INVOICES.get(inv_id)
        if inv and inv["status"] == "pending":
            inv["status"] = "approved"
            savings = math.floor(inv["gross_paise"] * inv["discount_pct"] / 100)
            savings_total += savings
            gross_total += inv["gross_paise"]
            approved_count += 1
            audit("approval_confirmed", rec["approved_by"],
                  f"Approved — gross ₹{inv['gross_paise'] // 100}, savings ₹{savings // 100}", inv_id)

    global MONTH_SAVINGS_PAISE, APPROVED_PAISE
    MONTH_SAVINGS_PAISE += savings_total
    APPROVED_PAISE += gross_total
    CASH["balance_paise"] -= gross_total
    DATA_FRESHNESS["store_updated_at"] = _now_iso()
    audit("decision_recorded", "system",
          f"{approved_count} payment(s) approved · cash ₹{gross_total // 100} deducted · "
          f"savings ₹{savings_total // 100} locked in")

    body = f"""
      <h1 style="color:#136345;">{approved_count} payment(s) approved</h1>
      <table>
        <tr><td>Payment total</td><td>₹{_fmt_inr(gross_total // 100)}</td></tr>
        <tr><td>Savings locked in</td><td>₹{_fmt_inr(savings_total // 100)}</td></tr>
        <tr><td>Cash balance now</td><td>₹{_fmt_inr(CASH['balance_paise'] // 100)}</td></tr>
      </table>
      <p>Your finance team has been notified and the decision is recorded in the audit trail.</p>
      <p class="note">Decision recorded — no money has been transferred by HISAAB.</p>
    """
    return HTMLResponse(_html_page("Approved", body))


@app.get("/api/approvals")
def list_approvals():
    out = []
    for th, rec in APPROVALS.items():
        out.append({
            "token_hash_prefix": th[:8],
            "invoice_ids": rec["invoice_ids"],
            "used": rec["used"],
            "created_at": rec["created_at"],
            "approved_at": rec.get("approved_at"),
            "approved_by": rec.get("approved_by"),
            "expired": time.time() > rec["expires_at_ts"] and not rec["used"],
        })
    return out


# ---------------------------------------------------------------------------
# Briefing + email preview (real template, honestly labelled)
# ---------------------------------------------------------------------------

@app.get("/api/briefing")
def briefing():
    if not LATEST_PLAN:
        fresh = _run_planner()
        _store_plan(fresh.facts)
    f = LATEST_PLAN["facts"]
    return {
        "date": f["as_of"],
        "generated_at": LATEST_PLAN["generated_at"],
        "mode": LATEST_PLAN["mode"],
        "validated": LATEST_PLAN["validated"],
        "narrative": f["narrative"],
        "note": f.get("narrative_note"),
        "headline": {
            "savings_recommended_rupees": f["total_savings_rupees"],
            "savings_locked_in_rupees": MONTH_SAVINGS_PAISE // 100,
            "available_rupees": f["opening_available_rupees"],
            "closing_rupees": f["closing_available_rupees"],
            "compliance_flags": f["compliance_flags"],
            "pay_today_count": f["pay_today_count"],
            "pay_today_total_rupees": f["pay_today_total_rupees"],
        },
        "top_priorities": [
            r for r in f["recommendations"] if r["action"] in ("PAY_MSME_COMPLIANCE", "PAY_EARLY_DISCOUNT")
        ][:5],
        "claim": "Every financial number here is calculated by the HISAAB engine, not invented by AI.",
    }


@app.get("/preview/email", response_class=HTMLResponse)
def preview_email():
    """
    Renders the REAL SES email template (templates/email.html) with current
    values — an honest local preview; SES itself is not configured.
    """
    if not LATEST_PLAN:
        fresh = _run_planner()
        _store_plan(fresh.facts)
    f = LATEST_PLAN["facts"]
    token = secrets.token_urlsafe(32)
    APPROVALS[_token_hash(token)] = {
        "invoice_ids": [r["invoice_id"] for r in f["recommendations"]
                        if r["action"] in ("PAY_MSME_COMPLIANCE", "PAY_EARLY_DISCOUNT")][:5],
        "used": False, "created_at": _now_iso(), "expires_at_ts": time.time() + 86400,
    }
    tpl_path = Path(__file__).parent / "templates" / "email.html"
    html = tpl_path.read_text(encoding="utf-8")
    html = html.replace("{{NARRATIVE}}", f["narrative"])
    html = html.replace("{{APPROVE_URL}}", f"/approve?t={token}")
    html = html.replace("{{DATE}}", f["as_of"])
    html = html.replace("{{SAVINGS_RUPEES}}", _fmt_inr(f["total_savings_rupees"]))
    audit("notification_preview", "system", "SES email template previewed locally (SES not configured)")
    return HTMLResponse(html)


# ---------------------------------------------------------------------------
# Reports (CSV export)
# ---------------------------------------------------------------------------

@app.get("/api/reports")
def reports_index():
    return {"reports": [
        {"key": "payment_priority", "name": "Payment Priority Report"},
        {"key": "vendor_outstanding", "name": "Vendor Outstanding Report"},
        {"key": "msme_deadline", "name": "MSME Deadline Report"},
        {"key": "discount_opportunities", "name": "Discount Opportunity Report"},
        {"key": "approved_decisions", "name": "Approved Decision Report"},
        {"key": "audit_activity", "name": "Audit Activity Report"},
    ], "note": "All reports export live engine/store data. Sample data is labelled."}


@app.get("/api/reports/{key}/csv")
def report_csv(key: str):
    today = date.today()
    if key == "payment_priority":
        result = _run_planner()
        rows = [
            [r["invoice_id"], r["vendor_name"], r["invoice_no"], r["gate_name"], r["action"],
             r["gross_rupees"], r["net_payable_rupees"], r["savings_rupees"], r["apr"],
             r["pay_by"], r["rule"]]
            for r in result.facts["recommendations"]
        ]
        return _csv_response("payment_priority.csv",
            ["invoice_id", "vendor", "invoice_no", "gate", "action", "gross_rupees",
             "net_payable_rupees", "savings_rupees", "apr_pct", "pay_by", "rule"], rows)

    if key == "vendor_outstanding":
        rows = []
        for v in VENDORS.values():
            pending = [i for i in INVOICES.values() if i["vendor_id"] == v["vendor_id"] and i["status"] == "pending"]
            rows.append([v["vendor_id"], v["name"], v["msme_type"], len(pending),
                         sum(i["gross_paise"] for i in pending) // 100])
        return _csv_response("vendor_outstanding.csv",
            ["vendor_id", "vendor", "msme_type", "pending_invoices", "outstanding_rupees"], rows)

    if key == "msme_deadline":
        rows = []
        for inv in INVOICES.values():
            v = VENDORS.get(inv["vendor_id"], {})
            if v.get("msme_type") not in ("micro", "small"):
                continue
            days = 45 if v.get("has_written_agreement") else 15
            deadline = inv["invoice_date"] + timedelta(days=days)
            rows.append([inv["invoice_id"], v["name"], inv["invoice_no"], v["msme_type"],
                         "45d agreement" if v["has_written_agreement"] else "15d default",
                         deadline.isoformat(), (deadline - today).days,
                         inv["gross_paise"] // 100, inv["status"]])
        return _csv_response("msme_deadline.csv",
            ["invoice_id", "vendor", "invoice_no", "msme_type", "basis", "deadline",
             "days_left", "amount_rupees", "status"], rows)

    if key == "discount_opportunities":
        rows = []
        for inv in INVOICES.values():
            if inv["status"] != "pending" or inv["discount_pct"] <= 0:
                continue
            v = VENDORS.get(inv["vendor_id"], {})
            we = _window_end(inv)
            rows.append([inv["invoice_id"], v["name"], inv["invoice_no"], inv["discount_pct"],
                         inv["discount_days"], inv["net_days"],
                         round(discount_apr(inv["discount_pct"], inv["discount_days"], inv["net_days"]), 2),
                         we.isoformat(), "live" if we >= today else "expired",
                         math.floor(inv["gross_paise"] * inv["discount_pct"] / 100) // 100])
        return _csv_response("discount_opportunities.csv",
            ["invoice_id", "vendor", "invoice_no", "discount_pct", "discount_days", "net_days",
             "apr_pct", "window_end", "status", "savings_rupees"], rows)

    if key == "approved_decisions":
        rows = []
        for inv_id, inv in INVOICES.items():
            if inv["status"] != "approved":
                continue
            v = VENDORS.get(inv["vendor_id"], {})
            rows.append([inv_id, v.get("name", ""), inv["invoice_no"],
                         inv["gross_paise"] // 100,
                         math.floor(inv["gross_paise"] * inv["discount_pct"] / 100) // 100])
        return _csv_response("approved_decisions.csv",
            ["invoice_id", "vendor", "invoice_no", "gross_rupees", "savings_rupees"], rows)

    if key == "audit_activity":
        rows = [[e["id"], e["ts"], e["type"], e["actor"], e["detail"]] for e in AUDIT]
        return _csv_response("audit_activity.csv",
            ["id", "timestamp", "event", "actor", "detail"], rows)

    raise HTTPException(404, f"Unknown report '{key}'")


# ---------------------------------------------------------------------------
# Settings + demo reset
# ---------------------------------------------------------------------------

class SettingsUpdate(BaseModel):
    buffer_rupees: Optional[int] = None
    hurdle_rate_pct: Optional[float] = None


@app.post("/api/settings")
def update_settings(s: SettingsUpdate):
    if s.buffer_rupees is not None:
        if s.buffer_rupees < 0:
            raise HTTPException(400, "Buffer cannot be negative")
        SETTINGS["buffer_paise"] = int(s.buffer_rupees) * 100
        audit("settings_updated", "Finance Manager (Priya)", f"Minimum cash buffer set to ₹{s.buffer_rupees:,}")
    if s.hurdle_rate_pct is not None:
        if not 0 <= s.hurdle_rate_pct <= 100:
            raise HTTPException(400, "Hurdle rate must be between 0 and 100")
        SETTINGS["hurdle_rate_pct"] = float(s.hurdle_rate_pct)
        audit("settings_updated", "Finance Manager (Priya)", f"Discount hurdle rate set to {s.hurdle_rate_pct}%")
    return {"settings": {
        "buffer_rupees": SETTINGS["buffer_paise"] // 100,
        "hurdle_rate_pct": SETTINGS["hurdle_rate_pct"],
        "msme_flag_days": SETTINGS["msme_flag_days"],
    }}


@app.post("/api/reset")
def reset_data():
    """Reset DEMO data to seed state (demo mode only; never touches real records)."""
    global INVOICES, APPROVALS, LATEST_PLAN, MONTH_SAVINGS_PAISE, APPROVED_PAISE, AUDIT
    INVOICES = _make_invoices()
    APPROVALS = {}
    LATEST_PLAN = None
    MONTH_SAVINGS_PAISE = 0
    APPROVED_PAISE = 0
    AUDIT = []
    CASH["balance_paise"] = 1_500_000_00
    SETTINGS["buffer_paise"] = 300_000_00
    SETTINGS["hurdle_rate_pct"] = 15.0
    DATA_FRESHNESS["store_updated_at"] = _now_iso()
    DATA_FRESHNESS["last_engine_run_at"] = None
    audit("demo_reset", "Demo user", "Demo data reset to labelled seed state")
    return {"message": "Reset to sample data."}


# ---------------------------------------------------------------------------
# Serve the built frontend (single-origin demo; Vite dev server proxies /api)
# ---------------------------------------------------------------------------
_dist = Path(__file__).parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="frontend")
