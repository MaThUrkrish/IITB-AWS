/**
 * HISAAB — Activity & Audit: append-only event timeline with server timestamps.
 */
import { useEffect, useState } from 'react'
import {
  UploadCloud, Cpu, ShieldCheck, FileCheck2, Bell, Settings2,
  RotateCcw, AlertTriangle, CheckCircle2, Eye, Pencil, History,
} from 'lucide-react'
import { api } from '../api.js'
import { Card, EmptyState, Skeleton } from '../components/ui.jsx'
import { fmtDateTime } from '../format.js'

const ICONS = {
  invoice_uploaded: [UploadCloud, 'info'],
  extraction_completed: [Eye, 'info'],
  extraction_needs_review: [AlertTriangle, 'gold'],
  invoice_confirmed: [CheckCircle2, 'green'],
  invoice_corrected: [Pencil, 'gold'],
  vendor_created: [UploadCloud, 'info'],
  facts_validated: [CheckCircle2, 'green'],
  payment_plan_generated: [Cpu, 'gold'],
  briefing_generated: [Bell, 'info'],
  approval_requested: [ShieldCheck, 'info'],
  approval_confirmed: [ShieldCheck, 'green'],
  decision_recorded: [FileCheck2, 'green'],
  notification_preview: [Bell, 'info'],
  settings_updated: [Settings2, 'gold'],
  demo_reset: [RotateCcw, 'gold'],
}

export default function AuditTrail() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  const load = () => {
    api.audit(300).then(setData).catch((e) => setError(e.message))
  }
  useEffect(() => { load() }, [])

  if (error) return <div className="card"><EmptyState title="Could not load audit trail">{error}</EmptyState></div>
  if (!data) return <div className="card"><Skeleton rows={7} /></div>

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Activity & Audit</h1>
          <p className="page-sub">
            Every consequential action — uploads, extractions, engine runs, approvals, decisions —
            with server-generated timestamps. History is append-only; nobody silently edits the trail.
          </p>
        </div>
        <div className="page-actions">
          <span className="chip chip--neutral">{data.total} events</span>
          <button className="btn btn--ghost btn--sm" onClick={load}>Refresh</button>
        </div>
      </div>

      <Card pad={false}>
        {data.events.length === 0 ? (
          <EmptyState title="No events yet">
            Upload an invoice or run the payment engine — every step is recorded here.
          </EmptyState>
        ) : (
          <div style={{ padding: 'var(--sp-5)' }}>
            <div className="timeline">
              {data.events.map((e) => {
                const [Icon, tone] = ICONS[e.type] || [History, 'gray']
                return (
                  <div className="tl-row" key={e.id}>
                    <div className={`tl-dot ${tone}`}><Icon size={12} aria-hidden="true" /></div>
                    <div>
                      <div className="tl-title">{e.type.replace(/_/g, ' ')}</div>
                      <div className="tl-detail">{e.detail}</div>
                      <div className="tl-meta">
                        <span>{fmtDateTime(e.ts)}</span>
                        <span>actor: {e.actor}</span>
                        {e.invoice_id && <span>ref: {e.invoice_id}</span>}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
