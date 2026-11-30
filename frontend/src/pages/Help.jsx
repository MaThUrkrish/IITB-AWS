/**
 * HISAAB — Help & Documentation: 90-second guided demo script + FAQ.
 */
import { useState } from 'react'
import { PlayCircle, CheckCircle2 } from 'lucide-react'
import { useStore } from '../store.jsx'
import { Card } from '../components/ui.jsx'
import { Link } from '../router.jsx'

const STEPS = [
  ['0–10 s', 'The problem', 'Look at the Overview: pending invoices, statutory deadlines, discounts and a cash buffer — all fighting for the same rupees.'],
  ['10–20 s', 'Invoice intelligence', 'Open Invoices, upload a PDF (demo extractor, labelled) or import a CSV (parsed for real), then confirm the fields.'],
  ['20–35 s', 'Payment engine', 'Press "Run payment engine" and watch the three gates sort every invoice: compliance, discounts, scheduled.'],
  ['35–50 s', 'Paisa Meter', 'Potential savings vs locked-in savings, cash after planned decisions — with the reasoning printed on the board.'],
  ['50–60 s', 'What-if simulation', 'Move the buffer or hurdle slider on the Overview and see exactly which recommendations change and why.'],
  ['60–75 s', 'CFO approval', 'On the Payment Desk select payments, issue the secure link, open it, review, approve — GET never approves, POST does, once.'],
  ['75–90 s', 'Business impact', 'Check Cashflow (projection updated once), Approvals (ledger) and Activity & Audit (append-only trail).'],
]

const FAQ = [
  ['Can the AI invent financial numbers?', 'No. The Python engine computes every value; Bedrock only narrates a frozen facts JSON, a numeric validator rejects unknown numbers, and if validation fails twice a deterministic template speaks instead. In this demo the template mode is always active and labelled as such.'],
  ['How are payment priorities calculated?', 'Gate 1: MSME statutory deadlines inside 7 days (15-day rule, 45 with written agreement). Gate 2: discount window open AND annualised return ≥ your hurdle AND cash after buffer supports the net payment, sorted by APR. Gate 3: everything else rides to its due date.'],
  ['Does HISAAB transfer money?', 'Never. Approval records a decision, updates projections and the audit trail. A real payment run would need a separately authorised banking integration.'],
  ['Is an approval a bank transfer?', 'No — realised savings are counted only from approved decisions, and the app states plainly that no money moved.'],
  ['What if Bedrock is unavailable?', 'The Jinja2 fallback renders the same facts deterministically. The UI honestly labels which mode produced the briefing.'],
  ['Is the MSMED/43B(h) advice legal advice?', 'No. Every compliance screen carries "Indicative information, not legal advice" and tells you to confirm classification and applicability with your CA.'],
]

export default function Help() {
  const [openFaq, setOpenFaq] = useState(0)
  const { resetDemo } = useStore()

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Help & Documentation</h1>
          <p className="page-sub">
            The guided 90-second demo path, how the engine thinks, and straight answers to judge-y questions.
          </p>
        </div>
        <div className="page-actions">
          <button className="btn btn--gold btn--sm" onClick={resetDemo}>
            <PlayCircle size={14} aria-hidden="true" /> Reset demo to start fresh
          </button>
        </div>
      </div>

      <Card title="Guided walkthrough — 90 seconds" sub="Pausable at any step; every screen is real functionality, labelled sample data" pad={false}>
        <ol style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {STEPS.map(([time, title, body], i) => (
            <li key={time} style={{ display: 'grid', gridTemplateColumns: '86px 1fr', gap: 12, padding: '14px var(--sp-5)', borderBottom: '1px dashed var(--border)' }}>
              <span className="chip chip--ink" style={{ alignSelf: 'start', justifyContent: 'center' }}>{time}</span>
              <span>
                <strong>{i + 1}. {title}</strong>
                <span style={{ display: 'block', fontSize: 13, color: 'var(--text-secondary)', marginTop: 2, lineHeight: 1.6 }}>{body}</span>
              </span>
            </li>
          ))}
        </ol>
        <div style={{ padding: 'var(--sp-4) var(--sp-5)' }}>
          <Link to="/app" className="btn btn--primary btn--sm">
            <CheckCircle2 size={13} aria-hidden="true" /> Start from the Overview
          </Link>
        </div>
      </Card>

      <Card title="Straight answers" sub="The questions judges (and CFOs) ask first" style={{}} pad={false}>
        <div style={{ padding: 'var(--sp-2) var(--sp-5) var(--sp-5)' }}>
          {FAQ.map(([q, a], i) => (
            <div key={q} style={{ borderBottom: '1px dashed var(--border)', paddingTop: 12 }}>
              <button onClick={() => setOpenFaq(openFaq === i ? -1 : i)}
                      aria-expanded={openFaq === i}
                      style={{ background: 'none', border: 'none', cursor: 'pointer', padding: '2px 0', fontSize: 14, fontWeight: 700, color: 'var(--ink)', textAlign: 'left', width: '100%' }}>
                {q} {openFaq === i ? '−' : '+'}
              </button>
              {openFaq === i && (
                <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.7, padding: '6px 0 12px' }}>{a}</p>
              )}
            </div>
          ))}
        </div>
      </Card>

      <Card title="Where the code lives" sub="Repository map">
        <div className="expand-grid">
          <div><dt>Engine</dt><dd>engine/planner.py — three-gate planner, integer paise</dd></div>
          <div><dt>Local API</dt><dd>server.py — FastAPI, in-memory demo store</dd></div>
          <div><dt>Cloud functions</dt><dd>functions/{'{engine,narrate,approve,deliver,ingest}'}</dd></div>
          <div><dt>Infrastructure</dt><dd>template.yaml (SAM) + statemachine/briefing.asl.json</dd></div>
          <div><dt>Docs</dt><dd>docs/ — audit, architecture, security, deployment…</dd></div>
          <div><dt>Tests</dt><dd>pytest tests/ — engine, validator, API flows</dd></div>
        </div>
      </Card>
    </div>
  )
}
