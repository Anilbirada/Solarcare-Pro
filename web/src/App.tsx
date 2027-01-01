import React, { useEffect, useState } from 'react'
import { Layout, NavTab } from './components/Layout'
import { UpdateBanner } from './components/UpdateBanner'
import { useAuth } from './context/AuthContext'
import { getServerBaseUrl } from './lib/api'
import { CustomersPlantsPage } from './pages/CustomersPlantsPage'
import { DashboardPage } from './pages/DashboardPage'
import { EmployeePortalPage } from './pages/EmployeePortalPage'
import { JobsOperationsPage } from './pages/JobsOperationsPage'
import { LoginPage } from './pages/LoginPage'
import { ManagerDashboardPage } from './pages/ManagerDashboardPage'
import { ProfileMediaPage } from './pages/ProfileMediaPage'
import { ReportsFinancePage } from './pages/ReportsFinancePage'
import { TablesAndWaterPage } from './pages/TablesAndWaterPage'
import { TeamWorkforcePage } from './pages/TeamWorkforcePage'

export default function App() {
  const { user, isManager, isEmployee } = useAuth()
  const [activeTab, setActiveTab] = useState<NavTab>('home')
  const [liveConnected, setLiveConnected] = useState(false)
  const [refreshSignal, setRefreshSignal] = useState(0)
  const [reducedMotion, setReducedMotion] = useState(false)
  const [lowBandwidth, setLowBandwidth] = useState(false)

  useEffect(() => {
    setActiveTab('home')
  }, [user?.role_name])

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

  const renderContent = () => {
    if (activeTab === 'profile') {
      return (
        <ProfileMediaPage
          reducedMotion={reducedMotion}
          setReducedMotion={setReducedMotion}
          lowBandwidth={lowBandwidth}
          setLowBandwidth={setLowBandwidth}
          onDataChanged={() => setRefreshSignal((n) => n + 1)}
        />
      )
    }

    if (isManager) {
      if (activeTab === 'tables') return <TablesAndWaterPage defaultTab="tables" />
      if (activeTab === 'team') return <TeamWorkforcePage />
      if (activeTab === 'production') return <TablesAndWaterPage defaultTab="water" />
      return <ManagerDashboardPage />
    }

    if (isEmployee) {
      if (activeTab === 'attendance') return <EmployeePortalPage view="attendance" />
      if (activeTab === 'mywork') return <EmployeePortalPage view="mywork" />
      if (activeTab === 'salary') return <EmployeePortalPage view="salary" />
      return <EmployeePortalPage view="home" />
    }

    // Owner / Admin / Supervisor / Accountant
    if (activeTab === 'team') return <TeamWorkforcePage />
    if (activeTab === 'jobs') {
      return (
        <div className="space-y-8">
          <JobsOperationsPage />
          <TablesAndWaterPage defaultTab="tables" />
          <CustomersPlantsPage />
        </div>
      )
    }
    if (activeTab === 'reports') return <ReportsFinancePage />
    return (
      <DashboardPage
        refreshSignal={refreshSignal}
        lowBandwidth={lowBandwidth}
        onNavigate={(t) => setActiveTab(t === 'customers' ? 'jobs' : t)}
      />
    )
  }

  return (
    <Layout
      activeTab={activeTab}
      onTabChange={setActiveTab}
      liveConnected={liveConnected}
      reducedMotion={reducedMotion}
    >
      <UpdateBanner refreshSignal={refreshSignal} />
      {renderContent()}
    </Layout>
  )
}
