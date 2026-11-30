/**
 * HISAAB — Compliance intelligence.
 * MSME statutory deadlines, Section 43B(h) concerns (with honest uncertainty),
 * MSME-1 draft readiness, missing vendor information.
 */
import { useEffect, useState } from 'react'
import { FileWarning, UserX } from 'lucide-react'
import { api } from '../api.js'
import { Card, Pill, EmptyState, Skeleton, LegalDisclaimer } from '../components/ui.jsx'
import { fmtRupees, fmtDate, daysLabel } from '../format.js'

export default function Compliance() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let live = true
    api.compliance()
      .then((d) => { if (live) setData(d) })
      .catch((e) => { if (live) setError(e.message) })
    return () => { live = false }
  }, [])

  if (error) return <div className="card"><EmptyState title="Could not load compliance data">{error}</EmptyState></div>
  if (!data) return <div className="card"><Skeleton rows={6} /></div>

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Compliance</h1>
          <p className="page-sub">
            Statutory payment windows under the MSMED Act and potential Section 43B(h)
            concerns. HISAAB helps you spot issues — it does not replace your chartered accountant.
          </p>
        </div>
        <div className="page-actions">
          <span className="chip chip--warn">{data.flagged.length} flagged</span>
          {data.overdue_count > 0 && <span className="chip chip--danger">{data.overdue_count} overdue</span>}
        </div>
      </div>

      <Card
        title="MSME statutory deadlines"
        sub="Micro/small suppliers: 15-day window (45 days with a written agreement) from invoice date"
        pad={false}
        className="board-card"
      >
        {data.flagged.length === 0 ? (
          <EmptyState title="No statutory deadlines in the 7-day window">
            When an MSME invoice's payment window approaches, it appears here with the reason.
          </EmptyState>
        ) : (
          <div className="tablewrap">
            <table className="hx">
              <thead>
                <tr>
                  <th>Supplier / Invoice</th><th>Basis</th><th>Deadline</th>
                  <th className="num">Amount (₹)</th><th>Why flagged</th><th>Section 43B(h)</th>
                </tr>
              </thead>
              <tbody>
                {data.flagged.map((i) => (
                  <tr key={i.invoice_id}>
                    <td data-label="Supplier">
                      <strong>{i.vendor_name}</strong>
                      <small style={{ display: 'block', color: 'var(--text-muted)' }}>{i.invoice_no} · MSME {i.msme_type}</small>
                    </td>
                    <td data-label="Basis"><span className="chip chip--neutral">{i.basis}</span></td>
                    <td data-label="Deadline">
                      {fmtDate(i.deadline)}
                      <small style={{ display: 'block', color: i.overdue ? 'var(--red-600)' : 'var(--text-muted)' }}>
                        {daysLabel(i.days_left)}
                      </small>
                    </td>
                    <td className="num" data-label="Amount">{fmtRupees(i.amount_rupees)}</td>
                    <td data-label="Why" style={{ maxWidth: 240, fontSize: 12.5 }}>{i.why}</td>
                    <td data-label="43B(h)" style={{ maxWidth: 240, fontSize: 12.5, color: 'var(--text-secondary)' }}>{i['43bh']}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="grid-2" style={{ marginBlock: 'var(--sp-4)' }}>
        <Card title={<span style={{ display: 'inline-flex', gap: 8, alignItems: 'center' }}><FileWarning size={15} aria-hidden="true" /> MSME-1 readiness</span>}
               sub="Half-yearly delayed-payment return status">
          <p style={{ fontSize: 13.5, lineHeight: 1.7, marginBottom: 10 }}>
            Where an MSME supplier is paid after the statutory window, Form MSME-1 requires
            disclosure of the delay. HISAAB pre-collects the delayed-payment facts from your
            ledger so the form is mostly filled for you.
          </p>
          <Pill tone="review">{data.msme1_status}</Pill>
          <div style={{ marginTop: 12 }}>
            <LegalDisclaimer />
          </div>
        </Card>

        <Card title={<span style={{ display: 'inline-flex', gap: 8, alignItems: 'center' }}><UserX size={15} aria-hidden="true" /> Missing vendor information</span>}
               sub="Gaps that weaken compliance detection">
          {data.missing_vendor_info.length === 0 ? (
            <p style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>All vendor records carry classification and Udyam details.</p>
          ) : (
            <div style={{ display: 'grid', gap: 8 }}>
              {data.missing_vendor_info.map((m) => (
                <div key={m.vendor_id + m.missing} style={{ fontSize: 13, display: 'flex', justifyContent: 'space-between', gap: 10, borderBottom: '1px dashed var(--border)', paddingBottom: 7 }}>
                  <span>{m.name}</span>
                  <span className="chip chip--warn">{m.missing}</span>
                </div>
              ))}
            </div>
          )}
          <p style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 12 }}>
            Vendor classification (manufacturer / service provider / trader) and Udyam status
            determine which statutory provisions apply — keep them current.
          </p>
        </Card>
      </div>

      <Card title="How compliance flags are computed">
        <ul style={{ fontSize: 13.5, lineHeight: 1.8, color: 'var(--text-secondary)', paddingLeft: 20, margin: 0 }}>
          <li>MSME classification comes from the vendor record (Udyam / manual entry) — never guessed from an invoice.</li>
          <li>Statutory window: invoice date + 15 days; +45 days where a written agreement exists (as applicable under the MSMED Act).</li>
          <li>Section 43B(h): payment-timing consequences for deduction — applicability depends on supplier classification and conditions, so every flag says <em>"confirm with your CA"</em>.</li>
          <li>A delayed payment does not permanently disallow the expense; the deduction may shift to the year of actual payment.</li>
        </ul>
        <div style={{ marginTop: 12 }}>
          <LegalDisclaimer />
        </div>
      </Card>
    </div>
  )
}
