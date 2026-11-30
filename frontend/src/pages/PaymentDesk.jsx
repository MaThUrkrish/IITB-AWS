/**
 * HISAAB — Payment Desk: the core decision workflow.
 * Prioritised queue → filters → detail inspection → send for CFO approval.
 * Recommendation ≠ approval ≠ payment: the desk records decisions only.
 */
import { useMemo, useState } from 'react'
import { Search, ShieldCheck, Eye, Loader2, Send, Info } from 'lucide-react'
import { useStore } from '../store.jsx'
import { api } from '../api.js'
import { Card, ActionPill, StatusPill, EmptyState, Pill } from '../components/ui.jsx'
import { fmtRupees, fmtDate, fmtPct, ACTION_LABELS, GATE_NAMES, daysLabel } from '../format.js'

const FILTERS = [
  ['all', 'All'],
  ['msme', 'MSME priority'],
  ['discount', 'Discount opportunities'],
  ['scheduled', 'Scheduled'],
  ['overdue', 'Overdue'],
  ['defer', 'Needs review'],
  ['approved', 'Approved'],
]

export default function PaymentDesk() {
  const { plan, invoices, runEngine, planLoading, toast } = useStore()
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [detail, setDetail] = useState(null)
  const [selected, setSelected] = useState(() => new Set())
  const [sending, setSending] = useState(false)
  const [approveUrl, setApproveUrl] = useState(null)

  const recs = useMemo(() => plan?.facts?.recommendations ?? [], [plan])

  const rows = useMemo(() => {
    let list
    if (filter === 'approved') {
      list = invoices.filter((i) => i.status === 'approved').map((i) => ({
        invoice_id: i.invoice_id, vendor_name: i.vendor_name, invoice_no: i.invoice_no,
        gross_rupees: i.gross_rupees, savings_rupees: 0, action: 'APPROVED',
        pay_by: i.due_date, reason: 'Approved via Payment Desk / CFO link.', apr: 0, gate: 0, compliance_flag: false,
      }))
    } else if (filter === 'all') {
      const inPlan = recs.map((r) => r.invoice_id)
      list = recs
      // pending invoices absent from the stale plan appear as unplaned rows
      list = list.concat(
        invoices.filter((i) => i.status === 'pending' && !inPlan.includes(i.invoice_id))
          .map((i) => ({
            invoice_id: i.invoice_id, vendor_name: i.vendor_name, invoice_no: i.invoice_no,
            gross_rupees: i.gross_rupees, savings_rupees: 0, action: 'PAY_SCHEDULED',
            pay_by: i.due_date, reason: 'Not in the current plan — re-run the engine.',
            apr: 0, gate: 3, compliance_flag: i.compliance_flag, stale: true,
          })),
      )
    } else {
      list = recs.filter((r) => {
        if (filter === 'msme') return r.action === 'PAY_MSME_COMPLIANCE' || (r.compliance_flag && r.action !== 'PAY_EARLY_DISCOUNT')
        if (filter === 'discount') return r.action === 'PAY_EARLY_DISCOUNT'
        if (filter === 'scheduled') return r.action === 'PAY_SCHEDULED'
        if (filter === 'overdue') return r.pay_by && new Date(r.pay_by) < new Date(new Date().toDateString())
        if (filter === 'defer') return r.action === 'DEFER'
        return true
      })
    }
    if (query.trim()) {
      const q = query.trim().toLowerCase()
      list = list.filter((r) =>
        r.vendor_name?.toLowerCase().includes(q) || r.invoice_no?.toLowerCase().includes(q) ||
        r.invoice_id?.toLowerCase().includes(q))
    }
    return list
  }, [filter, query, recs, invoices])

  const gate1 = recs.filter((r) => r.action === 'PAY_MSME_COMPLIANCE').length
  const gate2 = recs.filter((r) => r.action === 'PAY_EARLY_DISCOUNT').length

  const toggle = (id) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const sendForApproval = async () => {
    if (selected.size === 0) return
    setSending(true)
    try {
      const res = await api.createApproval([...selected])
      setApproveUrl(res.approve_url)
      toast(`Secure approval link created for ${res.invoice_count} payment(s) — valid 24 h`, 'success')
    } catch (e) {
      toast(e.message, 'error')
    } finally {
      setSending(false)
    }
  }

  const flagTone = (r) => {
    if (r.action === 'PAY_MSME_COMPLIANCE') return 'red'
    if (r.action === 'PAY_EARLY_DISCOUNT') return 'gold'
    if (r.action === 'DEFER') return 'red'
    if (r.action === 'APPROVED') return 'green'
    return 'gray'
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Payment Desk</h1>
          <p className="page-sub">
            The prioritised payment queue with the rule behind every row. Inspect a decision,
            then send it for CFO approval — HISAAB records decisions; it never transfers money.
          </p>
        </div>
        <div className="page-actions">
          <button className="btn btn--primary btn--sm" onClick={runEngine} disabled={planLoading}>
            {planLoading ? <Loader2 size={13} className="spin" aria-hidden="true" /> : <ShieldCheck size={13} aria-hidden="true" />}
            {planLoading ? 'Running engine…' : 'Run payment engine'}
          </button>
        </div>
      </div>

      {recs.length > 0 && (
        <div className="statrow" style={{ marginBottom: 'var(--sp-4)' }}>
          <div className="card stat">
            <div className="stat-label">Gate 1 · Compliance</div>
            <div className="stat-value">{gate1}</div>
            <div className="stat-sub">statutory MSME deadlines in window</div>
          </div>
          <div className="card stat">
            <div className="stat-label">Gate 2 · Discounts</div>
            <div className="stat-value">{gate2}</div>
            <div className="stat-sub">APR above hurdle + cash-safe</div>
          </div>
          <div className="card stat">
            <div className="stat-label">Gate 3 · Scheduled</div>
            <div className="stat-value">{recs.length - gate1 - gate2}</div>
            <div className="stat-sub">riding to their due dates</div>
          </div>
          <div className="card stat">
            <div className="stat-label">Recommended savings</div>
            <div className="stat-value">{fmtRupees(plan.facts.total_savings_rupees)}</div>
            <div className="stat-sub">only on approved decisions does it lock in</div>
          </div>
        </div>
      )}

      <Card pad={false}>
        <div className="filterbar">
          {FILTERS.map(([key, label]) => (
            <button key={key} className={`fchip ${filter === key ? 'active' : ''}`} onClick={() => setFilter(key)}>
              {label}
            </button>
          ))}
          <div style={{ marginLeft: 'auto', position: 'relative' }}>
            <Search size={14} aria-hidden="true" style={{ position: 'absolute', left: 10, top: 9, color: 'var(--text-muted)' }} />
            <input className="searchbox" style={{ paddingLeft: 30, minWidth: 200 }}
                   placeholder="Search vendor or invoice…" value={query}
                   onChange={(e) => setQuery(e.target.value)} aria-label="Search payments" />
          </div>
        </div>

        {rows.length === 0 ? (
          <EmptyState
            title="Nothing in this queue"
            action={<button className="btn btn--primary btn--sm" onClick={runEngine} disabled={planLoading}>Run payment engine</button>}
          >
            {recs.length === 0
              ? 'The engine has not produced recommendations yet. Run it to build today\'s payment queue.'
              : 'No rows match this filter right now.'}
          </EmptyState>
        ) : (
          <div className="tablewrap">
            <table className="hx">
              <thead>
                <tr>
                  <th className="no-sort" style={{ width: 30 }}><span className="sr-only">Priority flag</span></th>
                  <th>Supplier / Invoice</th>
                  <th>Decision</th>
                  <th>Pay by</th>
                  <th className="num">Amount (₹)</th>
                  <th className="num">Savings (₹)</th>
                  <th>Approval</th>
                  <th className="no-sort"><span className="sr-only">Inspect</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const days = r.pay_by ? Math.round((new Date(r.pay_by + 'T00:00:00') - new Date(new Date().toDateString())) / 86400000) : null
                  const isApprovedRow = r.action === 'APPROVED'
                  return (
                    <tr key={r.invoice_id}>
                      <td className="rowflag"><div className={flagTone(r)} /></td>
                      <td data-label="Supplier">
                        <strong>{r.vendor_name}</strong>
                        <small style={{ display: 'block', color: 'var(--text-muted)' }}>{r.invoice_no}</small>
                      </td>
                      <td data-label="Decision">
                        {isApprovedRow ? <Pill tone="approved">Approved</Pill> : <ActionPill action={r.action} />}
                        {r.stale && <span className="chip chip--neutral" style={{ marginLeft: 6 }}>stale</span>}
                      </td>
                      <td data-label="Pay by">
                        {fmtDate(r.pay_by)}
                        <small style={{ display: 'block', color: days < 0 ? 'var(--red-600)' : 'var(--text-muted)' }}>
                          {daysLabel(days)}
                        </small>
                      </td>
                      <td className="num" data-label="Amount">{fmtRupees(isApprovedRow ? r.gross_rupees : r.net_payable_rupees ?? r.gross_rupees)}</td>
                      <td className="num" data-label="Savings" style={{ color: r.savings_rupees > 0 ? 'var(--green-600)' : 'var(--text-muted)' }}>
                        {r.savings_rupees > 0 ? fmtRupees(r.savings_rupees) : '—'}
                      </td>
                      <td data-label="Approval">
                        {isApprovedRow ? <Pill tone="approved">Recorded</Pill> : (
                          <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 12.5, cursor: 'pointer' }}>
                            <input type="checkbox" checked={selected.has(r.invoice_id)} onChange={() => toggle(r.invoice_id)}
                                   disabled={r.action === 'DEFER'}
                                   aria-label={`Send ${r.vendor_name} ${r.invoice_no} for approval`} />
                            Send
                          </label>
                        )}
                      </td>
                      <td data-label="Inspect">
                        <button className="btn btn--ghost btn--sm" onClick={() => setDetail(r)}>
                          <Eye size={13} aria-hidden="true" /> Why?
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        {selected.size > 0 && (
          <div className="filterbar" style={{ borderTop: '1px solid var(--border)', borderBottom: 'none', background: 'var(--gold-10)' }}>
            <span style={{ fontSize: 13, fontWeight: 600 }}>{selected.size} payment(s) selected</span>
            <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              gross {fmtRupees([...selected].reduce((s, id) => s + (invoices.find((i) => i.invoice_id === id)?.gross_rupees ?? 0), 0))}
            </span>
            <button className="btn btn--primary btn--sm" style={{ marginLeft: 'auto' }} onClick={sendForApproval} disabled={sending}>
              {sending ? <Loader2 size={13} className="spin" aria-hidden="true" /> : <Send size={13} aria-hidden="true" />}
              Send for CFO approval
            </button>
          </div>
        )}
      </Card>

      {approveUrl && (
        <div className="card card-pad" style={{ marginTop: 'var(--sp-4)', borderColor: 'var(--info-border)', background: 'var(--info-bg)' }}>
          <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
            <Info size={16} aria-hidden="true" style={{ color: 'var(--info)', flexShrink: 0, marginTop: 2 }} />
            <div>
              <div style={{ fontWeight: 700, fontSize: 13.5 }}>Secure approval link ready</div>
              <p style={{ fontSize: 12.5, color: 'var(--text-secondary)', margin: '4px 0 8px', lineHeight: 1.6 }}>
                Single-use, expires in 24 hours. In production this link is emailed to the CFO via SES.
                Opening it shows a review page — approving requires a deliberate POST, so email scanners
                cannot consume the token.
              </p>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <a className="btn btn--primary btn--sm" href={approveUrl} target="_blank" rel="noreferrer">
                  Open CFO review page
                </a>
                <button className="btn btn--ghost btn--sm" onClick={() => { navigator.clipboard?.writeText(approveUrl); toast('Link copied', 'success') }}>
                  Copy link
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {detail && <DetailModal rec={detail} invoice={invoices.find((i) => i.invoice_id === detail.invoice_id)} onClose={() => setDetail(null)} />}
    </div>
  )
}

function DetailModal({ rec, invoice, onClose }) {
  const facts = rec
  return (
    <div className="overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label="Decision detail">
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <header className="modal-head">
          <div>
            <div className="card-title">{facts.vendor_name} · {facts.invoice_no}</div>
            <div className="card-sub">{ACTION_LABELS[facts.action] || facts.action}</div>
          </div>
          <button className="btn btn--ghost btn--sm" style={{ marginLeft: 'auto' }} onClick={onClose}>Close</button>
        </header>
        <div className="modal-body">
          <div className="expand-grid" style={{ marginBottom: 14 }}>
            <div><dt>Rule selected</dt><dd><code style={{ fontSize: 12 }}>{facts.rule || '—'}</code></dd></div>
            <div><dt>Gate</dt><dd>{GATE_NAMES[facts.gate] || '—'}</dd></div>
            <div><dt>Pay by</dt><dd>{fmtDate(facts.pay_by)}</dd></div>
            <div><dt>Gross</dt><dd>{fmtRupees(facts.gross_rupees)}</dd></div>
            <div><dt>Net payable</dt><dd>{fmtRupees(facts.net_payable_rupees ?? facts.gross_rupees)}</dd></div>
            <div><dt>Savings</dt><dd>{fmtRupees(facts.savings_rupees)}</dd></div>
            <div><dt>APR</dt><dd>{facts.apr ? fmtPct(facts.apr) : '—'}</dd></div>
            <div><dt>MSME deadline</dt><dd>{facts.msme_deadline ? fmtDate(facts.msme_deadline) : 'N/A'}</dd></div>
          </div>

          <p className="reason-note">{facts.reason}</p>

          {invoice && (
            <div style={{ marginTop: 14 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: 8 }}>
                Source data (from the invoice record)
              </div>
              <div className="expand-grid">
                <div><dt>Invoice date</dt><dd>{fmtDate(invoice.invoice_date)}</dd></div>
                <div><dt>Due date</dt><dd>{fmtDate(invoice.due_date)}</dd></div>
                <div><dt>Terms</dt><dd>{invoice.discount_pct > 0 ? `${invoice.discount_pct}% / ${invoice.discount_days}d net ${invoice.net_days}d` : 'no discount'}</dd></div>
                <div><dt>MSME status</dt><dd>{invoice.msme_type}</dd></div>
                <div><dt>Status</dt><dd><StatusPill status={invoice.status} /></dd></div>
              </div>
            </div>
          )}

          <p style={{ marginTop: 14, fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.6 }}>
            Assumptions: hurdle rate and cash buffer shown on the Overview what-if panel apply here.
            Approval records the decision and updates cash projections; it does not move money.
          </p>
        </div>
        <footer className="modal-foot">
          <button className="btn btn--primary" onClick={onClose}>Understood</button>
        </footer>
      </div>
    </div>
  )
}
