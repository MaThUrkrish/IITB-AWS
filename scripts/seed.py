"""
Seed DynamoDB table `paysmart` with realistic Mumbai mid-market sample data.

Usage:
    python seed.py              # writes to DynamoDB
    python seed.py --dry-run    # prints items without writing
"""

import argparse
import os
import uuid
from datetime import date, datetime
from decimal import Decimal

import boto3

TABLE_NAME = os.environ.get("TABLE_NAME", "paysmart")
AWS_REGION = os.environ.get("AWS_DEFAULT_REGION", "ap-south-1")


# ---------------------------------------------------------------------------
# Vendor definitions
# ---------------------------------------------------------------------------

vendors = [
    {
        "pk": "TENANT#t1",
        "sk": "VENDOR#V001",
        "vendor_id": "V001",
        "name": "Sharma Steel Suppliers",
        "msme_type": "small",
        "has_written_agreement": True,
        "gstin": "27AABCS1234D1Z5",
    },
    {
        "pk": "TENANT#t1",
        "sk": "VENDOR#V002",
        "vendor_id": "V002",
        "name": "Patel Packaging Pvt Ltd",
        "msme_type": "micro",
        "has_written_agreement": False,
        "gstin": "27AABCP5678E2Z6",
    },
    {
        "pk": "TENANT#t1",
        "sk": "VENDOR#V003",
        "vendor_id": "V003",
        "name": "Reliance Industrial Gases",
        "msme_type": "none",
        "has_written_agreement": False,
        "gstin": "27AAACR0054A1ZK",
    },
    {
        "pk": "TENANT#t1",
        "sk": "VENDOR#V004",
        "vendor_id": "V004",
        "name": "Kumar Logistics Express",
        "msme_type": "small",
        "has_written_agreement": False,
        "gstin": "27AABCK7890F3Z7",
    },
    {
        "pk": "TENANT#t1",
        "sk": "VENDOR#V005",
        "vendor_id": "V005",
        "name": "TechnoFab Engineering",
        "msme_type": "medium",
        "has_written_agreement": True,
        "gstin": "27AABCT3456G4Z8",
    },
]


def build_invoice(
    nnn: str,
    vendor_id: str,
    msme_type: str,
    invoice_date: date,
    due_date: date,
    gross_paise: int,
    discount_pct: float,
    discount_days: int,
    net_days: int,
) -> dict:
    inv_uuid = uuid.uuid4()
    return {
        "pk": "TENANT#t1",
        "sk": f"INV#{inv_uuid}",
        "invoice_id": str(inv_uuid),
        "vendor_id": vendor_id,
        "invoice_no": f"INV-2024-{nnn}",
        "invoice_date": invoice_date.isoformat(),
        "due_date": due_date.isoformat(),
        "gross_paise": Decimal(str(gross_paise)),
        "discount_pct": Decimal(str(discount_pct)),
        "discount_days": Decimal(str(discount_days)),
        "net_days": Decimal(str(net_days)),
        "msme_status": msme_type,
        "status": "pending",
        "s3_key": f"invoices/sample/INV-2024-{nnn}.pdf",
        "created_at": datetime.now().isoformat(),
    }


def build_invoices(today: date) -> list:
    from datetime import timedelta

    td = timedelta

    return [
        # INV001 — V002 micro, no agreement → 15-day deadline, URGENT (due in 2 days)
        build_invoice(
            "001", "V002", "micro",
            invoice_date=today - td(days=13),
            due_date=today + td(days=2),
            gross_paise=8500000,
            discount_pct=0.0,
            discount_days=0,
            net_days=15,
        ),
        # INV002 — V001 small, with agreement → 45-day deadline, due in 5 days
        build_invoice(
            "002", "V001", "small",
            invoice_date=today - td(days=40),
            due_date=today + td(days=5),
            gross_paise=12000000,
            discount_pct=1.5,
            discount_days=7,
            net_days=45,
        ),
        # INV003 — V003 non-MSME, 2% discount/10 days → APR ~37.24% → PAY_EARLY_DISCOUNT
        build_invoice(
            "003", "V003", "none",
            invoice_date=today - td(days=5),
            due_date=today + td(days=25),
            gross_paise=20000000,
            discount_pct=2.0,
            discount_days=10,
            net_days=30,
        ),
        # INV004 — V004 small, no agreement → 15-day deadline, due in 5 days
        build_invoice(
            "004", "V004", "small",
            invoice_date=today - td(days=10),
            due_date=today + td(days=5),
            gross_paise=4500000,
            discount_pct=0.0,
            discount_days=0,
            net_days=15,
        ),
        # INV005 — V003 non-MSME, 1% discount/7 days → APR ~26.3% → gate 2
        build_invoice(
            "005", "V003", "none",
            invoice_date=today - td(days=2),
            due_date=today + td(days=28),
            gross_paise=35000000,
            discount_pct=1.0,
            discount_days=7,
            net_days=30,
        ),
        # INV006 — V005 medium, 0.5% discount/5 days → APR ~8.9% < 15% hurdle → PAY_SCHEDULED
        build_invoice(
            "006", "V005", "medium",
            invoice_date=today - td(days=15),
            due_date=today + td(days=15),
            gross_paise=18000000,
            discount_pct=0.5,
            discount_days=5,
            net_days=30,
        ),
        # INV007 — V001 small, 2.5% discount/10 days → APR ~21%
        build_invoice(
            "007", "V001", "small",
            invoice_date=today - td(days=3),
            due_date=today + td(days=42),
            gross_paise=9500000,
            discount_pct=2.5,
            discount_days=10,
            net_days=45,
        ),
        # INV008 — V002 micro, no agreement → compliance approaching
        build_invoice(
            "008", "V002", "micro",
            invoice_date=today - td(days=8),
            due_date=today + td(days=7),
            gross_paise=3000000,
            discount_pct=0.0,
            discount_days=0,
            net_days=15,
        ),
        # INV009 — V003 non-MSME, large scheduled
        build_invoice(
            "009", "V003", "none",
            invoice_date=today - td(days=20),
            due_date=today + td(days=10),
            gross_paise=50000000,
            discount_pct=0.0,
            discount_days=0,
            net_days=30,
        ),
        # INV010 — V004 small, no agreement → OVERDUE on MSMED
        build_invoice(
            "010", "V004", "small",
            invoice_date=today - td(days=12),
            due_date=today + td(days=3),
            gross_paise=2200000,
            discount_pct=0.0,
            discount_days=0,
            net_days=15,
        ),
        # INV011 — V005 medium, 1.8% discount/10 days → APR ~27%
        build_invoice(
            "011", "V005", "medium",
            invoice_date=today - td(days=7),
            due_date=today + td(days=23),
            gross_paise=15000000,
            discount_pct=1.8,
            discount_days=10,
            net_days=30,
        ),
        # INV012 — V003 non-MSME, scheduled
        build_invoice(
            "012", "V003", "none",
            invoice_date=today - td(days=1),
            due_date=today + td(days=29),
            gross_paise=7500000,
            discount_pct=0.0,
            discount_days=0,
            net_days=30,
        ),
    ]


def build_cash_snapshot(today: date) -> dict:
    return {
        "pk": "TENANT#t1",
        "sk": f"CASH#{today.isoformat()}",
        "balance_paise": Decimal("150000000"),   # ₹15,00,000
        "buffer_paise": Decimal("30000000"),      # ₹3,00,000
        "snapshot_date": today.isoformat(),
    }


def print_summary() -> None:
    print()
    print("✅ PaySmart seed data loaded")
    print("   Vendors:  5")
    print("   Invoices: 12")
    print("   Cash:     ₹15,00,000 (buffer ₹3,00,000)")
    print()
    print("Scenario highlights:")
    print("   🔴 2 MSME compliance flags (within 7 days)")
    print("   💰 3 early-payment discount opportunities")
    print("   📅 7 scheduled payments")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PaySmart DynamoDB table")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print items without writing to DynamoDB",
    )
    args = parser.parse_args()

    today = date.today()
    invoices = build_invoices(today)
    cash = build_cash_snapshot(today)

    all_items = vendors + invoices + [cash]

    if args.dry_run:
        import json

        print(f"=== DRY RUN — {len(all_items)} items (not written) ===\n")
        for item in all_items:
            # Convert Decimal to float for pretty-printing only
            printable = {
                k: float(v) if isinstance(v, Decimal) else v
                for k, v in item.items()
            }
            print(json.dumps(printable, indent=2, default=str))
        print_summary()
        return

    dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
    table = dynamodb.Table(TABLE_NAME)

    with table.batch_writer() as batch:
        for item in all_items:
            batch.put_item(Item=item)

    print_summary()


if __name__ == "__main__":
    main()
