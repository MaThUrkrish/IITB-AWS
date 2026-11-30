/**
 * HISAAB — API client.
 * Same-origin by default (Vite dev proxies /api; production serves the built
 * app from the same host as the API or behind one domain).
 */

const BASE = import.meta.env.VITE_API_BASE || ''

async function req(method, path, { body, formData, timeout = 15000 } = {}) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeout)
  try {
    const res = await fetch(BASE + path, {
      method,
      signal: ctrl.signal,
      ...(formData ? { body: formData } : body !== undefined ? {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      } : {}),
    })
    const text = await res.text()
    let data = null
    try { data = text ? JSON.parse(text) : null } catch { data = text }
    if (!res.ok) {
      const detail = data?.detail || data?.message || `Request failed (${res.status})`
      const err = new Error(typeof detail === 'string' ? detail : 'Request failed')
      err.status = res.status
      throw err
    }
    return data
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  meta:      () => req('GET', '/api/meta'),
  health:    () => req('GET', '/api/health'),
  stats:     () => req('GET', '/api/stats'),
  cash:      () => req('GET', '/api/cash'),
  kpis:      () => req('GET', '/api/kpis'),
  invoices:  () => req('GET', '/api/invoices'),
  invoice:   (id) => req('GET', `/api/invoices/${id}`),
  confirmInvoice: (id, patch) => req('POST', `/api/invoices/${id}/confirm`, { body: patch }),
  vendors:   () => req('GET', '/api/vendors'),
  vendor:    (id) => req('GET', `/api/vendors/${id}`),
  runEngine: () => req('POST', '/api/engine/run'),
  latestPlan: () => req('GET', '/api/engine/latest'),
  whatIf:    (payload) => req('POST', '/api/engine/whatif', { body: payload }),
  waterfall: () => req('GET', '/api/cashflow/waterfall'),
  compliance: () => req('GET', '/api/compliance'),
  audit:     (limit = 200) => req('GET', `/api/audit?limit=${limit}`),
  approvals: () => req('GET', '/api/approvals'),
  createApproval: (invoiceIds) => req('POST', '/api/approve/create', { body: { invoice_ids: invoiceIds } }),
  briefing:  () => req('GET', '/api/briefing'),
  reports:   () => req('GET', '/api/reports'),
  updateSettings: (payload) => req('POST', '/api/settings', { body: payload }),
  resetDemo: () => req('POST', '/api/reset'),

  upload(file, onProgress) {
    return new Promise((resolve, reject) => {
      const fd = new FormData()
      fd.append('file', file)
      const xhr = new XMLHttpRequest()
      xhr.open('POST', BASE + '/api/invoices/upload')
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100))
      }
      xhr.onload = () => {
        let data = null
        try { data = JSON.parse(xhr.responseText) } catch { /* non-JSON */ }
        if (xhr.status >= 200 && xhr.status < 300) resolve(data)
        else reject(new Error(data?.detail || `Upload failed (${xhr.status})`))
      }
      xhr.onerror = () => reject(new Error('Network error during upload'))
      xhr.send(fd)
    })
  },
}
