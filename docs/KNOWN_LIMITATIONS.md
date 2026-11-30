# HISAAB — Known Limitations

Honesty first. Everything below is either labelled in the product or impossible
to hide; nothing here is presented as production capability.

## Environment-locked (this build)

1. **Nothing is deployed to AWS** — no credentials in the build environment.
   docs/AWS_DEPLOYMENT.md scripts the full path for an operator.
2. **Bedrock is not live** — narrative runs in deterministic Template mode,
   labelled in the briefing footer and command bar. The Bedrock path (Converse,
   temperature 0, validator, retry-then-fallback) is implemented in
   `functions/narrate/index.py` and covered by tests, but was not exercised
   against a live model.
3. **Textract is not live** — the demo upload validates files (MIME, signature,
   size) and applies a labelled demo extractor; CSV import is genuinely parsed.
   The production ingest Lambda uses AnalyzeExpense with review thresholds.
4. **SES is not live** — the app renders the real email template locally
   (`/preview/email`) with a working approval link; sandbox/identity setup is
   documented.
5. **SAM CLI absent** — `template.yaml` was reviewed by inspection, not
   `sam validate`.

## Product scope (by design, for the hackathon)

6. **In-memory demo store** — `server.py` keeps data in process memory; Reset
   Demo restores seed state. The cloud path uses the DynamoDB single-table
   design documented in ARCHITECTURE.md.
7. **No user authentication** — single-tenant demo (`TENANT#t1`). Role design
   (Cognito groups, backend authorisation) is specified in SECURITY.md; the UI
   never relies on role-hiding for anything security-critical, and there is
   nothing to hide in a demo store.
8. **No bank integration / payment execution** — approvals record decisions
   only; every approval surface says "no money has been transferred".
9. **Realised savings** are counted from approvals, not bank confirmations —
   the "Realised" state is defined but deliberately not claimed anywhere.
10. **Audit events are in-process** — append-only within the running demo; the
    cloud design writes them to DynamoDB.
11. **Vendor onboarding is manual/CSV** — no GSTIN/Udyam verification service
    (classification must be human-confirmed; the UI flags missing info).
12. **Single currency (INR)** and single company per demo reset.
13. **The 90-second walkthrough is a documented script** (docs/DEMO_SCRIPT.md),
    not an automated in-app tour — a deliberate choice to keep every demo
    second showing real functionality.
14. **Frontend tests** are build+lint+scripted API-contract tests + manual
    browser passes (recorded in QUALITY_REPORT.md); no JS unit-test framework
    existed in the original repo and none was added.
15. **Compliance features are indicative only** — MSMED/43B(h)/MSME-1 flags
    carry "Indicative information, not legal advice" on every screen.
