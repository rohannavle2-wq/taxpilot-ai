import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, tokens, type User } from './api'

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (payload: Record<string, unknown>) => Promise<void>
  demo: () => Promise<void>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    async function boot() {
      if (!tokens.access) {
        setLoading(false)
        return
      }
      try {
        const me = await api.me()
        if (!cancelled) setUser(me)
      } catch {
        tokens.clear()
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void boot()
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const pair = await api.login(email, password)
    tokens.set(pair.access_token, pair.refresh_token)
    setUser(await api.me())
  }, [])

  const register = useCallback(async (payload: Record<string, unknown>) => {
    const pair = await api.register(payload)
    tokens.set(pair.access_token, pair.refresh_token)
    setUser(await api.me())
  }, [])

  const demo = useCallback(async () => {
    const pair = await api.demo()
    tokens.set(pair.access_token, pair.refresh_token)
    setUser(await api.me())
  }, [])

  const logout = useCallback(() => {
    tokens.clear()
    setUser(null)
  }, [])

  const refreshUser = useCallback(async () => {
    if (!tokens.access) return
    setUser(await api.me())
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, demo, logout, refreshUser }),
    [user, loading, login, register, demo, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
