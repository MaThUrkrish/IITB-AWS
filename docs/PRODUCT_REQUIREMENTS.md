# HISAAB — Product Requirements (as built, v2.0.0)

Source: the master transformation brief (HISAAB V5). Status column reflects
what exists in this repository after the transformation.

## 1. Identity
| Requirement | Status |
|---|---|
| Product name HISAAB, tagline "Hisaab barabar, roz subah 9 baje." | Done — backend, frontend, email, approval pages |
| AI-assisted MSME cashflow intelligence positioning | Done — landing + Overview framing |

## 2. Non-negotiables
| Requirement | Status |
|---|---|
| Protect existing repo; audit first; git baseline | Done — `docs/PROJECT_AUDIT.md`, baseline commit, all changes committed |
| No fake functionality; sample data labelled | Done — Sample data chip, demo-extractor labels, not-configured states |
| Financial correctness before polish; integer paise; explicit rounding | Done — engine invariants + tests |
| No overengineering; keep stack | Done — same frameworks; no new frontend deps |
| Work end-to-end as far as environment allows | Done — full local product; AWS deployment scripted, not claimed |

## 3. Experience & IA
| Requirement | Status |
|---|---|
| Primary nav: Overview, Payment Desk, Invoices, Vendors, Cashflow, Compliance, Approvals, Reports, Activity & Audit | Done — sidebar + hash routing |
| Secondary nav: Settings, Help/Docs (Integrations inside Settings; Notifications surface = audit/briefing; Team & Access = security doc design) | Done — as scoped |
| App shell: company, FY, freshness, AI mode, health, Reset Demo, mobile nav | Done |

## 4. Dashboard (Overview)
| Requirement | Status |
|---|---|
| Command bar with accurate statuses | Done (AI: Template / Bedrock off / engine timestamp) |
| Paisa Meter hero (locked-in vs potential, recommendation, cash after decisions, next action) | Done |
| Premium briefing slip (date/time, verified stamp only when validated, engine provenance, source note, engine-not-AI claim) | Done |
| 5 KPIs with meaning, calculation, period, source, updated time, "How calculated" | Done |
| Cashflow waterfall (opening → gate1 → gate2 → scheduled → buffer), approval updates projection, inspectable numbers | Done |
| Payment Departure Board (3 platforms, countdowns, reasons, empty state with genuine action) | Done |
| What-if simulator (buffer + hurdle → backend re-plan → changed list + why) | Done |
| Vendor intelligence (exposure, MSME status, history-based risk notes, search, profile) | Done (risk = sample-history on-time rate, labelled) |
| Compliance intelligence (deadlines, overdue, 43B(h) concerns w/ caution, MSME-1 draft, missing info, why-flagged) | Done |
| Audit trail (append-only, server timestamps, all required event types) | Done |
| System health (real states incl. not_configured) | Done |

## 5. Payment Desk
Prioritised queue, recommended amount, vendor, references, deadlines, cash impact, gate, explanation, approval state; filters (All/MSME/Discount/Scheduled/Overdue/Approved/Needs review); detail view (why/rule/data/impact/savings/deadline/assumptions); recommendation ≠ approval ≠ payment — **Done**.

## 6. Invoices
Upload (drag-drop, progress, validation, retry-by-reupload, manual correction); extraction (demo-labelled locally, Textract pipeline in Lambda with review thresholds, AMOUNT_PAID fix); invoice detail (metadata, fields, confidence-mode, terms, MSME logic, recommendation, audit); table (sticky header, search, filters, sort, urgency flag, row expansion, single "Pay by" column, mobile cards) — **Done**.

## 7. Financial engine
Three gates order + tests; APR formula + boundary tests; floor discounts; savings states; cash impact consistency (dashboard/desk/invoice/approvals/reports read the same plan/facts); explainability record per recommendation — **Done** (realised-bank-confirmation state deliberately not claimed).

## 8. AI layer
Facts frozen → minimised → Bedrock narrates → validator → retry once → Jinja2 fallback → cache by facts SHA-256; temperature 0; Converse API; validator rebuilt per spec + 19 tests; UI distinguishes modes honestly — **Done** (live Bedrock untested: no credentials).

## 9. CFO approval
Email/briefing content requirements (company, date, summary, savings, cash impact, deadlines, secure link); secure flow (single-use hashed token, 24 h, GET review / POST approve, conditional update, no sensitive URL data, origin guard, actor+timestamp, cash+savings consistency, duplicate prevention) — **Done**. Email: real SES template previewed locally; SES itself documented as not configured.

## 10. AWS architecture
Target architecture reconciled with repo (S3/CloudFront, API GW+Mangum, DynamoDB single table +KMS+PITR, S3→Textract→ingest, EventBridge 9:00 IST → Step Functions pipeline, secure approval path); services justified; auth roles designed; security controls + threat model; cost-control checklist; deployment/rollback/cleanup docs — **Done as design/docs; deployment honestly not executed** (no credentials).

## 11. Reporting
Six reports with defined metrics + CSV export; sample-vs-live distinction labelled; PDF export omitted (documented choice) — **Done**.

## 12. Onboarding & demo
Guided 90-second script (docs/DEMO_SCRIPT.md + Help page), Reset Demo restoring seed state only, empty states + guidance, demo data never mixed with real — **Done**.

## 13. Brand & presentation
Landing page (hero, problem, product, benefits, how-it-works, trust/explainability, AWS overview, sources→docs, CTA), logo mark/favicon, metadata/OG tags, 404-free hash routing (unknown → Overview), loading screens (skeletons), docs page — **Done**. No partnerships claimed anywhere.

## 14. Testing & quality
Engine/validator/API tests (72), build, lint, boot, browser passes desktop+mobile, E2E approval + import flows — **Done**; JS unit framework intentionally not added (documented).

## 15. Accessibility/performance/reliability
Focus-visible styles, aria labels/landmarks, reduced-motion tokens, semantic tables, responsive 360/768/1024+, API timeouts, idempotent approvals, structured logs — **Done** (WCAG-AA-oriented palette; full audit pending).
