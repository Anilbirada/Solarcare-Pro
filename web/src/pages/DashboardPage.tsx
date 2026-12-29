import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Building2,
  CalendarClock,
  CheckCircle2,
  IndianRupee,
  Layers,
  Sun,
  Tractor,
  TrendingUp,
  Users,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiRequest } from '../lib/api'
import { cacheData, readCachedData } from '../lib/offlineQueue'

interface DashboardProps {
  refreshSignal: number
  lowBandwidth: boolean
  onNavigate: (tab: 'customers' | 'jobs' | 'reports' | 'profile') => void
}

export function DashboardPage({ refreshSignal, lowBandwidth, onNavigate }: DashboardProps) {
  const [data, setData] = useState<any>(() => readCachedData('dashboard', null))
  const [media, setMedia] = useState<any[]>([])
  const [loading, setLoading] = useState(!data)

  const load = async () => {
    try {
      const [summary, mediaList] = await Promise.all([
        apiRequest('/api/v1/dashboard/summary'),
        apiRequest('/api/v1/media/library'),
      ])
      setData(summary)
      cacheData('dashboard', summary)
      setMedia(mediaList)
    } catch {
      // keep cached data if offline
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [refreshSignal])

  if (loading && !data) {
    return (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 rounded-2xl bg-white/80 animate-pulse border border-slate-200" />
        ))}
      </div>
    )
  }

  const k = data?.kpis || {}
  const f = data?.financials
  const charts = data?.charts || {}
  const banner = media.find((m) => m.placement === 'dashboard_banner') || media[0]

  return (
    <div className="space-y-6">
      {/* Solar Operations Hero Banner */}
      <div className="relative rounded-3xl overflow-hidden bg-gradient-to-r from-emerald-600 via-teal-600 to-sky-600 text-white shadow-lg">
        {!lowBandwidth && (
          <img
            src={banner?.file_url || '/media/solar-farm-wide.jpg'}
            alt="Solar Farm Operations"
            loading="lazy"
            className="absolute inset-0 w-full h-full object-cover opacity-30 mix-blend-overlay"
          />
        )}
        <div className="relative z-10 p-6 sm:p-7 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider bg-white/20 px-3 py-1 rounded-full">
              <Sun className="w-3.5 h-3.5 text-amber-300" /> {data?.business?.company_name || 'SolarCare Pro'} • Owner: {data?.business?.owner_name || 'Basavaraj Biradar'}
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold mt-2">
              {(k.panels_cleaned_month || 0).toLocaleString()} Modules Cleaned This Month
            </h2>
            <p className="text-sm text-emerald-50 mt-1">
              {k.total_plants || 0} solar plants • {(k.total_panels || 0).toLocaleString()} registered panels •{' '}
              {k.active_jobs || 0} active jobs • {k.scheduled_jobs || 0} scheduled • {k.active_workers || 0} active workers
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => onNavigate('jobs')}
              className="px-4 py-2.5 rounded-xl bg-white text-emerald-700 font-bold text-sm shadow-sm hover:bg-emerald-50"
            >
              + Schedule / Log Production
            </button>
            <button
              onClick={() => onNavigate('customers')}
              className="px-4 py-2.5 rounded-xl bg-white/15 border border-white/30 text-white font-bold text-sm hover:bg-white/25"
            >
              Manage Plants
            </button>
          </div>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Panels Cleaned Today"
          value={(k.panels_cleaned_today || 0).toLocaleString()}
          sub={`Week: ${(k.panels_cleaned_week || 0).toLocaleString()} • Month: ${(k.panels_cleaned_month || 0).toLocaleString()}`}
          icon={<CheckCircle2 className="w-6 h-6" />}
          gradient="from-emerald-500 to-teal-600"
        />
        <KpiCard
          title="Total Registered Panels"
          value={(k.total_panels || 0).toLocaleString()}
          sub={`${k.total_plants || 0} Solar Plants • ${k.total_customers || 0} Customers`}
          icon={<Layers className="w-6 h-6" />}
          gradient="from-sky-500 to-blue-600"
        />
        <KpiCard
          title="Active Contracts & Jobs"
          value={`${k.active_contracts || 0} / ${k.total_jobs || 0}`}
          sub={k.expiring_contracts ? `${k.expiring_contracts} expiring within 30d` : 'All contracts healthy'}
          icon={<Building2 className="w-6 h-6" />}
          gradient="from-amber-500 to-orange-500"
        />
        <KpiCard
          title="Active Teams & Tractors"
          value={`${k.active_teams || 0} / ${k.available_tractors || 0}`}
          sub="Ready for field dispatch"
          icon={<Tractor className="w-6 h-6" />}
          gradient="from-violet-500 to-purple-600"
        />
      </div>

      {/* Financial KPI Row (Visible only to Owner / Admin / Accountant) */}
      {f && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <FinanceCard label="Today's Revenue" value={`₹${f.today_revenue.toLocaleString('en-IN')}`} accent="text-emerald-700 bg-emerald-50 border-emerald-200" />
          <FinanceCard label="Monthly Revenue" value={`₹${f.monthly_revenue.toLocaleString('en-IN')}`} accent="text-sky-700 bg-sky-50 border-sky-200" />
          <FinanceCard label="Outstanding Payments" value={`₹${f.total_outstanding.toLocaleString('en-IN')}`} accent="text-amber-700 bg-amber-50 border-amber-200" />
          <FinanceCard
            label="Net Monthly Profit"
            value={`₹${f.net_profit.toLocaleString('en-IN')}`}
            sub={`Expenses: ₹${f.monthly_expenses.toLocaleString('en-IN')}`}
            accent="text-violet-700 bg-violet-50 border-violet-200"
          />
        </div>
      )}

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-base font-extrabold text-slate-900">Daily Cleaning Production (14 Days)</h3>
              <p className="text-xs text-slate-500">Verified accepted solar modules per day</p>
            </div>
            <TrendingUp className="w-5 h-5 text-emerald-600" />
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.daily_production || []}>
                <defs>
                  <linearGradient id="solarPanels" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#059669" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#059669" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} fontSize={11} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Area type="monotone" dataKey="panels" stroke="#059669" strokeWidth={2.5} fill="url(#solarPanels)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {f ? (
          <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-extrabold text-slate-900">Revenue vs Operating Expenses</h3>
                <p className="text-xs text-slate-500">Monthly financial comparison (INR)</p>
              </div>
              <IndianRupee className="w-5 h-5 text-sky-600" />
            </div>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.revenue_vs_expenses || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" fontSize={11} />
                  <YAxis fontSize={11} />
                  <Tooltip />
                  <Bar dataKey="revenue" name="Revenue (₹)" fill="#0284C7" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="expenses" name="Expenses (₹)" fill="#F59E0B" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-extrabold text-slate-900">Team Productivity (Panels / Hour)</h3>
                <p className="text-xs text-slate-500">Measured from actual daily field records</p>
              </div>
              <Users className="w-5 h-5 text-violet-600" />
            </div>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.team_productivity || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="team_name" fontSize={11} />
                  <YAxis fontSize={11} />
                  <Tooltip />
                  <Bar dataKey="panels_per_hour" name="Panels/Hr" fill="#7C3AED" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>

      {/* Upcoming Schedules & Operations Media Gallery */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <CalendarClock className="w-5 h-5 text-emerald-600" /> Upcoming Cleaning Schedules
            </h3>
            <button onClick={() => onNavigate('jobs')} className="text-xs font-bold text-emerald-600 hover:underline">
              View All Jobs →
            </button>
          </div>
          {(data?.upcoming_schedules || []).length === 0 ? (
            <div className="text-center py-8 space-y-3">
              <p className="text-slate-600 font-semibold text-sm">
                No cleaning jobs scheduled. Create your first cleaning job.
              </p>
              <button
                onClick={() => onNavigate('jobs')}
                className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold"
              >
                + Schedule First Cleaning Job
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {data.upcoming_schedules.map((j: any) => (
                <div
                  key={j.id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3.5 rounded-xl bg-slate-50 border border-slate-200/80"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-extrabold text-slate-900 text-sm">{j.job_code}</span>
                      <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-sky-100 text-sky-800 uppercase">
                        {j.status.replace('_', ' ')}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-slate-700 mt-0.5">{j.plant_name}</p>
                    <p className="text-xs text-slate-500">
                      {j.customer_name} • Team: {j.team_name}
                    </p>
                  </div>
                  <div className="text-left sm:text-right">
                    <p className="text-sm font-extrabold text-emerald-700">{j.planned_panels} panels</p>
                    <p className="text-xs font-semibold text-slate-500">{j.scheduled_date}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80">
          <h3 className="text-base font-extrabold text-slate-900 mb-3">Field Operations Showcase</h3>
          <div className="space-y-3">
            {media.slice(0, 3).map((m) => (
              <div key={m.id} className="rounded-xl overflow-hidden border border-slate-200 bg-slate-50">
                {!lowBandwidth && (
                  <img
                    src={m.file_url}
                    alt={m.title}
                    loading="lazy"
                    className="w-full h-28 object-cover"
                  />
                )}
                <div className="p-2.5">
                  <p className="text-xs font-extrabold text-slate-900">{m.title}</p>
                  <p className="text-[11px] text-slate-500 line-clamp-2 mt-0.5">{m.description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {k.expiring_contracts > 0 && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 flex items-center gap-3 text-amber-900">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
          <p className="text-sm font-semibold">
            {k.expiring_contracts} customer contract(s) are expiring within 30 days. Review renewals in Customers → Contracts.
          </p>
        </div>
      )}
    </div>
  )
}

function KpiCard({
  title,
  value,
  sub,
  icon,
  gradient,
}: {
  title: string
  value: string
  sub: string
  icon: React.ReactNode
  gradient: string
}) {
  return (
    <div className={`rounded-2xl p-4 sm:p-5 text-white bg-gradient-to-br ${gradient} shadow-md`}>
      <div className="flex items-start justify-between">
        <p className="text-xs sm:text-sm font-bold text-white/90">{title}</p>
        <div className="p-2 rounded-xl bg-white/20">{icon}</div>
      </div>
      <p className="text-2xl sm:text-3xl font-extrabold mt-2 tracking-tight">{value}</p>
      <p className="text-[11px] sm:text-xs font-medium text-white/85 mt-1">{sub}</p>
    </div>
  )
}

function FinanceCard({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent: string }) {
  return (
    <div className={`rounded-2xl p-4 border ${accent} shadow-sm`}>
      <p className="text-xs font-bold uppercase tracking-wide opacity-80">{label}</p>
      <p className="text-xl sm:text-2xl font-extrabold mt-1">{value}</p>
      {sub && <p className="text-xs font-semibold opacity-75 mt-0.5">{sub}</p>}
    </div>
  )
}
