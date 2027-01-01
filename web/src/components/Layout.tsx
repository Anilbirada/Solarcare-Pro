import React, { useEffect, useState } from 'react'
import {
  BarChart3,
  Briefcase,
  CalendarCheck,
  CloudOff,
  Home,
  LayoutGrid,
  RefreshCw,
  Sun,
  UserCircle,
  Users,
  Wallet,
  Wifi,
  Zap,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { getOfflineQueue, syncOfflineQueue } from '../lib/offlineQueue'

export type NavTab =
  | 'home'
  | 'team'
  | 'jobs'
  | 'reports'
  | 'profile'
  | 'tables'
  | 'production'
  | 'attendance'
  | 'mywork'
  | 'salary'

interface LayoutProps {
  activeTab: NavTab
  onTabChange: (tab: NavTab) => void
  liveConnected: boolean
  reducedMotion: boolean
  children: React.ReactNode
}

export function Layout({ activeTab, onTabChange, liveConnected, reducedMotion, children }: LayoutProps) {
  const { user, isManager, isEmployee } = useAuth()
  const [online, setOnline] = useState(navigator.onLine)
  const [pendingCount, setPendingCount] = useState(() => getOfflineQueue().length)
  const [syncing, setSyncing] = useState(false)

  useEffect(() => {
    const onOnline = () => {
      setOnline(true)
      handleSync()
    }
    const onOffline = () => setOnline(false)
    const onQueue = () => setPendingCount(getOfflineQueue().length)

    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    window.addEventListener('solarcare:queue-changed', onQueue)
    return () => {
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
      window.removeEventListener('solarcare:queue-changed', onQueue)
    }
  }, [])

  const handleSync = async () => {
    if (!navigator.onLine || getOfflineQueue().length === 0) return
    setSyncing(true)
    try {
      await syncOfflineQueue()
      setPendingCount(getOfflineQueue().length)
    } finally {
      setSyncing(false)
    }
  }

  let navItems: Array<{ id: NavTab; label: string; icon: React.ReactNode }>
  if (isManager) {
    navItems = [
      { id: 'home', label: 'Home', icon: <Home className="w-5 h-5" /> },
      { id: 'tables', label: 'Tables', icon: <LayoutGrid className="w-5 h-5" /> },
      { id: 'team', label: 'Team', icon: <Users className="w-5 h-5" /> },
      { id: 'production', label: 'Production', icon: <Briefcase className="w-5 h-5" /> },
      { id: 'profile', label: 'Profile', icon: <UserCircle className="w-5 h-5" /> },
    ]
  } else if (isEmployee) {
    navItems = [
      { id: 'home', label: 'Home', icon: <Home className="w-5 h-5" /> },
      { id: 'attendance', label: 'Attendance', icon: <CalendarCheck className="w-5 h-5" /> },
      { id: 'mywork', label: 'My Work', icon: <Briefcase className="w-5 h-5" /> },
      { id: 'salary', label: 'Salary', icon: <Wallet className="w-5 h-5" /> },
      { id: 'profile', label: 'Profile', icon: <UserCircle className="w-5 h-5" /> },
    ]
  } else {
    navItems = [
      { id: 'home', label: 'Home', icon: <Home className="w-5 h-5" /> },
      { id: 'team', label: 'Team', icon: <Users className="w-5 h-5" /> },
      { id: 'jobs', label: 'Jobs', icon: <Briefcase className="w-5 h-5" /> },
      { id: 'reports', label: 'Reports', icon: <BarChart3 className="w-5 h-5" /> },
      { id: 'profile', label: 'Profile', icon: <UserCircle className="w-5 h-5" /> },
    ]
  }

  return (
    <div className={`min-h-screen solar-bg-mesh relative overflow-x-hidden ${reducedMotion ? 'reduced-motion' : ''}`}>
      {!reducedMotion && (
        <div className="pointer-events-none fixed inset-0 overflow-hidden -z-10">
          <div className="absolute -top-20 -right-20 w-72 h-72 rounded-full bg-emerald-400/15 blur-3xl animate-solar-float" />
          <div className="absolute top-1/3 -left-24 w-72 h-72 rounded-full bg-sky-400/15 blur-3xl animate-solar-glow" />
        </div>
      )}

      <header className="sticky top-0 z-30 bg-white/90 backdrop-blur-md border-b border-slate-200/80 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-600 via-teal-500 to-sky-500 flex items-center justify-center text-white shadow-md">
              <Sun className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight text-slate-900 leading-none">
                SolarCare <span className="text-emerald-600">Pro</span>
              </h1>
              <p className="text-xs font-medium text-slate-500 mt-0.5">
                {user?.role_display_name} • {user?.full_name}
              </p>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-1 bg-slate-100/90 p-1 rounded-xl">
            {navItems.map((item) => (
              <button
                key={item.id}
                onClick={() => onTabChange(item.id)}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-all ${
                  activeTab === item.id
                    ? 'bg-gradient-to-r from-emerald-600 to-teal-600 text-white shadow-sm'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-white/70'
                }`}
              >
                {item.icon}
                {item.label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            {pendingCount > 0 && (
              <button
                onClick={handleSync}
                disabled={syncing || !online}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-amber-100 text-amber-800 text-xs font-bold border border-amber-300"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
                Sync ({pendingCount})
              </button>
            )}
            <div
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold ${
                online
                  ? liveConnected
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-sky-50 text-sky-700 border border-sky-200'
                  : 'bg-rose-50 text-rose-700 border border-rose-200'
              }`}
            >
              {online ? (
                liveConnected ? (
                  <>
                    <Zap className="w-3.5 h-3.5" />
                    <span className="hidden sm:inline">Live</span>
                  </>
                ) : (
                  <>
                    <Wifi className="w-3.5 h-3.5" />
                    <span className="hidden sm:inline">Online</span>
                  </>
                )
              ) : (
                <>
                  <CloudOff className="w-3.5 h-3.5" />
                  <span>Offline</span>
                </>
              )}
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 pt-5 pb-24 md:pb-10 animate-fade-up">{children}</main>

      <nav className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-white/95 backdrop-blur-lg border-t border-slate-200 shadow-[0_-4px_20px_rgba(0,0,0,0.06)]">
        <div className="grid grid-cols-5 h-16">
          {navItems.map((item) => {
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                onClick={() => onTabChange(item.id)}
                className={`flex flex-col items-center justify-center gap-1 transition-colors ${
                  active ? 'text-emerald-600' : 'text-slate-500'
                }`}
              >
                <div className={`p-1.5 rounded-xl ${active ? 'bg-emerald-50' : ''}`}>{item.icon}</div>
                <span className="text-[11px] font-bold">{item.label}</span>
              </button>
            )
          })}
        </div>
      </nav>
    </div>
  )
}
