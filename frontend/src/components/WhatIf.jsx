/**
 * HISAAB — What-if simulator.
 * Sliders change assumptions → backend re-plans the SAME facts → results and
 * the exact changed recommendations are displayed. No frontend math.
 */
import { useState, useEffect, useRef } from 'react'
import { RotateCcw, GitCompareArrows, Loader2 } from 'lucide-react'
import { fmtRupees } from '../format.js'
import { useStore } from '../store.jsx'
import { ActionPill } from './ui.jsx'

export default function WhatIf() {
  const { meta, whatif, whatifLoading, runWhatIf } = useStore()
  const base = meta?.settings
  const [buffer, setBuffer] = useState(null)
  const [hurdle, setHurdle] = useState(null)
  const first = useRef(true)

  useEffect(() => {
    if (base && first.current) {
      first.current = false
      requestAnimationFrame(() => {
        setBuffer(base.buffer_rupees)
        setHurdle(base.hurdle_rate_pct)
      })
    }
  }, [base])

  // Debounced auto-run: never display stale results as current.
  const timer = useRef(null)
  useEffect(() => {
    if (buffer === null || hurdle === null || first.current) return
    if (timer.current) clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      runWhatIf({ buffer_rupees: buffer, hurdle_rate_pct: hurdle })
    }, 450)
    return () => clearTimeout(timer.current)
  }, [buffer, hurdle, runWhatIf])

  const dirty = base && (buffer !== base.buffer_rupees || hurdle !== base.hurdle_rate_pct)
  const facts = whatif?.facts
  const changes = whatif?.changed ?? []

  const reset = () => {
    if (!base) return
    setBuffer(base.buffer_rupees)
    setHurdle(base.hurdle_rate_pct)
  }

  if (!base) return null

  return (
    <section aria-label="What-if simulator">
      <div className="slider-row">
        <div className="slider-head">
          <span className="slider-name">Minimum cash buffer</span>
          <span className={`slider-val tnum ${dirty && buffer !== base.buffer_rupees ? 'changed' : ''}`}>
            {fmtRupees(buffer)}
            {buffer !== base.buffer_rupees && (
              <small style={{ color: 'var(--text-muted)', fontWeight: 400 }}> (base {fmtRupees(base.buffer_rupees)})</small>
            )}
          </span>
        </div>
        <input type="range" min={50000} max={1500000} step={25000} value={buffer ?? base.buffer_rupees}
               onChange={(e) => setBuffer(Number(e.target.value))}
               aria-label="Minimum cash buffer in rupees" />
        <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
          Cash the engine will never plan to touch — from ₹50,000 to ₹15,00,000
        </div>
      </div>

      <div className="slider-row">
        <div className="slider-head">
          <span className="slider-name">Discount hurdle rate (min APR)</span>
          <span className={`slider-val tnum ${dirty && hurdle !== base.hurdle_rate_pct ? 'changed' : ''}`}>
            {Number(hurdle ?? base.hurdle_rate_pct).toFixed(1)}%
            {hurdle !== base.hurdle_rate_pct && (
              <small style={{ color: 'var(--text-muted)', fontWeight: 400 }}> (base {base.hurdle_rate_pct}%)</small>
            )}
          </span>
        </div>
        <input type="range" min={0} max={40} step={0.5} value={hurdle ?? base.hurdle_rate_pct}
               onChange={(e) => setHurdle(Number(e.target.value))}
               aria-label="Minimum annualised return for taking an early-payment discount" />
        <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
          A discount is recommended only if its annualised return clears this bar
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
        {whatifLoading && (
          <span className="chip chip--info"><Loader2 size={12} className="spin" aria-hidden="true" /> Re-planning…</span>
        )}
        {dirty && !whatifLoading && (
          <>
            <span className="chip chip--warn"><GitCompareArrows size={12} aria-hidden="true" /> Simulation only — nothing saved</span>
            <button className="btn btn--ghost btn--sm" onClick={reset}>
              <RotateCcw size={12} aria-hidden="true" /> Reset to current
            </button>
          </>
        )}
        {!dirty && !whatifLoading && (
          <span className="chip chip--neutral">Showing current assumptions</span>
        )}
      </div>

      <div className="whatif-changes" aria-live="polite">
        {facts && (
          <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 12, fontSize: 12.5 }}>
            <span>Recommended savings: <strong>{fmtRupees(facts.total_savings_rupees)}</strong></span>
            <span>Cash after planned actions: <strong>{fmtRupees(facts.closing_available_rupees)}</strong></span>
            <span>Actions today: <strong>{facts.pay_today_count}</strong></span>
          </div>
        )}
        {changes.length > 0 ? (
          <>
            <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--info)', marginBottom: 8, letterSpacing: '.04em' }}>
              CHANGED vs CURRENT PLAN ({changes.length})
            </div>
            {changes.map((c) => (
              <div className="change-row" key={c.invoice_id}>
                <span className="change-action">{c.vendor_name}</span>
                <span className="change-note">
                  <ActionPill action={c.from_action} /> → <ActionPill action={c.to_action} />
                  <span style={{ display: 'block', marginTop: 3 }}>
                    pay by {c.from_pay_by} → {c.to_pay_by}
                  </span>
                </span>
              </div>
            ))}
          </>
        ) : facts && !whatifLoading ? (
          <p style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
            No recommendation changes under these assumptions.
          </p>
        ) : null}
      </div>
    </section>
  )
}
