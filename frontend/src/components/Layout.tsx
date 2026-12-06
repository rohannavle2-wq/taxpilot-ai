import { useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import {
  BadgeIndianRupee,
  BookOpenCheck,
  Calculator,
  CreditCard,
  FileBarChart,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  ReceiptIndianRupee,
  ScanLine,
  Settings,
  Sparkles,
  X,
} from 'lucide-react'
import { useAuth } from '../lib/auth'
import { financialYearLabel } from '../lib/format'
import { ConsentBanner } from './ui'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/assistant', label: 'AI Accountant', icon: Sparkles },
  { to: '/tax', label: 'Tax Assistant', icon: Calculator },
  { to: '/invoices', label: 'Invoices', icon: FileText },
  { to: '/expenses', label: 'Expenses', icon: ReceiptIndianRupee },
  { to: '/reports', label: 'Financial Reports', icon: FileBarChart },
  { to: '/documents', label: 'Document Analyzer', icon: ScanLine },
  { to: '/planning', label: 'Tax Planning', icon: BadgeIndianRupee },
  { to: '/settings', label: 'Settings', icon: Settings },
]

function SidebarLink({ item, onNavigate }: { item: (typeof NAV)[number]; onNavigate?: () => void }) {
  const Icon = item.icon
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        `flex min-h-[44px] items-center gap-3 rounded-lg px-3 text-sm font-medium transition ${
          isActive
            ? 'bg-white/10 text-white'
            : 'text-navy-200 hover:bg-white/5 hover:text-white'
        }`
      }
    >
      <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
      <span className="truncate">{item.label}</span>
    </NavLink>
  )
}

export default function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    setOpen(false)
    // Route change must start at the top, or a user lands mid-page.
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
  }, [location.pathname])

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open])

  const initials = (user?.full_name || 'T')
    .split(' ')
    .map((part) => part[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()

  return (
    <div className="min-h-screen bg-navy-50 lg:flex">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col bg-navy-800 lg:flex">
        <div className="flex h-16 items-center gap-2.5 px-5">
          <BookOpenCheck className="h-6 w-6 text-mint-400" aria-hidden />
          <span className="text-lg font-bold tracking-tight text-white">TaxPilot</span>
          <span className="rounded bg-mint-500/20 px-1.5 py-0.5 text-[10px] font-bold text-mint-400">AI</span>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2" aria-label="Main">
          {NAV.map((item) => (
            <SidebarLink key={item.to} item={item} />
          ))}
        </nav>
        <div className="space-y-1 border-t border-white/10 px-3 py-3">
          <NavLink
            to="/billing"
            className={({ isActive }) =>
              `flex min-h-[44px] items-center gap-3 rounded-lg px-3 text-sm font-medium ${
                isActive ? 'bg-white/10 text-white' : 'text-navy-200 hover:bg-white/5 hover:text-white'
              }`
            }
          >
            <CreditCard className="h-[18px] w-[18px]" aria-hidden />
            Billing
          </NavLink>
          <Link
            to="/contact"
            className="flex min-h-[44px] items-center justify-center rounded-lg border border-white/20 px-3 text-sm font-medium text-navy-100 hover:bg-white/5"
          >
            Contact us
          </Link>
        </div>
      </aside>

      {/* Mobile drawer */}
      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-navy-900/50" onClick={() => setOpen(false)} aria-hidden />
          <div className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-navy-800 shadow-xl">
            <div className="flex h-16 items-center justify-between px-4">
              <div className="flex items-center gap-2">
                <BookOpenCheck className="h-5 w-5 text-mint-400" aria-hidden />
                <span className="text-base font-bold text-white">TaxPilot AI</span>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-lg p-2 text-navy-200 hover:bg-white/10"
                aria-label="Close menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2" aria-label="Main">
              {NAV.map((item) => (
                <SidebarLink key={item.to} item={item} onNavigate={() => setOpen(false)} />
              ))}
              <Link
                to="/billing"
                className="flex min-h-[44px] items-center gap-3 rounded-lg px-3 text-sm font-medium text-navy-200 hover:bg-white/5"
              >
                <CreditCard className="h-[18px] w-[18px]" aria-hidden />
                Billing
              </Link>
              <Link
                to="/contact"
                className="flex min-h-[44px] items-center gap-3 rounded-lg px-3 text-sm font-medium text-navy-200 hover:bg-white/5"
              >
                Contact us
              </Link>
            </nav>
          </div>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-navy-100 bg-white/95 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="-ml-2 rounded-lg p-2 text-navy-700 hover:bg-navy-50 lg:hidden"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-navy-800">
              {user?.business_name || user?.full_name || 'Your business'}
            </p>
            <p className="truncate text-xs text-navy-500">
              {user ? `${financialYearLabel(user.financial_year)} · GSTIN ${user.gstin || 'not set'}` : ''}
            </p>
          </div>
          <span className="hidden rounded-full bg-mint-50 px-2.5 py-1 text-[11px] font-semibold text-mint-600 ring-1 ring-inset ring-mint-100 sm:inline">
            DEMO DATA
          </span>
          <div className="flex items-center gap-2">
            <span
              className="grid h-9 w-9 place-items-center rounded-full bg-navy-800 text-xs font-bold text-white"
              title={user?.full_name}
            >
              {initials}
            </span>
            <button
              type="button"
              onClick={logout}
              className="grid h-10 w-10 place-items-center rounded-lg text-navy-500 hover:bg-navy-50 hover:text-navy-800"
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 sm:px-6 sm:py-7">{children}</main>

        <footer className="border-t border-navy-100 bg-white px-4 py-5 sm:px-6">
          <div className="mx-auto flex max-w-7xl flex-col gap-2 text-xs text-navy-500 sm:flex-row sm:items-center sm:justify-between">
            <p>
              © {new Date().getFullYear()} TaxPilot AI · Built for Indian businesses. Estimates are
              arithmetic on your inputs, not tax advice.
            </p>
            <div className="-mx-2 -my-2 flex gap-2">
              <Link to="/contact" className="tap px-2 hover:text-navy-800">
                Contact
              </Link>
              <Link to="/privacy" className="tap px-2 hover:text-navy-800">
                Privacy
              </Link>
              <Link to="/terms" className="tap px-2 hover:text-navy-800">
                Terms
              </Link>
            </div>
          </div>
        </footer>
      </div>
      <ConsentBanner />
    </div>
  )
}
