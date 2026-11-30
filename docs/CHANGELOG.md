# HISAAB — Changelog

All changes are recorded as git commits on `main`; the baseline commit is the
unmodified repository as extracted from the uploaded archive.

## [2.0.0] — 2026-11-30 — "From prototype to HISAAB"

### Identity
- Rebranded the three-way split (PaySmart CFO / Payvera) to **HISAAB** — backend, frontend, email, approval pages.
- Product tagline and landing positioning: *"Know what to pay. Know when to pay. Know what you save."*

### Financial engine (engine/planner.py → v2.0.0)
- Added `buffer_rupees`, opening/closing available cash, per-gate outflows and a 5-step cashflow waterfall to facts.
- Savings states separated: potential / eligible / recommended (+ approved tracked server-side).
- Every recommendation now carries `rule`, human `reason` and the exact `inputs` used (explainability contract, tested).
- Planner accepts `hurdle_rate_pct` and `buffer_paise_override` for deterministic what-if re-planning.
- Engine version stamped into every facts payload.

### Security
- **Fixed critical defect:** cloud `/approve` no longer approves on GET — GET renders a review page only; POST performs a conditional single-use approval (origin-checked).
- Approval tokens are stored **hashed (SHA-256)** locally and in Lambda; raw tokens never stored or logged; replay → 409, expiry → 410 (tested).
- Cloud approval now writes the cash movement + audit events (previously invoices were approved but cash never changed).
- Uploads: MIME/extension allow-list + magic-byte signature checks + 5 MB cap (renamed executables rejected, tested).

### Honesty fixes
- Upload endpoint no longer fabricates "Textract" extractions: CSV parsed for real; PDF/images labelled demo extractor with mandatory human review.
- AI mode surfaced truthfully (`AI: Template`, `Bedrock off` chips; briefing footer states template mode and engine provenance).
- "Verified" stamp now reflects actual validation (template mode is correct by construction; Bedrock mode only after validator passes).
- Health panel reports real component states (`not_configured` where true).
- `ingest` no longer substitutes `AMOUNT_PAID` for total due (AMOUNT_DUE→TOTAL; part-paid amounts kept as review hints); Udyam treated as review hint only; confidence threshold drives `needs_review`.

### Bedrock numeric validator (functions/narrate)
- Rebuilt: digit-after-decimal requirement (sentence-ending full stops safe), Decimal-normalised equivalence, allowed set built from actual JSON leaf values + date parts, identifier redaction, negative-magnitude handling, structural numerals not a bypass; failure logs carry counts only.
- Retry-once then deterministic fallback retained; caching by SHA-256 of canonical facts retained.

### Cloud functions
- `functions/engine` now maps DynamoDB items into the **shared** planner dataclasses (previously divergent local dataclasses would crash the deployed planner).
- `functions/deliver` reads the planner's flat `recommendations` (the phantom `gate1_recommendations` keys are gone) and stores hashed tokens.

### Backend API (server.py)
- New endpoints: `/api/meta`, `/api/health`, `/api/kpis`, `/api/engine/latest`, `/api/engine/whatif`, `/api/cashflow/waterfall`, `/api/compliance`, `/api/audit`, `/api/approvals`, `/api/briefing`, `/preview/email`, `/api/reports` + six CSV exports, `/api/settings`, `/api/invoices/{id}/confirm`.
- Immutable server-generated audit trail across upload → extraction → plan → approval → decision.
- Demo reset semantics (labelled, seed-restoring, never "production").

### Frontend (React 19 + Vite)
- Full app shell: sidebar with 9 primary + 2 secondary destinations, command bar (company, FY, cash-ready, AI mode, engine freshness, Reset Demo), mobile drawer navigation.
- New screens: Landing, Overview (Paisa Meter hero + briefing slip + 5 KPI cards with "How calculated" + departure board + what-if + waterfall + vendor/compliance strips + system health), Payment Desk, Invoices (upload/review/table), Vendors, Cashflow, Compliance, Approvals, Reports, Activity & Audit, Settings, Help (90-second script + FAQ).
- Payment Desk: gate stat tiles, filter chips, search, priority flags, decision pills, per-row "Why?" modal with rule/inputs/reason, selection → secure CFO link.
- Design tokens extended (semantic states, chart series); departure board uses restrained split-flap-style flips (reduced-motion aware); responsive tables become cards ≤700px; loading/empty/error states everywhere; keyboard/focus/aria labels.

### Tests
- 12 → **72 pytest tests**: engine v2 additions (18), numeric validator (19), API + security flows (35).

### Docs
- README rewritten; docs/: PROJECT_AUDIT, ARCHITECTURE (Mermaid), FINANCIAL_ENGINE, SECURITY (+threat model), AWS_DEPLOYMENT, API_REFERENCE, TESTING/QUALITY_REPORT, DEMO_SCRIPT, RESEARCH_AND_EVIDENCE, KNOWN_LIMITATIONS, PRODUCT_REQUIREMENTS, CHANGELOG.

## [1.x] — original prototype (as extracted)
- PaySmart CFO/Payvera single-page prototype: local FastAPI mock, 3-gate planner, 5 Lambda functions, SAM template, Step Functions workflow, minimal one-page frontend, 12 engine tests.
