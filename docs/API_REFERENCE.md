# HISAAB — API Reference (local demo API)

Base: `http://localhost:8000` · All money figures in integer rupees in responses (paise fields marked where present). Sample data everywhere unless stated.

## Meta & health

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness + engine version |
| GET | `/api` | API info + honesty note |
| GET | `/api/meta` | Company, FY label, today, AI mode (`template`), engine version, data freshness, current settings |
| GET | `/api/health` | Real component states: `api/database/engine/extraction/bedrock/template_fallback/email/scheduler` → operational / degraded / not_configured |
| GET | `/api/stats` | Invoice counts, month savings (approved), approved totals, cash |

## Invoices

| Method | Path | Description |
|---|---|---|
| GET | `/api/invoices` | All invoices enriched: MSME deadline, days-to-due, compliance flag, APR, discount window, live savings, review state, extraction mode |
| GET | `/api/invoices/{id}` | Detail + audit events for the invoice + current-plan recommendation |
| POST | `/api/invoices/{id}/confirm` | Confirm/correct extracted fields (gross_rupees, dates, discount terms, invoice_no). Marks reviewed. |
| POST | `/api/invoices/upload` | multipart `file`. CSV → real parser. PDF/PNG/JPG → signature+size validated → **demo extractor, labelled, needs review**. Errors: 400 (type/content/date/amount), 413 (>5 MB) |

## Vendors

| Method | Path | Description |
|---|---|---|
| GET | `/api/vendors` | Outstanding, pending count, next MSME deadline, live discounts, risk note (sample history) |
| GET | `/api/vendors/{id}` | Profile + invoices + 43B(h) caution text |

## Engine

| Method | Path | Description |
|---|---|---|
| POST | `/api/engine/run` | Runs the deterministic planner, stores latest plan, writes audit events, returns facts + template narrative (`narrative_mode=template`) |
| GET | `/api/engine/latest` | Latest stored plan (`has_plan`, facts, mode, validated, generated_at) |
| POST | `/api/engine/whatif` | Body: `{buffer_rupees?, hurdle_rate_pct?}` → re-plans same facts, returns assumptions + facts + `changed[]` (from→to). Nothing stored. |
| GET | `/api/cashflow/waterfall` | 5-step waterfall computed fresh |

## KPIs, compliance, audit

| Method | Path | Description |
|---|---|---|
| GET | `/api/kpis` | Five KPIs with value, period, source, `how`, optional history arrays |
| GET | `/api/compliance` | Flagged MSME deadlines (+why, +43B(h) note), overdue count, missing vendor info, MSME-1 status (Draft), disclaimer |
| GET | `/api/audit?limit=N` | Append-only events, newest first, server timestamps |

## Approvals (secure)

| Method | Path | Description |
|---|---|---|
| POST | `/api/approve/create` | Body `{invoice_ids:[...]}` (must be pending) → `{approve_url, token_prefix, expires_in_hours}`. Stores SHA-256 hash only. |
| GET | `/approve?t=<token>` | **Review page only** — no state change (scanner-safe). Renders invoice table, totals, cash-after, savings. |
| POST | `/approve` | Form `t=<token>` → conditional single-use approval. Origin-checked. Cash deducted once; savings locked; audit events. Replay → 409; expired → 410; unknown → 404. |
| GET | `/api/approvals` | Ledger with used/expired state and approver |

## Briefing, email, reports, settings

| Method | Path | Description |
|---|---|---|
| GET | `/api/briefing` | Date, narrative, mode, validated, headline figures, top priorities, engine claim |
| GET | `/preview/email` | Renders the REAL SES template with live values + fresh approval link (local preview; SES not configured) |
| GET | `/api/reports` | Report index |
| GET | `/api/reports/{key}/csv` | `payment_priority · vendor_outstanding · msme_deadline · discount_opportunities · approved_decisions · audit_activity` → text/csv download |
| POST | `/api/settings` | `{buffer_rupees?, hurdle_rate_pct?}` — validated, audited |
| POST | `/api/reset` | Demo reset to labelled seed state (never touches real records in a real deployment) |

## Status codes

`400` validation (bad type/date/amount/token format) · `403` cross-origin POST ·
`404` unknown resource/token · `409` token already used · `410` expired token ·
`413` upload too large.
