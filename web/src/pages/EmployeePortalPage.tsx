import React, { useEffect, useState } from 'react'
import { Download, ShieldCheck, UserCircle } from 'lucide-react'
import { apiRequest, downloadProtectedFile } from '../lib/api'
import { formatDateIN, formatINR } from '../lib/format'

export function EmployeePortalPage({ view }: { view: 'home' | 'attendance' | 'mywork' | 'salary' }) {
  const [data, setData] = useState<any>(null)
  const [payslips, setPayslips] = useState<any[]>([])

  useEffect(() => {
    apiRequest('/api/v1/workforce/me/dashboard').then(setData).catch(() => {})
    apiRequest('/api/v1/payroll/my-payslips').then(setPayslips).catch(() => {})
  }, [])

  if (!data) {
    return <div className="p-8 text-center text-slate-500 font-semibold">Loading your personal dashboard...</div>
  }

  if (!data.linked_employee) {
    return (
      <div className="bg-white rounded-2xl p-8 border border-slate-200 text-center max-w-md mx-auto">
        <UserCircle className="w-12 h-12 text-emerald-600 mx-auto" />
        <h2 className="text-lg font-extrabold text-slate-900 mt-3">Profile Not Linked Yet</h2>
        <p className="text-sm text-slate-500 mt-1">Ask the SolarCare Pro administrator to link your user login to your employee record.</p>
      </div>
    )
  }

  const prof = data.profile
  const emp = prof.employee
  const attSum = prof.attendance_summary

  if (view === 'attendance') {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-extrabold text-slate-900">My Shift Attendance (Read-Only)</h2>
          <span className="text-xs font-bold bg-slate-100 text-slate-600 px-2.5 py-1 rounded-full flex items-center gap-1">
            <ShieldCheck className="w-3.5 h-3.5" /> Admin Verified
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Card label="Attended Shifts" value={attSum.total_attended_shifts} />
          <Card label="Morning / Evening" value={`${attSum.morning_present} / ${attSum.evening_present}`} />
          <Card label="Absent / Leave" value={`${attSum.total_absent_shifts} / ${attSum.total_leave_shifts}`} />
          <Card label="Working Hours" value={`${attSum.total_working_hours} h`} />
        </div>
        <div className="bg-white rounded-2xl p-4 border border-slate-200 overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="bg-slate-100">
                <th className="p-2.5 font-bold">Date</th>
                <th className="p-2.5 font-bold">Morning</th>
                <th className="p-2.5 font-bold">Evening</th>
                <th className="p-2.5 font-bold text-right">Total</th>
              </tr>
            </thead>
            <tbody>
              {prof.attendance_table.map((row: any) => (
                <tr key={row.date} className="border-t border-slate-100">
                  <td className="p-2.5 font-bold">{formatDateIN(row.date)}</td>
                  <td className="p-2.5">{row.morning}</td>
                  <td className="p-2.5">{row.evening}</td>
                  <td className="p-2.5 text-right font-extrabold text-emerald-700">{row.total_shifts}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    )
  }

  if (view === 'mywork') {
    return (
      <div className="space-y-3">
        <h2 className="text-xl font-extrabold text-slate-900">My Cleaning Work History</h2>
        {prof.work_history.length === 0 ? (
          <div className="bg-white rounded-2xl p-6 border border-slate-200 text-sm text-slate-500">No work history recorded yet.</div>
        ) : prof.work_history.map((w: any) => (
          <div key={w.id} className="bg-white rounded-2xl p-4 border border-slate-200 flex justify-between items-center">
            <div>
              <p className="font-extrabold text-slate-900">{w.plant_name} {w.table_number && `• ${w.table_number}`}</p>
              <p className="text-xs text-slate-500">{formatDateIN(w.date)} • {w.shift_name}</p>
            </div>
            <p className="font-extrabold text-emerald-700">{w.accepted_panels} panels</p>
          </div>
        ))}
      </div>
    )
  }

  if (view === 'salary') {
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-extrabold text-slate-900">My Salary & Payslips (Read-Only)</h2>
        <div className="grid grid-cols-2 gap-3">
          <Card label="Salary Type" value={emp.salary_type.replace('_', ' ')} />
          <Card label="Outstanding Advance" value={formatINR(emp.outstanding_advance)} />
        </div>
        {payslips.length === 0 ? (
          <div className="bg-white rounded-2xl p-6 border border-slate-200 text-sm text-slate-500">No approved payslips yet.</div>
        ) : payslips.map((ps) => (
          <div key={ps.payroll_record_id} className="bg-white rounded-2xl p-4 border border-slate-200 flex flex-wrap justify-between items-center gap-3">
            <div>
              <p className="font-extrabold text-slate-900">{ps.period_label}</p>
              <p className="text-xs text-slate-500">Shifts: {ps.attended_shifts} • Gross: {formatINR(ps.gross_salary)} • Advance: -{formatINR(ps.advance_deduction)}</p>
            </div>
            <div className="flex items-center gap-3">
              <div className="text-right">
                <p className="font-extrabold text-emerald-700">{formatINR(ps.net_payable)}</p>
                <p className="text-[11px] font-bold text-slate-500 uppercase">{ps.payment_status}</p>
              </div>
              <button
                onClick={() => downloadProtectedFile(`/api/v1/payroll/payslips/${ps.payroll_record_id}/pdf`, `${ps.payslip_number}.pdf`)}
                className="px-3 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold flex items-center gap-1"
              >
                <Download className="w-3.5 h-3.5" /> PDF
              </button>
            </div>
          </div>
        ))}
        {prof.advances?.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-base font-extrabold text-slate-900">My Advances (Read-Only)</h3>
            {prof.advances.map((a: any) => (
              <div key={a.id} className="bg-white rounded-2xl p-3.5 border border-slate-200 flex justify-between items-center text-xs">
                <div>
                  <p className="font-bold text-slate-900">{a.reason}</p>
                  <p className="text-slate-500">{formatDateIN(a.advance_date)} • {a.payment_method.toUpperCase()} • {a.repayment_status}</p>
                </div>
                <div className="text-right">
                  <p className="font-extrabold text-amber-700">{formatINR(a.amount)}</p>
                  <p className="text-slate-500">Balance: {formatINR(a.remaining_amount)}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="bg-gradient-to-r from-emerald-600 to-sky-600 text-white rounded-3xl p-6 shadow-md">
        <p className="text-xs font-bold uppercase opacity-85">{emp.employee_code} • {emp.employment_status}</p>
        <h2 className="text-2xl font-extrabold mt-1">WELCOME, {emp.full_name.toUpperCase()}!</h2>
        <p className="text-sm opacity-90 capitalize mt-1">Your SolarCare Pro Employee Dashboard • {emp.responsibility_role.replace(/_/g, ' ')}</p>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        <Card label="Attended Shifts" value={attSum.total_attended_shifts} />
        <Card label="Working Hours" value={`${attSum.total_working_hours} h`} />
        <Card label="Advance Balance" value={formatINR(emp.outstanding_advance)} />
      </div>
    </div>
  )
}

function Card({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm">
      <p className="text-[11px] font-bold text-slate-500 uppercase">{label}</p>
      <p className="text-lg font-extrabold text-slate-900 mt-1">{value}</p>
    </div>
  )
}
