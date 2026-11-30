/**
 * HISAAB — Settings: cash buffer, discount hurdle rate, integrations status.
 */
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useStore } from '../store.jsx'
import { Card, LegalDisclaimer } from '../components/ui.jsx'
import { fmtRupees } from '../format.js'

export default function Settings() {
  const { meta, health, toast, loadCore } = useStore()
  const [buffer, setBuffer] = useState(null)
  const [hurdle, setHurdle] = useState(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (meta?.settings) {
      requestAnimationFrame(() => {
        setBuffer((b) => b ?? meta.settings.buffer_rupees)
        setHurdle((h) => h ?? meta.settings.hurdle_rate_pct)
      })
    }
  }, [meta])

  const save = async () => {
    setSaving(true)
    try {
      await api.updateSettings({ buffer_rupees: Number(buffer), hurdle_rate_pct: Number(hurdle) })
      toast('Settings saved — engine will use them on the next run', 'success')
      await loadCore()
    } catch (e) {
      toast(e.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const dirty = meta?.settings && (buffer !== meta.settings.buffer_rupees || hurdle !== meta.settings.hurdle_rate_pct)

  return (
    <div>
      <div className="page-head">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-sub">Engine assumptions and integration status. Changes are recorded in the audit trail.</p>
        </div>
      </div>

      <div className="grid-2">
        <Card title="Payment engine assumptions" sub="Apply to every subsequent engine run and report">
          <label style={{ display: 'grid', gap: 6, marginBottom: 16, fontSize: 12.5, fontWeight: 600, color: 'var(--text-secondary)' }}>
            Minimum cash buffer (₹)
            <input className="searchbox" type="number" min="0" step="25000" value={buffer ?? ''} onChange={(e) => setBuffer(Number(e.target.value))} />
            <span style={{ fontWeight: 400, color: 'var(--text-muted)', fontSize: 11.5 }}>
              Cash the planner will never allocate — currently {fmtRupees(buffer ?? 0)}
            </span>
          </label>
          <label style={{ display: 'grid', gap: 6, marginBottom: 18, fontSize: 12.5, fontWeight: 600, color: 'var(--text-secondary)' }}>
            Discount hurdle rate (% APR)
            <input className="searchbox" type="number" min="0" max="100" step="0.5" value={hurdle ?? ''} onChange={(e) => setHurdle(Number(e.target.value))} />
            <span style={{ fontWeight: 400, color: 'var(--text-muted)', fontSize: 11.5 }}>
              Early-payment discounts are recommended only when their annualised return clears this bar
            </span>
          </label>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            <button className="btn btn--primary btn--sm" onClick={save} disabled={saving || !dirty}>
              Save settings
            </button>
            {dirty && <span className="chip chip--warn">unsaved changes</span>}
          </div>
        </Card>

        <Card title="Integrations" sub="Actual status — no green theatre" pad={false}>
          <div style={{ padding: 'var(--sp-4) var(--sp-5)', display: 'grid', gap: 10 }}>
            {health && Object.entries(health.components).map(([key, c]) => (
              <div key={key} style={{ display: 'grid', gridTemplateColumns: '1fr auto', gap: 4, borderBottom: '1px dashed var(--border)', paddingBottom: 9 }}>
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, textTransform: 'capitalize' }}>{key.replace(/_/g, ' ')}</div>
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>{c.detail}</div>
                </div>
                <span className={`chip chip--${c.state === 'operational' ? 'ok' : c.state === 'degraded' ? 'warn' : c.state === 'failed' ? 'danger' : 'neutral'}`}
                      style={{ alignSelf: 'start' }}>
                  {c.state.replace(/_/g, ' ')}
                </span>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <div style={{ marginTop: 'var(--sp-4)' }}>
        <LegalDisclaimer />
      </div>
    </div>
  )
}
