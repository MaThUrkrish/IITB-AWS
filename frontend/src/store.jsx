/**
 * HISAAB — application store (context + reducer).
 * Owns: meta, health, cash, stats, invoices, vendors, kpis, latest plan,
 * what-if state, toasts. All numbers come from the API — never computed here.
 */
import { createContext, useContext, useReducer, useCallback, useEffect } from 'react'
import { api } from './api.js'

const Ctx = createContext(null)

const init = {
  meta: null,
  health: null,
  cash: null,
  stats: null,
  kpis: null,
  invoices: [],
  vendors: [],
  plan: null,           // latest stored engine plan {facts, generated_at, mode, validated}
  planLoading: false,
  planLoaded: false,
  whatif: null,         // last what-if response
  whatifLoading: false,
  loading: true,
  error: null,
  toast: null,
  navOpen: false,
}

function reducer(s, a) {
  switch (a.type) {
    case 'PATCH':        return { ...s, ...a.v }
    case 'SET_META':     return { ...s, meta: a.v }
    case 'SET_HEALTH':   return { ...s, health: a.v }
    case 'SET_CASH':     return { ...s, cash: a.v }
    case 'SET_STATS':    return { ...s, stats: a.v }
    case 'SET_KPIS':     return { ...s, kpis: a.v }
    case 'SET_INVOICES': return { ...s, invoices: a.v }
    case 'SET_VENDORS':  return { ...s, vendors: a.v }
    case 'SET_PLAN':     return { ...s, plan: a.v, planLoaded: true, planLoading: false }
    case 'PLAN_LOADING': return { ...s, planLoading: true }
    case 'SET_WHATIF':   return { ...s, whatif: a.v, whatifLoading: false }
    case 'WHATIF_LOADING': return { ...s, whatifLoading: a.v }
    case 'SET_TOAST':    return { ...s, toast: a.v }
    case 'NAV':          return { ...s, navOpen: a.v }
    default:             return s
  }
}

export function StoreProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, init)

  const toast = useCallback((msg, type = 'info') => {
    dispatch({ type: 'SET_TOAST', v: { msg, type, id: Date.now() } })
    setTimeout(() => dispatch({ type: 'SET_TOAST', v: null }), 4200)
  }, [])

  const loadCore = useCallback(async () => {
    try {
      const [meta, health, cash, stats, kpis, invoices, vendors] = await Promise.all([
        api.meta(), api.health(), api.cash(), api.stats(), api.kpis(), api.invoices(), api.vendors(),
      ])
      dispatch({ type: 'PATCH', v: { meta, health, cash, stats, kpis, invoices, vendors, loading: false, error: null } })
    } catch (e) {
      dispatch({ type: 'PATCH', v: { loading: false, error: e.message || 'Cannot reach the HISAAB API. Is uvicorn running on port 8000?' } })
    }
  }, [])

  const loadPlan = useCallback(async () => {
    dispatch({ type: 'PLAN_LOADING' })
    try {
      const latest = await api.latestPlan()
      if (latest?.has_plan) {
        dispatch({ type: 'SET_PLAN', v: { facts: latest.facts, generated_at: latest.generated_at, mode: latest.mode, validated: latest.validated } })
      } else {
        dispatch({ type: 'SET_PLAN', v: null })
      }
    } catch {
      dispatch({ type: 'SET_PLAN', v: null })
    }
  }, [])

  const runEngine = useCallback(async () => {
    dispatch({ type: 'PLAN_LOADING' })
    try {
      const facts = await api.runEngine()
      dispatch({ type: 'SET_PLAN', v: { facts, generated_at: new Date().toISOString(), mode: 'template', validated: true } })
      await Promise.all([loadCore()])
      toast(`Engine run complete — ${facts.pay_today_count || 0} action(s) recommended`, 'success')
      return facts
    } catch (e) {
      dispatch({ type: 'SET_PLAN', v: null })
      toast('Engine run failed: ' + (e.message || 'unknown error'), 'error')
      return null
    }
  }, [loadCore, toast])

  const runWhatIf = useCallback(async (payload) => {
    dispatch({ type: 'WHATIF_LOADING', v: true })
    try {
      const res = await api.whatIf(payload)
      dispatch({ type: 'SET_WHATIF', v: res })
      return res
    } catch (e) {
      toast('What-if failed: ' + (e.message || 'unknown error'), 'error')
      dispatch({ type: 'WHATIF_LOADING', v: false })
      return null
    }
  }, [toast])

  const resetDemo = useCallback(async () => {
    if (!window.confirm('Reset all demo data to the labelled sample state?')) return
    try {
      await api.resetDemo()
      dispatch({ type: 'SET_WHATIF', v: null })
      dispatch({ type: 'SET_PLAN', v: null })
      await Promise.all([loadCore(), loadPlan()])
      toast('Demo data reset to sample state', 'success')
    } catch (e) {
      toast('Reset failed: ' + (e.message || 'unknown error'), 'error')
    }
  }, [loadCore, loadPlan, toast])

  const refresh = useCallback(async () => { await Promise.all([loadCore(), loadPlan()]) }, [loadCore, loadPlan])

  useEffect(() => { loadCore(); loadPlan() }, [loadCore, loadPlan])

  return (
    <Ctx.Provider value={{
      ...state,            // state.toast = toast data ({msg,type,id}) or null
      toastData: state.toast,
      toast,               // toast(msg, type) — display function
      dispatch, runEngine, runWhatIf, resetDemo, refresh, loadCore,
    }}>
      {children}
    </Ctx.Provider>
  )
}

export const useStore = () => useContext(Ctx)
