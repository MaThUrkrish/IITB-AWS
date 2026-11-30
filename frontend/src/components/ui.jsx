/**
 * HISAAB — shared UI primitives.
 * Status chips, empty/error/loading states, toast, disclaimers.
 */
import { CheckCircle2, Info, Inbox, RefreshCw, XCircle, Scale } from 'lucide-react'

export function Pill({ tone = 'pending', children }) {
  return <span className={`pill pill--${tone}`}>{children}</span>
}

export function ActionPill({ action }) {
  const map = {
    PAY_MSME_COMPLIANCE: ['gate1', 'Gate 1 · Compliance'],
    PAY_EARLY_DISCOUNT: ['gate2', 'Gate 2 · Discount'],
    PAY_SCHEDULED: ['gate3', 'Gate 3 · Scheduled'],
    DEFER: ['defer', 'Defer'],
  }
  const [tone, label] = map[action] || ['pending', action]
  return <Pill tone={tone}>{label}</Pill>
}

export function StatusPill({ status }) {
  const map = {
    pending: ['pending', 'Pending'],
    approved: ['approved', 'Approved'],
    review: ['review', 'Needs review'],
    overdue: ['defer', 'Overdue'],
  }
  const [tone, label] = map[status] || ['pending', status]
  return <Pill tone={tone}>{label}</Pill>
}

export function EmptyState({ title, children, action }) {
  return (
    <div className="empty">
      <Inbox size={30} strokeWidth={1.5} aria-hidden="true" style={{ marginBottom: 10, opacity: .6 }} />
      <h3>{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  )
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="empty" role="alert">
      <XCircle size={30} strokeWidth={1.5} aria-hidden="true" style={{ marginBottom: 10, color: 'var(--danger)' }} />
      <h3>Something went wrong</h3>
      <p>{message}</p>
      {onRetry && (
        <button className="btn btn--ghost" onClick={onRetry}>
          <RefreshCw size={14} aria-hidden="true" /> Try again
        </button>
      )}
    </div>
  )
}

export function Skeleton({ rows = 4 }) {
  return (
    <div style={{ padding: 'var(--sp-5)' }} aria-hidden="true">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton-line" style={{ width: `${88 - i * 11}%` }} />
      ))}
    </div>
  )
}

export function Toast({ toast }) {
  if (!toast) return null
  return (
    <div className={`toast ${toast.type}`} role="status" aria-live="polite">
      {toast.type === 'success' ? <CheckCircle2 size={16} aria-hidden="true" /> :
       toast.type === 'error' ? <XCircle size={16} aria-hidden="true" /> :
       <Info size={16} aria-hidden="true" />}
      {toast.msg}
    </div>
  )
}

export function LegalDisclaimer() {
  return (
    <p className="disclaimer">
      <Scale size={13} aria-hidden="true" style={{ verticalAlign: '-2px', marginRight: 6 }} />
      Indicative information, not legal advice. MSME classification and Section 43B(h)
      applicability depend on facts — confirm with your CA.
    </p>
  )
}

export function Card({ title, sub, right, children, className = '', pad = true }) {
  return (
    <section className={`card ${className}`}>
      {(title || right) && (
        <header className="card-head">
          <div>
            <div className="card-title">{title}</div>
            {sub && <div className="card-sub">{sub}</div>}
          </div>
          {right && <div className="card-head-right">{right}</div>}
        </header>
      )}
      <div style={pad ? { padding: 'var(--sp-5)' } : undefined}>{children}</div>
    </section>
  )
}

export function SampleChip() {
  return <span className="chip chip--sample">Sample data</span>
}
