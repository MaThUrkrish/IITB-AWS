# HISAAB — Project Audit (Stage 0)

**Date of audit:** 30 Nov 2025 (Asia/Kolkata)
**Audited snapshot:** `iit-b.zip` → "extra work" directory, committed as baseline `5977ccf` on branch `main`.
**Audit method:** every source file read; baseline tests, backend boot check and frontend production build executed. No code was modified during the audit.

---

## 1. What the repository actually is

A hackathon prototype of an MSME supplier-payment decision product, built as:

| Layer | Technology | Entry point |
|---|---|---|
| Local API | FastAPI, in-memory Python dicts (no DB) | `server.py` (uvicorn :8000) |
| Financial engine | Pure Python, integer paise, three-gate planner | `engine/planner.py` |
| Production backend | 5 AWS Lambda functions (Python 3.12) | `functions/{engine,narrate,approve,deliver,ingest}/index.py` |
| Orchestration | AWS Step Functions Standard Workflow | `statemachine/briefing.asl.json` |
| Infrastructure | AWS SAM template (KMS, DynamoDB, S3, SES, Textract, Bedrock, EventBridge) | `template.yaml` |
| Frontend | React 19 + Vite, plain CSS design tokens | `frontend/src` |
| Tests | pytest (engine only) | `tests/test_planner.py` (12 tests) |
| Email | Static HTML template | `templates/email.html` |
| LLM prompt | Static system prompt | `prompts/system.txt` |

**Branding is inconsistent three ways:** backend calls itself "PaySmart CFO", frontend calls itself "Payvera", and the product brief calls for **HISAAB**. This is fixed in Stage 2/3 of the transformation.

## 2. Baseline check results (before any changes)

| Check | Command | Result |
|---|---|---|
| Engine unit tests | `pytest tests/ -q` | **12 passed** |
| Backend boot | `uvicorn server:app --port 8123` | **starts; `/health` returns ok; `/api/stats` returns live seed data** |
| Frontend install | `npm install` | ok, 0 vulnerabilities (after fixing read-only permissions inherited from the zip) |
| Frontend production build | `npm run build` | **success** (~326 kB JS) |
| SAM template validation | `sam validate` | **could not run — AWS SAM CLI is not installed in this environment** (template inspected manually instead) |
| Frontend lint | `npm run lint` | not runnable at baseline (permissions; re-checked after rebuild) |

## 3. Existing working features (verified, not assumed)

1. **Deterministic three-gate planner** (`engine/planner.py`) — Gate 1 MSME compliance (15/45-day deadline by written agreement, 7-day flag window, cash-out produces `DEFER`), Gate 2 early-payment discount (window + APR ≥ hurdle + buffer-safe net cost, APR-sorted), Gate 3 scheduled. Integer paise throughout; discount floor via `math.floor`. APR formula matches the spec (2/10 net 30 → 37.24%).
2. **Engine test suite** — 12 tests covering APR boundaries, MSME deadline rules, queue-jumping, buffer protection, floor behaviour, overdue MSME flags, facts type hygiene.
3. **Local mock API** — invoices, vendors, cash, engine run, stats, reset, upload, approval token creation, GET-confirm/POST-approve pair (the local `server.py` already implements the "GET shows a form, POST acts" pattern).
4. **Bedrock narrate Lambda with numeric validator + Jinja2 fallback + SHA-256 narrative cache** — the architecture is right; the validator has known weaknesses (see 5.1).
5. **Step Functions pipeline** with retry, catch, fallback-narrate and error-mode email.
6. **SAM template** — KMS-encrypted DynamoDB with PITR, scoped per-function policies, SES, Textract, Bedrock guardrail params from SSM.
7. **Seed script** for DynamoDB (`scripts/seed.py`) and a good existing design-token sheet (`frontend/src/theme.css` already uses the HISAAB palette).

## 4. Broken, incomplete or dishonest functionality

| # | Finding | Severity | Where |
|---|---|---|---|
| 4.1 | **Lambda `/approve` approves on GET.** `functions/approve/index.py` performs the conditional DynamoDB update immediately on any GET — email security scanners that follow links will consume the token and approve payments. The local `server.py` has the correct GET-confirm/POST-approve split; the Lambda does not. | **Critical** | `functions/approve/index.py` |
| 4.2 | **Tokens stored in plaintext.** Both the local server (`APPROVALS[token] = ...`) and `deliver` Lambda store the raw token as the DynamoDB SK / dict key. Anyone with read access to the table/store can approve as the CFO. Spec requires storing only a secure hash. | **High** | `server.py`, `functions/deliver`, `functions/approve` |
| 4.3 | **Upload endpoint fabricates data and claims it came from Textract.** `POST /api/invoices/upload` ignores file content entirely and returns fixed ₹50,000 / 2/10 net 30 fields; the frontend toast then says "fields extracted by Textract". This violates the "no fake functionality" rule. | **High** | `server.py`, `UploadZone.jsx` |
| 4.4 | **No file signature validation.** Upload checks only the filename extension; a renamed `.exe` passes. MIME/signature checking is required. | **High** | `server.py` |
| 4.5 | **Facts dict is missing `buffer_rupees`.** The Jinja fallback template and Bedrock prompt reference buffer, but `plan()` never emits it. The local narrative builder also omits compliance detail the spec wants (gate reasons per recommendation). | Medium | `engine/planner.py` |
| 4.6 | **Numeric validator weaknesses** (exactly the ones the spec predicts): regex `\d[\d]*\.?\d*` reads a sentence-ending full stop as a decimal point ("savings of 24500." → token "24500." never matches the allowed set → false rejection); no Decimal normalisation of equivalent forms; allowed set is built by scanning serialised JSON text. | **High** | `functions/narrate/index.py` |
| 4.7 | **`ingest` Lambda maps `AMOUNT_PAID` as a fallback for total due** — the spec explicitly forbids this (a part-paid invoice would be under-recorded). Also reads a non-standard `UDYAM_NUMBER` Textract field. | Medium | `functions/ingest/index.py` |
| 4.8 | **`functions/engine` defines its own divergent dataclasses** (`amount_paise`, `msme: bool`, no discount-terms model) and passes objects whose field names don't match what `plan()` reads (`gross_paise`, `msme_type`, `has_written_agreement`) — the deployed planner would crash. | **High** | `functions/engine/index.py` |
| 4.9 | **`deliver` Lambda reads `facts["gate1_recommendations"]` / `gate2_recommendations`** — keys the planner never produces (it produces a flat `recommendations` list). Result: approval links would contain zero invoices. | **High** | `functions/deliver/index.py` |
| 4.10 | **No cash deduction in the cloud approval path.** The Lambda approve marks invoices approved but never writes a cash-movement record, so the daily cash snapshot never reflects approvals. | **High** | `functions/approve/index.py` |
| 4.11 | **No audit trail anywhere.** The spec requires a server-generated event timeline (upload, extraction, plan, approval…); the store keeps none. | Medium | whole backend |
| 4.12 | **Potential vs locked-in savings are conflated.** `total_savings_rupees` counts *recommended* savings; the dashboard presents it as money "saved". Approval-based realised savings exist only as `MONTH_SAVINGS_PAISE` after POST approval. | Medium | `engine/planner.py`, frontend Hero |
| 4.13 | **Frontend is a single-page prototype** — no routing, no Payment Desk, no vendors/cashflow/compliance/reports/audit screens, no what-if simulator, no departure board, no landing page; `api.js` hardcodes `http://localhost:8000`; the hero bills *potential* savings as "Aaj bach sakta hai" with a "Verified" chip once *any* engine run happened (the claim "Numbers verified" is not backed by an actual validator run). | **High (product)** | `frontend/src` |
| 4.14 | **`ApproveModal`** drives an approval-creation flow whose token URL points at `localhost:8000` — unusable outside the demo machine. | Medium | `ApproveModal.jsx`, `server.py` |
| 4.15 | **SSM parameters are hard prerequisites** (`/paysmart/guardrail_id` etc. as `SSM::Parameter` types) — `sam validate`/deploy fails unless they pre-exist; not documented. | Low | `template.yaml` |
| 4.16 | **No user authentication/authorisation at all** (local or cloud). Spec accepts a design-only stance for the hackathon if honest. | Medium | whole app |
| 4.17 | `/api/reset` silently resets cash and approvals — acceptable for demo, but reset is not labelled as demo-only in the UI. | Low | `server.py` |

## 5. Security assessment

- **5.1 Approval flow (highest risk):** see 4.1, 4.2, 4.10. Fix pattern: store SHA-256 hash of token as key, GET renders review page, POST with origin/CSRF guard performs a conditional update keyed on `used = false`, then writes invoices approved + cash movement + audit events.
- **5.2 CORS:** local server allows only localhost dev origins — acceptable; production must be locked to the CloudFront domain (documented, not deployable here).
- **5.3 Secrets:** none found hardcoded; SES/Bedrock config arrives via env/SSM. `run_local.ps1` contains no secrets.
- **5.4 Uploads:** extension-only check (see 4.4); no size limit; no content sniffing.
- **5.5 Logs:** token values are truncated to 8 chars in Lambdas (good); local server logs token prefix too. No PII in logs found.
- **5.6 URL hygiene:** approval tokens travel in query strings. Spec accepts this but requires no *additional* sensitive identifiers in URLs and a threat model; documented in `docs/SECURITY.md`.

## 6. Financial correctness assessment

- Integer paise discipline: **good** in `engine/planner.py` (`gross_paise`, floor discounts). `discount_apr` uses float — acceptable for a *screening rate* comparison, never for money amounts.
- `available_paise` returned in `PlannerResult` is the **initial** snapshot, not residual cash after planned payments — the dashboard's "cash after planned decisions" cannot be derived today. Engine will emit `closing_available_paise`.
- Gate 2 window check is `as_of > window_end → skip`, i.e. pay-on-the-last-day counts as inside the window — intentional and documented.
- Gate 1 flag window `dtd <= 7` includes overdue items — intentional.
- No idempotency on approvals beyond `used` flag; race in local dict is single-threaded so safe, cloud path uses conditional update (good) but misses cash movement (4.10).

## 7. Frontend weaknesses (detail)

1. Single page; no navigation IA as required by the product spec (Overview / Payment Desk / Invoices / Vendors / Cashflow / Compliance / Approvals / Reports / Audit).
2. Departure board, waterfall, what-if simulator, vendor intelligence, compliance intelligence, audit timeline, system health, reports — all absent.
3. `fmtRupees` duplicated in JS what already exists in Python (formatting drift risk); dates formatted per-environment locale.
4. `api.js` hardcodes localhost:8000 and would break in any deployed setting; no timeout-retry policy; no error boundaries.
5. "Verified" chip is decorative — tied to "engine ran at least once", not to an actual validation event.
6. No tests for frontend (spec's frontend test list covered by build + lint + scripted API-flow tests + manual browser verification; documented honestly).

## 8. AWS deployment gaps

- No credentials in this environment: **nothing is deployed and nothing will be claimed as deployed.** All deployment material (commands, order, cost notes, cleanup) is provided in `docs/AWS_DEPLOYMENT.md` with honest "not deployed" labels.
- Template gaps found: SSM hard prerequisites (4.15); `EngineFunction` must package `engine/` with the Lambda (deployed zip layout differs from repo layout); EventBridge schedule timezone handling must be verified at deploy time (cron in UTC ≈ 9:00 IST needs explicit documentation, or EventBridge Scheduler with a named timezone).

## 9. Reusable components to keep

- `engine/planner.py` — core stays, extended (buffer in facts, residual cash, per-recommendation reasons, hurdle/buffer parameters exposed for what-if).
- `frontend/src/theme.css` — token sheet already matches the HISAAB brand palette; extended rather than replaced.
- Jinja2 fallback + SHA-256 caching pattern in `narrate`.
- Step Functions error-mode email pattern.
- Local GET-confirm/POST-approve pattern (promoted to the Lambda).

## 10. Prioritised transformation plan (executed after this audit)

| Stage | Scope |
|---|---|
| 2a | Engine: facts completeness (`buffer_rupees`, closing cash), per-recommendation rule reasons + assumptions, savings-state separation (potential vs recommended vs approved vs realised), planner accepts hurdle/buffer params for what-if; tests added before changing behaviour |
| 2b | `server.py`: HISAAB rebrand, secure approvals (hashed single-use tokens, GET review + POST approve, origin check, replay protection), honest upload (signature+MIME validation, real content parsing for the demo extractor, honest "Demo extractor" labelling), narrative mode = Template (truthful), audit event log, demo reset semantics |
| 2c | New API: `/api/kpis`, `/api/cashflow/waterfall`, `/api/vendors` (+detail), `/api/compliance`, `/api/audit`, `/api/engine/whatif`, `/api/reports/*.csv`, `/api/health` (real component states) |
| 2d | `narrate` validator rebuilt per spec (Decimal-normalised, digits-after-dot required, structured allowed-set) + tests; `functions/approve` GET→POST fix + hash storage + cash movement; `functions/engine` unified with shared dataclasses; `deliver` reads flat recommendations |
| 3–4 | Frontend: full app shell + 9 primary screens + landing page, all fed by real endpoints; HISAAB brand; departure board; waterfall; what-if; demo walkthrough support |
| 5 | Loading/empty/error states, responsive (360/768/1024), reduced-motion (already tokenised), focus/keyboard pass |
| 7 | Full pytest suite (engine + validator + API), production build, lint, boot check, browser-based visual verification desktop+mobile, `docs/QUALITY_REPORT.md` |
| 8 | Documentation suite + judge pitch material |

## 11. Honest constraints of this build environment

- No AWS credentials → **no deployment, no Bedrock/Textract/SES live calls.** The local server runs the AI layer in explicitly-labelled Template mode; extraction is a labelled demo parser; every integration surface reports its true state ("Not configured" where true).
- SAM CLI unavailable → template validated by inspection only; recorded as a limitation.
- No browser-automation framework in repo → E2E covered by scripted API-flow tests + manual browser verification during this build, recorded in the quality report.
