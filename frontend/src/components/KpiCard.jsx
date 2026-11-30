/**
 * HISAAB — KPI card with definition, period, source, and expandable
 * "How calculated" explanation. Optional SVG sparkline from real history.
 */
import { useState } from 'react'
import { ChevronDown, ChevronUp } from 'lucide-react'
import { fmtRupees } from '../format.js'

function Spark({ data, ariaLabel }) {
  if (!data || data.length < 2) return null
  const w = 120
  const h = 28
  const max = Math.max(...data)
  const min = Math.min(...data)
  const range = max - min || 1
  const pts = data.map((v, i) => {
    const x = (i / (data.length - 1)) * w
    const y = h - ((v - min) / range) * (h - 4) - 2
    return `${x.toFixed(1)},${y.toFixed(1)}`
  })
  const last = pts[pts.length - 1].split(',')
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${h}`} role="img" aria-label={ariaLabel} preserveAspectRatio="none">
      <polyline points={pts.join(' ')} fill="none" stroke="var(--chart-5)" strokeWidth="1.6" strokeLinejoin="round" />
      <circle cx={last[0]} cy={last[1]} r="2.2" fill="var(--gold)" />
    </svg>
  )
}

export default function KpiCard({ kpi, asOf }) {
  const [open, setOpen] = useState(false)
  const isMoney = kpi.value_rupees !== undefined && kpi.value_rupees !== null
  const count = kpi.value_count
  const amountSuffix =
    isMoney && count !== undefined && count !== null
      ? ` · ${count} invoice${count === 1 ? '' : 's'}`
      : count !== undefined && count !== null && kpi.unit
        ? ` ${kpi.unit}`
        : ''

  return (
    <article className={`card kpi ${open ? 'expanded' : ''}`}>
      <div className="kpi-top">
        <span className="kpi-label">{kpi.label}</span>
      </div>
      <div className="kpi-value tnum">
        {isMoney ? fmtRupees(kpi.value_rupees) : (count ?? '—')}
        <span style={{ fontSize: 12, fontFamily: 'var(--font-body)', fontWeight: 500, color: 'var(--text-muted)' }}>
          {amountSuffix}
        </span>
      </div>
      <div className="kpi-meta">
        {kpi.period} · {kpi.source}
        {asOf ? ` · as of ${new Date(asOf).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}` : ''}
      </div>
      {kpi.history_rupees?.length > 3 && (
        <Spark data={kpi.history_rupees} ariaLabel={`${kpi.history_label || 'history'} sparkline`} />
      )}
      <button className="kpi-toggle" onClick={() => setOpen(!open)}
              aria-expanded={open} aria-controls={`how-${kpi.key}`}>
        How calculated {open ? <ChevronUp size={12} aria-hidden="true" /> : <ChevronDown size={12} aria-hidden="true" />}
      </button>
      <div id={`how-${kpi.key}`} className="kpi-how">{kpi.how}</div>
    </article>
  )
}
