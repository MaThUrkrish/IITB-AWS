# HISAAB — 90-Second Demo Script (judge-facing)

Tagline: **Hisaab barabar, roz subah 9 baje.**
Positioning: *"Know what to pay. Know when to pay. Know what you save."*
Setup: `uvicorn server:app --port 8000` + built frontend at `http://127.0.0.1:8000`.
Start from **Reset Demo** (Settings → or command bar) so numbers match this script.

| Time | Screen | Say / do |
|---|---|---|
| 0–10 s | Overview | "A finance manager opens the morning: 12 invoices, ₹15 lakh cash, 5 MSME statutory deadlines, discounts — all competing for the same rupees. Spreadsheets can't answer 'what should I pay today'. HISAAB does — with the reason printed next to every row." |
| 10–20 s | Invoices | "Import an invoice: CSVs are parsed for real; PDF/images get validated and — because Textract isn't configured here — a clearly-labelled demo extractor fills fields that demand human confirmation. Nothing enters the decision pipeline unreviewed." |
| 20–35 s | Overview → Run Payment Engine | "The deterministic Python engine runs three gates: statutory MSME deadlines first, discounts whose annualised return clears our hurdle second, everything else scheduled — 9 actions recommended." |
| 35–50 s | Overview (Paisa Meter + board) | "The Paisa Meter keeps two numbers apart: ₹15,275 potential, ₹12,575 recommended today — and savings only become 'locked in' when an approver acts. Platform 1/2/3 on the departure board show compliance, discounts and schedule with countdowns." |
| 50–60 s | Overview → What-if | "Move the cash buffer or hurdle slider — the same facts re-plan server-side and the board tells us exactly which recommendations changed and why. No frontend maths; no stale numbers." |
| 60–75 s | Payment Desk → Approvals | "Select payments, issue the secure CFO link. In production SES emails it. Note the security: the link opens a *review page* — clicking it repeatedly changes nothing (email scanners are harmless). The CFO's deliberate POST approves once — replay it and you get a 409. Cash drops exactly ₹1,07,000, once." |
| 75–90 s | Cashflow + Audit | "Cashflow shows the projection after today's actions with the buffer protected. Activity & Audit records upload → extraction → plan → approval → decision, append-only, server-timestamped. That's the whole loop — AI explained the numbers; it never computed one." |

Close with the compliance posture: "MSMED 15/45-day windows and Section 43B(h)
flags are *potential issues* with 'confirm with your CA' everywhere — software
should help you spot issues, not impersonate a lawyer."

## Judge Q&A (short forms)

1. **Why is this problem important?** — MSME suppliers face statutory windows and cash-strapped buyers miss discounts and deadlines; payment prioritisation is manual spreadsheet work today.
2. **Who benefits?** — Finance managers (Priya), CFOs (Mr. Mehta), business owners (Aarav) — the personas are hypotheses, stated as such.
3. **Better than a spreadsheet?** — Deterministic re-planning on every change, deadline awareness, buffer protection, explanations, approvals and an audit trail — with reproducible numbers.
4. **Different from accounting software?** — Accounting records what happened; HISAAB decides what to do next and explains it.
5. **How are priorities calculated?** — Three gates: statutory deadline ≤7 days → window-open + APR ≥ hurdle + buffer-safe → schedule by due date. See docs/FINANCIAL_ENGINE.md.
6. **Can AI hallucinate values?** — It computes nothing. Facts are frozen JSON; a numeric validator rejects unknown numbers; template fallback speaks when validation fails. The UI labels which mode produced the briefing.
7. **What if Bedrock is unavailable?** — Jinja2 fallback renders the same facts; today's demo runs that mode honestly (labelled "Template").
8. **How does the approval link stay secure?** — Hashed single-use tokens, 24 h expiry, GET = review only, POST = conditional single-use update, origin check, replay-proof cash movement.
9. **Does it transfer money?** — No. It records decisions; a payment run needs a separately authorised banking integration.
10. **How is MSME compliance handled?** — 15/45-day deadline rules with "potential issue / confirm with your CA" language; never a legal guarantee; MSME-1 is "Draft".
11. **Why these AWS services?** — Serverless pay-per-request stack (S3/CloudFront, API GW, Lambda, DynamoDB+KMS, Step Functions+EventBridge, Textract, Bedrock, SES); each has one justified role.
12. **Cost control?** — No idle compute, PAY_PER_REQUEST table, billing alarms, expensive calls (Textract/Bedrock) capped per demo, documented cleanup.
13. **What is actually deployed?** — Nothing from this build (no credentials); deployment steps, checks, cost and cleanup are fully scripted in docs/AWS_DEPLOYMENT.md.
14. **What is still a prototype?** — In-memory demo store, no auth (design documented), demo extractor, template-mode AI, sample history — all labelled in-app and in docs/KNOWN_LIMITATIONS.md.
15. **What would production adoption need?** — Cognito auth + roles, DynamoDB-backed API via Mangum, Textract + SES live setup, re-auth before approval POST, S3 AV scan, observability alarms.
