/**
 * HISAAB — shared formatting utilities (single source).
 * Indian currency grouping, dates, percentages. No other file formats money.
 * Mirrors the backend rule: rupee values arrive as integers; display only.
 */

/** ₹12,00,000 style grouping. Accepts integer rupees (negative allowed). */
export function fmtRupees(rupees, { decimals = 0 } = {}) {
  if (rupees === null || rupees === undefined || Number.isNaN(Number(rupees))) return '—'
  const neg = Number(rupees) < 0
  const fixed = decimals > 0 ? Math.round(Math.abs(Number(rupees)) * 100) / 100 : Math.floor(Math.abs(Number(rupees)))
  const [intPart, decPart] = String(decimals > 0 ? fixed.toFixed(decimals) : fixed).split('.')
  let s = intPart
  let grouped
  if (s.length <= 3) {
    grouped = s
  } else {
    const last3 = s.slice(-3)
    let rest = s.slice(0, -3)
    const groups = []
    while (rest.length > 2) { groups.unshift(rest.slice(-2)); rest = rest.slice(0, -2) }
    if (rest) groups.unshift(rest)
    grouped = groups.join(',') + ',' + last3
  }
  return (neg ? '−₹' : '₹') + grouped + (decPart ? '.' + decPart : '')
}

/** Compact display for tight spaces: ₹12.0L / ₹1.2Cr / ₹45.6K */
export function fmtRupeesCompact(rupees) {
  if (rupees === null || rupees === undefined) return '—'
  const n = Number(rupees)
  const neg = n < 0 ? '−' : ''
  const a = Math.abs(n)
  if (a >= 1_00_00_000) return `${neg}₹${(a / 1_00_00_000).toFixed(a % 1_00_00_000 === 0 ? 0 : 2)}Cr`
  if (a >= 1_00_000) return `${neg}₹${(a / 1_00_000).toFixed(a % 1_00_000 === 0 ? 0 : 1)}L`
  if (a >= 1_000) return `${neg}₹${(a / 1_000).toFixed(a % 1_000 === 0 ? 0 : 1)}K`
  return `${neg}₹${a}`
}

/** "03 Dec 2026" */
export function fmtDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso + (iso.length === 10 ? 'T00:00:00' : ''))
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

/** "03 Dec" for tight table cells */
export function fmtDateShort(iso) {
  if (!iso) return '—'
  const d = new Date(iso + (iso.length === 10 ? 'T00:00:00' : ''))
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })
}

/** "30 Nov 2026, 09:00" */
export function fmtDateTime(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

export function fmtPct(v, digits = 2) {
  if (v === null || v === undefined) return '—'
  return `${Number(v).toFixed(digits)}%`
}

export function daysLabel(n) {
  if (n === null || n === undefined) return '—'
  if (n < 0) return `${-n}d overdue`
  if (n === 0) return 'today'
  return `${n}d left`
}

export const ACTION_LABELS = {
  PAY_MSME_COMPLIANCE: 'Pay now — MSME compliance',
  PAY_EARLY_DISCOUNT: 'Pay early — take discount',
  PAY_SCHEDULED: 'Scheduled — ride to due date',
  DEFER: 'Defer — insufficient cash',
}

export const GATE_NAMES = { 1: 'MSME Compliance', 2: 'Early-payment discount', 3: 'Scheduled' }
