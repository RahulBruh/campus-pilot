import { useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { get, post, setUnauthorizedHandler, tokenStore } from './api'
import type { User } from './types'

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  startDemo: () => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

interface TokenResponse {
  access_token: string
  user: User
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => !!tokenStore.get())

  const logout = useCallback(() => {
    tokenStore.clear()
    setUser(null)
    qc.clear()
  }, [qc])

  useEffect(() => {
    setUnauthorizedHandler(logout)
    if (!tokenStore.get()) return
    get<User>('/auth/me')
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [logout])

  const accept = (r: TokenResponse) => {
    tokenStore.set(r.access_token)
    setUser(r.user)
  }

  const value: AuthState = {
    user,
    loading,
    logout,
    login: async (email, password) => accept(await post<TokenResponse>('/auth/login', { email, password })),
    register: async (name, email, password) =>
      accept(await post<TokenResponse>('/auth/register', { name, email, password })),
    startDemo: async () => accept(await post<TokenResponse>('/auth/demo')),
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth outside AuthProvider')
  return ctx
}
