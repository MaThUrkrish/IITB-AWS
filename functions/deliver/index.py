"""
deliver/index.py
Lambda: sends the PaySmart CFO morning briefing via SES.
Triggered by Step Functions with:
  {"tenant_id": "TENANT#t1", "date": "YYYY-MM-DD", "error_mode": false}
"""

import hashlib
import json
import logging
import os
import secrets
import time
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TABLE_NAME = os.environ["TABLE_NAME"]
FROM_EMAIL = os.environ["FROM_EMAIL"]
CFO_EMAIL = os.environ["CFO_EMAIL"]
APPROVE_API_URL = os.environ["APPROVE_API_URL"].rstrip("/")


def _token_hash(token: str) -> str:
    """Only the SHA-256 hash is stored — the raw token never sits in the table."""
    return hashlib.sha256(token.encode()).hexdigest()

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

ses = boto3.client("ses")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _send_error_email(date_str: str) -> None:
    """Send a minimal fallback email when error_mode is True."""
    subject = f"PaySmart | Briefing error — {date_str}"
    body_text = (
        "PaySmart encountered an error generating today's briefing. "
        "Please check your payment dashboard."
    )
    ses.send_email(
        Source=FROM_EMAIL,
        Destination={"ToAddresses": [CFO_EMAIL]},
        Message={
            "Subject": {"Data": subject, "Charset": "UTF-8"},
            "Body": {
                "Text": {"Data": body_text, "Charset": "UTF-8"},
                "Html": {
                    "Data": f"<p>{body_text}</p>",
                    "Charset": "UTF-8",
                },
            },
        },
    )
    logger.info("Fallback error email sent for date=%s", date_str)


def _get_brief(tenant_id: str, date_str: str) -> dict:
    """Fetch the BRIEF item from DynamoDB."""
    response = table.get_item(
        Key={"pk": tenant_id, "sk": f"BRIEF#{date_str}"}
    )
    item = response.get("Item")
    if not item:
        raise ValueError(
            f"No brief found for tenant={tenant_id} date={date_str}"
        )
    return item


def _extract_invoice_ids(facts: dict) -> list:
    """
    Pull invoice IDs from the engine's FLAT recommendations list (facts.recommendations),
    taking only the actions that need approval today:
      Gate 1 — PAY_MSME_COMPLIANCE
      Gate 2 — PAY_EARLY_DISCOUNT
    Gate 3 scheduled payments ride to their due dates and are not part of the link.
    """
    ids = []
    for rec in facts.get("recommendations", []):
        if rec.get("action") in ("PAY_MSME_COMPLIANCE", "PAY_EARLY_DISCOUNT"):
            inv_id = rec.get("invoice_id")
            if inv_id:
                ids.append(inv_id)
    return ids


def _store_approval(tenant_id: str, token: str, invoice_ids: list) -> None:
    """Write the APPROVAL item keyed by the token HASH (raw token never stored)."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ttl = int(time.time()) + 86400  # 24 hours

    table.put_item(
        Item={
            "pk": tenant_id,
            "sk": f"APPROVAL#{_token_hash(token)}",
            "invoice_ids": invoice_ids,
            "ttl": ttl,
            "used": False,
            "created_at": now_iso,
        }
    )
    # Log only the first 8 characters — never the full token.
    logger.info(
        "Approval item stored: tenant=%s token_prefix=%s invoice_count=%d",
        tenant_id,
        token[:8],
        len(invoice_ids),
    )


def _build_html(narrative: str, approve_url: str, date_str: str, savings_rupees: str) -> str:
    """Load the email template and substitute placeholders."""
    template_path = "/var/task/templates/email.html"
    with open(template_path, encoding="utf-8") as fh:
        html = fh.read()

    html = html.replace("{{NARRATIVE}}", narrative)
    html = html.replace("{{APPROVE_URL}}", approve_url)
    html = html.replace("{{DATE}}", date_str)
    html = html.replace("{{SAVINGS_RUPEES}}", savings_rupees)
    return html


def _update_brief_sent(tenant_id: str, date_str: str, token_prefix: str) -> None:
    """Mark the brief as email-sent in DynamoDB."""
    now_iso = datetime.now(timezone.utc).isoformat()
    table.update_item(
        Key={"pk": tenant_id, "sk": f"BRIEF#{date_str}"},
        UpdateExpression=(
            "SET email_sent = :sent, "
            "email_sent_at = :ts, "
            "approval_token_prefix = :prefix"
        ),
        ExpressionAttributeValues={
            ":sent": True,
            ":ts": now_iso,
            ":prefix": token_prefix,
        },
    )


# ---------------------------------------------------------------------------
# Handler
# ---------------------------------------------------------------------------

def handler(event: dict, context) -> dict:
    tenant_id: str = event["tenant_id"]
    date_str: str = event["date"]
    error_mode: bool = bool(event.get("error_mode", False))

    logger.info(
        "deliver invoked: tenant=%s date=%s error_mode=%s",
        tenant_id,
        date_str,
        error_mode,
    )

    try:
        # ── Error-mode: send fallback email and return early ──────────────
        if error_mode:
            _send_error_email(date_str)
            return {
                "tenant_id": tenant_id,
                "date": date_str,
                "email_sent": True,
                "error_mode": True,
                "approve_url_domain": APPROVE_API_URL,
            }

        # ── Normal mode ───────────────────────────────────────────────────

        # 1. Fetch brief from DynamoDB
        brief = _get_brief(tenant_id, date_str)
        narrative: str = brief["narrative"]
        facts_json: str = brief.get("facts_json", "{}")
        facts: dict = json.loads(facts_json) if isinstance(facts_json, str) else facts_json

        # 2. Generate approval token (URL-safe, ~43 chars)
        token = secrets.token_urlsafe(32)

        # 3. Extract invoice IDs and store approval item
        invoice_ids = _extract_invoice_ids(facts)
        _store_approval(tenant_id, token, invoice_ids)

        # 4. Build approve URL
        approve_url = f"{APPROVE_API_URL}/approve?t={token}"

        # 5–6. Build HTML from template
        savings_rupees = str(facts.get("total_savings_rupees", "0"))
        html_body = _build_html(narrative, approve_url, date_str, savings_rupees)

        # 7. Send via SES
        subject = f"PaySmart | Aaj ke payments \u2014 {date_str} | Action needed"
        ses.send_email(
            Source=FROM_EMAIL,
            Destination={"ToAddresses": [CFO_EMAIL]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Html": {"Data": html_body, "Charset": "UTF-8"},
                    "Text": {"Data": narrative, "Charset": "UTF-8"},
                },
            },
        )
        logger.info("SES email sent: tenant=%s date=%s", tenant_id, date_str)

        # 8. Mark brief as sent
        _update_brief_sent(tenant_id, date_str, token[:8])

        return {
            "tenant_id": tenant_id,
            "date": date_str,
            "email_sent": True,
            "approve_url_domain": APPROVE_API_URL,
        }

    except Exception:
        logger.exception(
            "deliver failed: tenant=%s date=%s", tenant_id, date_str
        )
        raise
