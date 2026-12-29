import React, { useEffect, useState } from 'react'
import { CheckSquare, ClipboardCheck, Fuel, Play, Plus, Tractor, Users, Wrench } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { enqueueOfflineOperation } from '../lib/offlineQueue'
import { useAuth } from '../context/AuthContext'

export function JobsOperationsPage() {
  const { user, canInspect } = useAuth()
  const [subTab, setSubTab] = useState<'jobs' | 'production' | 'quality' | 'team' | 'fleet'>('jobs')
  const [jobs, setJobs] = useState<any[]>([])
  const [plants, setPlants] = useState<any[]>([])
  const [teams, setTeams] = useState<any[]>([])
  const [employees, setEmployees] = useState<any[]>([])
  const [tractors, setTractors] = useState<any[]>([])
  const [equipment, setEquipment] = useState<any[]>([])
  const [production, setProduction] = useState<any[]>([])
  const [inspections, setInspections] = useState<any[]>([])
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  // Job form
  const [jPlantId, setJPlantId] = useState('')
  const [jSectionId, setJSectionId] = useState('')
  const [jTeamId, setJTeamId] = useState('')
  const [jTractorId, setJTractorId] = useState('')
  const [jDate, setJDate] = useState(new Date().toISOString().slice(0, 10))
  const [jPanels, setJPanels] = useState('205')
  const [jRate, setJRate] = useState('1.30')
  const [jNotes, setJNotes] = useState('')

  // Production form
  const [prJobId, setPrJobId] = useState('')
  const [prHours, setPrHours] = useState('8')
  const [prCleaned, setPrCleaned] = useState('205')
  const [prRejected, setPrRejected] = useState('0')
  const [prWater, setPrWater] = useState('600')
  const [prRemarks, setPrRemarks] = useState('')

  // QC form
  const [qcJobId, setQcJobId] = useState('')
  const [qcAccepted, setQcAccepted] = useState('205')
  const [qcRejected, setQcRejected] = useState('0')
  const [qcApprove, setQcApprove] = useState(true)
  const [qcRemarks, setQcRemarks] = useState('Spotless wash verified.')

  // Fuel form
  const [fTractorId, setFTractorId] = useState('')
  const [fHours, setFHours] = useState('6')
  const [fLiters, setFLiters] = useState('15')
  const [fCost, setFCost] = useState('1380')

  // Worker & Team forms
  const [wName, setWName] = useState('')
  const [wPhone, setWPhone] = useState('')
  const [wSalary, setWSalary] = useState('16000')
  const [wRole, setWRole] = useState('water_pressure_operator')
  const [teamName, setTeamName] = useState('')

  // Tractor & Equipment forms
  const [trReg, setTrReg] = useState('')
  const [trModel, setTrModel] = useState('')
  const [eqName, setEqName] = useState('')
  const [eqCat, setEqCat] = useState('solar_brush')
  const [eqQty, setEqQty] = useState('2')

  // Field Photo upload
  const [photoStage, setPhotoStage] = useState<'before' | 'after'>('after')

  const loadAll = async () => {
    try {
      const [jb, pl, tm, emp, tr, eq, pr, qc] = await Promise.all([
        apiRequest('/api/v1/jobs'),
        apiRequest('/api/v1/plants'),
        apiRequest('/api/v1/workforce/teams').catch(() => []),
        apiRequest('/api/v1/workforce/employees').catch(() => []),
        apiRequest('/api/v1/assets/tractors').catch(() => []),
        apiRequest('/api/v1/assets/equipment').catch(() => []),
        apiRequest('/api/v1/production').catch(() => []),
        apiRequest('/api/v1/quality').catch(() => []),
      ])
      setJobs(jb)
      setPlants(pl)
      setTeams(tm)
      setEmployees(emp)
      setTractors(tr)
      setEquipment(eq)
      setProduction(pr)
      setInspections(qc)
      if (!jPlantId && pl.length > 0) setJPlantId(String(pl[0].id))
      if (!jTeamId && tm.length > 0) setJTeamId(String(tm[0].id))
      if (!jTractorId && tr.length > 0) setJTractorId(String(tr[0].id))
      if (!fTractorId && tr.length > 0) setFTractorId(String(tr[0].id))
      if (!prJobId && jb.length > 0) setPrJobId(String(jb[0].id))
      if (!qcJobId && jb.length > 0) setQcJobId(String(jb[0].id))
    } catch (e: any) {
      setErr(e.message)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  const selectedPlant = plants.find((p) => String(p.id) === jPlantId)

  const createJob = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    if (!selectedPlant) return
    try {
      await apiRequest('/api/v1/jobs', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: selectedPlant.customer_id,
          solar_plant_id: selectedPlant.id,
          section_id: jSectionId ? Number(jSectionId) : null,
          team_id: jTeamId ? Number(jTeamId) : null,
          tractor_id: jTractorId ? Number(jTractorId) : null,
          scheduled_date: jDate,
          planned_panels: Number(jPanels),
          applicable_rate: Number(jRate),
          instructions: jNotes || null,
        }),
      })
      setMsg('Cleaning job scheduled successfully.')
      setJNotes('')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const advanceStatus = async (jobId: number, nextStatus: string) => {
    setErr('')
    try {
      await apiRequest(`/api/v1/jobs/${jobId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      })
      setMsg(`Job status updated to ${nextStatus.replace('_', ' ')}.`)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const submitProduction = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    const payload = {
      job_id: Number(prJobId),
      production_date: new Date().toISOString().slice(0, 10),
      actual_working_hours: Number(prHours),
      panels_cleaned: Number(prCleaned),
      panels_inspected: Number(prCleaned),
      accepted_panels: Math.max(0, Number(prCleaned) - Number(prRejected)),
      rejected_panels: Number(prRejected),
      water_consumption_liters: Number(prWater),
      worker_remarks: prRemarks || null,
    }

    if (!navigator.onLine) {
      enqueueOfflineOperation('daily_production', payload)
      setMsg('Saved offline! Will automatically sync when internet returns.')
      return
    }
    try {
      await apiRequest('/api/v1/production', { method: 'POST', body: JSON.stringify(payload) })
      setMsg('Daily production logged & productivity calculated.')
      setPrRemarks('')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const submitQC = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/quality', {
        method: 'POST',
        body: JSON.stringify({
          job_id: Number(qcJobId),
          inspector_name: user?.full_name || 'Supervisor',
          inspection_date: new Date().toISOString().slice(0, 10),
          all_panels_cleaned: true,
          dirt_removed: true,
          no_panel_damage: true,
          soft_cleaning_completed: true,
          photos_uploaded: true,
          inspection_completed: true,
          supervisor_approved: qcApprove,
          accepted_panels: Number(qcAccepted),
          rejected_panels: Number(qcRejected),
          reclean_required: Number(qcRejected) > 0,
          remarks: qcRemarks,
        }),
      })
      setMsg('Quality inspection saved & job approval updated.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const markAttendance = async (employeeId: number) => {
    setErr('')
    const payload = {
      employee_id: employeeId,
      attendance_date: new Date().toISOString().slice(0, 10),
      status: 'present',
      working_hours: 8.0,
      gps_consent: true,
    }
    if (!navigator.onLine) {
      enqueueOfflineOperation('attendance', payload)
      setMsg('Attendance queued offline.')
      return
    }
    try {
      await apiRequest('/api/v1/workforce/attendance', { method: 'POST', body: JSON.stringify(payload) })
      setMsg('Attendance marked present (8h).')
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const submitFuel = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/assets/fuel', {
        method: 'POST',
        body: JSON.stringify({
          tractor_id: Number(fTractorId),
          record_date: new Date().toISOString().slice(0, 10),
          running_hours: Number(fHours),
          diesel_liters: Number(fLiters),
          cost_amount: Number(fCost),
        }),
      })
      setMsg('Tractor diesel & running hours logged.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addWorker = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/workforce/employees', {
        method: 'POST',
        body: JSON.stringify({
          full_name: wName,
          mobile_number: wPhone,
          joining_date: new Date().toISOString().slice(0, 10),
          monthly_salary: Number(wSalary),
          responsibility_role: wRole,
        }),
      })
      setWName('')
      setWPhone('')
      setMsg('Worker registered successfully.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addTeam = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/workforce/teams', {
        method: 'POST',
        body: JSON.stringify({
          name: teamName,
          default_tractor_id: tractors[0]?.id || null,
          members: employees.slice(0, 4).map((emp) => ({
            employee_id: emp.id,
            assigned_role: emp.responsibility_role,
          })),
        }),
      })
      setTeamName('')
      setMsg('Cleaning team created.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addTractor = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/assets/tractors', {
        method: 'POST',
        body: JSON.stringify({
          registration_number: trReg,
          model: trModel,
          fuel_type: 'diesel',
        }),
      })
      setTrReg('')
      setTrModel('')
      setMsg('Tractor added to fleet.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addEquipment = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/assets/equipment', {
        method: 'POST',
        body: JSON.stringify({
          name: eqName,
          category: eqCat,
          quantity: Number(eqQty),
          tractor_id: tractors[0]?.id || null,
          condition: 'good',
        }),
      })
      setEqName('')
      setMsg('Equipment item added.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const cancelJob = async (jobId: number) => {
    const reason = window.prompt('Enter cancellation reason:')
    if (!reason || reason.trim().length < 3) return
    setErr('')
    try {
      await apiRequest(`/api/v1/jobs/${jobId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: 'cancelled', cancellation_reason: reason.trim() }),
      })
      setMsg('Job cancelled.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const uploadJobPhoto = async (jobId: number, file: File | null) => {
    if (!file) return
    setErr('')
    try {
      const fd = new FormData()
      fd.append('entity_type', 'cleaning_job')
      fd.append('entity_id', String(jobId))
      fd.append('photo_stage', photoStage)
      fd.append('file', file)
      await apiRequest('/api/v1/media/photos/upload', { method: 'POST', body: fd })
      setMsg(`Uploaded ${photoStage}-cleaning site photograph.`)
    } catch (e: any) {
      setErr(e.message)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900">Field Operations & Crew Hub</h2>
          <p className="text-sm text-slate-500">Jobs, daily production, quality control, 4-worker crew & tractor fleet.</p>
        </div>
        <div className="flex flex-wrap bg-white p-1 rounded-xl border border-slate-200 shadow-sm gap-1">
          {[
            { id: 'jobs', label: 'Jobs' },
            { id: 'production', label: 'Daily Production' },
            { id: 'quality', label: 'Quality Check' },
            { id: 'team', label: 'Team & Attendance' },
            { id: 'fleet', label: 'Tractors & Gear' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setSubTab(t.id as any)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                subTab === t.id ? 'bg-emerald-600 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-bold">{msg}</div>}
      {err && <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-bold">{err}</div>}

      {subTab === 'jobs' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3">
            {jobs.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200 space-y-2">
                <p className="text-slate-700 font-bold text-base">
                  No cleaning jobs scheduled. Create your first cleaning job.
                </p>
                <p className="text-xs text-slate-500">
                  Select a registered solar plant, block, team, tractor, and cleaning date on the right.
                </p>
              </div>
            ) : jobs.map((j) => (
              <div key={j.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-extrabold text-slate-900">{j.job_code}</span>
                      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-extrabold bg-emerald-50 text-emerald-700 uppercase">
                        {j.status.replace('_', ' ')}
                      </span>
                    </div>
                    <p className="text-sm font-bold text-slate-700 mt-1">
                      {j.plant_name} • {j.section_name}
                    </p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Team: {j.team_name} • Tractor: {j.tractor_reg} • Date: {j.scheduled_date}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-base font-extrabold text-sky-700">{j.planned_panels} panels</p>
                    <p className="text-xs text-slate-500">₹{j.applicable_rate}/panel</p>
                  </div>
                </div>
                <div className="mt-3 pt-3 border-t border-slate-100 flex flex-wrap gap-2">
                  {j.status === 'assigned' && (
                    <button onClick={() => advanceStatus(j.id, 'work_started')} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-bold flex items-center gap-1">
                      <Play className="w-3.5 h-3.5" /> Start Work
                    </button>
                  )}
                  {j.status === 'work_started' && (
                    <button onClick={() => advanceStatus(j.id, 'in_progress')} className="px-3 py-1.5 rounded-lg bg-amber-500 text-white text-xs font-bold">
                      Mark In Progress
                    </button>
                  )}
                  {j.status === 'in_progress' && (
                    <button onClick={() => advanceStatus(j.id, 'quality_check')} className="px-3 py-1.5 rounded-lg bg-violet-600 text-white text-xs font-bold">
                      Send to Quality Check
                    </button>
                  )}
                  <label className="px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-bold cursor-pointer hover:bg-slate-200">
                    Upload {photoStage} Photo
                    <input
                      type="file"
                      accept="image/*"
                      capture="environment"
                      className="hidden"
                      onChange={(e) => uploadJobPhoto(j.id, e.target.files?.[0] || null)}
                    />
                  </label>
                  <button
                    type="button"
                    onClick={() => setPhotoStage((s) => (s === 'before' ? 'after' : 'before'))}
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-slate-500 text-[11px] font-bold"
                  >
                    Stage: {photoStage}
                  </button>
                  {j.status !== 'invoiced' && j.status !== 'cancelled' && (
                    <button onClick={() => cancelJob(j.id)} className="px-2.5 py-1.5 rounded-lg bg-rose-50 text-rose-700 text-xs font-bold">
                      Cancel
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={createJob} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
            <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <Plus className="w-4 h-4 text-emerald-600" /> Schedule Cleaning Job
            </h3>
            <select required value={jPlantId} onChange={(e) => setJPlantId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="">Select Solar Plant</option>
              {plants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <select value={jSectionId} onChange={(e) => setJSectionId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="">Full Plant / All Blocks</option>
              {(selectedPlant?.sections || []).map((s: any) => <option key={s.id} value={s.id}>{s.name} ({s.module_count})</option>)}
            </select>
            <select value={jTeamId} onChange={(e) => setJTeamId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="">Assign Team</option>
              {teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
            <select value={jTractorId} onChange={(e) => setJTractorId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="">Assign Tractor</option>
              {tractors.map((tr) => <option key={tr.id} value={tr.id}>{tr.registration_number}</option>)}
            </select>
            <input type="date" required value={jDate} onChange={(e) => setJDate(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <div className="grid grid-cols-2 gap-2">
              <input type="number" required value={jPanels} onChange={(e) => setJPanels(e.target.value)} placeholder="Planned Panels" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <input type="number" step="0.05" required value={jRate} onChange={(e) => setJRate(e.target.value)} placeholder="Rate ₹" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <input value={jNotes} onChange={(e) => setJNotes(e.target.value)} placeholder="Job instructions..." className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white font-bold text-sm">
              Create Cleaning Job
            </button>
          </form>
        </div>
      )}

      {subTab === 'production' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3">
            {production.map((p) => (
              <div key={p.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex flex-wrap justify-between gap-2">
                <div>
                  <p className="text-sm font-extrabold text-slate-900">{p.plant_name}</p>
                  <p className="text-xs text-slate-500">{p.production_date} • {p.actual_working_hours} hrs • Water: {p.water_consumption_liters}L</p>
                  {p.worker_remarks && <p className="text-xs text-slate-600 mt-1 italic">"{p.worker_remarks}"</p>}
                </div>
                <div className="text-right">
                  <p className="text-base font-extrabold text-emerald-700">{p.accepted_panels} accepted</p>
                  <p className="text-xs font-bold text-sky-700">{p.productivity_panels_per_hour} panels/hr • ₹{p.estimated_revenue}</p>
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={submitProduction} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
            <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <CheckSquare className="w-4 h-4 text-emerald-600" /> Record Daily Production
            </h3>
            <select required value={prJobId} onChange={(e) => setPrJobId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="">Select Job</option>
              {jobs.map((j) => <option key={j.id} value={j.id}>{j.job_code} — {j.plant_name}</option>)}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <input type="number" step="0.5" required value={prHours} onChange={(e) => setPrHours(e.target.value)} placeholder="Working Hours" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <input type="number" required value={prCleaned} onChange={(e) => setPrCleaned(e.target.value)} placeholder="Panels Cleaned" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input type="number" value={prRejected} onChange={(e) => setPrRejected(e.target.value)} placeholder="Rejected" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <input type="number" value={prWater} onChange={(e) => setPrWater(e.target.value)} placeholder="Water (Liters)" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <input value={prRemarks} onChange={(e) => setPrRemarks(e.target.value)} placeholder="Crew remarks / delays" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white font-bold text-sm">
              Save Production (Offline Ready)
            </button>
          </form>
        </div>
      )}

      {subTab === 'quality' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3">
            {inspections.map((q) => (
              <div key={q.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex justify-between items-center">
                <div>
                  <p className="font-extrabold text-slate-900">{q.job_code} • {q.inspector_name}</p>
                  <p className="text-xs text-slate-500">{q.inspection_date} • {q.remarks}</p>
                </div>
                <div className="text-right">
                  <span className={`px-2.5 py-1 rounded-full text-xs font-extrabold ${q.supervisor_approved ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                    {q.supervisor_approved ? 'APPROVED' : 'PENDING'}
                  </span>
                  <p className="text-xs font-bold text-slate-700 mt-1">{q.accepted_panels} accepted / {q.rejected_panels} rej</p>
                </div>
              </div>
            ))}
          </div>

          {canInspect && (
            <form onSubmit={submitQC} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <ClipboardCheck className="w-4 h-4 text-violet-600" /> Quality Control Inspection
              </h3>
              <select required value={qcJobId} onChange={(e) => setQcJobId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="">Select Job</option>
                {jobs.map((j) => <option key={j.id} value={j.id}>{j.job_code} ({j.status})</option>)}
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input type="number" required value={qcAccepted} onChange={(e) => setQcAccepted(e.target.value)} placeholder="Accepted Panels" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input type="number" value={qcRejected} onChange={(e) => setQcRejected(e.target.value)} placeholder="Rejected" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <label className="flex items-center gap-2 text-sm font-bold text-slate-700">
                <input type="checkbox" checked={qcApprove} onChange={(e) => setQcApprove(e.target.checked)} className="w-4 h-4 accent-emerald-600" />
                Supervisor Approve for Invoicing
              </label>
              <input value={qcRemarks} onChange={(e) => setQcRemarks(e.target.value)} placeholder="Inspection remarks" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-purple-600 text-white font-bold text-sm">
                Submit QC & Approve
              </button>
            </form>
          )}
        </div>
      )}

      {subTab === 'team' && (
        <div className="space-y-5">
          {employees.length === 0 && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-5 space-y-2">
              <h3 className="text-sm font-extrabold text-emerald-900">
                First-Time Cleaning Team Onboarding (4 Core Roles)
              </h3>
              <p className="text-xs text-emerald-800">
                Register your actual field workers below and assign each responsibility:
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1 text-xs font-bold text-emerald-900">
                <div className="bg-white/80 rounded-xl p-2.5 border border-emerald-200">1. Water-Pressure Spraying</div>
                <div className="bg-white/80 rounded-xl p-2.5 border border-emerald-200">2. Solar Panel Brushing</div>
                <div className="bg-white/80 rounded-xl p-2.5 border border-emerald-200">3. Wiper Cleaning</div>
                <div className="bg-white/80 rounded-xl p-2.5 border border-emerald-200">4. Final Soft Cleaning & Inspection</div>
              </div>
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {employees.map((e) => (
              <div key={e.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-extrabold bg-sky-50 text-sky-700 px-2 py-0.5 rounded-md">{e.employee_code}</span>
                    <Users className="w-4 h-4 text-emerald-600" />
                  </div>
                  <h3 className="text-base font-extrabold text-slate-900 mt-2">{e.full_name}</h3>
                  <p className="text-xs font-bold text-emerald-700 capitalize mt-0.5">
                    {e.responsibility_role.replace(/_/g, ' ')}
                  </p>
                  <p className="text-xs text-slate-500 mt-1">{e.mobile_number}</p>
                </div>
                <button
                  onClick={() => markAttendance(e.id)}
                  className="mt-4 w-full py-2 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-extrabold hover:bg-emerald-100"
                >
                  Mark Present Today (8h)
                </button>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <form onSubmit={addWorker} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3">
              <h3 className="text-base font-extrabold text-slate-900">+ Add Cleaning Worker</h3>
              <input required value={wName} onChange={(e) => setWName(e.target.value)} placeholder="Worker Full Name *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <div className="grid grid-cols-2 gap-2">
                <input required value={wPhone} onChange={(e) => setWPhone(e.target.value)} placeholder="Mobile Number *" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input type="number" value={wSalary} onChange={(e) => setWSalary(e.target.value)} placeholder="Salary ₹" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <select value={wRole} onChange={(e) => setWRole(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="water_pressure_operator">Water-Pressure Operator</option>
                <option value="brush_operator">Brush Operator</option>
                <option value="wiper_operator">Wiper Operator</option>
                <option value="final_inspection_operator">Final Cleaning & Inspection Operator</option>
              </select>
              <button type="submit" className="w-full py-2.5 rounded-xl bg-emerald-600 text-white font-bold text-sm">
                Register Worker
              </button>
            </form>

            <form onSubmit={addTeam} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3">
              <h3 className="text-base font-extrabold text-slate-900">+ Create Cleaning Team ({teams.length} active)</h3>
              <input required value={teamName} onChange={(e) => setTeamName(e.target.value)} placeholder="Team Name (e.g. Beta Tractor Crew) *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <p className="text-xs text-slate-500">Automatically links available crew members & primary tractor.</p>
              <button type="submit" className="w-full py-2.5 rounded-xl bg-sky-600 text-white font-bold text-sm">
                Create Team
              </button>
            </form>
          </div>
        </div>
      )}

      {subTab === 'fleet' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {tractors.map((tr) => (
                <div key={tr.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-extrabold text-amber-700 bg-amber-50 px-2 py-0.5 rounded-md">{tr.registration_number}</span>
                    <Tractor className="w-5 h-5 text-amber-600" />
                  </div>
                  <h3 className="text-base font-extrabold text-slate-900 mt-2">{tr.model}</h3>
                  <p className="text-xs text-slate-600 mt-1">Running Hours: {tr.total_running_hours} hrs • Fuel: {tr.fuel_type}</p>
                  <p className="text-xs text-slate-500 mt-1">Next Service: {tr.next_service_due_date || 'N/A'}</p>
                </div>
              ))}
            </div>
            <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
              <h3 className="text-sm font-extrabold text-slate-900 mb-3 flex items-center gap-2">
                <Wrench className="w-4 h-4 text-sky-600" /> Cleaning Equipment Inventory ({equipment.length})
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {equipment.map((eq) => (
                  <div key={eq.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs flex justify-between">
                    <div>
                      <p className="font-extrabold text-slate-800">{eq.name}</p>
                      <p className="text-slate-500 capitalize">{eq.category.replace(/_/g, ' ')} • Qty {eq.quantity}</p>
                    </div>
                    <span className="font-bold text-emerald-700 uppercase">{eq.condition}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="space-y-4">
            <form onSubmit={submitFuel} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <Fuel className="w-4 h-4 text-amber-600" /> Log Tractor Diesel & Hours
              </h3>
              <select required value={fTractorId} onChange={(e) => setFTractorId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                {tractors.map((tr) => <option key={tr.id} value={tr.id}>{tr.registration_number}</option>)}
              </select>
              <input type="number" step="0.5" value={fHours} onChange={(e) => setFHours(e.target.value)} placeholder="Running Hours" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input type="number" step="0.5" value={fLiters} onChange={(e) => setFLiters(e.target.value)} placeholder="Diesel (Liters)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input type="number" value={fCost} onChange={(e) => setFCost(e.target.value)} placeholder="Fuel Cost (₹)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 text-white font-bold text-sm">
                Save Fuel Record
              </button>
            </form>

            <form onSubmit={addTractor} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-2.5">
              <h3 className="text-sm font-extrabold text-slate-900">+ Register New Tractor</h3>
              <input required value={trReg} onChange={(e) => setTrReg(e.target.value)} placeholder="Reg No (e.g. MH-12-TR-9988)" className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <input required value={trModel} onChange={(e) => setTrModel(e.target.value)} placeholder="Model (e.g. Swaraj 744 FE)" className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <button type="submit" className="w-full py-2 rounded-xl bg-slate-900 text-white font-bold text-xs">Add Tractor</button>
            </form>

            <form onSubmit={addEquipment} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-2.5">
              <h3 className="text-sm font-extrabold text-slate-900">+ Add Cleaning Equipment</h3>
              <input required value={eqName} onChange={(e) => setEqName(e.target.value)} placeholder="Equipment Name" className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              <div className="grid grid-cols-2 gap-2">
                <select value={eqCat} onChange={(e) => setEqCat(e.target.value)} className="px-2.5 py-2 rounded-xl border border-slate-300 text-xs">
                  <option value="water_pressure_pump">Pressure Pump</option>
                  <option value="sprayer">Sprayer</option>
                  <option value="solar_brush">Solar Brush</option>
                  <option value="wiper">Wiper</option>
                  <option value="hose">Hose</option>
                  <option value="soft_cleaning">Soft Kit</option>
                </select>
                <input type="number" min="1" value={eqQty} onChange={(e) => setEqQty(e.target.value)} placeholder="Qty" className="px-2.5 py-2 rounded-xl border border-slate-300 text-xs" />
              </div>
              <button type="submit" className="w-full py-2 rounded-xl bg-sky-600 text-white font-bold text-xs">Add Equipment</button>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
