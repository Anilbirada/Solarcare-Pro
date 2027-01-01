import React, { useEffect, useState } from 'react'
import { Droplets, LayoutGrid, Plus, RefreshCw } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { formatDateIN } from '../lib/format'
import { useAuth } from '../context/AuthContext'

export function TablesAndWaterPage({ defaultTab = 'tables' }: { defaultTab?: 'tables' | 'water' }) {
  const { canManage } = useAuth()
  const [tab, setTab] = useState<'tables' | 'water'>(defaultTab)
  const [plants, setPlants] = useState<any[]>([])
  const [shifts, setShifts] = useState<any[]>([])
  const [tractors, setTractors] = useState<any[]>([])
  const [tableData, setTableData] = useState<any>({ summary: {}, tables: [] })
  const [waterData, setWaterData] = useState<any>({ summary: {}, records: [] })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  // Table form
  const [tPlantId, setTPlantId] = useState('')
  const [tNumber, setTNumber] = useState('Table 1')
  const [tPanels, setTPanels] = useState('120')
  const [tWatt, setTWatt] = useState('550')

  // Cycle form
  const [cName, setCName] = useState('Cycle 1 - Jan 2027')

  // Water form
  const [wPlantId, setWPlantId] = useState('')
  const [wShiftId, setWShiftId] = useState('')
  const [wTractorId, setWTractorId] = useState('')
  const [wTanks, setWTanks] = useState('2')
  const [wCap, setWCap] = useState('2000')
  const [wOp, setWOp] = useState('')

  const loadAll = async () => {
    try {
      const [pl, sh, tr, td, wd] = await Promise.all([
        apiRequest('/api/v1/plants'),
        apiRequest('/api/v1/workforce/shifts'),
        apiRequest('/api/v1/assets/tractors').catch(() => []),
        apiRequest('/api/v1/tables'),
        apiRequest('/api/v1/water-tanks'),
      ])
      setPlants(pl)
      setShifts(sh)
      setTractors(tr)
      setTableData(td)
      setWaterData(wd)
      if (!tPlantId && pl.length > 0) setTPlantId(String(pl[0].id))
      if (!wPlantId && pl.length > 0) setWPlantId(String(pl[0].id))
      if (!wShiftId && sh.length > 0) setWShiftId(String(sh[0].id))
      if (!wTractorId && tr.length > 0) setWTractorId(String(tr[0].id))
    } catch (e: any) {
      setErr(e.message)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const addTable = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/tables', {
        method: 'POST',
        body: JSON.stringify({
          solar_plant_id: Number(tPlantId),
          table_number: tNumber,
          total_panels: Number(tPanels),
          panel_wattage: Number(tWatt),
        }),
      })
      setMsg(`Solar table '${tNumber}' added.`)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const startNewCycle = async () => {
    if (!tPlantId) return
    setErr('')
    try {
      await apiRequest('/api/v1/tables/cycles', {
        method: 'POST',
        body: JSON.stringify({
          solar_plant_id: Number(tPlantId),
          cycle_name: cName,
          start_date: new Date().toISOString().slice(0, 10),
        }),
      })
      setMsg(`New cleaning cycle '${cName}' started! Previous cycle history preserved.`)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addWaterRecord = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/water-tanks', {
        method: 'POST',
        body: JSON.stringify({
          record_date: new Date().toISOString().slice(0, 10),
          solar_plant_id: Number(wPlantId),
          shift_id: wShiftId ? Number(wShiftId) : null,
          tractor_id: wTractorId ? Number(wTractorId) : null,
          tanks_used: Number(wTanks),
          tank_capacity_liters: Number(wCap),
          operator_name: wOp || null,
        }),
      })
      setMsg('Water tank consumption recorded.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const ts = tableData.summary || {}

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900">Solar Tables & Water Tank Tracking</h2>
          <p className="text-sm text-slate-500">Track panel rows per cleaning cycle and shift-wise tractor water usage.</p>
        </div>
        <div className="flex bg-white p-1 rounded-xl border border-slate-200 shadow-sm gap-1">
          <button onClick={() => setTab('tables')} className={`px-3.5 py-2 rounded-lg text-xs font-bold ${tab === 'tables' ? 'bg-emerald-600 text-white' : 'text-slate-600'}`}>
            Solar Tables ({ts.total_tables || 0})
          </button>
          <button onClick={() => setTab('water')} className={`px-3.5 py-2 rounded-lg text-xs font-bold ${tab === 'water' ? 'bg-sky-600 text-white' : 'text-slate-600'}`}>
            Water Tanks ({waterData.summary?.total_tanks || 0})
          </button>
        </div>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-bold">{msg}</div>}
      {err && <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-bold">{err}</div>}

      {tab === 'tables' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-white rounded-2xl p-3.5 border border-slate-200">
                <p className="text-[11px] font-bold text-slate-500 uppercase">Total Panels</p>
                <p className="text-xl font-extrabold text-slate-900">{ts.total_panels || 0}</p>
              </div>
              <div className="bg-white rounded-2xl p-3.5 border border-slate-200">
                <p className="text-[11px] font-bold text-slate-500 uppercase">Completed</p>
                <p className="text-xl font-extrabold text-emerald-700">{ts.completed_tables || 0}</p>
              </div>
              <div className="bg-white rounded-2xl p-3.5 border border-slate-200">
                <p className="text-[11px] font-bold text-slate-500 uppercase">Partial</p>
                <p className="text-xl font-extrabold text-amber-600">{ts.partial_tables || 0}</p>
              </div>
              <div className="bg-white rounded-2xl p-3.5 border border-slate-200">
                <p className="text-[11px] font-bold text-slate-500 uppercase">Pending Panels</p>
                <p className="text-xl font-extrabold text-rose-700">{ts.pending_panels || 0}</p>
              </div>
            </div>

            {tableData.tables.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200 text-slate-500 font-semibold text-sm">
                No solar tables registered yet. Add Table 1, Table 2, etc. on the right.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {tableData.tables.map((t: any) => (
                  <div key={t.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm space-y-2">
                    <div className="flex justify-between items-center">
                      <span className="font-extrabold text-slate-900 flex items-center gap-1.5">
                        <LayoutGrid className="w-4 h-4 text-emerald-600" /> {t.table_number}
                      </span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase ${
                        t.cleaning_status === 'completed' ? 'bg-emerald-100 text-emerald-800' : t.cleaning_status === 'partial' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600'
                      }`}>
                        {t.cleaning_status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500">{t.plant_name}</p>
                    <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-emerald-500 to-teal-500" style={{ width: `${t.progress_percent}%` }} />
                    </div>
                    <div className="flex justify-between text-xs font-bold">
                      <span className="text-emerald-700">Accepted: {t.accepted_panels_unique}</span>
                      <span className="text-amber-700">Pending: {t.pending_panels} / {t.total_panels}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {canManage && (
            <div className="space-y-4">
              <form onSubmit={addTable} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3">
                <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                  <Plus className="w-4 h-4 text-emerald-600" /> Add Solar Table
                </h3>
                <select required value={tPlantId} onChange={(e) => setTPlantId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                  <option value="">Select Solar Plant</option>
                  {plants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
                <input required value={tNumber} onChange={(e) => setTNumber(e.target.value)} placeholder="Table Number (e.g. Table 1)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                <div className="grid grid-cols-2 gap-2">
                  <input required type="number" value={tPanels} onChange={(e) => setTPanels(e.target.value)} placeholder="Total Panels" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                  <input type="number" value={tWatt} onChange={(e) => setTWatt(e.target.value)} placeholder="Wattage (W)" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                </div>
                <button type="submit" className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-bold text-sm">Save Table</button>
              </form>

              <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3">
                <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                  <RefreshCw className="w-4 h-4 text-sky-600" /> Start New Cleaning Cycle
                </h3>
                <input value={cName} onChange={(e) => setCName(e.target.value)} placeholder="Cycle Name" className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <button onClick={startNewCycle} type="button" className="w-full py-2 rounded-xl bg-sky-600 text-white font-bold text-xs">Start Cycle (Keep Old History)</button>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'water' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div className="bg-sky-50 border border-sky-200 rounded-2xl p-4">
                <p className="text-xs font-bold text-sky-700 uppercase">Total Water Tanks</p>
                <p className="text-2xl font-extrabold text-sky-900">{waterData.summary?.total_tanks || 0}</p>
              </div>
              <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4">
                <p className="text-xs font-bold text-emerald-700 uppercase">Total Litres</p>
                <p className="text-2xl font-extrabold text-emerald-900">{(waterData.summary?.total_liters || 0).toLocaleString('en-IN')} L</p>
              </div>
            </div>

            {waterData.records.map((r: any) => (
              <div key={r.id} className="bg-white rounded-2xl p-4 border border-slate-200 flex justify-between items-center">
                <div>
                  <p className="font-extrabold text-slate-900">{r.plant_name} • {r.shift_name}</p>
                  <p className="text-xs text-slate-500">{formatDateIN(r.record_date)} • {r.tractor_reg || 'Tractor'} • Cap: {r.tank_capacity_liters}L</p>
                </div>
                <div className="text-right">
                  <p className="font-extrabold text-sky-700">{r.tanks_used} Tank(s)</p>
                  <p className="text-xs font-bold text-slate-500">{r.total_liters} L</p>
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={addWaterRecord} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
            <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <Droplets className="w-4 h-4 text-sky-600" /> Record Water Tanks Used
            </h3>
            <select required value={wPlantId} onChange={(e) => setWPlantId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              {plants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <select value={wShiftId} onChange={(e) => setWShiftId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              {shifts.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <select value={wTractorId} onChange={(e) => setWTractorId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="">Select Tractor</option>
              {tractors.map((tr) => <option key={tr.id} value={tr.id}>{tr.registration_number}</option>)}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <input required type="number" step="0.5" value={wTanks} onChange={(e) => setWTanks(e.target.value)} placeholder="Tanks Used" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <input required type="number" value={wCap} onChange={(e) => setWCap(e.target.value)} placeholder="Capacity (L)" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <input value={wOp} onChange={(e) => setWOp(e.target.value)} placeholder="Operator Name" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <button type="submit" className="w-full py-2.5 rounded-xl bg-sky-600 text-white font-bold text-sm">Save Water Record</button>
          </form>
        </div>
      )}
    </div>
  )
}
