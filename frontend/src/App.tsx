import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { useAuth } from './lib/auth'

// Route-level code splitting: the dashboard ships first, the chart-heavy
// report pages and the heavy tax planner load on demand.
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Assistant = lazy(() => import('./pages/Assistant'))
const TaxAssistant = lazy(() => import('./pages/TaxAssistant'))
const Invoices = lazy(() => import('./pages/Invoices'))
const Expenses = lazy(() => import('./pages/Expenses'))
const Reports = lazy(() => import('./pages/Reports'))
const Documents = lazy(() => import('./pages/Documents'))
const Planning = lazy(() => import('./pages/Planning'))
const SettingsPage = lazy(() => import('./pages/Settings'))
const Billing = lazy(() => import('./pages/Billing'))
const Login = lazy(() => import('./pages/Login'))
const Contact = lazy(() => import('./pages/Contact'))
const Legal = lazy(() => import('./pages/Legal'))
const NotFound = lazy(() => import('./pages/NotFound'))

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner label="Signing you in" />
  if (!user) return <Navigate to="/login" state={{ from: location.pathname }} replace />
  return <Layout>{children}</Layout>
}

export default function App() {
  return (
    <Suspense fallback={<Spinner label="Loading" />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/privacy" element={<Legal kind="privacy" />} />
        <Route path="/terms" element={<Legal kind="terms" />} />
        <Route
          path="/"
          element={
            <RequireAuth>
              <Dashboard />
            </RequireAuth>
          }
        />
        {[
          ['/assistant', Assistant],
          ['/tax', TaxAssistant],
          ['/invoices', Invoices],
          ['/expenses', Expenses],
          ['/reports', Reports],
          ['/documents', Documents],
          ['/planning', Planning],
          ['/settings', SettingsPage],
          ['/billing', Billing],
          ['/contact', Contact],
        ].map(([path, Component]) => {
          const Page = Component as React.ComponentType
          return (
            <Route
              key={path as string}
              path={path as string}
              element={
                <RequireAuth>
                  <Page />
                </RequireAuth>
              }
            />
          )
        })}
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  )
}
