/**
 * HISAAB — Application shell: sidebar, command bar, mobile nav, routing.
 */
import { useEffect, useMemo } from 'react'
import {
  LayoutDashboard, Banknote, FileText, Building2, Waves, Scale,
  CheckCheck, BarChart3, History, Settings as SettingsIcon, HelpCircle, Menu, X,
  RotateCcw, Activity,
} from 'lucide-react'
import { useStore } from './store.jsx'
import { useRoute, navigate, Link } from './router.jsx'
import { Toast, SampleChip } from './components/ui.jsx'
import { fmtRupeesCompact, fmtDateTime } from './format.js'

import Landing from './pages/Landing.jsx'
import Overview from './pages/Overview.jsx'
import PaymentDesk from './pages/PaymentDesk.jsx'
import Invoices from './pages/Invoices.jsx'
import Vendors from './pages/Vendors.jsx'
import Cashflow from './pages/Cashflow.jsx'
import Compliance from './pages/Compliance.jsx'
import Approvals from './pages/Approvals.jsx'
import Reports from './pages/Reports.jsx'
import AuditTrail from './pages/AuditTrail.jsx'
import Settings from './pages/Settings.jsx'
import Help from './pages/Help.jsx'

const PRIMARY = [
  { path: '/app', label: 'Overview', icon: LayoutDashboard },
  { path: '/app/payments', label: 'Payment Desk', icon: Banknote },
  { path: '/app/invoices', label: 'Invoices', icon: FileText },
  { path: '/app/vendors', label: 'Vendors', icon: Building2 },
  { path: '/app/cashflow', label: 'Cashflow', icon: Waves },
  { path: '/app/compliance', label: 'Compliance', icon: Scale },
  { path: '/app/approvals', label: 'Approvals', icon: CheckCheck },
  { path: '/app/reports', label: 'Reports', icon: BarChart3 },
  { path: '/app/audit', label: 'Activity & Audit', icon: History },
]

const SECONDARY = [
  { path: '/app/settings', label: 'Settings', icon: SettingsIcon },
  { path: '/app/help', label: 'Help & Docs', icon: HelpCircle },
]

function SideNav({ onNavigate }) {
  const route = useRoute()
  const { invoices } = useStore()
  const complianceCount = useMemo(
    () => invoices.filter((i) => i.compliance_flag && i.status === 'pending').length,
    [invoices],
  )

  const item = (n) => {
    const Icon = n.icon
    const active = route === n.path
    return (
      <Link key={n.path} to={n.path} className={`nav-item ${active ? 'active' : ''}`}
            onClick={onNavigate} aria-current={active ? 'page' : undefined}>
        <Icon size={16} aria-hidden="true" />
        {n.label}
        {n.path === '/app/compliance' && complianceCount > 0 && (
          <span className="nav-badge" aria-label={`${complianceCount} compliance flags`}>{complianceCount}</span>
        )}
      </Link>
    )
  }

  return (
    <nav aria-label="Main navigation">
      <div className="nav-section">
        <div className="nav-label">Operations</div>
        {PRIMARY.map(item)}
        <div className="nav-label" style={{ marginTop: 14 }}>Workspace</div>
        {SECONDARY.map(item)}
      </div>
      <div className="sidebar-foot">
        <p className="sidebar-note">
          Numbers are computed by the deterministic HISAAB engine.<br />
          AI only explains — never calculates.
        </p>
      </div>
    </nav>
  )
}

function CommandBar() {
  const { meta, health, cash, resetDemo, navOpen, dispatch } = useStore()
  const lastRun = meta?.data_freshness?.last_engine_run_at
  const bedrockState = health?.components?.bedrock?.state

  return (
    <header className="commandbar" role="banner">
      <div className="cb-left">
        <button className="mobmenu-btn" aria-label="Open navigation menu"
                aria-expanded={navOpen}
                onClick={() => dispatch({ type: 'NAV', v: !navOpen })}>
          {navOpen ? <X size={17} /> : <Menu size={17} />}
        </button>
        <span className="cb-company">{meta?.company || 'HISAAB'}</span>
        {meta?.is_sample_data && <SampleChip />}
        <span className="cb-fy">{meta?.financial_year}</span>
      </div>
      <div className="cb-right">
        {cash && (
          <span className="freshness" title="Available cash (balance − buffer), from the live store">
            <Activity size={12} aria-hidden="true" />
            Cash ready {fmtRupeesCompact(cash.available_rupees)}
          </span>
        )}
        <span className="chip chip--info" title={meta?.ai_mode_note}>
          <span className="dot" aria-hidden="true" />
          AI: {meta?.ai_mode === 'template' ? 'Template' : meta?.ai_mode}
        </span>
        {bedrockState !== 'operational' && (
          <span className="chip chip--neutral chip--bedrock" title="Bedrock is not configured in this environment">
            Bedrock off
          </span>
        )}
        <span className="freshness" title="Last successful engine calculation">
          Engine: {lastRun ? fmtDateTime(lastRun) : 'not run yet'}
        </span>
        <button className="btn btn--ghost btn--sm" onClick={resetDemo}>
          <RotateCcw size={13} aria-hidden="true" /> Reset Demo
        </button>
      </div>
    </header>
  )
}

function AppShell() {
  const route = useRoute()
  const { navOpen, dispatch, toastData } = useStore()

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') dispatch({ type: 'NAV', v: false }) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [dispatch])

  if (!route.startsWith('/app')) {
    return <><Landing /><Toast toast={toastData} /></>
  }

  const page = (() => {
    switch (route) {
      case '/app':            return <Overview />
      case '/app/payments':   return <PaymentDesk />
      case '/app/invoices':   return <Invoices />
      case '/app/vendors':    return <Vendors />
      case '/app/cashflow':   return <Cashflow />
      case '/app/compliance': return <Compliance />
      case '/app/approvals':  return <Approvals />
      case '/app/reports':    return <Reports />
      case '/app/audit':      return <AuditTrail />
      case '/app/settings':   return <Settings />
      case '/app/help':       return <Help />
      default:                return <Overview />
    }
  })()

  return (
    <div className="shell">
      <a className="sr-only" href="#main">Skip to content</a>
      <aside className={`sidebar ${navOpen ? 'open' : ''}`} aria-label="Sidebar">
        <div className="sidebar-brand">
          <div className="brand-mark" aria-hidden="true">₹</div>
          <div>
            <div className="brand-name">HISAAB</div>
            <div className="brand-sub">Hisaab barabar</div>
          </div>
        </div>
        <SideNav onNavigate={() => dispatch({ type: 'NAV', v: false })} />
      </aside>
      {navOpen && (
        <div className="mob-scrim show" onClick={() => dispatch({ type: 'NAV', v: false })}
             aria-hidden="true" />
      )}
      <div className="main-wrap">
        <CommandBar />
        <main className="main-content" id="main">
          {page}
        </main>
      </div>
      <Toast toast={toastData} />
    </div>
  )
}

export default function AppShellRoutes() {
  return <AppShell />
}

export { navigate }
