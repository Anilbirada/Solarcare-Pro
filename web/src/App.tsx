import React, { useEffect, useState } from 'react'
import { Layout, NavTab } from './components/Layout'
import { useAuth } from './context/AuthContext'
import { getServerBaseUrl } from './lib/api'
import { CustomersPlantsPage } from './pages/CustomersPlantsPage'
import { DashboardPage } from './pages/DashboardPage'
import { JobsOperationsPage } from './pages/JobsOperationsPage'
import { LoginPage } from './pages/LoginPage'
import { ProfileMediaPage } from './pages/ProfileMediaPage'
import { ReportsFinancePage } from './pages/ReportsFinancePage'

export default function App() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<NavTab>('home')
  const [liveConnected, setLiveConnected] = useState(false)
  const [refreshSignal, setRefreshSignal] = useState(0)
  const [reducedMotion, setReducedMotion] = useState(false)
  const [lowBandwidth, setLowBandwidth] = useState(false)

  useEffect(() => {
    if (!user) return
    const base = getServerBaseUrl()
    let wsUrl: string
    if (base) {
      wsUrl = base.replace(/^http/i, 'ws') + '/ws/live'
    } else {
      const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
      wsUrl = `${proto}://${window.location.host}/ws/live`
    }
    const ws = new WebSocket(wsUrl)
    ws.onopen = () => setLiveConnected(true)
    ws.onclose = () => setLiveConnected(false)
    ws.onmessage = () => setRefreshSignal((n) => n + 1)
    return () => ws.close()
  }, [user])

  if (!user) {
    return <LoginPage />
  }

  return (
    <Layout
      activeTab={activeTab}
      onTabChange={setActiveTab}
      liveConnected={liveConnected}
      reducedMotion={reducedMotion}
    >
      {activeTab === 'home' && (
        <DashboardPage
          refreshSignal={refreshSignal}
          lowBandwidth={lowBandwidth}
          onNavigate={(t) => setActiveTab(t)}
        />
      )}
      {activeTab === 'customers' && <CustomersPlantsPage />}
      {activeTab === 'jobs' && <JobsOperationsPage />}
      {activeTab === 'reports' && <ReportsFinancePage />}
      {activeTab === 'profile' && (
        <ProfileMediaPage
          reducedMotion={reducedMotion}
          setReducedMotion={setReducedMotion}
          lowBandwidth={lowBandwidth}
          setLowBandwidth={setLowBandwidth}
          onDataChanged={() => setRefreshSignal((n) => n + 1)}
        />
      )}
    </Layout>
  )
}
