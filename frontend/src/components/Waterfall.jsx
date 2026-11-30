/**
 * HISAAB — Cashflow waterfall.
 * Renders the engine's waterfall steps; click a row to inspect exact numbers.
 * Scheduled payments show as commitments (dashed) rather than today's outflow.
 */
import { useState } from 'react'
import { fmtRupees } from '../format.js'

const TONE = {
  opening_available: ['opening', 'opening'],
  msme_priority: ['gate1', 'gate1'],
  discount_payments: ['gate2', 'gate2'],
  scheduled_commitments: ['gate3', 'gate3'],
  buffer_reference: ['buffer', 'buffer'],
}

export default function Waterfall({ waterfall, balanceRupees, note }) {
  const [openStep, setOpenStep] = useState(null)
  if (!waterfall?.length) return null

  const maxAbs = Math.max(...waterfall.map((w) => Math.abs(w.resulting_rupees)), 1)

  return (
    <div className="wf">
      {waterfall.map((w, idx) => {
        const [cls] = TONE[w.step] || ['gate3', 'gate3']
        const isScheduled = w.step === 'scheduled_commitments'
        const isBuffer = w.step === 'buffer_reference'
        const widthPct = Math.max(4, (Math.abs(w.resulting_rupees) / maxAbs) * 100)
        const delta = w.delta_rupees
        const open = openStep === idx
        return (
          <div key={w.step}>
            <button
              className="wf-row"
              style={{ background: 'none', border: 'none', width: '100%', textAlign: 'left', cursor: 'pointer', padding: 0 }}
              onClick={() => setOpenStep(open ? null : idx)}
              aria-expanded={open}
            >
              <span className="wf-label">{w.label}</span>
              <span className="wf-bar-wrap" aria-hidden="true">
                <div className={`wf-bar ${cls}`} style={{ width: `${widthPct}%`, opacity: isScheduled ? .55 : 1 }} />
              </span>
              <span className="wf-amount tnum">
                {fmtRupees(w.resulting_rupees)}
              </span>
            </button>
            {open && (
              <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', padding: '6px 2px 2px', lineHeight: 1.6 }}>
                {delta !== 0 && (
                  <>Change: <strong className={delta < 0 ? '' : ''}>{fmtRupees(delta)}</strong> · </>
                )}
                Resulting cash: <strong>{fmtRupees(w.resulting_rupees)}</strong>
                {isScheduled && ' — a commitment on its due date, not today\'s outflow.'}
                {isBuffer && ` — protected minimum buffer (of ${fmtRupees(balanceRupees)} balance).`}
                <span className="sr-only">
                  Step {idx + 1} of {waterfall.length}. {w.label}: resulting {w.resulting_rupees} rupees.
                </span>
              </div>
            )}
          </div>
        )
      })}
      {note && <p style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 4 }}>{note}</p>}
    </div>
  )
}
