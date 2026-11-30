# PaySmart CFO — Live Demo Script (90 seconds)

## Pre-Demo Checklist

- [ ] Laptop charged, screen mirroring tested
- [ ] 10 PDF invoices ready on Desktop (`sample_invoices/` folder)
- [ ] Browser open to PaySmart ingest UI (tab 1)
- [ ] Phone cast to screen (tab 2 open to Gmail on phone)
- [ ] Backup video ready to play if Wi-Fi fails
- [ ] DynamoDB seeded with fresh data (`python scripts/seed.py`)
- [ ] 9 AM briefing email already in CFO's inbox (pre-sent for reliability)
- [ ] Step Functions execution screenshot ready

---

## Demo Flow

### [0:00–0:15] Invoice Upload — "Textract ne padh liya"

**What you do:** Drag 10 PDF files from Desktop into the upload zone.

**What happens:** Progress bar fills; table populates in real time — vendor name, amount, due date, MSME flag.

**What you say:**
> "In 10 invoices mein se 2 MSME vendors hain. Textract ne automatically fields nikal liye — manually kuch nahi karna pada."

**Fallback:** Show the pre-populated table (data already in DynamoDB from `seed.py`). Say: *"Demo speed ke liye data pre-loaded hai."*

---

### [0:15–0:35] Recommendation Table — "Ye code ne decide kiya, AI ne nahi"

**What you do:** Click **"Run Payment Engine"** button. Recommendation table appears.

**What happens:**
- 🔴 Red row at top: MSME compliance alert (Patel Packaging — 2 days left)
- 🟢 Green rows: 2 early-payment discount opportunities (₹2,000 + ₹3,500 savings)
- ⬜ Grey rows: 7 scheduled payments

**What you say:**
> "Dekho — MSME wala invoice sabse upar hai. Kyunki 2 din mein statutory deadline hai. Ye prioritization ek Python rule ne ki — AI ne nahi. AI sirf andar se brief likhega."

**Point to screen:** Hover over the MSME row's **"i"** icon → shows tooltip: *"MSMED Act: 15-day payment rule (no written agreement)"*

---

### [0:35–0:55] CFO Briefing Email — "9 baje inbox mein aa gaya"

**What you do:** Switch to phone cast. Open Gmail. Show the PaySmart email.

**What you say:**
> "Mr. Mehta ke phone pe subah 9 baje ye email aa chuka tha. Unhone login nahi kiya — email mein hi sab kuch hai."

**Read one line from briefing:** *(read the first 2 sentences of the AI narrative aloud)*

**Point to:** The savings callout box — *"₹5,500 bachenge aaj ke actions se"*

---

### [0:55–1:10] One-Tap Approve — "The moment"

**What you do:** On phone, tap the green **"✅ Approve Payments"** button.

**What happens:** Browser opens, shows:
> *"✅ 2 payments approved. Savings: ₹5,500. Your finance team has been notified."*

**Back on laptop:** Dashboard updates — 2 invoice rows change from `pending` → `approved`.

**What you say:**
> "Bas. Mr. Mehta ne 8 seconds mein ₹5,500 bachaye. Koi login nahi, koi dashboard nahi."

**Pause 2 seconds for effect.**

---

### [1:10–1:30] Wrap-Up — "The numbers"

**What you say:**
> "Is month mein total savings: ₹1.2 lakh. Sirf early-payment discounts se. Setup time: 10 minutes. SAP connector nahi chahiye — PDF upload karo aur ho gaya."

**Show:** Month-to-date savings counter on dashboard (₹1,20,000).

---

## Q&A Anchors (keep these ready)

| Question | Answer |
|----------|--------|
| **"AI hallucination?"** | Point to recommendation table: *"Ye numbers AI ne nahi nikale — Python code ne. AI sirf prose likhi."* |
| **"Data security?"** | *"Single-tenant, apka data apke AWS account mein, KMS encrypted, PITR on."* |
| **"Tally integration?"** | *"Roadmap mein hai — read-only ODBC connector. Abhi PDF se kaam chalata hai."* |
