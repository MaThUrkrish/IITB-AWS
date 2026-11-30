"""
HISAAB — Backend API test suite (FastAPI TestClient, in-memory store).

Run with:  pytest tests/test_server_api.py -v
These tests exercise the REAL API flows: upload validation, engine runs,
what-if, secure approvals (GET never approves), cash impact, audit events,
CSV reports and demo reset. No AWS services are used or mocked as real.
"""

import io
import time
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

import server as srv


@pytest.fixture()
def client():
    """Fresh app state per test (reset store to seed)."""
    srv.reset_data()
    return TestClient(srv.app)


# ---------------------------------------------------------------------------
# Health & meta
# ---------------------------------------------------------------------------

def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["engine"].startswith("hisaab-engine-")


def test_meta_is_honest_about_ai_mode(client):
    r = client.get("/api/meta")
    assert r.status_code == 200
    assert r.json()["ai_mode"] == "template"
    assert r.json()["is_sample_data"] is True


def test_system_health_reports_unconfigured_components(client):
    r = client.get("/api/health")
    comps = r.json()["components"]
    assert comps["bedrock"]["state"] == "not_configured"
    assert comps["email"]["state"] == "not_configured"
    assert comps["engine"]["state"] == "operational"


# ---------------------------------------------------------------------------
# Invoices & vendors
# ---------------------------------------------------------------------------

def test_invoices_have_msme_deadlines(client):
    invs = client.get("/api/invoices").json()
    assert len(invs) >= 10
    by_id = {i["invoice_id"]: i for i in invs}
    # INV001: V002 micro, no agreement → invoice_date + 15
    i1 = by_id["INV001"]
    assert i1["msme_deadline"] is not None
    assert i1["compliance_flag"] is True


def test_vendor_detail_includes_43bh_caution(client):
    micro = next(v for v in client.get("/api/vendors").json() if v["msme_type"] == "micro")
    d = client.get(f"/api/vendors/{micro['vendor_id']}").json()
    assert "43B(h)" in d["payment_note"]
    assert "CA" in d["payment_note"]


def test_upload_rejects_bad_extension(client):
    r = client.post("/api/invoices/upload",
                    files={"file": ("malware.exe", b"MZ...", "application/octet-stream")})
    assert r.status_code == 400


def test_upload_rejects_signature_mismatch(client):
    # .pdf extension but exe magic bytes
    r = client.post("/api/invoices/upload",
                    files={"file": ("invoice.pdf", b"MZ fake executable", "application/pdf")})
    assert r.status_code == 400
    assert "does not match" in r.json()["detail"]


def test_upload_rejects_oversize(client):
    big = b"%PDF-1.7\n" + b"x" * (5 * 1024 * 1024 + 1)
    r = client.post("/api/invoices/upload", files={"file": ("big.pdf", big, "application/pdf")})
    assert r.status_code == 413


def test_upload_pdf_is_labelled_demo_sample_and_needs_review(client):
    r = client.post("/api/invoices/upload",
                    files={"file": ("invoice.pdf", b"%PDF-1.7\n demo", "application/pdf")})
    assert r.status_code == 200
    body = r.json()
    assert body["extraction_mode"] == "demo_sample"
    assert body["review_required"] is True
    assert "DEMO EXTRACTOR" in body["message"]
    inv = client.get(f"/api/invoices/{body['invoice_id']}").json()
    assert inv["reviewed"] is False


def test_upload_png_valid(client):
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    r = client.post("/api/invoices/upload", files={"file": ("scan.png", png, "image/png")})
    assert r.status_code == 200
    assert r.json()["extraction_mode"] == "demo_sample"


def test_csv_import_really_parses_fields(client):
    csv_text = (
        "vendor_name,invoice_no,invoice_date,amount,due_date,discount_pct,discount_days,net_days\n"
        "Mehta Steels & Alloys,CSV-101,2026-11-10,45000,2026-12-15,2,10,30\n"
    )
    r = client.post("/api/invoices/upload",
                    files={"file": ("batch.csv", csv_text.encode(), "text/csv")})
    assert r.status_code == 200
    inv_id = r.json()["invoice_ids"][0]
    inv = client.get(f"/api/invoices/{inv_id}").json()
    assert inv["gross_rupees"] == 45000
    assert inv["discount_pct"] == 2.0
    assert inv["invoice_no"] == "CSV-101"
    assert inv["extraction_mode"] == "csv_parsed"


def test_csv_import_bad_date_rejected(client):
    csv_text = "vendor_name,invoice_no,invoice_date,amount\nX,C-1,31/31/2026,100\n"
    r = client.post("/api/invoices/upload", files={"file": ("bad.csv", csv_text.encode(), "text/csv")})
    assert r.status_code == 400


def test_confirm_correction_updates_amount(client):
    r = client.post("/api/invoices/upload",
                    files={"file": ("inv.pdf", b"%PDF-1.7 x", "application/pdf")})
    inv_id = r.json()["invoice_id"]
    c = client.post(f"/api/invoices/{inv_id}/confirm", json={"gross_rupees": 61000})
    assert c.status_code == 200
    assert c.json()["gross_rupees"] == 61000
    assert c.json()["reviewed"] is True


# ---------------------------------------------------------------------------
# Engine: plan, latest, what-if, waterfall, KPIs
# ---------------------------------------------------------------------------

def test_engine_run_returns_facts_and_template_mode(client):
    r = client.post("/api/engine/run")
    assert r.status_code == 200
    f = r.json()
    assert f["narrative_mode"] == "template"
    assert "HISAAB engine" in f["narrative_note"] or "template" in f["narrative_note"]
    assert f["buffer_rupees"] == 300000
    assert f["closing_available_rupees"] < f["opening_available_rupees"]
    assert any(rec["rule"] for rec in f["recommendations"])


def test_engine_latest_persists(client):
    client.post("/api/engine/run")
    lat = client.get("/api/engine/latest").json()
    assert lat["has_plan"] is True
    assert lat["mode"] == "template"
    assert lat["validated"] is True


def test_whatif_reports_changed_recommendations(client):
    client.post("/api/engine/run")
    r = client.post("/api/engine/whatif", json={"hurdle_rate_pct": 99.0})
    assert r.status_code == 200
    body = r.json()
    assert body["assumptions"]["hurdle_rate_pct"] == 99.0
    # Every previously recommended discount should now fall to scheduled
    changed = body["changed"]
    assert changed, "raising hurdle to 99% must change at least one recommendation"
    assert all(c["to_action"] == "PAY_SCHEDULED" for c in changed)


def test_whatif_validates_inputs(client):
    r = client.post("/api/engine/whatif", json={"hurdle_rate_pct": 150})
    assert r.status_code == 400
    r = client.post("/api/engine/whatif", json={"buffer_rupees": -5})
    assert r.status_code == 400


def test_waterfall_step_order_and_totals(client):
    w = client.get("/api/cashflow/waterfall").json()
    steps = [s["step"] for s in w["waterfall"]]
    assert steps == ["opening_available", "msme_priority", "discount_payments",
                     "scheduled_commitments", "buffer_reference"]
    opening = w["waterfall"][0]["resulting_rupees"]
    gate1 = w["waterfall"][1]["delta_rupees"]
    gate2 = w["waterfall"][2]["delta_rupees"]
    assert gate1 <= 0 and gate2 <= 0
    assert w["closing_available_rupees"] == opening + gate1 + gate2


def test_kpis_shape_and_msme_count(client):
    k = client.get("/api/kpis").json()
    keys = [x["key"] for x in k["kpis"]]
    assert keys == ["cash_ready", "savings_locked_in", "msme_due_7d",
                    "missed_discounts_mtd", "on_time_streak"]
    msme = next(x for x in k["kpis"] if x["key"] == "msme_due_7d")
    assert msme["value_count"] >= 1
    streak = next(x for x in k["kpis"] if x["key"] == "on_time_streak")
    assert streak["value_count"] == 3   # one late event 3 months back in sample history


# ---------------------------------------------------------------------------
# Compliance & audit
# ---------------------------------------------------------------------------

def test_compliance_flags_and_disclaimer(client):
    c = client.get("/api/compliance").json()
    assert c["disclaimer"] == "Indicative information, not legal advice."
    assert c["msme1_status"].startswith("Draft")
    assert len(c["flagged"]) >= 1
    assert any("43B(h)" in i["43bh"] or "43B" in i["43bh"] for i in c["flagged"])


def test_audit_events_generated_by_actions(client):
    client.post("/api/invoices/upload", files={"file": ("a.pdf", b"%PDF-1.7", "application/pdf")})
    client.post("/api/engine/run")
    events = client.get("/api/audit").json()["events"]
    types = {e["type"] for e in events}
    assert "invoice_uploaded" in types
    assert "extraction_completed" in types
    assert "payment_plan_generated" in types


# ---------------------------------------------------------------------------
# Approvals — the security-critical flow
# ---------------------------------------------------------------------------

def test_get_approve_does_not_change_state(client):
    """The original critical defect: GET must never approve."""
    ids = ["INV003"]
    tok = client.post("/api/approve/create", json={"invoice_ids": ids}).json()["approve_url"]
    token = tok.split("t=")[1]
    before_cash = client.get("/api/cash").json()["balance_rupees"]
    for _ in range(3):   # simulate email scanners hitting the link repeatedly
        r = client.get(f"/approve?t={token}")
        assert r.status_code == 200
    assert client.get("/api/cash").json()["balance_rupees"] == before_cash
    assert srv.INVOICES["INV003"]["status"] == "pending"
    rec = srv.APPROVALS[srv._token_hash(token)]
    assert rec["used"] is False


def test_full_approval_flow_updates_cash_and_savings(client):
    inv = client.get("/api/invoices/INV003").json()
    gross_before = client.get("/api/cash").json()["balance_rupees"]
    expected_savings = inv["gross_rupees"] * 2 // 100   # 2% floor

    tok = client.post("/api/approve/create", json={"invoice_ids": ["INV003"]}).json()["approve_url"]
    token = tok.split("t=")[1]
    r = client.post("/approve", data={"t": token}, follow_redirects=False)
    assert r.status_code in (200, 303)

    assert srv.INVOICES["INV003"]["status"] == "approved"
    cash = client.get("/api/cash").json()
    assert cash["balance_rupees"] == gross_before - inv["gross_rupees"]
    stats = client.get("/api/stats").json()
    assert stats["month_savings_rupees"] == expected_savings
    events = client.get("/api/audit").json()["events"]
    types = {e["type"] for e in events}
    assert "approval_confirmed" in types
    assert "decision_recorded" in types


def test_token_single_use_replay_rejected(client):
    tok = client.post("/api/approve/create", json={"invoice_ids": ["INV005"]}).json()["approve_url"]
    token = tok.split("t=")[1]
    r1 = client.post("/approve", data={"t": token})
    assert r1.status_code == 200
    balance_after_first = client.get("/api/cash").json()["balance_rupees"]

    r2 = client.post("/approve", data={"t": token})
    assert "Already used" in r2.text
    assert client.get("/api/cash").json()["balance_rupees"] == balance_after_first


def test_invalid_and_garbage_tokens_rejected(client):
    r = client.get("/approve?t=short")
    assert r.status_code == 400
    r = client.post("/approve", data={"t": "a" * 45})
    assert r.status_code == 404


def test_expired_token_rejected(client):
    tok = client.post("/api/approve/create", json={"invoice_ids": ["INV009"]}).json()["approve_url"]
    token = tok.split("t=")[1]
    srv.APPROVALS[srv._token_hash(token)]["expires_at_ts"] = time.time() - 10
    r = client.get(f"/approve?t={token}")
    assert r.status_code == 410
    r = client.post("/approve", data={"t": token})
    assert r.status_code == 410


def test_tokens_stored_hashed_only(client):
    """The raw token must never appear in the approval store keys."""
    tok = client.post("/api/approve/create", json={"invoice_ids": ["INV007"]}).json()["approve_url"]
    token = tok.split("t=")[1]
    assert srv._token_hash(token) in srv.APPROVALS
    assert token not in srv.APPROVALS
    assert token != srv._token_hash(token)


def test_empty_approval_rejected(client):
    r = client.post("/api/approve/create", json={"invoice_ids": []})
    assert r.status_code == 400


def test_cross_origin_post_blocked_when_header_present(client):
    tok = client.post("/api/approve/create", json={"invoice_ids": ["INV009"]}).json()["approve_url"]
    token = tok.split("t=")[1]
    r = client.post("/approve", data={"t": token},
                    headers={"Origin": "https://evil.example.com"})
    assert r.status_code == 403
    assert srv.INVOICES["INV009"]["status"] == "pending"


# ---------------------------------------------------------------------------
# Reports & CSV
# ---------------------------------------------------------------------------

def test_payment_priority_csv(client):
    client.post("/api/engine/run")
    r = client.get("/api/reports/payment_priority/csv")
    assert r.status_code == 200
    assert "invoice_id,vendor" in r.text
    assert "PAY_" in r.text


def test_all_reports_available(client):
    for key in ("vendor_outstanding", "msme_deadline", "discount_opportunities",
                "approved_decisions", "audit_activity"):
        assert client.get(f"/api/reports/{key}/csv").status_code == 200
    assert client.get("/api/reports/unknown/csv").status_code == 404


def test_email_preview_renders_real_template(client):
    client.post("/api/engine/run")
    r = client.get("/preview/email")
    assert r.status_code == 200
    assert "{{NARRATIVE}}" not in r.text      # placeholders replaced
    assert "/approve?t=" in r.text


# ---------------------------------------------------------------------------
# Settings & demo reset
# ---------------------------------------------------------------------------

def test_settings_update_roundtrip(client):
    r = client.post("/api/settings", json={"buffer_rupees": 250000, "hurdle_rate_pct": 18.0})
    assert r.status_code == 200
    assert r.json()["settings"]["buffer_rupees"] == 250000
    assert r.json()["settings"]["hurdle_rate_pct"] == 18.0
    meta = client.get("/api/meta").json()
    assert meta["settings"]["hurdle_rate_pct"] == 18.0


def test_settings_validation(client):
    assert client.post("/api/settings", json={"buffer_rupees": -1}).status_code == 400
    assert client.post("/api/settings", json={"hurdle_rate_pct": 200}).status_code == 400


def test_reset_restores_seed_state(client):
    client.post("/api/engine/run")
    client.post("/api/approve/create", json={"invoice_ids": ["INV003"]})
    client.post("/api/settings", json={"buffer_rupees": 100000})
    r = client.post("/api/reset")
    assert r.status_code == 200
    stats = client.get("/api/stats").json()
    assert stats["approved_invoices"] == 0
    assert stats["month_savings_rupees"] == 0
    assert client.get("/api/cash").json()["balance_rupees"] == 1500000
    assert client.get("/api/engine/latest").json()["has_plan"] is False
