# HISAAB — Security

## Approval flow (the highest-risk surface, fixed in this build)

The original prototype approved payments **on GET** — any email security
scanner following the link would consume the token and approve real decisions.
HISAAB v2:

1. Generates a `secrets.token_urlsafe(32)` token; stores **only its SHA-256 hash** as the record key (`APPROVAL#<hash>`). The raw token never touches the store or logs.
2. Expiry default **24 h** (`ttl`), enforced on both GET and POST.
3. **GET /approve** renders a review page only — no state change, `Cache-Control: no-store`. Scanners can hit it any number of times (covered by a dedicated test that hits GET ×3 and asserts cash is untouched).
4. **POST /approve** performs the approval via a **conditional single-use update** (`used = :false`); first write wins, replays get 409 and cash is deducted exactly once (tested).
5. Same-origin check on POST when the `Origin` header is present (cross-origin POST → 403, tested).
6. On success: invoices → approved (each conditioned on `status = :pending`), cash snapshot reduced once, savings locked in, audit events written.
7. URLs carry only the token — no invoice IDs or payment data in query strings. URLs are treated as potentially observable; no additional identifiers are placed in them.

## Uploads

- Extension allow-list (pdf/png/jpg/jpeg/csv), **5 MB cap**, and **magic-byte signature verification** (a renamed `.exe` is rejected — tested).
- CSVs are parsed with strict schema/date/amount validation; errors are specific and never silently defaulted.
- PDF/image extraction in the demo is a labelled **demo extractor**; real extraction (Textract) requires review of low-confidence fields and never treats `AMOUNT_PAID` as total due (ingest Lambda fixed).

## Data protection

- Money as integer paise; no card or bank credentials anywhere.
- Facts sent to Bedrock are **minimised**: identifier keys (`invoice_id`, `vendor_id`, `engine_version`) are redacted before the prompt; prompts contain no personal data beyond supplier names and figures.
- Logs: token prefixes only; validator failures log counts, never narrative/facts content; no secrets printed.
- DynamoDB (deployed path): SSE-KMS with customer-managed, rotating key; point-in-time recovery enabled.

## CORS / transport

- Local dev: strict localhost origin allow-list. Production: lock to the CloudFront/API domain (documented in deployment guide); HTTPS terminated at CloudFront/API Gateway; approval pages served `no-store`.

## Threat model (hackathon scope, honest)

| Threat | Mitigation | Residual risk |
|---|---|---|
| Email scanner consumes approval | GET = review only; single-use POST; hashed tokens | A human mistyping/clicking approve remains possible (by design — it IS the approval) |
| Token theft / replay | 24 h TTL, single-use conditional write, hash-only storage, origin check | Email account compromise still exposes a live link — production should add re-auth (Cognito) before POST |
| Duplicate approval / double cash deduction | Conditional updates on token AND invoice status; single cash-movement write | — |
| Malicious upload | Signature + size + type checks; Textract (not eval) processes content; review workflow | Deeply crafted polyglot files are out of demo scope; production adds S3 AV scanning |
| Cross-tenant exposure | Single-tenant demo (`TENANT#t1`); pk design ready for multi-tenant; **no auth in demo** | Real deployment requires Cognito + role checks (design in § below) |
| Broken access control | No auth in demo — labelled; backend enforces state rules regardless of UI | Production: Cognito groups (Admin/Finance/CFO/Auditor), backend authorisation on every route |
| Over-permissive IAM | Template scopes each Lambda to table+specific actions | Validate at deploy with IAM Access Analyzer |
| Prompt injection via invoice text | Facts are structured JSON; narrative is validated numerically; IDs redacted; output never executed | Text could still steer *prose* — bounded by validator + template fallback |
| Sensitive data in AI prompts | Redaction list + facts minimisation | Supplier names still travel to Bedrock — acceptable, documented |
| DoS / cost abuse | Serverless scale + demo store; production adds API Gateway throttling + WAF rate rules | Not configured locally |
| Query-string observation | Only the token is in URLs; nothing else sensitive; no-store on approval pages | Token in URL is visible to intermediate logs — accepted for email-link UX; production may move to short one-time code flow |

## Authentication & roles (design for production)

Cognito user pool with four groups — **Business Admin, Finance Manager,
CFO/Approver, Read-only Auditor**. Backend (Lambda/API Gateway authorizer)
enforces role on every route; the CFO email link remains a separate
limited-scope workflow that can approve only its referenced decision set and
never grants app access. Frontend role-hiding is treated as cosmetic only.
