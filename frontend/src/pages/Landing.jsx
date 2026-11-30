/**
 * HISAAB — Public landing page.
 * Communicates the product in seconds. Honest claims only.
 */
import { ArrowRight, Brain, ShieldCheck, Scale, TrainFront, Gauge, FileCheck2, Cloud } from 'lucide-react'
import { Link } from '../router.jsx'

export default function Landing() {
  return (
    <div>
      <section className="land-hero">
        <div className="land-inner">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 34 }}>
            <div className="brand-mark" aria-hidden="true">₹</div>
            <div>
              <div className="brand-name">HISAAB</div>
              <div style={{ fontSize: 11, color: 'var(--ink-20)', letterSpacing: '.08em' }}>HISAAB BARABAR, ROZ SUBAH 9 BAJE</div>
            </div>
          </div>
          <p className="land-kicker">AI-assisted MSME cashflow intelligence</p>
          <h1 className="land-h1">
            Know what to pay. Know when to pay.<br />
            <em>Know what you save.</em>
          </h1>
          <p className="land-sub">
            Turn supplier invoices into cash-aware payment decisions — with MSME deadline
            visibility, early-payment discount maths and CFO approvals. Every rupee figure is
            computed by a deterministic engine; the AI only explains it.
          </p>
          <div className="land-ctas">
            <Link to="/app" className="btn btn--gold" style={{ padding: '12px 22px', fontSize: 15 }}>
              Open live demo <ArrowRight size={15} aria-hidden="true" />
            </Link>
            <Link to="/app/help" className="btn btn--primary" style={{ background: 'rgba(255,255,255,.12)', color: '#fff', padding: '12px 22px', fontSize: 15 }}>
              How it works
            </Link>
          </div>
          <p style={{ marginTop: 14, fontSize: 12, color: 'var(--ink-20)' }}>
            Demo runs on clearly-labelled sample data — no signup, no real payments.
          </p>
        </div>
      </section>

      <section className="land-section">
        <div className="land-inner">
          <h2 className="land-h2">The daily 9 a.m. question every finance team faces</h2>
          <p style={{ color: 'var(--text-secondary)', maxWidth: 720, lineHeight: 1.7 }}>
            Which supplier should be paid first? Indian businesses juggle MSME statutory
            deadlines (15/45 days under the MSMED Act), early-payment discounts worth real
            money, a cash buffer they cannot touch, and a CFO whose approval should not need
            ten WhatsApp messages. Spreadsheets answer none of these with an explanation.
          </p>
          <div className="land-grid">
            <div className="card land-card">
              <TrainFront aria-hidden="true" style={{ color: 'var(--red-600)' }} />
              <h3>Payment Departure Board</h3>
              <p>Three gates, one board: statutory MSME deadlines first, discounts that clear
                 your hurdle rate second, everything else rides to its due date — with the reason
                 printed next to every row.</p>
            </div>
            <div className="card land-card">
              <Gauge aria-hidden="true" style={{ color: '#8a6408' }} />
              <h3>The Paisa Meter</h3>
              <p>Potential savings and locked-in savings are never mixed. You always see what is
                 on the table today versus what an approved decision has actually banked.</p>
            </div>
            <div className="card land-card">
              <Scale aria-hidden="true" style={{ color: 'var(--green-600)' }} />
              <h3>Compliance with humility</h3>
              <p>MSMED Act windows and Section 43B(h) concerns are flagged as
                 <em> potential</em> issues, with "confirm with your CA" where applicability
                 is uncertain — because software should not pretend to be a lawyer.</p>
            </div>
            <div className="card land-card">
              <Brain aria-hidden="true" style={{ color: 'var(--info)' }} />
              <h3>AI that explains, never calculates</h3>
              <p>Bedrock (when configured) writes the briefing from a frozen facts JSON. A numeric
                 validator rejects every invented number; otherwise a deterministic template
                 speaks instead.</p>
            </div>
            <div className="card land-card">
              <ShieldCheck aria-hidden="true" style={{ color: 'var(--green-600)' }} />
              <h3>Approvals that survive email scanners</h3>
              <p>Single-use hashed tokens; the link opens a review page, and only a deliberate
                 POST approves — scanners clicking the link cannot consume your decision.</p>
            </div>
            <div className="card land-card">
              <Cloud aria-hidden="true" style={{ color: '#B97D0D' }} />
              <h3>Serverless on AWS Mumbai</h3>
              <p>API Gateway → Lambda → DynamoDB (KMS-encrypted, PITR), Step Functions daily
                 9 a.m. IST briefing, Textract extraction, SES email — cost-conscious and
                 documented end to end.</p>
            </div>
          </div>
        </div>
      </section>

      <section className="land-section alt">
        <div className="land-inner">
          <h2 className="land-h2">How HISAAB works</h2>
          <div className="land-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)' }}>
            {[
              ['1 · Import', 'Upload invoices (Textract in production, CSV import in the demo) and confirm extracted fields — nothing is silently trusted.'],
              ['2 · Plan', 'The deterministic Python engine ranks every pending invoice through three gates against your live cash buffer.'],
              ['3 · Explain', 'Numbers arrive with their rule, inputs, APR, deadline and reason. The briefing narrates them — it never invents them.'],
              ['4 · Approve', 'The CFO reviews a secure link, approves once, and cash projections plus the audit trail update atomically.'],
            ].map(([t, d]) => (
              <div key={t}>
                <div style={{ fontWeight: 700, fontFamily: 'var(--font-display)', fontSize: 14, marginBottom: 8 }}>{t}</div>
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.65 }}>{d}</p>
              </div>
            ))}
          </div>
          <div style={{ marginTop: 34 }}>
            <Link to="/app" className="btn btn--primary" style={{ padding: '11px 20px' }}>
              <FileCheck2 size={15} aria-hidden="true" /> Try the guided demo
            </Link>
          </div>
        </div>
      </section>

      <footer className="land-foot">
        <p>
          HISAAB is a hackathon product built on labelled sample data. It does not transfer
          money and does not guarantee compliance, savings or financial outcomes.
          <br />
          MSMED Act references are indicative — verify applicability with your chartered accountant.
        </p>
      </footer>
    </div>
  )
}
