import React, { useEffect, useState } from 'react'
import {
  CalendarCheck,
  Clock,
  Download,
  IndianRupee,
  Lock,
  MessageCircle,
  Plus,
  RotateCcw,
  UserCheck,
  UserMinus,
  Users,
  Wallet,
} from 'lucide-react'
import { apiRequest, downloadProtectedFile } from '../lib/api'
import { formatDateIN, formatINR } from '../lib/format'
import { useAuth } from '../context/AuthContext'

export function TeamWorkforcePage() {
  const { canEditAttendance, canManage, canFinancial } = useAuth()
  const [subTab, setSubTab] = useState<'employees' | 'attendance' | 'shifts' | 'advances' | 'payroll'>('employees')
  const [employees, setEmployees] = useState<any[]>([])
  const [showInactive, setShowInactive] = useState(false)
  const [shifts, setShifts] = useState<any[]>([])
  const [advances, setAdvances] = useState<any[]>([])
  const [periods, setPeriods] = useState<any[]>([])
  const [activePeriod, setActivePeriod] = useState<any>(null)
  const [selectedProfile, setSelectedProfile] = useState<any>(null)
  const [profileTab, setProfileTab] = useState<'personal' | 'attendance' | 'salary' | 'advances' | 'work'>('personal')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  // Employee form
  const [eName, setEName] = useState('')
  const [ePhone, setEPhone] = useState('')
  const [eRole, setERole] = useState('water_pressure_operator')
  const [eSalaryType, setESalaryType] = useState('fixed_monthly')
  const [eRate, setERate] = useState('15000')
  const [eAllowance, setEAllowance] = useState('0')
  const [eLoginPass, setELoginPass] = useState('')

  // Shift form
  const [shName, setShName] = useState('')
  const [shStart, setShStart] = useState('05:00')
  const [shEnd, setShEnd] = useState('10:00')

  // Attendance state
  const [attDate, setAttDate] = useState(new Date().toISOString().slice(0, 10))
  const [attShiftId, setAttShiftId] = useState<string>('')
  const [attRecords, setAttRecords] = useState<any[]>([])

  // Advance form
  const [advEmpId, setAdvEmpId] = useState('')
  const [advAmount, setAdvAmount] = useState('')
  const [advReason, setAdvReason] = useState('Salary advance')
  const [advMethod, setAdvMethod] = useState('cash')

  // Payroll selector
  const now = new Date()
  const [payYear, setPayYear] = useState(now.getFullYear())
  const [payMonth, setPayMonth] = useState(now.getMonth() + 1)

  const loadAll = async () => {
    try {
      const [emps, shs] = await Promise.all([
        apiRequest(`/api/v1/workforce/employees?include_inactive=${showInactive}`),
        apiRequest('/api/v1/workforce/shifts'),
      ])
      setEmployees(emps)
      setShifts(shs)
      if (!attShiftId && shs.length > 0) setAttShiftId(String(shs[0].id))
      if (!advEmpId && emps.length > 0) setAdvEmpId(String(emps[0].id))

      if (canFinancial || canManage) {
        const [advs, pers] = await Promise.all([
          apiRequest('/api/v1/workforce/advances').catch(() => []),
          apiRequest('/api/v1/payroll/periods').catch(() => []),
        ])
        setAdvances(advs)
        setPeriods(pers)
      }
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const loadAttendance = async (d: string, sid: string) => {
    if (!sid) return
    try {
      const rows = await apiRequest(`/api/v1/workforce/attendance?attendance_date=${d}&shift_id=${sid}`)
      setAttRecords(rows)
    } catch {
      setAttRecords([])
    }
  }

  useEffect(() => {
    loadAll()
  }, [showInactive])

  useEffect(() => {
    if (subTab === 'attendance' && attShiftId) loadAttendance(attDate, attShiftId)
  }, [subTab, attDate, attShiftId])

  const openProfile = async (empId: number) => {
    setErr('')
    try {
      const prof = await apiRequest(`/api/v1/workforce/employees/${empId}/profile`)
      setSelectedProfile(prof)
      setProfileTab('personal')
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const createEmployee = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/workforce/employees', {
        method: 'POST',
        body: JSON.stringify({
          full_name: eName,
          mobile_number: ePhone,
          joining_date: new Date().toISOString().slice(0, 10),
          responsibility_role: eRole,
          salary_type: eSalaryType,
          salary_rate: Number(eRate),
          monthly_salary: eSalaryType === 'fixed_monthly' ? Number(eRate) : 0,
          default_allowances: Number(eAllowance),
          login_password: eLoginPass.trim() ? eLoginPass.trim() : null,
          login_role: eRole === 'manager' ? 'manager' : eRole === 'supervisor' ? 'supervisor' : 'worker',
        }),
      })
      setEName('')
      setEPhone('')
      setELoginPass('')
      setMsg('Employee registered & mobile-number login enabled.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const resignEmployee = async (emp: any) => {
    const reason = window.prompt(`Enter resignation reason for ${emp.full_name}:`)
    if (!reason || reason.trim().length < 2) return
    setErr('')
    try {
      await apiRequest(`/api/v1/workforce/employees/${emp.id}/resign`, {
        method: 'POST',
        body: JSON.stringify({ resignation_date: new Date().toISOString().slice(0, 10), reason }),
      })
      setMsg(`${emp.full_name} marked resigned. Login disabled; history preserved.`)
      setSelectedProfile(null)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const reactivateEmployee = async (emp: any) => {
    await apiRequest(`/api/v1/workforce/employees/${emp.id}/reactivate`, { method: 'POST' })
    setMsg(`${emp.full_name} reactivated.`)
    setSelectedProfile(null)
    loadAll()
  }

  const markShiftAttendance = async (emp: any, st: 'present' | 'absent' | 'leave') => {
    if (!attShiftId) return
    setErr('')
    setMsg('')
    const existing = attRecords.find((r) => r.employee_id === emp.id)
    let correction_reason: string | undefined
    if (existing) {
      const r = window.prompt(`Attendance already marked (${existing.status}). Enter correction reason:`)
      if (!r || r.trim().length < 3) return
      correction_reason = r.trim()
    }
    const shiftObj = shifts.find((s) => String(s.id) === attShiftId)
    try {
      await apiRequest('/api/v1/workforce/attendance', {
        method: 'POST',
        body: JSON.stringify({
          employee_id: emp.id,
          attendance_date: attDate,
          shift_id: Number(attShiftId),
          status: st,
          check_in_time: st === 'present' ? shiftObj?.start_time : null,
          check_out_time: st === 'present' ? shiftObj?.end_time : null,
          correction_reason,
        }),
      })
      setMsg(`${emp.full_name} marked ${st.toUpperCase()} for ${shiftObj?.name}.`)
      loadAttendance(attDate, attShiftId)
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const createShift = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/workforce/shifts', {
        method: 'POST',
        body: JSON.stringify({ name: shName, start_time: shStart, end_time: shEnd }),
      })
      setShName('')
      setMsg('Shift created successfully.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addAdvance = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/workforce/advances', {
        method: 'POST',
        body: JSON.stringify({
          employee_id: Number(advEmpId),
          advance_date: new Date().toISOString().slice(0, 10),
          amount: Number(advAmount),
          reason: advReason,
          payment_method: advMethod,
        }),
      })
      setAdvAmount('')
      setMsg('Money advance recorded.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const previewPayroll = async () => {
    setErr('')
    setMsg('')
    try {
      const p = await apiRequest('/api/v1/payroll/periods/preview', {
        method: 'POST',
        body: JSON.stringify({ year: Number(payYear), month: Number(payMonth) }),
      })
      setActivePeriod(p)
      setMsg(`Payroll preview generated for ${p.period_label}.`)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const approvePayroll = async (periodId: number) => {
    if (!window.confirm('Approve & lock this payroll period? Advances will be deducted and payslips generated.')) return
    setErr('')
    try {
      const p = await apiRequest(`/api/v1/payroll/periods/${periodId}/approve`, { method: 'POST' })
      setActivePeriod(p)
      setMsg('Payroll approved, locked, and payslips generated.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const paySalary = async (rec: any) => {
    const amtStr = window.prompt(`Enter salary payment for ${rec.employee_name} (Balance due: ₹${rec.balance_due}):`, String(rec.balance_due))
    if (!amtStr) return
    setErr('')
    try {
      await apiRequest('/api/v1/payroll/payments', {
        method: 'POST',
        body: JSON.stringify({
          payroll_record_id: rec.id,
          payment_date: new Date().toISOString().slice(0, 10),
          amount: Number(amtStr),
          payment_method: 'upi',
        }),
      })
      setMsg(`Recorded salary payment of ₹${amtStr}.`)
      if (activePeriod) {
        const updated = await apiRequest(`/api/v1/payroll/periods/${activePeriod.id}`)
        setActivePeriod(updated)
      }
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const activeEmps = employees.filter((e) => e.is_active)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900">Workforce, Shifts, Attendance & Payroll</h2>
          <p className="text-sm text-slate-500">Admin-controlled Morning/Evening shifts, employee profiles, advances & monthly salary.</p>
        </div>
        <div className="flex flex-wrap bg-white p-1 rounded-xl border border-slate-200 shadow-sm gap-1">
          {[
            { id: 'employees', label: 'Employees' },
            { id: 'attendance', label: 'Attendance' },
            { id: 'shifts', label: 'Shifts' },
            ...(canFinancial || canManage ? [{ id: 'advances', label: 'Advances' }, { id: 'payroll', label: 'Payroll' }] : []),
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => {
                setSubTab(t.id as any)
                setSelectedProfile(null)
              }}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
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

      {/* EMPLOYEE 5-TAB PROFILE */}
      {selectedProfile && (
        <div className="bg-white rounded-3xl p-6 border border-slate-200 shadow-md space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-emerald-600 to-sky-600 text-white flex items-center justify-center text-xl font-extrabold">
                {selectedProfile.employee.full_name.slice(0, 1)}
              </div>
              <div>
                <h3 className="text-xl font-extrabold text-slate-900">{selectedProfile.employee.full_name}</h3>
                <p className="text-xs font-bold text-slate-500">
                  {selectedProfile.employee.employee_code} • {selectedProfile.employee.responsibility_role.replace(/_/g, ' ')} •{' '}
                  <span className={selectedProfile.employee.is_active ? 'text-emerald-600' : 'text-rose-600'}>
                    {selectedProfile.employee.employment_status.toUpperCase()}
                  </span>
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              {canManage && selectedProfile.employee.is_active && (
                <button onClick={() => resignEmployee(selectedProfile.employee)} className="px-3 py-2 rounded-xl bg-rose-50 text-rose-700 border border-rose-200 text-xs font-bold flex items-center gap-1">
                  <UserMinus className="w-3.5 h-3.5" /> Resign Employee
                </button>
              )}
              {canManage && !selectedProfile.employee.is_active && (
                <button onClick={() => reactivateEmployee(selectedProfile.employee)} className="px-3 py-2 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-bold flex items-center gap-1">
                  <RotateCcw className="w-3.5 h-3.5" /> Reactivate
                </button>
              )}
              <button onClick={() => setSelectedProfile(null)} className="px-3 py-2 rounded-xl bg-slate-100 text-slate-700 text-xs font-bold">
                Close Profile
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
            {[
              { id: 'personal', label: 'Personal Info' },
              { id: 'attendance', label: 'Shift Attendance' },
              { id: 'salary', label: 'Salary History' },
              { id: 'advances', label: 'Advances' },
              { id: 'work', label: 'Work History' },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setProfileTab(t.id as any)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold ${profileTab === t.id ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600'}`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {profileTab === 'personal' && (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm">
              <InfoField label="Mobile" value={selectedProfile.employee.mobile_number} />
              <InfoField label="Joining Date" value={formatDateIN(selectedProfile.employee.joining_date)} />
              <InfoField label="Salary Type" value={selectedProfile.employee.salary_type.replace('_', ' ')} />
              <InfoField label="Salary / Rate" value={formatINR(selectedProfile.employee.salary_rate)} />
              <InfoField label="Outstanding Advance" value={formatINR(selectedProfile.employee.outstanding_advance)} />
              <InfoField label="Address" value={selectedProfile.employee.address || '—'} />
            </div>
          )}

          {profileTab === 'attendance' && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <MiniStat label="Attended Shifts" value={selectedProfile.attendance_summary.total_attended_shifts} color="text-emerald-700" />
                <MiniStat label="Morning / Evening" value={`${selectedProfile.attendance_summary.morning_present} / ${selectedProfile.attendance_summary.evening_present}`} color="text-sky-700" />
                <MiniStat label="Absent / Leave" value={`${selectedProfile.attendance_summary.total_absent_shifts} / ${selectedProfile.attendance_summary.total_leave_shifts}`} color="text-rose-700" />
                <MiniStat label="Working Hours" value={`${selectedProfile.attendance_summary.total_working_hours} h`} color="text-violet-700" />
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-100 text-slate-700">
                      <th className="p-2.5 font-bold">Date</th>
                      <th className="p-2.5 font-bold">Morning Shift</th>
                      <th className="p-2.5 font-bold">Evening Shift</th>
                      <th className="p-2.5 font-bold text-right">Total Shifts</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedProfile.attendance_table.map((row: any) => (
                      <tr key={row.date} className="border-t border-slate-100">
                        <td className="p-2.5 font-semibold">{formatDateIN(row.date)}</td>
                        <td className="p-2.5 font-bold">{row.morning}</td>
                        <td className="p-2.5 font-bold">{row.evening}</td>
                        <td className="p-2.5 text-right font-extrabold text-emerald-700">{row.total_shifts}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {profileTab === 'salary' && (
            <div className="space-y-2">
              {selectedProfile.salary_history.length === 0 ? (
                <p className="text-sm text-slate-500">No payroll records generated yet.</p>
              ) : selectedProfile.salary_history.map((s: any) => (
                <div key={s.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex flex-wrap justify-between items-center gap-2 text-xs">
                  <div>
                    <p className="font-extrabold text-slate-900">{s.period_label}</p>
                    <p className="text-slate-500">Shifts: {s.attended_shifts} • Gross: {formatINR(s.gross_salary)} • Advance: -{formatINR(s.advance_deduction)}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-extrabold text-emerald-700">Net: {formatINR(s.net_payable)}</p>
                    <p className="font-bold text-slate-500 uppercase">{s.payment_status}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {profileTab === 'advances' && (
            <div className="space-y-2">
              {selectedProfile.advances.length === 0 ? (
                <p className="text-sm text-slate-500">No money advances recorded.</p>
              ) : selectedProfile.advances.map((a: any) => (
                <div key={a.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex justify-between items-center text-xs">
                  <div>
                    <p className="font-extrabold text-slate-900">{a.reason}</p>
                    <p className="text-slate-500">{formatDateIN(a.advance_date)} • {a.payment_method.toUpperCase()} • Status: {a.repayment_status}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-extrabold text-amber-700">{formatINR(a.amount)}</p>
                    <p className="text-slate-500">Rem: {formatINR(a.remaining_amount)}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {profileTab === 'work' && (
            <div className="space-y-2">
              {selectedProfile.work_history.length === 0 ? (
                <p className="text-sm text-slate-500">No table cleaning work linked yet.</p>
              ) : selectedProfile.work_history.map((w: any) => (
                <div key={w.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex justify-between text-xs">
                  <div>
                    <p className="font-bold text-slate-900">{w.plant_name} {w.table_number && `• ${w.table_number}`}</p>
                    <p className="text-slate-500">{formatDateIN(w.date)} • {w.shift_name}</p>
                  </div>
                  <p className="font-extrabold text-emerald-700">{w.accepted_panels} accepted</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB: EMPLOYEES */}
      {subTab === 'employees' && !selectedProfile && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3">
            <div className="flex justify-between items-center">
              <p className="text-xs font-bold text-slate-500">{employees.length} employee(s) shown</p>
              <label className="text-xs font-bold text-slate-600 flex items-center gap-1.5">
                <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} className="accent-emerald-600" />
                Show Resigned / Inactive History
              </label>
            </div>
            {employees.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200">
                <p className="font-bold text-slate-700">No employees registered yet. Register your 4 cleaning workers to begin.</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {employees.map((e) => (
                  <button
                    key={e.id}
                    onClick={() => openProfile(e.id)}
                    className="text-left bg-white rounded-2xl p-5 border border-slate-200 shadow-sm hover:border-emerald-400 transition"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-extrabold bg-sky-50 text-sky-700 px-2 py-0.5 rounded-md">{e.employee_code}</span>
                      <span className={`text-[10px] font-extrabold px-2 py-0.5 rounded-full uppercase ${e.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'}`}>
                        {e.employment_status}
                      </span>
                    </div>
                    <h3 className="text-base font-extrabold text-slate-900 mt-2">{e.full_name}</h3>
                    <p className="text-xs font-bold text-emerald-700 capitalize">{e.responsibility_role.replace(/_/g, ' ')}</p>
                    <p className="text-xs text-slate-500 mt-1">{e.salary_type.replace('_', ' ')} • {formatINR(e.salary_rate)}</p>
                    {e.outstanding_advance > 0 && (
                      <p className="text-xs font-bold text-amber-700 mt-1">Advance Due: {formatINR(e.outstanding_advance)}</p>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          {canManage && (
            <form onSubmit={createEmployee} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <Plus className="w-4 h-4 text-emerald-600" /> Register Employee
              </h3>
              <input required value={eName} onChange={(e) => setEName(e.target.value)} placeholder="Full Name *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input required value={ePhone} onChange={(e) => setEPhone(e.target.value)} placeholder="Mobile Number *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <select value={eRole} onChange={(e) => setERole(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="water_pressure_operator">Worker 1: Water-Pressure Spraying</option>
                <option value="brush_operator">Worker 2: Solar Panel Brushing</option>
                <option value="wiper_operator">Worker 3: Wiper Cleaning</option>
                <option value="final_inspection_operator">Worker 4: Final Cleaning & Inspection</option>
                <option value="supervisor">Supervisor</option>
                <option value="manager">Manager</option>
              </select>
              <select value={eSalaryType} onChange={(e) => setESalaryType(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="fixed_monthly">Fixed Monthly Salary</option>
                <option value="per_shift">Per-Shift Payment</option>
                <option value="per_day">Per-Day Payment</option>
                <option value="hourly">Hourly Payment</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input required type="number" step="0.01" value={eRate} onChange={(e) => setERate(e.target.value)} placeholder="Rate / Salary ₹" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input type="number" step="0.01" value={eAllowance} onChange={(e) => setEAllowance(e.target.value)} placeholder="Allowance ₹" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <input
                type="password"
                minLength={8}
                value={eLoginPass}
                onChange={(e) => setELoginPass(e.target.value)}
                placeholder="Login Password (min 8 chars, optional)"
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white font-bold text-sm">
                Save Employee
              </button>
            </form>
          )}
        </div>
      )}

      {/* TAB: ADMIN SHIFT ATTENDANCE */}
      {subTab === 'attendance' && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <input type="date" value={attDate} onChange={(e) => setAttDate(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm font-bold" />
              <div className="flex gap-1.5">
                {shifts.map((s) => (
                  <button
                    key={s.id}
                    onClick={() => setAttShiftId(String(s.id))}
                    className={`px-3.5 py-2 rounded-xl text-xs font-extrabold ${
                      String(s.id) === attShiftId ? 'bg-sky-600 text-white' : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {s.name} ({s.start_time}–{s.end_time})
                  </button>
                ))}
              </div>
            </div>
            <span className="text-xs font-bold text-slate-500">
              {canEditAttendance ? 'Admin Attendance Control Enabled' : 'Read-Only View (Admin Only)'}
            </span>
          </div>

          <div className="space-y-2.5">
            {activeEmps.map((emp) => {
              const rec = attRecords.find((r) => r.employee_id === emp.id)
              return (
                <div key={emp.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-extrabold text-slate-900">{emp.full_name} <span className="text-xs text-slate-400">({emp.employee_code})</span></p>
                    <p className="text-xs text-slate-500 capitalize">
                      {emp.responsibility_role.replace(/_/g, ' ')} {rec ? `• Marked: ${rec.status.toUpperCase()} (${rec.working_hours}h)` : '• Not marked yet'}
                    </p>
                  </div>
                  {canEditAttendance && (
                    <div className="flex gap-2">
                      {(['present', 'absent', 'leave'] as const).map((st) => (
                        <button
                          key={st}
                          onClick={() => markShiftAttendance(emp, st)}
                          className={`px-4 py-2 rounded-xl text-xs font-extrabold uppercase transition ${
                            rec?.status === st
                              ? st === 'present'
                                ? 'bg-emerald-600 text-white'
                                : st === 'absent'
                                  ? 'bg-rose-600 text-white'
                                  : 'bg-amber-500 text-white'
                              : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                          }`}
                        >
                          {st}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* TAB: SHIFTS */}
      {subTab === 'shifts' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-4">
            {shifts.map((s) => (
              <div key={s.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-extrabold text-sky-700 bg-sky-50 px-2 py-0.5 rounded-md">{s.shift_code}</span>
                  <Clock className="w-5 h-5 text-emerald-600" />
                </div>
                <h3 className="text-lg font-extrabold text-slate-900 mt-2">{s.name}</h3>
                <p className="text-sm font-bold text-emerald-700 mt-1">{s.start_time} → {s.end_time} ({s.duration_hours} hrs)</p>
                <p className="text-xs text-slate-500 mt-1">{s.is_active ? 'Active' : 'Disabled'}</p>
              </div>
            ))}
          </div>
          {canManage && (
            <form onSubmit={createShift} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900">+ Add Custom Shift</h3>
              <input required value={shName} onChange={(e) => setShName(e.target.value)} placeholder="Shift Name (e.g. Noon Shift)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <div className="grid grid-cols-2 gap-2">
                <input type="time" value={shStart} onChange={(e) => setShStart(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input type="time" value={shEnd} onChange={(e) => setShEnd(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <button type="submit" className="w-full py-2.5 rounded-xl bg-sky-600 text-white font-bold text-sm">Save Shift</button>
            </form>
          )}
        </div>
      )}

      {/* TAB: ADVANCES */}
      {subTab === 'advances' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-2.5">
            {advances.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200 text-slate-500 text-sm">
                No money advances recorded yet.
              </div>
            ) : advances.map((a) => (
              <div key={a.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex justify-between items-center">
                <div>
                  <p className="font-extrabold text-slate-900">{a.employee_name} — {a.reason}</p>
                  <p className="text-xs text-slate-500">{formatDateIN(a.advance_date)} • {a.payment_method.toUpperCase()} • {a.repayment_status}</p>
                </div>
                <div className="text-right">
                  <p className="text-base font-extrabold text-amber-700">{formatINR(a.amount)}</p>
                  <p className="text-xs text-slate-500">Remaining: {formatINR(a.remaining_amount)}</p>
                </div>
              </div>
            ))}
          </div>
          {canFinancial && (
            <form onSubmit={addAdvance} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <Wallet className="w-4 h-4 text-amber-600" /> Record Money Advance
              </h3>
              <select required value={advEmpId} onChange={(e) => setAdvEmpId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                {activeEmps.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
              </select>
              <input required type="number" step="0.01" value={advAmount} onChange={(e) => setAdvAmount(e.target.value)} placeholder="Amount ₹ *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input required value={advReason} onChange={(e) => setAdvReason(e.target.value)} placeholder="Reason *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <select value={advMethod} onChange={(e) => setAdvMethod(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="cash">Cash</option>
                <option value="upi">UPI</option>
                <option value="bank_transfer">Bank Transfer</option>
              </select>
              <button type="submit" className="w-full py-2.5 rounded-xl bg-amber-500 text-white font-bold text-sm">Save Advance</button>
            </form>
          )}
        </div>
      )}

      {/* TAB: MONTHLY PAYROLL */}
      {subTab === 'payroll' && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <select value={payMonth} onChange={(e) => setPayMonth(Number(e.target.value))} className="px-3 py-2 rounded-xl border border-slate-300 text-sm font-bold">
                {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                  <option key={m} value={m}>{new Date(2027, m - 1, 1).toLocaleString('en-IN', { month: 'long' })}</option>
                ))}
              </select>
              <input type="number" value={payYear} onChange={(e) => setPayYear(Number(e.target.value))} className="w-24 px-3 py-2 rounded-xl border border-slate-300 text-sm font-bold" />
              <button onClick={previewPayroll} className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-extrabold">
                Generate Payroll Preview
              </button>
            </div>
            {activePeriod && activePeriod.status === 'draft' && (
              <button onClick={() => approvePayroll(activePeriod.id)} className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-extrabold flex items-center gap-1.5">
                <Lock className="w-3.5 h-3.5" /> Approve & Lock Payroll
              </button>
            )}
          </div>

          {activePeriod && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                <MiniStat label="Total Gross" value={formatINR(activePeriod.total_gross)} color="text-sky-700" />
                <MiniStat label="Advance Deducted" value={formatINR(activePeriod.total_advances_deducted)} color="text-amber-700" />
                <MiniStat label="Net Payable" value={formatINR(activePeriod.total_net_payable)} color="text-emerald-700" />
                <MiniStat label="Status" value={activePeriod.status.toUpperCase()} color="text-violet-700" />
              </div>

              {(activePeriod.records || []).map((r: any) => (
                <div key={r.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-extrabold text-slate-900">{r.employee_name} <span className="text-xs text-slate-400">({r.employee_code})</span></p>
                    <p className="text-xs text-slate-500">
                      Attended Shifts: {r.attended_shifts} (M:{r.morning_shifts} / E:{r.evening_shifts}) • Gross: {formatINR(r.gross_salary)} • Adv: -{formatINR(r.advance_deduction)}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="text-right mr-2">
                      <p className="text-base font-extrabold text-emerald-700">{formatINR(r.net_payable)}</p>
                      <p className="text-[11px] font-bold text-slate-500 uppercase">Due: {formatINR(r.balance_due)} ({r.payment_status})</p>
                    </div>
                    <button
                      onClick={() => downloadProtectedFile(`/api/v1/payroll/payslips/${r.id}/pdf`, `payslip_${r.employee_code}_${activePeriod.period_label.replace(' ', '_')}.pdf`)}
                      className="px-3 py-1.5 rounded-xl bg-slate-100 text-slate-800 text-xs font-bold flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" /> PDF
                    </button>
                    <a
                      href={`https://wa.me/?text=${encodeURIComponent(`SolarCare Pro Payslip (${activePeriod.period_label})\nEmployee: ${r.employee_name}\nAttended Shifts: ${r.attended_shifts}\nNet Payable: ₹${r.net_payable}\nBalance Due: ₹${r.balance_due}`)}`}
                      target="_blank"
                      rel="noreferrer"
                      className="px-3 py-1.5 rounded-xl bg-green-600 text-white text-xs font-bold flex items-center gap-1"
                    >
                      <MessageCircle className="w-3.5 h-3.5" /> WhatsApp
                    </a>
                    {r.balance_due > 0 && (
                      <button onClick={() => paySalary(r)} className="px-3 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-bold flex items-center gap-1">
                        <IndianRupee className="w-3.5 h-3.5" /> Pay
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {!activePeriod && periods.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-bold text-slate-500 uppercase">Saved Payroll Periods</p>
              {periods.map((p) => (
                <button
                  key={p.id}
                  onClick={async () => setActivePeriod(await apiRequest(`/api/v1/payroll/periods/${p.id}`))}
                  className="w-full text-left bg-white rounded-2xl p-4 border border-slate-200 flex justify-between items-center hover:border-emerald-400"
                >
                  <div>
                    <p className="font-extrabold text-slate-900">{p.period_label}</p>
                    <p className="text-xs text-slate-500 uppercase">{p.status}</p>
                  </div>
                  <p className="font-extrabold text-emerald-700">{formatINR(p.total_net_payable)}</p>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function InfoField({ label, value }: { label: string; value: string }) {
  return (
    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
      <p className="text-[11px] font-bold text-slate-500 uppercase">{label}</p>
      <p className="font-extrabold text-slate-900 mt-0.5">{value}</p>
    </div>
  )
}

function MiniStat({ label, value, color }: { label: string; value: string | number; color: string }) {
  return (
    <div className="bg-white rounded-2xl p-3.5 border border-slate-200 shadow-sm">
      <p className="text-[11px] font-bold text-slate-500 uppercase">{label}</p>
      <p className={`text-lg font-extrabold mt-0.5 ${color}`}>{value}</p>
    </div>
  )
}
