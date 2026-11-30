# DEPLOY NOTES — HISAAB on Vercel + Render (read me first)

This package is deploy-ready. What was changed vs your upload:
1. server.py — CORS now allows https://iitb-aws.vercel.app
2. requirements.txt — NEW (fastapi, uvicorn, python-multipart)
3. render.yaml — NEW (Render blueprint: free plan, singapore region,
   health check on /api/health)
Backend was test-run locally: /api/health, /api/meta, /api/kpis all
returned 200 with CORS header for the Vercel origin.

## Step 1 — Get this code into your GitHub repo
Either:
- (web UI) On github.com open your hisaab repo → add/replace these 3 files:
  server.py (replace whole file), requirements.txt, render.yaml → Commit.
  Easiest way to replace server.py: open it → pencil "Edit" → select all →
  paste the version from this package → Commit changes.
- (terminal) unzip this package, then:
    cd hisaab-deploy
    git remote add origin https://github.com/<you>/<repo>.git   # skip if set
    git add -A && git commit -m "Deploy-ready: CORS + Render blueprint"
    git push origin main        # (or master)

## Step 2 — Render backend (~5 min, free)
1. render.com → sign in with GitHub.
2. New + → Blueprint → select your hisaab repo → it reads render.yaml.
3. Click Apply / Create. Wait until it shows Live (health check: /api/health).
4. Copy your URL: https://hisaab-api-xxxx.onrender.com (no trailing slash).
5. Test: open <URL>/api/health in a browser → must show JSON.

## Step 3 — Vercel frontend (~3 min)
1. vercel.com → project iitb-aws → Settings → Environment Variables.
2. Add: Name = VITE_API_BASE, Value = https://hisaab-api-xxxx.onrender.com,
   Environments = Production + Preview → Save.
3. Deployments → latest → ⋯ → Redeploy (required: Vite bakes the env var at
   build time).
4. Open https://iitb-aws.vercel.app → dashboard loads seeded demo data.

## Known behaviour (not bugs)
- Render free tier sleeps after ~15 min idle → first request takes 30–50 s.
- Demo store is in-memory → resets to seed on restart (same as Reset Demo).
- The AWS SAM stack stays untouched: S3 → Textract → Lambda → Step Functions
  → SES briefing email; the Approve link in that email uses the Lambda
  ApproveApiUrl and works independently of Vercel/Render.

## Troubleshooting
- Dashboard shows "Request failed" → check Step 3.4 (redeploy done?) and that
  VITE_API_BASE has no trailing slash.
- CORS error in browser console → the Render URL must match the value exactly;
  https not http.
- Render build fails → Logs tab; make sure requirements.txt is in repo root.
