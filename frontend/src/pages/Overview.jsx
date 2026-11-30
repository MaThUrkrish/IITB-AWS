/**
 * HISAAB — Overview: the command centre.
 * Paisa Meter + briefing, five KPIs, departure board, what-if, waterfall,
 * vendor risk strip, system health.
 */
import { Link } from '../router.jsx'
import { useStore } from '../store.jsx'
import PaisaMeter from '../components/PaisaMeter.jsx'
import BriefingSlip from '../components/BriefingSlip.jsx'
import KpiCard from '../components/KpiCard.jsx'
import DepartureBoard from '../components/DepartureBoard.jsx'
import Waterfall from '../components/Waterfall.jsx'
import WhatIf from '../components/WhatIf.jsx'
import { Card, ErrorState, Skeleton, LegalDisclaimer } from '../components/ui.jsx'
import { fmtRupees, fmtRupeesCompact } from '../format.js'

function HealthStrip() {
  const { health } = useStore()
  if (!health) return null
  const items = Object.entries(health.components)
  return (
    <Card
      title="System health"
      sub="Real component states — 'Not configured' is shown honestly, never dressed up green"
      pad={false}
    >
      <div style={{ padding: 'var(--sp-5)' }}>
        <div className="healthgrid">
          {items.map(([key, c]) => (
            <div className="health-item" key={key}>
              <div className="health-name">{key.replace(/_/g, ' ')}</div>
              <div className={`health-state state-${c.state}`}>
                {c.state.replace(/_/g, ' ').replace(/^./, (ch) => ch.toUpperCase())}
              </div>
              <div className="health-detail">{c.detail}</div>
            </div>
          ))}
        </div>
        <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 12 }}>
          Last planner run: {health.last_planner_run || 'never'} · checked {fmtCheck(health.checked_at)}
        </p>
      </div>
    </Card>
  )
}

function fmtCheck(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
}

export default function Overview() {
  const { loading, error, kpis, invoices, plan, refresh, vendors } = useStore()

  if (loading) {
    return (
      <div>
        <div className="page-head"><div className="page-title">Overview</div></div>
        <div className="card"><Skeleton rows={8} /></div>
      </div>
    )
  }
  if (error && !kpis) {
    return <div className="card"><ErrorState message={error} onRetry={refresh} /></div>
  }

  const flagged = invoices.filter((i) => i.compliance_flag && i.status === 'pending')
  const topVendors = [...vendors].sort((a, b) => b.outstanding_rupees - a.outstanding_rupees).slice(0, 5)
  const wfCard = <WaterfallCard />

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Overview</h1>
          <p className="page-sub">
            What should the business do with its money today? Every figure below is
            engine-computed — the AI only narrates.
          </p>
        </div>
        <div className="page-actions">
          <Link to="/app/payments" className="btn btn--primary btn--sm">Open Payment Desk</Link>
        </div>
      </div>

      <div className="hero" style={{ marginBottom: 'var(--sp-4)' }}>
        <PaisaMeter />
        <BriefingSlip />
      </div>

      <div className="grid-kpi" style={{ marginBottom: 'var(--sp-4)' }}>
        {(kpis?.kpis ?? []).map((k) => <KpiCard key={k.key} kpi={k} asOf={kpis?.as_of} />)}
      </div>

      <Card
        title="Payment Departure Board"
        sub="Three platforms, one decision: compliance first, discounts second, schedule the rest"
        className="board-card"
        pad={false}
        right={<Link to="/app/payments" className="btn btn--ghost btn--sm">Full queue</Link>}
      >
        <DepartureBoard plan={plan} invoices={invoices} />
      </Card>

      <div className="grid-2" style={{ marginBlock: 'var(--sp-4)' }}>
        <Card
          title="What-if simulator"
          sub="Change assumptions — the engine re-plans the same facts and shows exactly what changed"
        >
          <WhatIf />
        </Card>
        {wfCard}
      </div>

      <div className="grid-2" style={{ marginBottom: 'var(--sp-4)' }}>
        <Card
          title="Vendor exposure"
          sub="Top outstanding balances with risk notes from sample history"
          right={<Link to="/app/vendors" className="btn btn--ghost btn--sm">All vendors</Link>}
          pad={false}
        >
          <div className="tablewrap" style={{ maxHeight: 300 }}>
            <table className="hx">
              <thead>
                <tr>
                  <th>Vendor</th><th>MSME</th>
                  <th className="num">Outstanding</th><th>Next deadline</th>
                </tr>
              </thead>
              <tbody>
                {topVendors.map((v) => (
                  <tr key={v.vendor_id}>
                    <td>
                      {v.name}
                      {v.risk_flag && <span className="chip chip--warn" style={{ marginLeft: 8 }}>Watch</span>}
                    </td>
                    <td><span className="chip chip--neutral">{v.msme_type}</span></td>
                    <td className="num">{fmtRupees(v.outstanding_rupees)}</td>
                    <td>{v.next_msme_deadline ? (
                      <span className={flagDeadlineClass(v.next_msme_deadline)}>{fmtDeadlineLabel(v.next_msme_deadline)}</span>
                    ) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card
          title="Compliance intelligence"
          sub={`${flagged.length} invoice(s) inside the 7-day MSMED window`}
          right={<Link to="/app/compliance" className="btn btn--ghost btn--sm">Details</Link>}
        >
          {flagged.length === 0 ? (
            <p style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>
              Nothing approaching statutory deadlines right now.
            </p>
          ) : (
            <div style={{ display: 'grid', gap: 10 }}>
              {flagged.slice(0, 4).map((i) => (
                <div key={i.invoice_id} style={{ fontSize: 13, display: 'flex', justifyContent: 'space-between', gap: 10, borderBottom: '1px dashed var(--border)', paddingBottom: 8 }}>
                  <span>
                    <strong>{i.vendor_name}</strong>
                    <span style={{ color: 'var(--text-muted)' }}> · {i.invoice_no}</span>
                    <span style={{ display: 'block', fontSize: 12, color: i.days_to_msme_deadline < 0 ? 'var(--red-600)' : 'var(--text-secondary)' }}>
                      {i.days_to_msme_deadline < 0
                        ? `Overdue by ${-i.days_to_msme_deadline} day(s)`
                        : `${i.days_to_msme_deadline} day(s) to statutory deadline`}
                    </span>
                  </span>
                  <span className="tnum" style={{ fontWeight: 700 }}>{fmtRupees(i.gross_rupees)}</span>
                </div>
              ))}
            </div>
          )}
          <div style={{ marginTop: 14 }}>
            <LegalDisclaimer />
          </div>
        </Card>
      </div>

      <HealthStrip />
    </div>
  )
}

function WaterfallCard() {
  const { meta } = useStore()
  const { plan } = useStore()
  const waterfall = plan?.facts?.waterfall
  return (
    <Card
      title="Cashflow waterfall"
      sub="Where the engine plans to send your cash today"
    >
      {waterfall ? (
        <Waterfall
          waterfall={waterfall}
          balanceRupees={plan.facts.cash_balance_rupees}
          bufferRupees={plan.facts.buffer_rupees}
          note={`Opening balance ${fmtRupeesCompact(plan.facts.cash_balance_rupees)} · buffer ${fmtRupeesCompact(plan.facts.buffer_rupees)} · click any row to inspect the exact numbers. Settings buffer: ${fmtRupeesCompact(meta?.settings?.buffer_rupees)}.`}
        />
      ) : (
        <p style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>
          Run the payment engine to project today's cashflow.
        </p>
      )}
    </Card>
  )
}

function flagDeadlineClass(iso) {
  const d = Math.round((new Date(iso + 'T00:00:00') - new Date(new Date().toDateString())) / 86400000)
  if (d < 0) return 'chip chip--danger'
  if (d <= 3) return 'chip chip--warn'
  return 'chip chip--neutral'
}

function fmtDeadlineLabel(iso) {
  const d = Math.round((new Date(iso + 'T00:00:00') - new Date(new Date().toDateString())) / 86400000)
  if (d < 0) return `${-d}d overdue`
  if (d === 0) return 'today'
  return `${d}d left`
}
