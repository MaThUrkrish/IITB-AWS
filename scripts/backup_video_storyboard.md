# PaySmart CFO — Backup Video Storyboard

## Purpose

Pre-recorded 90-second demo video. Play this if conference Wi-Fi fails or the live demo breaks.
Record this the night before the hackathon on a local or staging AWS environment.

---

## Recording Setup

| Setting | Value |
|---------|-------|
| Screen resolution | 1920×1080 |
| Browser zoom | 125% (for visibility) |
| Phone cast | Use phone as second display; record both screens |
| Audio | Record voiceover separately and mix, or record live |
| Tool | OBS Studio or QuickTime |

---

## Scenes

### Scene 1 [0:00–0:12] — Invoice Upload

- **Screen:** Browser showing upload UI. 10 PDFs on Desktop visible.
- **Action:** Drag all 10 files. Show progress animation. Table populates with vendor names, amounts, due dates, and MSME flags.
- **Caption overlay (bottom):** `10 invoices uploaded · Textract extracts fields automatically`
- **Voiceover:**
  > "Priya, our finance manager, drags 10 invoices. Textract reads every field — vendor, amount, due date, GSTIN — in seconds."

---

### Scene 2 [0:12–0:30] — Recommendation Table

- **Screen:** Clean recommendation table with colored rows.
- **Action:** Slow scroll. Red MSME rows at top. Hover over compliance badge to show tooltip.
- **Caption overlay:** `MSME deadline: 2 days · Ranked by compliance first, then annualised return`
- **Voiceover:**
  > "The payment engine ranked Patel Packaging first — 2 days to MSMED deadline. This is a Python rule, not AI guesswork. Early-payment discounts come next, ranked by annualised return."
- **Highlight:** Flash the APR column (37.2%, 26.3%) for 2 seconds.

---

### Scene 3 [0:30–0:50] — CFO Email

- **Screen:** Split view — laptop showing engine output on the left, phone showing Gmail on the right.
- **Action:** Scroll the email slowly. Show narrative text. Show savings callout box.
- **Caption overlay:** `Delivered at 9:00 AM IST · No login required`
- **Voiceover:**
  > "At 9 AM, Mr. Mehta's inbox: a 120-word briefing written in plain English. Cash position, what to approve, MSME deadlines. No dashboard. No login."

---

### Scene 4 [0:50–1:08] — One-Tap Approve

- **Screen:** Phone in hand (close-up shot if possible). Approval email visible.
- **Action:** Tap **Approve** button. Browser opens. Success page shown.
- **Caption overlay:** `✅ Conditional DynamoDB update · Token expires in 24 hours · Idempotent`
- **Voiceover:**
  > "One tap. Two payments approved. ₹5,500 saved. The token is single-use and expires in 24 hours."
- **Cut to:** Laptop dashboard — approved rows turn green.

---

### Scene 5 [1:08–1:25] — Architecture Flash

- **Screen:** Architecture diagram (screenshot of real AWS Step Functions execution graph — green checkmarks on all states).
- **Caption overlay:** `Two pipelines · Numbers never touch the LLM · Validator rejects hallucinations`
- **Voiceover:**
  > "Two pipelines: ingest on upload, brief at 9 AM. Every number computed by Python. Bedrock only writes the prose. A regex validator kills any invented number before it reaches the CFO."

---

### Scene 6 [1:25–1:30] — Closing Slide

- **Screen:** White slide. Text:
  ```
  PaySmart CFO
  ₹1.2L saved this month
  Setup: 10 minutes
  ```
- **Voiceover:**
  > "PaySmart CFO. Built for India's mid-market CFOs."

---

## Post-Recording

- [ ] Export as MP4, 1080p
- [ ] Keep file under 500 MB
- [ ] Test playback on the presentation laptop before the day
- [ ] Store on USB drive AND as a Google Drive link (share the link in the team chat)
- [ ] Cue video to frame 1 before the hackathon starts
