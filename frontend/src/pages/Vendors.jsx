/**
 * HISAAB — Vendor intelligence: exposure, MSME status, deadlines, risk.
 */
import { useState } from 'react'
import { useStore } from '../store.jsx'
import { Card, Pill, EmptyState, LegalDisclaimer } from '../components/ui.jsx'
import { fmtRupees, fmtDate, fmtPct } from '../format.js'

export default function Vendors() {
  const { vendors, invoices } = useStore()
  const [query, setQuery] = useState('')
  const [detailId, setDetailId] = useState(null)

  const list = vendors.filter((v) =>
    v.name?.toLowerCase().includes(query.toLowerCase()))

  const detail = detailId ? vendors.find((v) => v.vendor_id === detailId) : null
  const detailInvoices = detail
    ? invoices.filter((i) => i.vendor_id === detail.vendor_id)
    : []

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Vendors</h1>
          <p className="page-sub">
            Supplier exposure, MSME classification and payment behaviour. Risk notes come from
            the labelled sample payment history — not fabricated scores.
          </p>
        </div>
        <div className="page-actions">
          <input className="searchbox" placeholder="Search vendors…" value={query}
                 onChange={(e) => setQuery(e.target.value)} aria-label="Search vendors" />
        </div>
      </div>

      <Card pad={false}>
        {list.length === 0 ? (
          <EmptyState title="No vendors match">Try a different search.</EmptyState>
        ) : (
          <div className="tablewrap">
            <table className="hx">
              <thead>
                <tr>
                  <th>Vendor</th>
                  <th>Classification</th>
                  <th className="num">Outstanding (₹)</th>
                  <th className="num">Pending</th>
                  <th>Next MSME deadline</th>
                  <th className="num">Live discounts</th>
                  <th>Risk</th>
                  <th className="no-sort"><span className="sr-only">Open</span></th>
                </tr>
              </thead>
              <tbody>
                {list.map((v) => (
                  <tr key={v.vendor_id}>
                    <td data-label="Vendor">
                      <strong>{v.name}</strong>
                      <small style={{ display: 'block', color: 'var(--text-muted)' }}>{v.location || '—'} · {v.activity_type || 'activity unknown'}</small>
                    </td>
                    <td data-label="Classification">
                      <span className={`chip ${v.msme_type === 'micro' || v.msme_type === 'small' ? 'chip--info' : 'chip--neutral'}`}>
                        {v.msme_type === 'none' ? 'non-MSME' : `MSME ${v.msme_type}`}
                      </span>
                    </td>
                    <td className="num" data-label="Outstanding">{fmtRupees(v.outstanding_rupees)}</td>
                    <td className="num" data-label="Pending">{v.pending_count}</td>
                    <td data-label="Deadline">{v.next_msme_deadline ? fmtDate(v.next_msme_deadline) : '—'}</td>
                    <td className="num" data-label="Discounts" style={{ color: v.live_discount_rupees > 0 ? 'var(--green-600)' : 'var(--text-muted)' }}>
                      {v.live_discount_rupees > 0 ? fmtRupees(v.live_discount_rupees) : '—'}
                    </td>
                    <td data-label="Risk">
                      {v.risk_flag
                        ? <Pill tone="defer">Watch</Pill>
                        : <Pill tone="approved">Steady</Pill>}
                    </td>
                    <td data-label="Profile">
                      <button className="btn btn--ghost btn--sm" onClick={() => setDetailId(v.vendor_id)}>Profile</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {detail && (
        <div className="overlay" onClick={() => setDetailId(null)} role="dialog" aria-modal="true" aria-label="Vendor profile">
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <header className="modal-head">
              <div>
                <div className="card-title">{detail.name}</div>
                <div className="card-sub">{detail.location} · {detail.activity_type || 'activity unknown'}</div>
              </div>
              <button className="btn btn--ghost btn--sm" style={{ marginLeft: 'auto' }} onClick={() => setDetailId(null)}>Close</button>
            </header>
            <div className="modal-body">
              <div className="statrow" style={{ marginBottom: 16 }}>
                <div className="card stat">
                  <div className="stat-label">Outstanding</div>
                  <div className="stat-value">{fmtRupees(detail.outstanding_rupees)}</div>
                </div>
                <div className="card stat">
                  <div className="stat-label">On-time rate</div>
                  <div className="stat-value">{detail.on_time_rate != null ? fmtPct(detail.on_time_rate * 100, 0) : '—'}</div>
                  <div className="stat-sub">sample history</div>
                </div>
                <div className="card stat">
                  <div className="stat-label">MSME</div>
                  <div className="stat-value" style={{ fontSize: 16 }}>{detail.msme_type}</div>
                  <div className="stat-sub">{detail.has_written_agreement ? '45-day agreement' : '15-day default'}</div>
                </div>
              </div>

              <dl className="expand-grid" style={{ marginBottom: 14 }}>
                <div><dt>GSTIN</dt><dd>{detail.gstin || '—'}</dd></div>
                <div><dt>Udyam</dt><dd>{detail.udyam_number || 'not on record'}</dd></div>
              </dl>

              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '.05em', marginBottom: 8 }}>
                Invoices
              </div>
              {detailInvoices.length === 0 ? (
                <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>No invoices for this vendor.</p>
              ) : (
                <div className="tablewrap" style={{ maxHeight: 240 }}>
                  <table className="hx">
                    <thead>
                      <tr><th>Invoice</th><th className="num">Amount</th><th>Due</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                      {detailInvoices.map((i) => (
                        <tr key={i.invoice_id}>
                          <td>{i.invoice_no}</td>
                          <td className="num">{fmtRupees(i.gross_rupees)}</td>
                          <td>{fmtDate(i.due_date)}</td>
                          <td><Pill tone={i.status === 'approved' ? 'approved' : 'pending'}>{i.status}</Pill></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div style={{ marginTop: 14 }}>
                <p className="disclaimer">{detail.msme_type === 'micro' || detail.msme_type === 'small'
                  ? 'Section 43B(h) likely applies to payments to this supplier — deduction timing follows the actual payment year. Confirm with your CA.'
                  : '43B(h) may not apply. Confirm with your CA.'}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      <div style={{ marginTop: 'var(--sp-4)' }}>
        <LegalDisclaimer />
      </div>
    </div>
  )
}
