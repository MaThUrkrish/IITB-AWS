"""
HISAAB — Engine Function (cloud)
================================
Runs the deterministic payment planner against DynamoDB data and writes the
frozen facts JSON for the narrate step.

Uses the SAME shared dataclasses and planner as the local server
(engine/planner.py) — one engine, one behaviour, everywhere.
"""

import json
import logging
import os
import sys
from datetime import date as Date, datetime, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key, Attr
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Make the bundled engine package importable in the Lambda task root.
_TASK_DIR = "/var/task"
if _TASK_DIR not in sys.path:
    sys.path.insert(0, _TASK_DIR)

from engine.planner import Invoice, Vendor, CashSnapshot, plan  # noqa: E402

TABLE_NAME = os.environ["TABLE_NAME"]


# ---------------------------------------------------------------------------
# DynamoDB helpers
# ---------------------------------------------------------------------------

def _int(value) -> int:
    """DynamoDB Decimal → int."""
    return int(value) if isinstance(value, Decimal) else int(value)


def _date(value) -> Date:
    return Date.fromisoformat(value)


def _load_invoices(table, tenant_id: str) -> list[Invoice]:
    """All pending INV# items mapped to the SHARED planner Invoice shape."""
    invoices: list[Invoice] = []
    kwargs = {
        "KeyConditionExpression": Key("pk").eq(tenant_id) & Key("sk").begins_with("INV#"),
        "FilterExpression": Attr("status").eq("pending"),
    }
    while True:
        resp = table.query(**kwargs)
        for item in resp.get("Items", []):
            vendor_msme = item.get("msme_status", "none")
            invoices.append(Invoice(
                invoice_id=item["sk"].removeprefix("INV#"),
                vendor_id=item.get("vendor_id", ""),
                invoice_no=item.get("invoice_no", ""),
                invoice_date=_date(item["invoice_date"]) if item.get("invoice_date") else _date(item["due_date"]),
                due_date=_date(item["due_date"]),
                gross_paise=_int(item["gross_paise"]),
                discount_pct=float(item.get("discount_pct", 0)),
                discount_days=_int(item.get("discount_days", 0)),
                net_days=_int(item.get("net_days", 30)),
                msme_status=vendor_msme,
                status=item["status"],
            ))
        last = resp.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last

    logger.info("Loaded %d pending invoices", len(invoices))
    return invoices


def _load_vendors(table, tenant_id: str) -> dict[str, Vendor]:
    """All VENDOR# items mapped to the SHARED planner Vendor shape."""
    vendors: dict[str, Vendor] = {}
    kwargs = {
        "KeyConditionExpression": Key("pk").eq(tenant_id) & Key("sk").begins_with("VENDOR#"),
    }
    while True:
        resp = table.query(**kwargs)
        for item in resp.get("Items", []):
            vid = item["sk"].removeprefix("VENDOR#")
            vendors[vid] = Vendor(
                vendor_id=vid,
                name=item.get("name", vid),
                msme_type=item.get("msme_type", "none"),
                has_written_agreement=bool(item.get("has_written_agreement", False)),
                activity_type=item.get("activity_type", ""),
            )
        last = resp.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last

    logger.info("Loaded %d vendors", len(vendors))
    return vendors


def _load_cash(table, tenant_id: str) -> CashSnapshot:
    """Latest CASH# snapshot (exact date preferred, else most recent)."""
    raise_for_date = None
    # Most recent snapshot by sk descending (sk encodes ISO date).
    resp = table.query(
        KeyConditionExpression=Key("pk").eq(tenant_id) & Key("sk").begins_with("CASH#"),
        ScanIndexForward=False,
        Limit=1,
    )
    items = resp.get("Items", [])
    if not items:
        raise ValueError(f"No cash snapshot found for tenant {tenant_id}")
    item = items[0]
    return CashSnapshot(
        balance_paise=_int(item["balance_paise"]),
        buffer_paise=_int(item.get("buffer_paise", 0)),
    )


# ---------------------------------------------------------------------------
# Main handler
# ---------------------------------------------------------------------------

def handler(event: dict, context) -> dict:
    tenant_id: str = event["tenant_id"]
    date_str: str = event["date"]

    logger.info("Engine start tenant=%s date=%s", tenant_id, date_str)

    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(TABLE_NAME)

    try:
        invoices = _load_invoices(table, tenant_id)
        vendors = _load_vendors(table, tenant_id)
        cash = _load_cash(table, tenant_id)
    except (ClientError, ValueError):
        logger.exception("Failed to load data from DynamoDB")
        raise

    try:
        result = plan(invoices, vendors, cash, _date(date_str))
    except Exception:
        logger.exception("Planner raised an exception")
        raise

    facts: dict = result.facts
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        table.update_item(
            Key={"pk": tenant_id, "sk": f"BRIEF#{date_str}"},
            UpdateExpression=(
                "SET facts_json = :fj, engine_version = :ev, engine_ran_at = :ts, "
                "facts_validated = :v"
            ),
            ExpressionAttributeValues={
                ":fj": json.dumps(facts),
                ":ev": facts.get("engine_version", "unknown"),
                ":ts": now_iso,
                ":v": True,
            },
        )
    except ClientError:
        logger.exception("DynamoDB update_item (facts) failed")
        raise

    summary = {
        "total_savings_rupees": facts.get("total_savings_rupees", 0),
        "compliance_flags": facts.get("compliance_flags", 0),
        "pay_today_count": facts.get("pay_today_count", 0),
        "closing_available_rupees": facts.get("closing_available_rupees", 0),
    }
    logger.info("Engine done tenant=%s date=%s summary=%s", tenant_id, date_str, summary)

    return {
        "tenant_id": tenant_id,
        "date": date_str,
        "facts_summary": summary,
    }
