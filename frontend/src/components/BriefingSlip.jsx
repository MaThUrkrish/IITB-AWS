/**
 * HISAAB — CFO Morning Briefing slip.
 * Typeset like a financial statement. Only shows the "engine-computed" stamp
 * when the plan actually comes from the deterministic engine (template mode is
 * correct by construction; Bedrock mode only after validator passes).
 */
import { ShieldCheck, Clock3, Database } from 'lucide-react'
import { fmtDateTime, fmtDate } from '../format.js'
import { useStore } from '../store.jsx'
import { Skeleton, EmptyState } from './ui.jsx'

function highlightNumbers(text) {
  // Date tokens first (kept whole), then money/plain numbers.
  const parts = String(text).split(/(\d{4}-\d{2}-\d{2}|₹-?\d[\d,]*(?:\.\d+)?|-?\d[\d,]*(?:\.\d+)?%?)/g)
  return parts.map((part, i) =>
    /^\d{4}-\d{2}-\d{2}$/.test(part)
      ? <span key={i}>{part}</span>
      : /^-?\d[\d,]*(?:\.\d+)?%?$/.test(part) || /^₹/.test(part)
        ? <mark key={i}>{part}</mark>
        : part,
  )
}

export default function BriefingSlip() {
  const { plan, planLoading } = useStore()
  const facts = plan?.facts

  return (
    <section className="slip" aria-label="CFO morning briefing">
      <header className="slip-head">
        <div>
          <div className="slip-title">CFO Morning Briefing</div>
          <div className="slip-date" style={{ textAlign: 'left', marginTop: 3 }}>
            {facts?.as_of ? fmtDate(facts.as_of) : fmtDate(new Date().toISOString())} · roz subah 9 baje
          </div>
        </div>
        {plan?.validated && (
          <span className="slip-stamp">
            <ShieldCheck size={13} aria-hidden="true" />
            Engine verified
          </span>
        )}
      </header>

      <div className="slip-body" aria-live="polite">
        {planLoading && !facts ? (
          <Skeleton rows={5} />
        ) : facts?.narrative ? (
          <p>{highlightNumbers(facts.narrative)}</p>
        ) : (
          <EmptyState title="Briefing not generated yet">
            Run the payment engine to generate today's briefing from live invoice data.
          </EmptyState>
        )}
      </div>

      <footer className="slip-foot">
        <Clock3 size={12} aria-hidden="true" />
        <span>
          {plan?.generated_at ? `Calculated ${fmtDateTime(plan.generated_at)}` : 'Not calculated yet'}
        </span>
        <span aria-hidden="true">·</span>
        <Database size={12} aria-hidden="true" />
        <span>
          {plan?.mode === 'template'
            ? 'Template narrative — engine numbers, no AI generation'
            : plan?.mode === 'bedrock'
              ? 'Bedrock narrative — validator-passed'
              : 'Awaiting engine run'}
        </span>
      </footer>
      {facts?.narrative_note && (
        <div style={{ padding: '0 var(--sp-5) var(--sp-4)', fontSize: 11.5, color: 'var(--text-muted)', lineHeight: 1.5 }}>
          {facts.narrative_note}
        </div>
      )}
    </section>
  )
}
