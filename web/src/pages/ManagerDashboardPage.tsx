import React, { useEffect, useState } from 'react'
import { CheckCircle2, Droplets, LayoutGrid, Users } from 'lucide-react'
import { apiRequest } from '../lib/api'

export function ManagerDashboardPage() {
  const [data, setData] = useState<any>(null)
  const [shifts, setShifts] = useState<any[]>([])
  const [shiftId, setShiftId] = useState<string>('')

  const load = async (sid = shiftId) => {
    const [d, s] = await Promise.all([
      apiRequest(`/api/v1/manager/dashboard${sid ? `?shift_id=${sid}` : ''}`),
      apiRequest('/api/v1/workforce/shifts'),
    ])
    setData(d)
    setShifts(s)
  }

  useEffect(() => {
    load()
  }, [shiftId])

  if (!data) {
    return <div className="p-8 text-center text-slate-500 font-semibold">Loading operational dashboard...</div>
  }

  const ts = data.tables_summary || {}
  const pr = data.production || {}
  const wf = data.workforce || {}
  const wt = data.water || {}

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900">Manager Operations Dashboard</h2>
          <p className="text-sm text-slate-500">Live table-wise progress, shift attendance, QCI, and water usage.</p>
        </div>
        <select value={shiftId} onChange={(e) => setShiftId(e.target.value)} className="px-3.5 py-2 rounded-xl border border-slate-300 bg-white text-sm font-bold">
          <option value="">All Shifts</option>
          {shifts.map((s) => (
            <option key={s.id} value={s.id}>{s.name} ({s.start_time}–{s.end_time})</option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl p-4 bg-gradient-to-br from-emerald-600 to-teal-600 text-white shadow-md">
          <LayoutGrid className="w-5 h-5 mb-2 opacity-90" />
          <p className="text-xs font-bold opacity-85">Tables Completed / Total</p>
          <p className="text-2xl font-extrabold mt-1">{ts.completed_tables || 0} / {ts.total_tables || 0}</p>
          <p className="text-[11px] opacity-85">Partial: {ts.partial_tables || 0} • Pending: {ts.pending_tables || 0}</p>
        </div>
        <div className="rounded-2xl p-4 bg-gradient-to-br from-sky-600 to-blue-600 text-white shadow-md">
          <CheckCircle2 className="w-5 h-5 mb-2 opacity-90" />
          <p className="text-xs font-bold opacity-85">Panels Cleaned Today</p>
          <p className="text-2xl font-extrabold mt-1">{pr.panels_cleaned_today || 0}</p>
          <p className="text-[11px] opacity-85">M: {pr.morning_shift_panels || 0} • E: {pr.evening_shift_panels || 0} • QCI Wait: {pr.panels_awaiting_qci || 0}</p>
        </div>
        <div className="rounded-2xl p-4 bg-gradient-to-br from-violet-600 to-purple-600 text-white shadow-md">
          <Users className="w-5 h-5 mb-2 opacity-90" />
          <p className="text-xs font-bold opacity-85">Shift Attendance</p>
          <p className="text-2xl font-extrabold mt-1">{wf.present_selected_shift || 0} / {wf.active_employees || 0}</p>
          <p className="text-[11px] opacity-85">Absent: {wf.absent_selected_shift || 0}</p>
        </div>
        <div className="rounded-2xl p-4 bg-gradient-to-br from-amber-500 to-orange-500 text-white shadow-md">
          <Droplets className="w-5 h-5 mb-2 opacity-90" />
          <p className="text-xs font-bold opacity-85">Water Tanks Today</p>
          <p className="text-2xl font-extrabold mt-1">{wt.tanks_used_today || 0}</p>
          <p className="text-[11px] opacity-85">{wt.liters_used_today || 0} Litres used</p>
        </div>
      </div>

      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
        <h3 className="text-base font-extrabold text-slate-900 mb-3">Table-Wise Cleaning Status</h3>
        {(data.tables || []).length === 0 ? (
          <p className="text-sm text-slate-500">No solar plant tables registered yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="bg-slate-100 text-slate-700">
                  <th className="p-2.5 font-bold">Table</th>
                  <th className="p-2.5 font-bold">Plant</th>
                  <th className="p-2.5 font-bold text-right">Total Panels</th>
                  <th className="p-2.5 font-bold text-right">Accepted</th>
                  <th className="p-2.5 font-bold text-right">Pending</th>
                  <th className="p-2.5 font-bold">Status</th>
                </tr>
              </thead>
              <tbody>
                {data.tables.map((t: any) => (
                  <tr key={t.id} className="border-t border-slate-100">
                    <td className="p-2.5 font-extrabold text-slate-900">{t.table_number}</td>
                    <td className="p-2.5">{t.plant_name}</td>
                    <td className="p-2.5 text-right font-bold">{t.total_panels}</td>
                    <td className="p-2.5 text-right font-bold text-emerald-700">{t.accepted_panels_unique}</td>
                    <td className="p-2.5 text-right font-bold text-amber-700">{t.pending_panels}</td>
                    <td className="p-2.5">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase ${
                        t.cleaning_status === 'completed' ? 'bg-emerald-100 text-emerald-800' : t.cleaning_status === 'partial' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600'
                      }`}>
                        {t.cleaning_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
