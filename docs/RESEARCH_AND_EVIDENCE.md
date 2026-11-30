# HISAAB — Research & Evidence

Rules followed: no invented statistics, no invented interviews, personas are
labelled hypotheses, every external reference carries source + access date,
legal provisions are distinguished from product assumptions, and ambiguous
provisions are marked for professional verification.

## Legal and regulatory references

| # | Reference | Source | Accessed | Used for |
|---|---|---|---|---|
| 1 | MSMED Act 2006 — Sections 15–17: supplier payment period (45 days where an agreement exists in writing; otherwise 15 days from acceptance) and interest on delay | India Code, MSMED Act 2006 text — https://www.indiacode.nic.in/handle/123456789/13680 | 30 Nov 2026 | Gate-1 deadline rules (15/45) |
| 2 | MSME Samadhaan — delayed-payment monitoring portal for micro/small supplier dues | https://samadhaan.msme.gov.in/ | 30 Nov 2026 | Compliance screen context |
| 3 | Ministry of MSME — enterprise classification (micro/small/medium) | https://msme.gov.in/ | 30 Nov 2026 | Vendor `msme_type` semantics |
| 4 | Finance Act 2023 → **Section 43B(h)**, Income-tax Act: deduction for MSME purchases allowed on **payment** (or on due-date basis where payment made within the statutory time limit) | Income Tax Department / Finance Act 2023 materials — https://www.incometax.gov.in/ ; Act text via India Code | 30 Nov 2026 | 43B(h) timing flags, with "confirm with your CA" |
| 5 | Form MSME-1 — half-yearly return of delayed payments (Companies Act / MSMED Rule 11 as notified for specified companies) | MCA notifications summarised on msme.gov.in / samadhaan portal | 30 Nov 2026 | MSME-1 "Draft — verify with your CA" |
| 6 | Udyam registration — MSME identity/registration | https://udyamregistration.gov.in/ | 30 Nov 2026 | Vendor Udyam field (review hint only) |
| 7 | RBI — baseline guidelines for digital channels (context for approval-link hygiene) | https://www.rbi.org.in/ | 30 Nov 2026 | Security doc posture |

**Positioning note (deliberate):** Section 43B(h) does **not** apply
universally to every supplier — applicability depends on the buyer's category
and the supplier's classification, and treatment of a delayed payment is a
deduction-timing question, not a permanent disallowance. HISAAB therefore
labels every such flag *Potential issue* / *Requires verification* and shows
"43B(h) may not apply. Confirm with your CA." on non-MSME vendors. Every
compliance screen carries **"Indicative information, not legal advice."**
MSME-1 readiness is labelled **Draft — verify with your CA**.

## Product assumptions (not verified research — treat as hypotheses)

- **Persona Priya (Finance Manager)**, **Mr. Mehta (CFO)**, **Aarav (Business Operator)** are product hypotheses used to shape workflows; no customer interviews were conducted.
- Sample payment behaviour (`on_time_rate`, monthly history) is fabricated and labelled *Sample data* in the UI and exports.
- The 15% default discount hurdle rate is a demo assumption, user-configurable in Settings.

## Competition references

- Techfest IIT Bombay competitions index: https://techfest.org/competitions/aws
- Official problem statement PDF: https://techfest.org/media/compiProbStatement/Campus_to_Cloud_Hackathon_sponsored_by_AWS.docx_2_compressed.pdf
- Rule deadlines, eligibility and judging criteria must be re-verified on the
  official pages at submission time; nothing here should be assumed current.

## AWS references used for design decisions

- SAM template developer guide — https://docs.aws.amazon.com/serverless-application-model/
- Bedrock Converse API — https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html
- Textract AnalyzeExpense — https://docs.aws.amazon.com/textract/latest/dg/analyzerexpense.html
- DynamoDB conditional updates & transactions — https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpression.html
- EventBridge Scheduler with timezones — https://docs.aws.amazon.com/scheduler/latest/UserGuide/managing-schedule-timezones.html
