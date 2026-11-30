"""
HISAAB — Narrate Function
=========================
Bedrock generates prose ONLY from pre-computed engine facts. Numbers are never
touched by the LLM: every numeric claim in the generated narrative is validated
against the allowed-fact set; on failure we retry once, then fall back to the
deterministic Jinja2 template.

Validator design notes (fixes the known weaknesses of the previous version):
  * Sentence-ending full stops are NOT read as decimal points — the numeric
    pattern requires digits after the dot (`37.` is the number 37, `37.24`).
  * All equivalent numeric representations are normalised through Decimal
    (e.g. 24500 == 24,500 == 24500.0).
  * The allowed set is built from ACTUAL JSON leaf values plus numeric parts of
    date strings — never by scanning serialised JSON text (which would turn
    structural numerals into an uncontrolled bypass).
  * Negative amounts validate by magnitude; the sign belongs to prose.
  * Failure logs never contain facts or narrative content.
"""

import hashlib
import json
import logging
import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

import boto3
from botocore.exceptions import ClientError
from jinja2 import Template

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
TABLE_NAME = os.environ["TABLE_NAME"]
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "ap.amazon.nova-pro-v1:0")
GUARDRAIL_ID = os.environ.get("GUARDRAIL_ID", "")
GUARDRAIL_VERSION = os.environ.get("GUARDRAIL_VERSION", "DRAFT")

# Bedrock facts minimisation: these keys never leave the system (they are
# either identifiers the briefing does not need, or internal bookkeeping).
REDACTED_KEYS = {"invoice_id", "vendor_id", "engine_version"}

# ---------------------------------------------------------------------------
# Bedrock system prompt
# ---------------------------------------------------------------------------
SYSTEM = (
    "You are a finance analyst writing a 120-word morning briefing for an Indian CFO.\n"
    "STRICT RULES:\n"
    "1. Use ONLY numbers present in the FACTS JSON. Never compute, sum, convert, or estimate.\n"
    "2. If a number is not in FACTS, do not mention it.\n"
    "3. No investment, tax or legal advice. State compliance flags as reminders to verify with your CA.\n"
    "4. Tone: crisp, respectful, Hinglish-friendly English. No emoji. No preamble.\n"
    "5. Structure: cash position → discount actions with savings → MSME deadlines → one clear ask.\n"
    "6. Output plain text only. 120 words maximum."
)

# ---------------------------------------------------------------------------
# Jinja2 fallback template (deterministic; numbers only from facts)
# ---------------------------------------------------------------------------
_TEMPLATE_SRC = """\
Good morning. As of {{ as_of }}, available cash is ₹{{ available_rupees | int }} \
(after ₹{{ buffer_rupees | int }} buffer).
{% if pay_today_count > 0 %}
Action today: {{ pay_today_count }} payment(s) totalling ₹{{ pay_today_total_rupees | int }}, \
saving ₹{{ total_savings_rupees | int }} in early-payment discounts.
{% endif %}
{% if closing_available_rupees is defined %}
After these actions, projected cash is ₹{{ closing_available_rupees | int }}.
{% endif %}
{% if compliance_flags > 0 %}
{{ compliance_flags }} MSME invoice(s) approaching statutory deadline — please verify with your CA.
{% endif %}
Approve recommended payments using the link below.\
"""

_JINJA_TEMPLATE = Template(_TEMPLATE_SRC)


def render_template(facts: dict) -> str:
    """Render the Jinja2 fallback narrative from facts, tolerating missing keys."""
    context = {
        "as_of": facts.get("as_of", "today"),
        "available_rupees": facts.get("available_rupees", facts.get("opening_available_rupees", 0)),
        "buffer_rupees": facts.get("buffer_rupees", 0),
        "pay_today_count": facts.get("pay_today_count", 0),
        "pay_today_total_rupees": facts.get("pay_today_total_rupees", 0),
        "total_savings_rupees": facts.get("total_savings_rupees", 0),
        "closing_available_rupees": facts.get("closing_available_rupees"),
        "compliance_flags": facts.get("compliance_flags", 0),
    }
    return _JINJA_TEMPLATE.render(**context).strip()


# ---------------------------------------------------------------------------
# Numeric validator
# ---------------------------------------------------------------------------

# Numbers with OPTIONAL decimal part that REQUIRES a following digit — so a
# sentence-ending full stop can never glue onto the number.
_NUM_TOKEN_RE = re.compile(
    r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?"   # Indian / western grouped: 1,23,456.5
    r"|\d+\.\d+"                          # decimals: 37.24
    r"|\d+"                               # plain integers: 24500
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _dec(text: str):
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def numbers_in(text: str) -> set:
    """
    Every numeric token in *text* as normalised Decimals.
    Grouping commas are stripped only from inside tokens (never globally, so
    prose like '2, 3 and 5' still yields 2, 3, 5 — no fake mega-numbers).
    """
    found = set()
    for token in _NUM_TOKEN_RE.findall(text):
        d = _dec(token.replace(",", ""))
        if d is not None:
            found.add(d)
    return found


def _allowed_from_value(value, allowed: set) -> None:
    """Recursively add allowed numbers from actual JSON values."""
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float, Decimal)):
        d = Decimal(str(value))
        allowed.add(d)
        if d < 0:
            allowed.add(-d)          # magnitude validates; sign lives in prose
        return
    if isinstance(value, str):
        if _DATE_RE.match(value):    # numeric parts of dates: 2026, 11, 30
            for part in value.split("-"):
                d = _dec(part)
                if d is not None:
                    allowed.add(d)
            return
        d = _dec(value.replace(",", ""))
        if d is not None:            # preformatted numeric display strings
            allowed.add(d)
            if d < 0:
                allowed.add(-d)
        return
    if isinstance(value, dict):
        for k, v in value.items():
            _allowed_from_value(v, allowed)
        return
    if isinstance(value, (list, tuple)):
        for v in value:
            _allowed_from_value(v, allowed)


def build_allowed_set(facts: dict) -> set:
    """Allowed numeric set from the facts object's real values (never a JSON-text scan)."""
    allowed: set = set()
    _allowed_from_value(_redact(facts), allowed)
    return allowed


def _redact(facts: dict) -> dict:
    """Strip identifier keys the narrative never needs (facts minimisation)."""
    def clean(obj):
        if isinstance(obj, dict):
            return {k: clean(v) for k, v in obj.items() if k not in REDACTED_KEYS}
        if isinstance(obj, list):
            return [clean(v) for v in obj]
        return obj
    return clean(facts)


def validate_narrative(narrative: str, facts: dict) -> tuple[bool, set]:
    """Return (passed, invented_numbers). Unknown numeric claims are rejected."""
    allowed = build_allowed_set(facts)
    claimed = numbers_in(narrative)
    invented = {c for c in claimed if c not in allowed}
    return len(invented) == 0, invented


# ---------------------------------------------------------------------------
# Bedrock call
# ---------------------------------------------------------------------------

def _facts_for_llm(facts: dict) -> dict:
    return _redact(facts)


def _build_converse_kwargs(facts: dict) -> dict:
    user_text = f"FACTS:\n{json.dumps(_facts_for_llm(facts), indent=2)}\n\nWrite the morning briefing."
    kwargs: dict = {
        "modelId": BEDROCK_MODEL_ID,
        "system": [{"text": SYSTEM}],
        "messages": [{"role": "user", "content": [{"text": user_text}]}],
        "inferenceConfig": {"temperature": 0.0, "maxTokens": 400},
    }
    if GUARDRAIL_ID:
        kwargs["guardrailConfig"] = {
            "guardrailIdentifier": GUARDRAIL_ID,
            "guardrailVersion": GUARDRAIL_VERSION,
            "trace": "enabled",
        }
    return kwargs


def call_bedrock(facts: dict) -> str:
    """Call Bedrock Converse API and return the generated text."""
    bedrock = boto3.client("bedrock-runtime")
    kwargs = _build_converse_kwargs(facts)
    response = bedrock.converse(**kwargs)
    return response["output"]["message"]["content"][0]["text"]


# ---------------------------------------------------------------------------
# Main handler
# ---------------------------------------------------------------------------

def handler(event: dict, context) -> dict:
    tenant_id: str = event["tenant_id"]
    date: str = event["date"]
    use_template: bool = event.get("use_template", False)

    logger.info("Narrate start tenant=%s date=%s use_template=%s", tenant_id, date, use_template)

    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(TABLE_NAME)

    # ------------------------------------------------------------------
    # 1. Read facts from DynamoDB
    # ------------------------------------------------------------------
    try:
        resp = table.get_item(Key={"pk": tenant_id, "sk": f"BRIEF#{date}"})
    except ClientError:
        logger.exception("DynamoDB get_item failed")
        raise

    item = resp.get("Item")
    if not item:
        raise ValueError(f"No briefing item found for {tenant_id} / BRIEF#{date}")

    facts_json_raw = item.get("facts_json")
    if not facts_json_raw:
        raise ValueError("facts_json field missing from briefing item")

    facts: dict = json.loads(facts_json_raw)

    # ------------------------------------------------------------------
    # 2. Cache check (SHA-256 of canonicalised facts)
    # ------------------------------------------------------------------
    facts_hash = hashlib.sha256(
        json.dumps(facts, sort_keys=True).encode()
    ).hexdigest()

    if item.get("narrative_hash") == facts_hash and item.get("narrative"):
        logger.info("Cache hit for tenant=%s date=%s — returning cached narrative", tenant_id, date)
        return {
            "tenant_id": tenant_id,
            "date": date,
            "narrative": item["narrative"],
            "used_fallback": item.get("used_fallback", False),
        }

    # ------------------------------------------------------------------
    # 3. Generate narrative (Bedrock with validation, or forced template)
    # ------------------------------------------------------------------
    used_fallback = False
    validated = False
    narrative = ""

    if use_template:
        logger.info("use_template=True — skipping Bedrock, rendering Jinja2")
        narrative = render_template(facts)
        used_fallback = True
        validated = True   # deterministic by construction
    else:
        for attempt in range(1, 3):  # up to 2 attempts
            try:
                candidate = call_bedrock(facts)
            except ClientError:
                logger.exception("Bedrock call failed on attempt %d", attempt)
                raise

            passed, invented = validate_narrative(candidate, facts)
            if passed:
                logger.info("Validation passed on attempt %d", attempt)
                narrative = candidate
                validated = True
                break
            # Log only counts/shapes — never narrative or facts content.
            logger.warning(
                "Validation FAILED on attempt %d — %d unknown numeric claim(s), falling back per policy",
                attempt, len(invented),
            )

        if not narrative:
            logger.warning("Bedrock unavailable or invalid — using deterministic Jinja2 fallback")
            narrative = render_template(facts)
            used_fallback = True
            validated = True   # deterministic by construction

    # ------------------------------------------------------------------
    # 4. Persist to DynamoDB
    # ------------------------------------------------------------------
    try:
        table.update_item(
            Key={"pk": tenant_id, "sk": f"BRIEF#{date}"},
            UpdateExpression=(
                "SET narrative = :n, model_id = :m, narrative_hash = :h, "
                "used_fallback = :uf, validated = :v, narrated_at = :ts"
            ),
            ExpressionAttributeValues={
                ":n": narrative,
                ":m": "jinja2-fallback" if used_fallback else BEDROCK_MODEL_ID,
                ":h": facts_hash,
                ":uf": used_fallback,
                ":v": validated,
                ":ts": datetime.utcnow().isoformat(),
            },
        )
    except ClientError:
        logger.exception("DynamoDB update_item failed")
        raise

    logger.info(
        "Narrate done tenant=%s date=%s used_fallback=%s validated=%s",
        tenant_id, date, used_fallback, validated,
    )

    return {
        "tenant_id": tenant_id,
        "date": date,
        "narrative": narrative,
        "used_fallback": used_fallback,
        "validated": validated,
    }
