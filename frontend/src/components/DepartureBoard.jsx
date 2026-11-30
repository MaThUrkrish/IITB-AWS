/**
 * HISAAB — Payment Departure Board.
 * Platform 1 MSME Compliance · Platform 2 Early-Payment Discounts ·
 * Platform 3 Scheduled. Split-flap-flavoured flip on value change,
 * restrained and professional; reduced-motion aware.
 */
import { useMemo } from 'react'
import { TrainFront } from 'lucide-react'
import { fmtRupees, fmtDateShort, daysLabel } from '../format.js'
import { EmptyState } from './ui.jsx'

function Flip({ children }) {
  // Keying on the value remounts the span on change → CSS flip animation replays.
  // No refs touched during render (React 19 safe).
  return <span key={String(children)} className="flip">{children}</span>
}

function urgencyClass(days) {
  if (days === null || days === undefined) return ''
  if (days < 0) return 'urgent'
  if (days <= 3) return 'soon'
  return ''
}

export default function DepartureBoard({ plan }) {
  const recs = useMemo(() => plan?.facts?.recommendations ?? [], [plan])

  const platforms = useMemo(() => {
    const p1 = recs.filter((r) => r.action === 'PAY_MSME_COMPLIANCE' || r.action === 'DEFER')
    const p2 = recs.filter((r) => r.action === 'PAY_EARLY_DISCOUNT')
    const p3 = recs.filter((r) => r.action === 'PAY_SCHEDULED')
    return [
      { tag: 'Platform 1', name: 'MSME Compliance', recs: p1 },
      { tag: 'Platform 2', name: 'Early-Payment Discounts', recs: p2 },
      { tag: 'Platform 3', name: 'Scheduled Payments', recs: p3 },
    ]
  }, [recs])

  const daysTo = (payBy) => {
    if (!payBy) return null
    const today = new Date(); today.setHours(0, 0, 0, 0)
    return Math.round((new Date(payBy + 'T00:00:00') - today) / 86400000)
  }

  if (!recs.length) {
    return (
      <EmptyState
        title="No payment recommendations yet"
        action={
          <span className="chip chip--neutral">The board fills up after an engine run</span>
        }
      >
        Run the payment engine — Platform 1 will show MSME statutory deadlines,
        Platform 2 discount opportunities worth taking, Platform 3 scheduled payments.
      </EmptyState>
    )
  }

  return (
    <div className="board">
      {platforms.map((p) => (
        <section className="platform" key={p.tag} aria-label={`${p.tag} — ${p.name}`}>
          <header className="platform-head">
            <TrainFront size={14} aria-hidden="true" style={{ color: 'var(--text-muted)' }} />
            <span className="platform-tag"><Flip id={p.tag}>{p.tag}</Flip></span>
            <span className="platform-name">{p.name}</span>
            <span className="platform-count"><Flip id={p.tag + 'c'}>{p.recs.length} payment(s)</Flip></span>
          </header>
          {p.recs.length > 0 && (
            <div className="dep-row head" aria-hidden="true">
              <span>Supplier / Invoice</span>
              <span>Departs (pay by)</span>
              <span style={{ textAlign: 'right' }}>Amount (₹)</span>
              <span style={{ textAlign: 'right' }}>Savings</span>
              <span className="dep-reason">Why this platform</span>
            </div>
          )}
          {p.recs.map((r) => {
            const d = daysTo(r.pay_by)
            return (
              <div className="dep-row" key={p.tag + r.invoice_id}>
                <span className="dep-dest">
                  {r.vendor_name}
                  <small>{r.invoice_no}{r.compliance_flag ? ' · statutory' : ''}</small>
                </span>
                <span className={`dep-time ${urgencyClass(d)}`}>
                  <Flip id={r.invoice_id + 't'}>{fmtDateShort(r.pay_by)}</Flip>
                  <small style={{ display: 'block', fontWeight: 500, color: 'var(--text-muted)' }}>
                    {daysLabel(d)}
                  </small>
                </span>
                <span className="dep-money tnum">{fmtRupees(r.net_payable_rupees)}</span>
                <span className="dep-money tnum" style={{ color: r.savings_rupees > 0 ? 'var(--green-600)' : 'var(--text-muted)' }}>
                  {r.savings_rupees > 0 ? fmtRupees(r.savings_rupees) : '—'}
                </span>
                <span className="dep-reason">{r.reason}</span>
              </div>
            )
          })}
          {p.recs.length === 0 && (
            <div style={{ padding: '8px var(--sp-5) 14px', fontSize: 12.5, color: 'var(--text-muted)' }}>
              Nothing on this platform right now.
            </div>
          )}
        </section>
      ))}
    </div>
  )
}
