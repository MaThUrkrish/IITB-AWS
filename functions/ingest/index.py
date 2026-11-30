"""
PaySmart CFO — Ingest Lambda
Triggered by EventBridge rule on S3 ObjectCreated events for the invoice bucket.
Calls Textract AnalyzeExpense, normalizes fields, writes Invoice + Vendor items to DynamoDB.
"""

import json
import logging
import math
import os
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TABLE_NAME = os.environ["TABLE_NAME"]
BUCKET_NAME = os.environ["BUCKET_NAME"]
CONFIDENCE_THRESHOLD = float(os.environ.get("TEXTRACT_CONFIDENCE_THRESHOLD", "80.0"))

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
textract = boto3.client("textract")

SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}

DATE_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %b %Y"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_field(fields: list, name: str) -> str:
    """Return the ValueDetection text for the first SummaryField whose Type.Text matches name."""
    return next(
        (
            f["ValueDetection"]["Text"]
            for f in fields
            if f.get("Type", {}).get("Text", "") == name
        ),
        "",
    )


def parse_date(raw: str) -> datetime | None:
    """Try each known date format; return a datetime or None."""
    raw = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def parse_amount_paise(raw: str) -> int:
    """
    Strip currency symbols / separators, convert to float, return floor(amount * 100) as paise.
    Returns 0 on failure.
    """
    cleaned = (
        raw.replace("₹", "")
           .replace("Rs.", "")
           .replace("INR", "")
           .replace(",", "")
           .strip()
    )
    try:
        return math.floor(float(cleaned) * 100)
    except ValueError:
        logger.warning("Could not parse amount: %r — defaulting to 0", raw)
        return 0


def min_confidence(expense_doc: dict) -> float:
    """Return the minimum confidence across all extracted SummaryFields."""
    confidences = [
        f.get("ValueDetection", {}).get("Confidence", 100.0)
        for f in expense_doc.get("SummaryFields", [])
    ]
    return min(confidences, default=100.0)


# ---------------------------------------------------------------------------
# Vendor look-up / creation
# ---------------------------------------------------------------------------

def find_vendor_by_gstin(gstin: str) -> dict | None:
    """Scan DynamoDB for a VENDOR item with the given GSTIN. Returns the item or None."""
    response = table.scan(
        FilterExpression=Attr("gstin").eq(gstin) & Attr("sk").begins_with("VENDOR#")
    )
    items = response.get("Items", [])
    return items[0] if items else None


def create_vendor(vendor_name: str, gstin: str, udyam_number: str) -> dict:
    """Create a new VENDOR item and return it."""
    vendor_id = str(uuid.uuid4())
    msme_type = "small" if udyam_number else "none"
    item = {
        "pk": "TENANT#t1",
        "sk": f"VENDOR#{vendor_id}",
        "vendor_id": vendor_id,
        "vendor_name": vendor_name,
        "gstin": gstin,
        "udyam_number": udyam_number,
        "msme_type": msme_type,
        "has_written_agreement": False,
        "created_at": datetime.utcnow().isoformat(),
        "tenant_id": "TENANT#t1",
    }
    table.put_item(Item=item)
    logger.info("Created new vendor %s (vendor_id=%s)", vendor_name, vendor_id)
    return item


def get_or_create_vendor(vendor_name: str, gstin: str, udyam_number: str) -> dict:
    """
    Look up vendor by GSTIN if present; otherwise create a new vendor record.
    If a Udyam number appears on the invoice, conservatively promote msme_type to 'small'.
    """
    vendor = None

    if gstin:
        vendor = find_vendor_by_gstin(gstin)

    if vendor is None:
        vendor = create_vendor(vendor_name, gstin, udyam_number)
    elif udyam_number and vendor.get("msme_type") == "none":
        # Udyam number present on invoice — conservative upgrade; human can correct.
        table.update_item(
            Key={"pk": vendor["pk"], "sk": vendor["sk"]},
            UpdateExpression="SET msme_type = :mt, udyam_number = :un",
            ExpressionAttributeValues={":mt": "small", ":un": udyam_number},
        )
        vendor["msme_type"] = "small"
        logger.info(
            "Updated vendor %s msme_type to 'small' (Udyam: %s)",
            vendor["vendor_id"],
            udyam_number,
        )

    return vendor


# ---------------------------------------------------------------------------
# Lambda handler
# ---------------------------------------------------------------------------

def handler(event: dict, context) -> dict:
    logger.info("Received event: %s", json.dumps(event))

    # 1. Extract bucket and key from EventBridge S3 ObjectCreated event.
    detail = event.get("detail", {})
    bucket = detail.get("bucket", {}).get("name", "")
    key = detail.get("object", {}).get("key", "")

    if not bucket or not key:
        logger.error("Could not extract bucket/key from event detail: %s", detail)
        return {"status": "error", "reason": "missing bucket or key"}

    # 2. Validate file extension (lowercase check).
    ext = "." + key.rsplit(".", 1)[-1].lower() if "." in key else ""
    if ext not in SUPPORTED_EXTENSIONS:
        logger.info("Skipping unsupported file type: %s (key=%s)", ext, key)
        return {"status": "skipped", "reason": f"unsupported extension: {ext}"}

    # 3. Call Textract AnalyzeExpense (synchronous — suitable for files < 5 MB).
    try:
        textract_response = textract.analyze_expense(
            Document={"S3Object": {"Bucket": bucket, "Name": key}}
        )
    except textract.exceptions.UnsupportedDocumentException:
        logger.warning("Textract: unsupported document format for key=%s", key)
        return {"status": "skipped", "reason": "UnsupportedDocumentException"}
    except textract.exceptions.InvalidS3ObjectException:
        logger.error("Textract: S3 object not found or not accessible: key=%s", key)
        return {"status": "error", "reason": "InvalidS3ObjectException"}
    except ClientError as exc:
        logger.error("Textract ClientError for key=%s: %s", key, exc)
        raise

    # 4. Parse Textract response.
    expense_docs = textract_response.get("ExpenseDocuments", [])
    if not expense_docs:
        logger.warning("No ExpenseDocuments in Textract response for key=%s", key)
        return {"status": "error", "reason": "no expense documents returned"}

    expense_doc = expense_docs[0]
    summary_fields = expense_doc.get("SummaryFields", [])

    raw_vendor_name    = get_field(summary_fields, "VENDOR_NAME")
    raw_invoice_no     = get_field(summary_fields, "INVOICE_RECEIPT_ID")
    raw_invoice_date   = get_field(summary_fields, "INVOICE_RECEIPT_DATE")
    raw_due_date       = get_field(summary_fields, "DUE_DATE")
    # Total amount DUE — never AMOUNT_PAID. A part-paid invoice's AMOUNT_PAID
    # is NOT the total due; substituting it would under-record liabilities.
    raw_total_due      = get_field(summary_fields, "AMOUNT_DUE") or get_field(summary_fields, "TOTAL")
    raw_amount_paid    = get_field(summary_fields, "AMOUNT_PAID")   # captured for review only
    raw_gstin          = get_field(summary_fields, "VENDOR_VAT_NUMBER")
    # NOTE: UDYAM_NUMBER is NOT a guaranteed standard Textract field; treat any
    # hit as a review hint, never as a verified MSME classification.
    raw_udyam          = get_field(summary_fields, "UDYAM_NUMBER")

    # 5. Normalize fields.
    vendor_name = raw_vendor_name.strip()
    invoice_no  = raw_invoice_no.strip().upper()
    gstin       = raw_gstin.upper().replace(" ", "")
    udyam_number = raw_udyam.strip()

    # Parse invoice date.
    invoice_date_dt = parse_date(raw_invoice_date)
    if invoice_date_dt is None and raw_invoice_date:
        logger.warning("Could not parse invoice_date %r for key=%s", raw_invoice_date, key)

    # Parse due date — fall back to today + 30 days if unparseable.
    due_date_dt = parse_date(raw_due_date)
    if due_date_dt is None:
        logger.warning(
            "Could not parse due_date %r for key=%s — defaulting to today + 30 days",
            raw_due_date,
            key,
        )
        due_date_dt = datetime.utcnow() + timedelta(days=30)

    invoice_date_str = invoice_date_dt.strftime("%Y-%m-%d") if invoice_date_dt else ""
    due_date_str     = due_date_dt.strftime("%Y-%m-%d")

    # Net days (invoice → due).
    if invoice_date_dt:
        net_days = max(0, (due_date_dt - invoice_date_dt).days)
    else:
        net_days = 30

    gross_paise = parse_amount_paise(raw_total_due)
    confidence  = min_confidence(expense_doc)

    # Review policy: low overall confidence, missing total, or a Udyam hint
    # from a non-standard field all require human confirmation.
    needs_review = (
        gross_paise <= 0
        or confidence < CONFIDENCE_THRESHOLD
        or bool(raw_udyam)
    )

    logger.info(
        "Parsed invoice: vendor=%r invoice_no=%r due=%s gross_paise=%d confidence=%.1f needs_review=%s",
        vendor_name, invoice_no, due_date_str, gross_paise, confidence, needs_review,
    )

    # 6. Look up or create vendor.
    vendor = get_or_create_vendor(vendor_name, gstin, udyam_number)
    vendor_id       = vendor["vendor_id"]
    vendor_msme_type = vendor["msme_type"]

    # 7. Write Invoice item to DynamoDB.
    invoice_id = str(uuid.uuid4())

    invoice_item = {
        "pk": "TENANT#t1",
        "sk": f"INV#{invoice_id}",
        "invoice_id": invoice_id,
        "vendor_id": vendor_id,
        "invoice_no": invoice_no or f"UNKNOWN-{invoice_id[:8]}",
        "invoice_date": invoice_date_str,
        "due_date": due_date_str,
        "gross_paise": Decimal(str(gross_paise)),
        "discount_pct": Decimal("0"),   # Textract doesn't extract discount terms; human enters later
        "discount_days": 0,
        "net_days": net_days,
        "msme_status": vendor_msme_type,
        "status": "pending",
        "s3_key": key,
        "textract_confidence": Decimal(str(round(confidence, 2))),
        "needs_review": needs_review,
        "amount_paid_paise": Decimal(str(parse_amount_paise(raw_amount_paid))) if raw_amount_paid else Decimal("0"),
        "udyam_raw": raw_udyam,          # review hint only — not a verified classification
        "created_at": datetime.utcnow().isoformat(),
        "tenant_id": "TENANT#t1",
    }

    table.put_item(Item=invoice_item)
    logger.info("Written invoice item: invoice_id=%s vendor_id=%s", invoice_id, vendor_id)

    # 8. Return summary.
    return {
        "status": "ok",
        "invoice_id": invoice_id,
        "vendor_id": vendor_id,
        "invoice_no": invoice_item["invoice_no"],
        "gross_paise": gross_paise,
        "due_date": due_date_str,
        "msme_status": vendor_msme_type,
        "textract_confidence": float(confidence),
    }
