import React, { createContext, useContext, useEffect, useState } from 'react'
import { apiRequest, AuthTokens, clearAuth, getStoredUser, saveAuth, UserInfo } from '../lib/api'

export interface OwnerSetupPayload {
  full_name: string
  email: string
  phone: string
  password: string
  confirm_password: string
  company_address?: string
  company_gstin?: string
}

interface AuthContextValue {
  user: UserInfo | null
  loading: boolean
  login: (mobileNumber: string, password: string) => Promise<void>
  completeOwnerSetup: (payload: OwnerSetupPayload) => Promise<void>
  logout: () => Promise<void>
  canFinancial: boolean
  canManage: boolean
  canInspect: boolean
  isManager: boolean
  isEmployee: boolean
  canEditAttendance: boolean
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(() => getStoredUser())
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const onUnauth = () => setUser(null)
    window.addEventListener('solarcare:unauthorized', onUnauth)
    return () => window.removeEventListener('solarcare:unauthorized', onUnauth)
  }, [])

  const login = async (mobileNumber: string, password: string) => {
    setLoading(true)
    try {
      const data = await apiRequest<AuthTokens>(
        '/api/v1/auth/login',
        { method: 'POST', body: JSON.stringify({ mobile_number: mobileNumber, password }) },
        false,
      )
      saveAuth(data)
      setUser(data.user)
    } finally {
      setLoading(false)
    }
  }

  const completeOwnerSetup = async (payload: OwnerSetupPayload) => {
    setLoading(true)
    try {
      const data = await apiRequest<AuthTokens>(
        '/api/v1/auth/owner-setup',
        { method: 'POST', body: JSON.stringify(payload) },
        false,
      )
      saveAuth(data)
      setUser(data.user)
    } finally {
      setLoading(false)
    }
  }

  const logout = async () => {
    const rt = localStorage.getItem('solarcare_refresh_token')
    if (rt) {
      try {
        await apiRequest('/api/v1/auth/logout', { method: 'POST', body: JSON.stringify({ refresh_token: rt }) })
      } catch {
        // proceed clearing local state
      }
    }
    clearAuth()
    setUser(null)
  }

  const role = user?.role_name || ''
  const canFinancial = ['owner', 'admin', 'accountant'].includes(role)
  const canManage = ['owner', 'admin'].includes(role)
  const canInspect = ['owner', 'admin', 'supervisor'].includes(role)
  const isManager = role === 'manager'
  const isEmployee = ['worker', 'team_leader'].includes(role)
  const canEditAttendance = ['owner', 'admin'].includes(role)

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        completeOwnerSetup,
        logout,
        canFinancial,
        canManage,
        canInspect,
        isManager,
        isEmployee,
        canEditAttendance,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
