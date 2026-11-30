# HISAAB — AWS Deployment Guide

> **Honest status: nothing is deployed from this environment.** There are no
> AWS credentials here, so no deployment, cost, or live-integration claims are
> made. This document contains the exact steps for an operator with
> credentials, so the deployed product can be reached in one session.

## 0. Preconditions

```bash
aws configure                       # credentials with admin-ish rights in ap-south-1
sam --version                       # AWS SAM CLI (not available in the build sandbox)
node -v                             # ≥ 20
python -V                           # ≥ 3.12
```

Region target: **ap-south-1 (Mumbai)**. Verify Bedrock model access
(Nova/required inference profile) and SES before committing to a demo date.

## 1. SSM prerequisites (template reads these at deploy time)

```bash
aws ssm put-parameter --name /paysmart/guardrail_id     --type String --value "<guardrail-id-or-dummy>"
aws ssm put-parameter --name /paysmart/guardrail_version --type String --value "DRAFT"
aws ssm put-parameter --name /paysmart/from_email       --type String --value "briefings@yourdomain.example"
aws ssm put-parameter --name /paysmart/cfo_email        --type String --value "cfo@yourdomain.example"
```

## 2. Validate + build + deploy

```bash
sam validate
sam build
sam deploy --guided --region ap-south-1 --capabilities CAPABILITY_IAM
# note the Outputs: ApiUrl, WebBucket?, StackName
```

Schedule check: the EventBridge rule targets 9:00 AM IST. If using a raw cron
in UTC (`cron(0 4 * * ? *)`), verify the mapping; prefer EventBridge Scheduler
with an explicit `Asia/Kolkata` timezone so DST assumptions never matter.

## 3. Frontend

```bash
cd frontend
npm ci && npm run build
# Option A (simplest): serve dist/ behind the same API via Mangum+Lambda static
# Option B: upload to the S3 web bucket and point CloudFront at it:
aws s3 sync dist/ s3://<web-bucket>/ --delete
aws cloudfront create-invalidation --distribution-id <id> --paths "/*"
```

Verify the public URL over HTTPS on desktop and mobile widths; the SPA expects
same-origin `/api` (or set `VITE_API_BASE` at build time to the API URL and
lock CORS to the CloudFront domain in `server.py`/Lambda CORS config).

## 4. Data initialisation + integrations

```bash
cd scripts
python seed.py --dry-run     # inspect
python seed.py               # writes vendors, invoices, cash, briefings
```

- **SES:** verify the sending identity; if the account is in sandbox mode,
  recipients must be verified too — say so in the demo, do not claim live email.
- **Bedrock:** confirm model access for `ap.amazon.nova-pro-v1:0` (or set
  `BEDROCK_MODEL_ID` to an accessible model/inference profile — do not assume
  model ARNs and inference-profile ARNs are interchangeable).
- **Textract:** upload a sample invoice to the invoices bucket; confirm the
  ingest Lambda writes the INV# item with `needs_review` and check the invoice
  review flow marks it.

## 5. Post-deploy verification checklist

- [ ] `GET https://<api>/health` → ok
- [ ] Landing + Overview load over HTTPS (desktop + mobile)
- [ ] Run engine → departure board fills
- [ ] Approval link: GET review page opens; POST approves once; replay → 409
- [ ] Audit events visible
- [ ] EventBridge schedule triggers (or trigger the Step Functions state machine manually) and the briefing email arrives / sandbox limitation stated
- [ ] Bedrock narrative validates, or `used_fallback=true` is recorded and displayed honestly
- [ ] CloudWatch alarms/log groups exist; no secrets in logs

## 6. Rollback

```bash
aws cloudformation list-stack-resources --stack-name <stack>   # inventory
sam deploy --guided --no-confirm                                # re-deploy previous build
# or:
aws cloudformation update-terminated-stacks ...                 # per your versioning
```

DynamoDB tables are `DeletionPolicy: Retain` — data survives stack replacement.

## 7. Cost control (do this BEFORE demoing)

1. Billing alarm at a low threshold (e.g. $5) + AWS Budgets alert.
2. Everything is pay-per-request serverless; no always-on compute.
3. Biggest per-call costs: Textract AnalyzeExpense and Bedrock — cap demo runs.
4. Set `bedrock:InvokeModel` + `textract:AnalyzeExpense` budget guards in IAM permissions boundary if the account is shared.
5. Demo data lives in one DynamoDB table (PAY_PER_REQUEST) — effectively free at demo volume.

## 8. Cleanup (avoid surprise bills)

```bash
sam delete --stack-name <stack> --region ap-south-1   # keeps Retain tables? answer prompts carefully
aws s3 rb s3://<web-bucket> --force
aws kms schedule-key-deletion --key-id <kms-key-id> --pending-window-in-days 7
aws ssm delete-parameters --names /paysmart/guardrail_id /paysmart/guardrail_version /paysmart/from_email /paysmart/cfo_email
```

If `DeletionPolicy: Retain` left the table behind:

```bash
aws dynamodb delete-table --table-name hisaab --region ap-south-1
```
