# HISAAB — Testing & Quality Report

**Build date:** 30 Nov 2026 (Asia/Kolkata) · **Engine:** hisaab-engine-2.0.0 · **App:** HISAAB v2.0.0

## 1. Actual results from this build

| Check | Command | Result |
|---|---|---|
| Engine unit tests | `pytest tests/test_planner.py` | **18 / 18 passed** |
| Numeric validator tests | `pytest tests/test_narrate_validator.py` | **19 / 19 passed** |
| Backend API + security tests | `pytest tests/test_server_api.py` | **35 / 35 passed** |
| **Total** | `pytest tests/ -q` | **72 / 72 passed** |
| Frontend production build | `npm run build` (Vite 8) | success — 339.6 kB JS / 24.8 kB CSS |
| Frontend lint | `npx eslint src/` | **0 errors, 0 warnings** |
| Backend boot | `uvicorn server:app` | starts; `/health` ok |
| Browser verification (desktop 1440×900) | agent-browser session | landing, overview, payment desk, compliance, cashflow, invoices, audit, approvals, reports, settings, help rendered; zero console errors on cold load |
| Browser verification (mobile 390×844) | agent-browser session | responsive card tables, wrapped command bar, hamburger nav |
| End-to-end approval (browser) | GET ×3 + POST + replay POST | GET: cash unchanged (scanner-safe) · POST: ₹15,00,000 → ₹13,93,000 once · replay: HTTP 409, cash unchanged |
| End-to-end CSV import (browser) | file input → upload → toast | "Imported 1 invoice(s) from CSV", fields parsed (₹88,000 / due 2026-12-20 / needs review / csv_parsed) |
| Engine run (browser) | Run Payment Engine | 9 actions recommended; Paisa Meter ₹12,575; departure board 15 rows; toast success |
| What-if (API) | POST /api/engine/whatif hurdle 99% | recommendations change flagged from→to |
| Bad upload rejection (API) | .exe / fake .pdf / oversize | 400 / 400 / 413 |

Not runnable in this environment (recorded honestly): `sam validate` (SAM CLI
absent), Lighthouse (no Chrome plugin path), live AWS calls (no credentials),
browser unit-test runner (no JS test framework configured in the repo — the API
flows above cover the contract the frontend consumes).

## 2. Test suite map

### Engine (`tests/test_planner.py`, 18)
APR classic/boundaries · MSME deadlines (15/45/non-MSME) · queue-jumping ·
buffer protection · no-cash-no-discount · floor behaviour · overdue flags ·
facts type hygiene · buffer+closing cash in facts · waterfall order+totals ·
savings-state separation · rule/reason/inputs presence · what-if hurdle &
buffer overrides recorded · engine version stamping.

### Numeric validator (`tests/test_narrate_validator.py`, 19)
Trailing full stops · decimals require digit after dot · Indian grouping ·
equivalent representations via Decimal · date-part allow-list · negative by
magnitude · structural/version numerals not a bypass · identifier redaction ·
percentage/currency forms · unknown numbers rejected · computed sums rejected ·
empty narrative · template renders from facts · template tolerates missing keys ·
retry-once policy · fallback after two failures.

### Backend API + security (`tests/test_server_api.py`, 35)
Health/meta honesty (`ai_mode=template`, bedrock `not_configured`) · invoice
enrichment · vendor 43B(h) caution · upload rejection matrix (extension,
signature, size) · demo-sample labelling + review flags · CSV real parsing +
bad-CSV rejection · correction confirm · engine run facts & template mode ·
latest persistence · what-if changes & validation · waterfall totals · KPI
shape (5 exact keys) & streak math · compliance disclaimer + 43B(h) presence ·
audit event generation · **GET-approve defect regression** · full approval flow
(cash + savings + audit) · single-use replay · invalid/expired/garbage tokens ·
hash-only storage · empty selection · cross-origin POST blocked · CSV reports ·
email preview placeholder replacement · settings round-trip + validation ·
reset restores seed.

## 3. Quality gates for future changes

1. `pytest tests/ -q` — 72 passing is the floor; financial behaviour changes need a test in the same PR.
2. `npm run build && npx eslint src/` — zero errors.
3. Manual browser pass: Overview → Payment Desk → approval link → review page → approve once → replay rejected → reset demo.
4. Any new UI number must come from `facts`/API — grep for hardcoded `₹` literals in components before merging.
