/**
 * HISAAB — The Paisa Meter (signature hero).
 * Locked-in savings vs potential savings, recommendation summary,
 * available cash after planned decisions. Count-up on value change only.
 */
import { useEffect, useRef, useState } from 'react'
import { Zap, Lock, PiggyBank, ArrowRight } from 'lucide-react'
import { Link } from '../router.jsx'
import { fmtRupees } from '../format.js'
import { useStore } from '../store.jsx'

const reducedMotion =
  typeof window !== 'undefined' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

function useCountUp(target) {
  const [value, setValue] = useState(target)
  const raf = useRef(null)
  const prev = useRef(null)
  useEffect(() => {
    if (prev.current === target) return
    prev.current = target
    if (reducedMotion || !Number.isFinite(target)) {
      const id = requestAnimationFrame(() => setValue(target))
      return () => cancelAnimationFrame(id)
    }
    if (raf.current) cancelAnimationFrame(raf.current)
    const start = performance.now()
    const from = 0
    const tick = (now) => {
      const p = Math.min((now - start) / 1100, 1)
      setValue(Math.round(from + (target - from) * (1 - Math.pow(1 - p, 3))))
      if (p < 1) raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
    return () => raf.current && cancelAnimationFrame(raf.current)
  }, [target])
  return value
}

export default function PaisaMeter() {
  const { plan, planLoading, stats, cash, invoices, runEngine } = useStore()
  const facts = plan?.facts

  const lockedIn = stats?.month_savings_rupees ?? 0
  const recommended = facts?.total_savings_rupees ?? 0
  const display = useCountUp(recommended)
  const payCount = facts?.pay_today_count ?? 0
  const closing = facts?.closing_available_rupees ?? cash?.available_rupees ?? 0
  const pending = invoices.filter((i) => i.status === 'pending').length

  const topAction = facts?.recommendations?.find(
    (r) => r.action === 'PAY_MSME_COMPLIANCE' || r.action === 'PAY_EARLY_DISCOUNT',
  )
  const topActionLabel = topAction
    ? `${topAction.vendor_name} — ${topAction.action === 'PAY_MSME_COMPLIANCE' ? 'MSME deadline' : 'discount'} · pay by ${topAction.pay_by}`
    : null

  return (
    <section className="pm" aria-label="Paisa Meter — savings and cash position">
      <div className="pm-label">
        <Zap size={13} aria-hidden="true" />
        Paisa Meter · aaj ka decision
      </div>

      <div>
        <div className="pm-figure" aria-live="polite" aria-atomic="true">
          {planLoading && !facts ? '₹—' : fmtRupees(display)}
        </div>
        <div className="pm-figure-sub">
          savings on the table today if you take the recommended early payments
        </div>
      </div>

      <div className="pm-rows">
        <div className="pm-row">
          <span className="k"><Lock size={12} aria-hidden="true" /> Savings locked in (approved)</span>
          <span className="v green">{fmtRupees(lockedIn)}</span>
        </div>
        <div className="pm-row">
          <span className="k"><PiggyBank size={12} aria-hidden="true" /> Potential savings (all invoices)</span>
          <span className="v">{fmtRupees(facts?.potential_savings_rupees ?? 0)}</span>
        </div>
        <div className="pm-row">
          <span className="k">Cash after planned decisions</span>
          <span className="v">{fmtRupees(closing)}</span>
        </div>
      </div>

      <div className="pm-split">
        {topAction ? (
          <p className="pm-cta-note">
            Next: <strong style={{ color: '#fff' }}>{topActionLabel}</strong>
          </p>
        ) : (
          <p className="pm-cta-note">
            {pending === 0
              ? 'No pending invoices — upload or import to begin.'
              : 'Run the engine to get today\'s payment recommendation.'}
          </p>
        )}
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn--gold" onClick={runEngine} disabled={planLoading}>
            <Zap size={14} aria-hidden="true" className={planLoading ? 'spin' : ''} />
            {planLoading ? 'Running…' : facts ? 'Re-run Engine' : 'Run Payment Engine'}
          </button>
          <Link to="/app/payments" className="btn btn--primary" style={{ background: 'rgba(255,255,255,.1)', color: '#fff' }}>
            Payment Desk <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </div>
      </div>
      <span className="sr-only">
        {payCount} payments recommended today, {lockedIn} rupees locked in this month,
        {recommended} rupees recommended savings.
      </span>
    </section>
  )
}
