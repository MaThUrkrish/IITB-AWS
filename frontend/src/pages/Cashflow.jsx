/**
 * HISAAB — Cashflow: engine waterfall + schedule of upcoming commitments.
 */
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useStore } from '../store.jsx'
import Waterfall from '../components/Waterfall.jsx'
import { Card, EmptyState, Skeleton } from '../components/ui.jsx'
import { fmtRupees, fmtDate, daysLabel } from '../format.js'

export default function Cashflow() {
  const { plan, runEngine, planLoading } = useStore()
  const [wf, setWf] = useState(null)

  useEffect(() => {
    api.waterfall().then(setWf).catch(() => setWf(null))
  }, [])

  const facts = plan?.facts
  const upcoming = (facts?.recommendations ?? [])
    .filter((r) => r.action !== 'DEFER')
    .sort((a, b) => (a.pay_by > b.pay_by ? 1 : -1))

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Cashflow</h1>
          <p className="page-sub">
            Opening cash → statutory payments → discount payments → scheduled commitments →
            closing projection, with the protected buffer as the floor. Every approval updates this projection.
          </p>
        </div>
      </div>

      <div className="grid-2-1" style={{ marginBottom: 'var(--sp-4)' }}>
        <Card title="Cashflow waterfall" sub="Click any bar row to inspect exact figures">
          {wf ? (
            <Waterfall
              waterfall={wf.waterfall}
              balanceRupees={wf.balance_rupees}
              bufferRupees={wf.buffer_rupees}
              note={wf.note}
            />
          ) : (
            <Skeleton rows={5} />
          )}
        </Card>

        <div style={{ display: 'grid', gap: 'var(--sp-4)' }}>
          <div className="statrow" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <div className="card stat">
              <div className="stat-label">Balance</div>
              <div className="stat-value">{fmtRupees(facts?.cash_balance_rupees ?? wf?.balance_rupees)}</div>
              <div className="stat-sub">live store</div>
            </div>
            <div className="card stat">
              <div className="stat-label">Buffer</div>
              <div className="stat-value">{fmtRupees(facts?.buffer_rupees ?? wf?.buffer_rupees)}</div>
              <div className="stat-sub">never planned away</div>
            </div>
            <div className="card stat">
              <div className="stat-label">Available now</div>
              <div className="stat-value">{fmtRupees(facts?.opening_available_rupees)}</div>
              <div className="stat-sub">balance − buffer</div>
            </div>
            <div className="card stat">
              <div className="stat-label">After planned actions</div>
              <div className="stat-value" style={{ color: 'var(--green-600)' }}>
                {fmtRupees(facts?.closing_available_rupees ?? wf?.closing_available_rupees)}
              </div>
              <div className="stat-sub">today's projection</div>
            </div>
          </div>

          {!plan && (
            <Card title="No plan yet">
              <p style={{ fontSize: 13.5, color: 'var(--text-secondary)', marginBottom: 12 }}>
                Run the payment engine to project cash after today's decisions.
              </p>
              <button className="btn btn--primary btn--sm" onClick={runEngine} disabled={planLoading}>
                Run payment engine
              </button>
            </Card>
          )}
        </div>
      </div>

      <Card title="Payment schedule" sub="All pending obligations in pay-by order (from the current plan)" pad={false}>
        {upcoming.length === 0 ? (
          <EmptyState title="Nothing scheduled yet">
            Run the payment engine to build the schedule.
          </EmptyState>
        ) : (
          <div className="tablewrap">
            <table className="hx">
              <thead>
                <tr>
                  <th>Supplier</th><th>Invoice</th><th>Gate</th>
                  <th>Pay by</th><th className="num">Net outflow (₹)</th><th className="num">Savings</th>
                </tr>
              </thead>
              <tbody>
                {upcoming.map((r) => {
                  const d = Math.round((new Date(r.pay_by + 'T00:00:00') - new Date(new Date().toDateString())) / 86400000)
                  return (
                    <tr key={r.invoice_id}>
                      <td data-label="Supplier">{r.vendor_name}</td>
                      <td data-label="Invoice">{r.invoice_no}</td>
                      <td data-label="Gate">
                        <span className={`chip ${r.gate === 1 ? 'chip--danger' : r.gate === 2 ? 'chip--warn' : 'chip--neutral'}`}>
                          Gate {r.gate}
                        </span>
                      </td>
                      <td data-label="Pay by">{fmtDate(r.pay_by)}
                        <small style={{ display: 'block', color: d < 0 ? 'var(--red-600)' : 'var(--text-muted)' }}>{daysLabel(d)}</small>
                      </td>
                      <td className="num" data-label="Net outflow">{fmtRupees(r.net_payable_rupees)}</td>
                      <td className="num" data-label="Savings" style={{ color: r.savings_rupees > 0 ? 'var(--green-600)' : 'var(--text-muted)' }}>
                        {r.savings_rupees > 0 ? fmtRupees(r.savings_rupees) : '—'}
                      </td>
                    </tr>
                  )
                })}
                <tr>
                  <td colSpan={4} style={{ textAlign: 'right', fontWeight: 700 }}>Committed total (net)</td>
                  <td className="num" style={{ fontWeight: 700 }}>{fmtRupees(upcoming.reduce((s, r) => s + r.net_payable_rupees, 0))}</td>
                  <td className="num" style={{ fontWeight: 700, color: 'var(--green-600)' }}>
                    {fmtRupees(upcoming.reduce((s, r) => s + r.savings_rupees, 0))}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
