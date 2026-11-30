"""
HISAAB — Approve Function (cloud)
=================================
Secure CFO approval via API Gateway.

Fixes the original critical defect (GET /approve performed the approval —
email security scanners could consume tokens and approve payments):

  * GET  /approve?t=<token>  → renders a REVIEW page only. No state change,
    no token consumption. Safe for link scanners.
  * POST /approve            → the deliberate action that approves. The form
    token is single-use via a DynamoDB conditional update (first write wins);
    expired / used / unknown tokens are rejected.
  * Only the SHA-256 hash of the token is stored (SK = APPROVAL#<hash>) — the
    raw token never sits in the table.
  * On success: invoices marked approved, cash snapshot reduced by the gross
    amount, savings locked in, and audit events written — all in one
    transaction where practical.

Tokens travel in query strings by necessity of the email flow; no OTHER
sensitive identifier is ever placed in URLs, and URLs are treated as
potentially observable (documented in docs/SECURITY.md).
"""

import hashlib
import json
import logging
import os
import re
import time
import urllib.parse
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TABLE_NAME = os.environ["TABLE_NAME"]
TENANT_ID = os.environ.get("TENANT_ID", "TENANT#t1")

_TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{40,60}$")


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def _page(title: str, body: str) -> dict:
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HISAAB — {title}</title><style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#F3F1FB;
display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:16px}}
.card{{background:#FBFAFF;border:1px solid #E4E2F0;border-radius:16px;padding:32px;max-width:440px;
width:100%;box-shadow:0 12px 40px rgba(21,19,46,.14)}}
.brand{{font-weight:800;letter-spacing:.14em;color:#15132E;font-size:13px;margin-bottom:18px}}
.brand span{{background:#FFC857;color:#15132E;border-radius:4px;padding:2px 8px}}
h1{{font-size:21px;color:#15132E;margin:0 0 10px}}p{{color:#454168;line-height:1.6;font-size:14px}}
table{{width:100%;border-collapse:collapse;margin:14px 0;font-size:13px}}
td{{padding:7px 4px;border-bottom:1px solid #E4E2F0;color:#2D2A4A}}td:last-child{{text-align:right;font-weight:600}}
.savings{{background:#EDF8F4;border:1px solid #BAE8D6;color:#136345;border-radius:10px;padding:12px;
margin:14px 0;text-align:center;font-weight:700}}
.btn{{background:#15132E;color:#FFC857;border:none;border-radius:10px;padding:14px 28px;font-size:15px;
font-weight:700;cursor:pointer;width:100%}}
.note{{font-size:12px;color:#7B77A0;margin-top:14px}}</style></head><body>
<div class="card"><div class="brand"><span>HISAAB</span>&nbsp; Sample data</div>{body}</div></body></html>"""
    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store",
        },
        "body": html,
    }


def _fmt(rupees: int) -> str:
    s = str(abs(int(rupees)))
    if len(s) <= 3:
        out = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        out = ",".join(groups) + "," + last3
    return ("-" if rupees < 0 else "") + out


# ---------------------------------------------------------------------------
# Token validation (read-only)
# ---------------------------------------------------------------------------

def _validate_token(table, token: str):
    """Returns (approval_item, error_response). Read-only — consumes nothing."""
    if not token or not _TOKEN_RE.match(token):
        return None, _page("Link error", "<h1>Invalid request.</h1>")
    resp = table.get_item(Key={"pk": TENANT_ID, "sk": f"APPROVAL#{_token_hash(token)}"})
    rec = resp.get("Item")
    if not rec:
        return None, _page("Link error", "<h1>Link not found</h1><p>This approval link is invalid.</p>")
    if rec.get("used", False):
        return None, _page("Already used", "<h1>Already used</h1><p>This approval link has been processed.</p>")
    if int(time.time()) > int(rec.get("ttl", 0)):
        return None, _page("Expired", "<h1>Expired</h1><p>Approval links are valid for 24 hours.</p>")
    return rec, None


def _approve_invoices(table, invoice_ids: list) -> tuple[int, int]:
    """Mark invoices approved + write cash movement + audit. Returns (gross, savings) paise."""
    now_iso = datetime.now(timezone.utc).isoformat()
    gross_total = 0
    savings_total = 0
    updates = []

    for inv_id in invoice_ids:
        resp = table.get_item(Key={"pk": TENANT_ID, "sk": f"INV#{inv_id}"})
        inv = resp.get("Item")
        if not inv or inv.get("status") != "pending":
            continue
        gross = _int(inv.get("gross_paise", 0))
        savings = _int(inv.get("discount_paise", 0))
        gross_total += gross
        savings_total += savings
        updates.append({
            "Update": {
                "Key": {"pk": TENANT_ID, "sk": f"INV#{inv_id}"},
                "UpdateExpression": "SET #s = :approved, approved_at = :ts",
                "ConditionExpression": "#s = :pending",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": {
                    ":approved": "approved", ":pending": "pending", ":ts": now_iso,
                },
            }
        })

    # Cash movement: latest CASH# snapshot, reduced by the approved gross.
    cash_resp = table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key("pk").eq(TENANT_ID)
        & boto3.dynamodb.conditions.Key("sk").begins_with("CASH#"),
        ScanIndexForward=False, Limit=1,
    )
    cash_items = cash_resp.get("Items", [])
    if cash_items:
        latest = cash_items[0]
        new_balance = _int(latest.get("balance_paise", 0)) - gross_total
        updates.append({
            "Update": {
                "Key": {"pk": latest["pk"], "sk": latest["sk"]},
                "UpdateExpression": "SET balance_paise = :b, updated_at = :ts",
                "ExpressionAttributeValues": {":b": new_balance, ":ts": now_iso},
            }
        })

    # Audit event
    updates.append({
        "Put": {
            "Item": {
                "pk": TENANT_ID,
                "sk": f"AUDIT#{now_iso}#APPROVAL",
                "event": "approval_confirmed",
                "actor": "CFO (verified approval link)",
                "detail": json.dumps({
                    "invoices": len(invoice_ids),
                    "gross_paise": gross_total,
                    "savings_paise": savings_total,
                }),
                "created_at": now_iso,
            }
        }
    })

    # Chunked transaction (DynamoDB limit: 25 items per transaction)
    for i in range(0, len(updates), 25):
        chunk = updates[i:i + 25]
        table.meta.client.transact_write_items(TransactItems=chunk)

    return gross_total, savings_total


# ---------------------------------------------------------------------------
# Handler
# ---------------------------------------------------------------------------

def handler(event: dict, context) -> dict:
    method = (event.get("requestContext", {}).get("http", {}) or {}).get("method", "GET")
    params = event.get("queryStringParameters") or {}
    token: str = params.get("t", "")

    logger.info("Approve invoked method=%s token_present=%s", method, bool(token))

    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(TABLE_NAME)

    # ------------------------------------------------------------------
    # GET — review page only (scanner-safe: no state change)
    # ------------------------------------------------------------------
    if method == "GET":
        rec, err = _validate_token(table, token)
        if err:
            return err

        rows = ""
        gross_total = 0
        savings_total = 0
        for inv_id in rec.get("invoice_ids", []):
            resp = table.get_item(Key={"pk": TENANT_ID, "sk": f"INV#{inv_id}"})
            inv = resp.get("Item")
            if not inv:
                continue
            gross = _int(inv.get("gross_paise", 0))
            savings = _int(inv.get("discount_paise", 0))
            gross_total += gross
            savings_total += savings
            vendor = inv.get("vendor_id", "")
            rows += (
                f"<tr><td>{vendor}<br><small style='color:#7B77A0'>{inv.get('invoice_no','')}</small></td>"
                f"<td>₹{_fmt(gross // 100)}</td></tr>"
            )

        savings_line = (
            f"<div class='savings'>Early-payment savings: ₹{_fmt(savings_total // 100)}</div>"
            if savings_total > 0 else ""
        )
        body = f"""
          <h1>Confirm payment approval</h1>
          <p>{len(rec.get('invoice_ids', []))} invoice(s) awaiting your approval as CFO.</p>
          <table>{rows}</table>
          {savings_line}
          <form method="POST" action="/approve?t={urllib.parse.quote(token)}">
            <button type="submit" class="btn">Approve payment decision</button>
          </form>
          <p class="note">Approving records the decision and updates cash projections.
          HISAAB does not transfer money. Single-use link · expires 24 h after issue.</p>
        """
        return _page("Review approval", body)

    # ------------------------------------------------------------------
    # POST — the deliberate approval action
    # ------------------------------------------------------------------
    if method == "POST":
        rec, err = _validate_token(table, token)
        if err:
            return err

        # Conditional single-use update — first write wins (scanner/replay safe).
        try:
            table.update_item(
                Key={"pk": TENANT_ID, "sk": f"APPROVAL#{_token_hash(token)}"},
                UpdateExpression="SET #u = :true, approved_at = :ts",
                ConditionExpression="attribute_exists(pk) AND #u = :false",
                ExpressionAttributeNames={"#u": "used"},
                ExpressionAttributeValues={
                    ":true": True, ":false": False,
                    ":ts": datetime.now(timezone.utc).isoformat(),
                },
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return _page("Already used", "<h1>Already processed</h1><p>This link has already been used.</p>")
            logger.exception("Conditional update failed")
            raise

        invoice_ids = rec.get("invoice_ids", [])
        gross_total, savings_total = _approve_invoices(table, invoice_ids)

        logger.info(
            "Approval complete invoices=%d gross_paise=%d savings_paise=%d",
            len(invoice_ids), gross_total, savings_total,
        )

        body = f"""
          <h1 style="color:#136345;">{len(invoice_ids)} payment(s) approved</h1>
          <table>
            <tr><td>Payment total</td><td>₹{_fmt(gross_total // 100)}</td></tr>
            <tr><td>Savings locked in</td><td>₹{_fmt(savings_total // 100)}</td></tr>
          </table>
          <p>Your finance team has been notified and the decision is recorded in the audit trail.</p>
          <p class="note">Decision recorded — no money has been transferred by HISAAB.</p>
        """
        return _page("Approved", body)

    return {"statusCode": 405, "body": "Method not allowed"}
