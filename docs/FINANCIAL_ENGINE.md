# HISAAB — Financial Engine Reference

Engine: `engine/planner.py` · version string `hisaab-engine-2.0.0` (stamped into every facts payload).

## Non-negotiable invariants

1. **Integer paise only** for money. Floats appear solely as APR *screening rates*, never amounts.
2. **Floor, never round** discounts: `discount_amount_paise = floor(gross_paise × pct / 100)`.
3. **Same inputs → same outputs.** No randomness, no clock reads inside the planner (`as_of` is passed in).
4. **The AI never computes.** Bedrock narrates the frozen facts JSON; a numeric validator rejects any unknown number; the deterministic template is the fallback.
5. **Buffer is sacred.** Available cash = balance − buffer. A payment is recommended only if it keeps closing cash ≥ 0 after the buffer is respected.

## Savings states (never mixed in the UI)

| State | Meaning | Where computed |
|---|---|---|
| Potential | Sum of floor-discounts on all pending discounted invoices | planner pre-scan |
| Eligible | …windows open AND APR ≥ hurdle | planner pre-scan |
| Recommended | …actually selected by Gate 2 this run | `total_savings_rupees` |
| Locked in (approved) | …on invoices whose decision the CFO approved | server approvals ledger (`month_savings_rupees`) |
| Realised | Only with an actual bank confirmation | **not implemented — never faked** |

The Paisa Meter shows *recommended* (on the table today) and *locked in* separately.

## Three gates, in execution order

**Gate 1 — MSME compliance** (`GATE1_MSME_DEADLINE`, `GATE1_INSUFFICIENT_CASH`)
- Vendors with `msme_type ∈ {micro, small}`: deadline = invoice_date + 15 days,
  or +45 days with `has_written_agreement`.
- Flagged when `days_to_deadline ≤ 7` (overdue included, i.e. negative days).
- Sorted by earliest deadline (ties broken by invoice_id for determinism).
- Paid in full if opening cash allows, else `DEFER` with an explicit reason.

**Gate 2 — early-payment discounts** (`GATE2_APR_ABOVE_HURDLE`)
- Requires: `discount_pct > 0`, `as_of ≤ invoice_date + discount_days`
  (pay-on-last-day counts as inside the window), `APR ≥ hurdle_rate_pct`
  (default 15%), and net cost fits in remaining available cash.
- Sorted by APR desc (ties by invoice_id). A discount skipped for lack of cash
  falls to Gate 3 **with the reason recorded** — the CFO sees why money was left on the table.

**Gate 3 — scheduled** (`GATE3_SCHEDULED_BY_DUE_DATE`)
- Everything else rides to its due date with a reason string
  (window closed / APR below hurdle / no qualifying features).

## APR

```
APR% = (discount_pct / (100 - discount_pct)) × (365 / (net_days - discount_days)) × 100
```

Examples: 2/10 net 30 → 37.24% · 1/10 net 45 → 10.24% · 0.5/5 net 30 → 7.34% (below the 15% hurdle → Gate 3).
Guards: `pct ≤ 0` or `net_days ≤ discount_days` → 0.0 (no division by zero; tested).

## Cashflow waterfall (5 fixed steps)

`opening_available → msme_priority → discount_payments → scheduled_commitments → buffer_reference`

- Opening = balance − buffer. Gate 1 and Gate 2 deltas are **today's outflow** (net of discount).
- Scheduled is a **commitment** (shown, labelled as such, not deducted from closing).
- `closing_available = opening − gate1_outflow − gate2_outflow` — the number every approval updates.
- Buffer row shows the protected minimum for reference.

## Explainability contract (tested)

Every recommendation carries: `rule` (machine id), `reason` (human sentence
generated only from input facts), `inputs` (the values the rule used), plus
gate, action, pay-by, savings, APR and MSME deadline. The UI shows all of it in
the Payment Desk "Why?" panel and on the departure board.

## What-if

`plan()` accepts `hurdle_rate_pct` and `buffer_paise_override`. The API re-plans
the **same source facts** under the new assumptions, records the assumptions in
the payload, and diffs actions against the latest stored plan (`changed[]` with
from→to). Nothing is stored; applying means saving settings and re-running.

## Test coverage (pytest)

APR boundaries, MSME deadline rules (15/45, non-MSME), queue-jumping, buffer
protection, insufficient cash, floor behaviour, overdue flags, facts type
hygiene, buffer/closing-cash presence, waterfall order and totals, savings
state separation, rule+reason presence, what-if overrides, engine version
stamping — see `tests/test_planner.py` (18 tests).
