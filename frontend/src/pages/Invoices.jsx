/**
 * HISAAB — Invoice management: upload/import, extraction review, table.
 * Extraction honesty: CSV is really parsed; PDF/image files get labelled
 * demo-sample fields that REQUIRE manual confirmation.
 */
import { useMemo, useRef, useState } from 'react'
import { UploadCloud, FileSpreadsheet, FileText, Loader2, AlertTriangle, CheckCircle2 } from 'lucide-react'
import { useStore } from '../store.jsx'
import { api } from '../api.js'
import { Card, StatusPill, EmptyState, Pill } from '../components/ui.jsx'
import { fmtRupees, fmtDate, fmtPct, fmtDateShort } from '../format.js'

const FILTERS = [
  ['all', 'All'],
  ['pending', 'Pending'],
  ['approved', 'Approved'],
  ['discount_live', 'Discount live'],
  ['compliance', 'MSME window'],
  ['review', 'Needs review'],
]

export default function Invoices() {
  const { invoices, refresh, toast } = useStore()
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState(['due_date', 'asc'])
  const [expanded, setExpanded] = useState(null)
  const [detail, setDetail] = useState(null)

  const rows = useMemo(() => {
    let list = [...invoices]
    if (filter === 'pending') list = list.filter((i) => i.status === 'pending')
    if (filter === 'approved') list = list.filter((i) => i.status === 'approved')
    if (filter === 'discount_live') list = list.filter((i) => i.discount_live)
    if (filter === 'compliance') list = list.filter((i) => i.compliance_flag && i.status === 'pending')
    if (filter === 'review') list = list.filter((i) => i.status === 'pending' && !i.reviewed)
    if (query.trim()) {
      const q = query.trim().toLowerCase()
      list = list.filter((i) => i.vendor_name?.toLowerCase().includes(q) || i.invoice_no?.toLowerCase().includes(q))
    }
    const [key, dir] = sort
    list.sort((a, b) => {
      const av = a[key] ?? ''
      const bv = b[key] ?? ''
      const cmp = typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv))
      return dir === 'asc' ? cmp : -cmp
    })
    return list
  }, [invoices, filter, query, sort])

  const th = (key, label, num = false) => (
    <th className={num ? 'num' : ''} onClick={() => setSort(([k, d]) => [key, k === key && d === 'asc' ? 'desc' : 'asc'])}
        aria-sort={sort[0] === key ? (sort[1] === 'asc' ? 'ascending' : 'descending') : 'none'}>
      {label} {sort[0] === key ? (sort[1] === 'asc' ? '↑' : '↓') : ''}
    </th>
  )

  const urgency = (i) => {
    if (i.status !== 'pending') return 'gray'
    if (i.days_to_msme_deadline !== null && i.days_to_msme_deadline < 0) return 'red'
    if (i.compliance_flag || i.days_to_due < 0) return 'red'
    if (i.discount_live) return 'gold'
    return 'green'
  }

  const payBy = (i) => {
    if (i.status === 'approved') return { date: i.due_date, note: 'approved — scheduled to due date' }
    if (i.days_to_msme_deadline !== null && i.days_to_msme_deadline < 0) return { date: i.msme_deadline, note: 'statutory deadline — overdue' }
    if (i.compliance_flag) return { date: i.msme_deadline, note: 'statutory deadline' }
    if (i.discount_live) return { date: i.discount_window_end, note: `discount window (${i.discount_pct}%)` }
    return { date: i.due_date, note: 'due date' }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Invoices</h1>
          <p className="page-sub">
            Upload, import and review supplier invoices. Extracted fields are always confirmed
            by a human before they drive payment decisions.
          </p>
        </div>
      </div>

      <UploadPanel onDone={refresh} toast={toast} />

      <div style={{ marginTop: 'var(--sp-4)' }}>
      <Card pad={false}>
        <div className="filterbar">
          {FILTERS.map(([key, label]) => (
            <button key={key} className={`fchip ${filter === key ? 'active' : ''}`} onClick={() => setFilter(key)}>
              {label}
            </button>
          ))}
          <div style={{ marginLeft: 'auto' }}>
            <input className="searchbox" placeholder="Search vendor or invoice…" value={query}
                   onChange={(e) => setQuery(e.target.value)} aria-label="Search invoices" />
          </div>
        </div>

        {rows.length === 0 ? (
          <EmptyState title="No invoices match">
            Adjust the filters, or import invoices using the panel above.
          </EmptyState>
        ) : (
          <div className="tablewrap">
            <table className="hx">
              <thead>
                <tr>
                  <th className="no-sort" style={{ width: 30 }}><span className="sr-only">Urgency</span></th>
                  {th('invoice_no', 'Invoice')}
                  {th('vendor_name', 'Supplier')}
                  {th('gross_rupees', 'Amount (₹)', true)}
                  {th('due_date', 'Due')}
                  {th('msme_deadline', 'Pay by & reason')}
                  {th('discount_pct', 'Discount / APR', true)}
                  {th('status', 'Status')}
                  <th className="no-sort"><span className="sr-only">Expand</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((i) => {
                  const pb = payBy(i)
                  const open = expanded === i.invoice_id
                  return (
                    <InvoiceRowLite key={i.invoice_id} inv={i} open={open} pb={pb} urgency={urgency(i)}
                      onToggle={() => setExpanded(open ? null : i.invoice_id)}
                      onOpenDetail={() => openDetail(i, setDetail)} th={th} />
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      </div>

      {detail && (
        <InvoiceDetailModal detail={detail} onClose={() => setDetail(null)} onSaved={async () => { setDetail(null); await refresh() }} toast={toast} />
      )}
    </div>
  )
}

async function openDetail(i, setDetail) {
  try {
    const d = await api.invoice(i.invoice_id)
    setDetail(d)
  } catch {
    setDetail(i)
  }
}

function InvoiceRowLite({ inv: i, open, pb, urgency, onToggle, onOpenDetail }) {
  return (
    <>
      <tr>
        <td className="rowflag"><div className={urgency} /></td>
        <td data-label="Invoice"><strong>{i.invoice_no}</strong></td>
        <td data-label="Supplier">{i.vendor_name}<small style={{ display: 'block', color: 'var(--text-muted)' }}><span className="chip chip--neutral">{i.msme_type}</span></small></td>
        <td className="num" data-label="Amount">{fmtRupees(i.gross_rupees)}</td>
        <td data-label="Due">{fmtDateShort(i.due_date)}</td>
        <td data-label="Pay by">
          {fmtDateShort(pb.date)}
          <small style={{ display: 'block', color: pb.note.includes('overdue') ? 'var(--red-600)' : 'var(--text-muted)' }}>{pb.note}</small>
        </td>
        <td className="num" data-label="Discount">
          {i.discount_pct > 0 ? (
            <>
              {i.discount_pct}%
              <small style={{ display: 'block', color: 'var(--text-muted)' }}>APR {fmtPct(i.apr)}</small>
            </>
          ) : '—'}
        </td>
        <td data-label="Status">
          <StatusPill status={i.status} />
          {!i.reviewed && i.status === 'pending' && <span style={{ marginLeft: 6 }}><Pill tone="review">Review</Pill></span>}
        </td>
        <td data-label="Expand">
          <button className="btn btn--ghost btn--sm" onClick={onToggle} aria-expanded={open}>
            {open ? 'Hide' : 'Details'}
          </button>
        </td>
      </tr>
      {open && (
        <tr className="expand-tr">
          <td colSpan={9} className="expand-row">
            <div className="expand-grid">
              <div><dt>Invoice date</dt><dd>{fmtDate(i.invoice_date)}</dd></div>
              <div><dt>Terms</dt><dd>{i.discount_pct > 0 ? `${i.discount_pct}% / ${i.discount_days}d net ${i.net_days}d` : 'net only'}</dd></div>
              <div><dt>Discount window</dt><dd>{i.discount_window_end ? `${fmtDate(i.discount_window_end)} ${i.discount_live ? '(live)' : '(closed)'}` : '—'}</dd></div>
              <div><dt>MSME deadline</dt><dd>{i.msme_deadline ? fmtDate(i.msme_deadline) : 'not applicable'}</dd></div>
              <div><dt>Extraction</dt><dd>{i.extraction_mode === 'csv_parsed' ? 'Parsed from CSV' : i.extraction_mode === 'demo_sample' ? 'Demo sample — confirm!' : 'Seed data'}</dd></div>
              <div><dt>Days to due</dt><dd>{i.days_to_due}</dd></div>
              <div className="reason-note">
                {i.compliance_flag
                  ? `MSME ${i.msme_type} supplier: statutory window applies (${i.days_to_msme_deadline} day(s) ${i.days_to_msme_deadline < 0 ? 'overdue' : 'left'}). 43B(h) may be a timing concern if payment slips — confirm with your CA.`
                  : i.discount_live
                    ? `Early-payment discount of ${i.discount_pct}% worth ${fmtRupees(i.potential_savings_rupees)} is live until ${fmtDate(i.discount_window_end)}.`
                    : 'No statutory deadline inside 7 days and no live discount — normal scheduling applies.'}
                {' '}
                <em>Indicative information, not legal advice.</em>
              </div>
            </div>
            <div style={{ marginTop: 12 }}>
              <button className="btn btn--primary btn--sm" onClick={onOpenDetail}>Review / correct fields</button>
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

function UploadPanel({ onDone, toast }) {
  const inputRef = useRef(null)
  const [drag, setDrag] = useState(false)
  const [busy, setBusy] = useState(null)   // {name, progress}

  const handleFiles = async (files) => {
    for (const file of files) {
      setBusy({ name: file.name, progress: 0 })
      try {
        const res = await api.upload(file, (p) => setBusy({ name: file.name, progress: p }))
        toast(res.message || `Imported ${res.imported ?? 1} invoice(s)`, res.extraction_mode === 'demo_sample' ? 'info' : 'success')
      } catch (e) {
        toast(e.message, 'error')
      } finally {
        setBusy(null)
      }
    }
    await onDone()
  }

  return (
    <Card title="Import invoices" sub="PDF/PNG/JPG (max 5 MB) or CSV — CSV columns: vendor_name, invoice_no, invoice_date, amount, optional due_date, discount_pct, discount_days, net_days">
      <div
        className={`dropzone ${drag ? 'drag' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); handleFiles([...e.dataTransfer.files]) }}
        role="button" tabIndex={0}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click() }}
        aria-label="Upload invoice files"
      >
        <UploadCloud size={26} aria-hidden="true" style={{ color: 'var(--ink-40)' }} />
        <div className="dropzone-title">Drag & drop, or click to browse</div>
        <div className="dropzone-sub">
          PDF · PNG · JPG · CSV — MIME + file-signature validated on the server
        </div>
        <input ref={inputRef} type="file" accept=".pdf,.png,.jpg,.jpeg,.csv" multiple hidden
               onChange={(e) => { handleFiles([...e.target.files]); e.target.value = '' }} />
      </div>

      {busy && (
        <div className="upl-row" aria-live="polite">
          {busy.name.endsWith('.csv') ? <FileSpreadsheet size={16} aria-hidden="true" /> : <FileText size={16} aria-hidden="true" />}
          <span style={{ flexShrink: 0 }}>{busy.name}</span>
          <div className="upl-progress"><div style={{ width: `${busy.progress}%` }} /></div>
          <span className="tnum" style={{ fontSize: 12, color: 'var(--text-muted)' }}>{busy.progress}%</span>
        </div>
      )}

      <p className="disclaimer" style={{ marginTop: 12 }}>
        <AlertTriangle size={13} aria-hidden="true" style={{ verticalAlign: '-2px', marginRight: 6 }} />
        Extraction honesty: CSV files are parsed for real. PDF/image fields come from a
        <strong> demo extractor</strong> (Amazon Textract is not configured here) and are flagged
        <strong> Needs review</strong> until you confirm or correct them.
      </p>
    </Card>
  )
}

function InvoiceDetailModal({ detail, onClose, onSaved, toast }) {
  const [form, setForm] = useState({
    gross_rupees: detail.gross_rupees,
    invoice_date: detail.invoice_date,
    due_date: detail.due_date,
    discount_pct: detail.discount_pct,
    discount_days: detail.discount_days,
    net_days: detail.net_days,
    invoice_no: detail.invoice_no,
  })
  const [saving, setSaving] = useState(false)
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const save = async () => {
    setSaving(true)
    try {
      await api.confirmInvoice(detail.invoice_id, {
        gross_rupees: Number(form.gross_rupees),
        invoice_date: form.invoice_date,
        due_date: form.due_date,
        discount_pct: Number(form.discount_pct),
        discount_days: Number(form.discount_days),
        net_days: Number(form.net_days),
        invoice_no: form.invoice_no,
      })
      toast('Invoice fields confirmed — decision data updated', 'success')
      await onSaved()
    } catch (e) {
      toast(e.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const isDemo = detail.extraction_mode === 'demo_sample'

  return (
    <div className="overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label="Invoice review">
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <header className="modal-head">
          <div>
            <div className="card-title">{detail.invoice_no} — {detail.vendor_name}</div>
            <div className="card-sub">
              {isDemo && 'Demo extractor output — confirm or correct every field below.'}
              {detail.extraction_mode === 'csv_parsed' && 'Parsed from your CSV — confirm to lock.'}
              {detail.extraction_mode === 'seed' && 'Seed sample data.'}
            </div>
          </div>
          <button className="btn btn--ghost btn--sm" style={{ marginLeft: 'auto' }} onClick={onClose}>Close</button>
        </header>
        <div className="modal-body">
          {isDemo && (
            <p className="disclaimer" style={{ marginBottom: 14 }}>
              These fields were NOT read from your document — they are sample values pending
              review. Correct anything that differs from the paper invoice.
            </p>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <label style={labelStyle}>Invoice number
              <input className="searchbox" style={{ width: '100%' }} value={form.invoice_no} onChange={set('invoice_no')} />
            </label>
            <label style={labelStyle}>Amount (₹)
              <input className="searchbox" style={{ width: '100%' }} type="number" min="1" value={form.gross_rupees} onChange={set('gross_rupees')} />
            </label>
            <label style={labelStyle}>Invoice date
              <input className="searchbox" style={{ width: '100%' }} type="date" value={form.invoice_date} onChange={set('invoice_date')} />
            </label>
            <label style={labelStyle}>Due date
              <input className="searchbox" style={{ width: '100%' }} type="date" value={form.due_date} onChange={set('due_date')} />
            </label>
            <label style={labelStyle}>Discount %
              <input className="searchbox" style={{ width: '100%' }} type="number" min="0" max="99" step="0.1" value={form.discount_pct} onChange={set('discount_pct')} />
            </label>
            <label style={labelStyle}>Discount days
              <input className="searchbox" style={{ width: '100%' }} type="number" min="0" value={form.discount_days} onChange={set('discount_days')} />
            </label>
            <label style={labelStyle}>Net days
              <input className="searchbox" style={{ width: '100%' }} type="number" min="0" value={form.net_days} onChange={set('net_days')} />
            </label>
          </div>
        </div>
        <footer className="modal-foot">
          <button className="btn btn--ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn--primary" onClick={save} disabled={saving}>
            {saving ? <Loader2 size={13} className="spin" aria-hidden="true" /> : <CheckCircle2 size={13} aria-hidden="true" />}
            Confirm fields
          </button>
        </footer>
      </div>
    </div>
  )
}

const labelStyle = { fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)', display: 'grid', gap: 4 }
