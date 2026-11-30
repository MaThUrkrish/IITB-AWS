/**
 * HISAAB — Reports: live CSV exports of engine/store data.
 */
import { useEffect, useState } from 'react'
import { Download, FileSpreadsheet } from 'lucide-react'
import { api } from '../api.js'
import { Card, EmptyState, Skeleton, SampleChip } from '../components/ui.jsx'

const DESCRIPTIONS = {
  payment_priority: 'Every pending invoice with its gate, action, pay-by date, savings, APR and the exact rule that selected it.',
  vendor_outstanding: 'Outstanding balance and pending invoice count per vendor, with MSME classification.',
  msme_deadline: 'All MSME invoices with statutory basis, deadline, days left and status.',
  discount_opportunities: 'Discounted invoices with APR, window end and live/expired state.',
  approved_decisions: 'Approved payment decisions with gross and locked-in savings.',
  audit_activity: 'Append-only audit events with server timestamps and actors.',
}

export default function Reports() {
  const [reports, setReports] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.reports().then(setReports).catch((e) => setError(e.message))
  }, [])

  if (error) return <div className="card"><EmptyState title="Could not load reports">{error}</EmptyState></div>
  if (!reports) return <div className="card"><Skeleton rows={5} /></div>

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Reports</h1>
          <p className="page-sub">
            Exports are generated live from the engine and store — never from fake or random
            values. Demo records are labelled in the export content and in the app header.
          </p>
          <div style={{ marginTop: 8 }}><SampleChip /> <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>this workspace runs on labelled sample data</span></div>
        </div>
      </div>

      <div className="land-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
        {reports.reports.map((r) => (
          <Card key={r.key} title={r.name} sub={DESCRIPTIONS[r.key]}
                right={
                  <a className="btn btn--primary btn--sm" href={`/api/reports/${r.key}/csv`} download>
                    <Download size={13} aria-hidden="true" /> CSV
                  </a>
                }>
          <p style={{ fontSize: 12.5, color: 'var(--text-muted)', display: 'flex', gap: 8, alignItems: 'center' }}>
            <FileSpreadsheet size={14} aria-hidden="true" />
            Generated fresh on every download · {r.key}.csv
          </p>
        </Card>
        ))}
      </div>
    </div>
  )
}
