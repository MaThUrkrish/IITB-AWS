/**
 * HISAAB — Approvals: secure approval links + decision history.
 * Shows the approval ledger (created links, used/expired state) and lets the
 * finance manager issue a CFO approval link from the current plan.
 */
import { useEffect, useState } from 'react'
import { ExternalLink, Copy, Loader2, ShieldCheck, Mail } from 'lucide-react'
import { useStore } from '../store.jsx'
import { api } from '../api.js'
import { Card, Pill, EmptyState, ActionPill } from '../components/ui.jsx'
import { fmtRupees, fmtDateTime, fmtDate } from '../format.js'

export default function Approvals() {
  const { plan, invoices, toast, refresh } = useStore()
  const [approvals, setApprovals] = useState(null)
  const [selected, setSelected] = useState(() => new Set())
  const [link, setLink] = useState(null)
  const [sending, setSending] = useState(false)

  const load = () => api.approvals().then(setApprovals).catch(() => setApprovals([]))
  useEffect(load, [])

  const recs = (plan?.facts?.recommendations ?? []).filter(
    (r) => r.action === 'PAY_MSME_COMPLIANCE' || r.action === 'PAY_EARLY_DISCOUNT',
  )

  const toggle = (id) => setSelected((prev) => {
    const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n
  })

  const create = async () => {
    setSending(true)
    try {
      const res = await api.createApproval([...selected])
      setLink(res.approve_url)
      toast(`Approval link issued (${res.invoice_count} payment(s), 24 h validity)`, 'success')
      load()
    } catch (e) {
      toast(e.message, 'error')
    } finally {
      setSending(false)
    }
  }

  const gross = [...selected].reduce(
    (s, id) => s + (invoices.find((i) => i.invoice_id === id)?.gross_rupees ?? 0), 0)

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Approvals</h1>
          <p className="page-sub">
            CFO approval workflow. A link opens a <strong>review page</strong>; the approval itself
            requires a deliberate confirmation POST, so email link-scanners can never consume a decision.
          </p>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 'var(--sp-4)' }}>
        <Card title="Draft a CFO approval"
              sub="Select today's Gate 1 + Gate 2 actions to include"
              right={<span className="chip chip--neutral">{recs.length} action(s) in plan</span>}>
          {recs.length === 0 ? (
            <EmptyState title="No approval-worthy actions yet">
              Run the payment engine first — Gate 1 (compliance) and Gate 2 (discount)
              recommendations will appear here for selection.
            </EmptyState>
          ) : (
            <>
              <div style={{ display: 'grid', gap: 8, marginBottom: 14 }}>
                {recs.map((r) => (
                  <label key={r.invoice_id} style={{ display: 'flex', gap: 10, alignItems: 'flex-start', fontSize: 13, cursor: 'pointer', borderBottom: '1px dashed var(--border)', paddingBottom: 8 }}>
                    <input type="checkbox" checked={selected.has(r.invoice_id)} onChange={() => toggle(r.invoice_id)}
                           aria-label={`Include ${r.vendor_name} ${r.invoice_no}`} style={{ marginTop: 3 }} />
                    <span style={{ flex: 1 }}>
                      <strong>{r.vendor_name}</strong> · {r.invoice_no}
                      <span style={{ display: 'block', color: 'var(--text-muted)', fontSize: 12 }}>
                        {fmtRupees(r.net_payable_rupees)} · pay by {fmtDate(r.pay_by)}
                        {r.savings_rupees > 0 && <> · saves <strong style={{ color: 'var(--green-600)' }}>{fmtRupees(r.savings_rupees)}</strong></>}
                      </span>
                      <ActionPill action={r.action} />
                    </span>
                  </label>
                ))}
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                <span style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                  {selected.size} selected · gross {fmtRupees(gross)}
                </span>
                <button className="btn btn--primary btn--sm" style={{ marginLeft: 'auto' }}
                        onClick={create} disabled={sending || selected.size === 0}>
                  {sending ? <Loader2 size={13} className="spin" aria-hidden="true" /> : <ShieldCheck size={13} aria-hidden="true" />}
                  Issue secure link
                </button>
              </div>
            </>
          )}
          {link && (
            <div style={{ marginTop: 14, border: '1px solid var(--info-border)', background: 'var(--info-bg)', borderRadius: 10, padding: 12 }}>
              <div style={{ fontSize: 12.5, fontWeight: 700, marginBottom: 6 }}>
                <Mail size={13} aria-hidden="true" style={{ verticalAlign: '-2px', marginRight: 5 }} />
                Link ready (in production: emailed via SES)
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <a className="btn btn--primary btn--sm" href={link} target="_blank" rel="noreferrer">
                  <ExternalLink size={13} aria-hidden="true" /> Open review page
                </a>
                <button className="btn btn--ghost btn--sm"
                        onClick={() => { navigator.clipboard?.writeText(link); toast('Copied', 'success') }}>
                  <Copy size={13} aria-hidden="true" /> Copy
                </button>
              </div>
            </div>
          )}
        </Card>

        <Card title="How the secure flow works" sub="Fixes the classic GET-approval defect">
          <ol style={{ fontSize: 13, lineHeight: 1.9, color: 'var(--text-secondary)', paddingLeft: 18, margin: 0 }}>
            <li>A cryptographically random single-use token is generated (its SHA-256 <em>hash</em> is stored — never the token).</li>
            <li>The link carries only the token; no invoice IDs or payment data travel in the URL.</li>
            <li><strong>GET</strong> renders a review page and consumes nothing — email scanners are harmless.</li>
            <li><strong>POST</strong> performs a conditional single-use update; expired/used/unknown tokens are rejected.</li>
            <li>On approval: invoices marked approved, cash deducted once, savings locked in, audit events written.</li>
          </ol>
          <p style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 12 }}>
            Approving records a decision and updates projections — HISAAB does not transfer money.
          </p>
        </Card>
      </div>

      <Card title="Approval ledger" sub="Every link ever issued, with its state" pad={false}>
        {!approvals?.length ? (
          <EmptyState title="No approvals issued yet">
            Approval links you create (and email previews) appear here with their lifecycle state.
          </EmptyState>
        ) : (
          <div className="tablewrap">
            <table className="hx">
              <thead>
                <tr>
                  <th>Token (hash prefix)</th><th>Invoices</th>
                  <th>Created</th><th>State</th><th>Approved at / by</th>
                </tr>
              </thead>
              <tbody>
                {approvals.map((a) => (
                  <tr key={a.token_hash_prefix}>
                    <td data-label="Token"><code>{a.token_hash_prefix}…</code></td>
                    <td data-label="Invoices">{a.invoice_ids.length}</td>
                    <td data-label="Created">{fmtDateTime(a.created_at)}</td>
                    <td data-label="State">
                      {a.used ? <Pill tone="approved">Approved</Pill>
                        : a.expired ? <Pill tone="defer">Expired</Pill>
                        : <Pill tone="pending">Awaiting approval</Pill>}
                    </td>
                    <td data-label="Approved by">
                      {a.approved_at ? `${fmtDateTime(a.approved_at)} · ${a.approved_by || 'CFO'}` : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div style={{ marginTop: 'var(--sp-4)' }}>
        <button className="btn btn--ghost btn--sm" onClick={refresh}>Refresh data</button>
      </div>
    </div>
  )
}
