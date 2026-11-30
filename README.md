# HISAAB

**Hisaab barabar, roz subah 9 baje.**
AI-assisted MSME Cashflow Intelligence and Supplier Payment Decision Platform.

HISAAB turns supplier invoices into cash-aware payment decisions: MSME statutory
deadline visibility, early-payment discount evaluation against a hurdle rate,
buffer-protected cash projections, and secure CFO approvals. Every financial
number is computed by a deterministic Python engine — the AI only explains it.

---

## Quick start (local demo)

```bash
# Backend — FastAPI + deterministic engine (no AWS needed)
pip install fastapi uvicorn pytest httpx jinja2
uvicorn server:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev          # http://localhost:5173 (proxies /api to :8000)
```

The production-style single-origin run serves the built frontend from the API:

```bash
cd frontend && npm run build && cd ..
uvicorn server:app --port 8000     # open http://127.0.0.1:8000
```

Everything you see runs on **clearly-labelled sample data**. Reset Demo restores
the seed state at any time. The demo never transfers money and never fakes an
integration: what is not configured is labelled *Not configured*.

## What is real vs what is not (read this first)

| Capability | This repo (local) | Deployed target (see docs/AWS_DEPLOYMENT.md) |
|---|---|---|
| Payment engine (3 gates) | **Real** — `engine/planner.py`, deterministic | Same code in Lambda |
| Approval security | **Real** — hashed single-use tokens, GET-review/POST-approve | Same + DynamoDB conditional writes |
| Invoice import | CSV **really parsed**; PDF/PNG/JPG validated (MIME + signature) then **demo-extracted (labelled)** | S3 → Textract AnalyzeExpense → review |
| AI narrative | Deterministic Jinja2 **template mode (labelled)** | Bedrock Converse + numeric validator + same fallback |
| Email | Local HTML preview of the real SES template | Amazon SES (sandbox-safe fallback documented) |
| Scheduler | Documented only | EventBridge → Step Functions, 9:00 AM IST |

## Repository map

```
engine/planner.py          Deterministic three-gate payment planner (integer paise)
server.py                  Local FastAPI demo API + approval pages + CSV reports
functions/                 AWS Lambda ports: engine, narrate, approve, deliver, ingest
statemachine/              Step Functions daily briefing workflow (ASL)
template.yaml              AWS SAM infrastructure (DynamoDB+KMS, SES, Textract, Bedrock…)
frontend/                  React 19 + Vite SPA (landing + 9 primary screens)
tests/                     pytest: engine, numeric validator, API/security flows
prompts/system.txt         Bedrock system prompt (facts-only narration)
templates/email.html       Real SES email template (also used for local preview)
docs/                      Audit, architecture, security, deployment, quality…
scripts/seed.py            DynamoDB seed for the deployed path
run_local.ps1              Windows helper to run API + frontend
```

## The three payment gates

1. **Gate 1 — MSME compliance.** Micro/small suppliers must be paid within the
   statutory window (15 days; 45 with a written agreement). Inside 7 days of the
   deadline (or overdue) the invoice jumps the queue. If cash cannot cover it,
   the item is flagged `DEFER` — visible, never hidden.
2. **Gate 2 — early-payment discounts.** Taken only when the discount window is
   open AND the annualised return ≥ your hurdle rate AND paying keeps the cash
   buffer intact. APR = (d/(100−d)) × (365/(net−discount)) × 100; e.g. 2/10 net
   30 → 37.24%.
3. **Gate 3 — scheduled.** Everything else rides to its due date, with the
   reason printed next to it.

Money maths uses **integer paise**; discounts are **floored**, never rounded.

## Tests

```bash
pytest tests/ -v          # 72 tests: engine, validator, API + security flows
cd frontend && npm run build && npx eslint src/
```

## Documentation

| File | Contents |
|---|---|
| [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md) | Stage-0 audit of the original prototype |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design + Mermaid diagram |
| [docs/FINANCIAL_ENGINE.md](docs/FINANCIAL_ENGINE.md) | Gates, formulas, rounding, explainability contract |
| [docs/SECURITY.md](docs/SECURITY.md) | Approval security + threat model |
| [docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md) | Deployment, cost and cleanup (nothing is deployed from here — no credentials) |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | Every endpoint |
| [docs/TESTING.md](docs/TESTING.md) | Test strategy and how to run it |
| [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | 90-second guided demo + judge Q&A |
| [docs/RESEARCH_AND_EVIDENCE.md](docs/RESEARCH_AND_EVIDENCE.md) | Sources for legal/regulatory references |
| [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | What is a prototype, honestly |
| [docs/QUALITY_REPORT.md](docs/QUALITY_REPORT.md) | Actual QA results from this build |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | Prototype → HISAAB v2 transformation log |

## Compliance posture (short version)

MSMED Act windows and Section 43B(h) flags are **indicative**; every compliance
screen carries *"Indicative information, not legal advice"* and points to a CA.
MSME-1 readiness is labelled *Draft*. HISAAB does not guarantee compliance,
savings or financial outcomes, and never moves money by itself.
IITB-AWS
