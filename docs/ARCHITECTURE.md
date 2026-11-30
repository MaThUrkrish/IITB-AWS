# HISAAB — Architecture

## Local demo runtime (what runs in this repo)

```mermaid
flowchart LR
    subgraph Browser
        FE["React SPA<br/>Landing + App shell<br/>(hash router)"]
    end
    subgraph Server["FastAPI (server.py) — single origin"]
        API["REST API /api/*"]
        APRV["/approve GET review<br/>POST approve"]
        EMAIL["/preview/email<br/>(real SES template)"]
        STORE["In-memory demo store<br/>(labelled, resettable)"]
    end
    subgraph Engine["Deterministic core"]
        PL["engine/planner.py<br/>3 gates · integer paise"]
        NAR["Jinja2 template<br/>narrative (mode=template)"]
    end
    FE -->|fetch /api/*| API
    FE -->|approval link| APRV
    API --> PL
    API <--> STORE
    PL -->|facts JSON| NAR
    NAR --> API
    APRV -->|conditional single-use| STORE
```

**Data flow of a decision:**
invoices + vendors + cash snapshot → `plan()` → frozen facts JSON (every number
the UI may show) → UI components render facts verbatim; the narrative layer
renders facts through a deterministic template. Nothing on the client computes
money: sliders on the Overview call `POST /api/engine/whatif`, which re-plans
the same source facts server-side and returns the changed rows.

## Deployed target architecture (template.yaml — designed, not deployed)

```mermaid
flowchart TB
    U[User browser] --> CF[CloudFront HTTPS]
    CF --> S3[S3 static hosting<br/>React build]
    U -->|REST| AGW[API Gateway HTTP API]
    U -->|email approval link| AGW
    AGW --> L1[Lambda: FastAPI via Mangum]
    S3E[S3 invoice uploads] -->|ObjectCreated| ING[Lambda: ingest]
    ING --> TX[Textract AnalyzeExpense]
    ING --> DB[(DynamoDB<br/>pk/sk single table<br/>KMS + PITR)]
    EB[EventBridge Scheduler<br/>cron 9:00 AM IST] --> SF[Step Functions Standard]
    SF --> LE[Lambda: engine<br/>shared planner]
    LE --> DB
    SF --> LN[Lambda: narrate<br/>Bedrock Converse + validator]
    LN --> BR[Amazon Bedrock<br/>model access + guardrail]
    LN -->|validation fails ×2| LF[Jinja2 fallback]
    SF --> LD[Lambda: deliver<br/>token + SES email]
    LD --> SES[Amazon SES]
    LD --> DB
    L1 --> DB
    L1 --> BR
```

### DynamoDB single-table design

| Entity | pk | sk | Notes |
|---|---|---|---|
| Invoice | `TENANT#t1` | `INV#<invoice_id>` | money in integer paise (`gross_paise`, `discount_paise`), `needs_review`, `status` |
| Vendor | `TENANT#t1` | `VENDOR#<vendor_id>` | `msme_type`, `has_written_agreement`, GSTIN/Udyam |
| Cash snapshot | `TENANT#t1` | `CASH#<date>` | `balance_paise`, `buffer_paise`; latest by sk desc |
| Briefing | `TENANT#t1` | `BRIEF#<date>` | `facts_json`, `narrative`, `narrative_hash`, `used_fallback`, `validated` |
| Approval | `TENANT#t1` | `APPROVAL#<sha256(token)>` | `invoice_ids`, `ttl` (24 h), `used` — raw token never stored |
| Audit | `TENANT#t1` | `AUDIT#<ts>#<type>` | append-only events |

Approval transitions use **conditional updates** (`used = :false`) so duplicate
or replayed approvals fail at the database, not by convention.

### Failure behaviour

| Failure | Behaviour |
|---|---|
| Bedrock unavailable / invalid output | Retry once → Jinja2 template fallback → `used_fallback=true` recorded and shown honestly |
| SES sandbox / unverified identity | Error-mode email path documented; demo uses local preview |
| Textract unsupported document | Invoice marked `needs_review`, never silently accepted |
| Step Functions task error | Retry ×3 (2s, ×2 backoff) → error-mode briefing email |
| Approval token replay | Conditional update fails → HTTP 409, cash untouched |
| Planner exception | Step Functions catch → NotifyFailure path |

### Why these AWS services (cost-conscious serverless)

- **S3 + CloudFront** — static SPA, HTTPS, no always-on compute.
- **API Gateway HTTP API + Lambda** — pay-per-request, no idle servers.
- **DynamoDB (PAY_PER_REQUEST, KMS, PITR)** — single-table fits all entities; conditional writes give single-use approvals.
- **Step Functions + EventBridge Scheduler** — the 9:00 AM IST pipeline with retry/fallback semantics expressed declaratively.
- **Textract AnalyzeExpense** — invoice field extraction; sync call for <5 MB docs.
- **Bedrock (Converse, temperature 0)** — narration only; validator-enforced.
- **SES** — briefing + approval email; local template preview keeps dev offline-friendly.
- **KMS** — table encryption key with rotation; least-privilege per-function IAM.

Estimated demo-scale cost is dominated by Textract/Bedrock calls (a few paise-to-
rupee scale for a demo month); see docs/AWS_DEPLOYMENT.md for the cost-control
checklist and cleanup commands.
