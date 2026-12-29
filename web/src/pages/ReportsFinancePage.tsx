import React, { useEffect, useState } from 'react'
import { Download, FileSpreadsheet, FileText, IndianRupee, MessageCircle, Plus, Receipt, ShieldAlert } from 'lucide-react'
import { apiRequest, downloadProtectedFile } from '../lib/api'
import { formatDateIN } from '../lib/format'
import { useAuth } from '../context/AuthContext'

export function ReportsFinancePage() {
  const { canFinancial } = useAuth()
  const [subTab, setSubTab] = useState<'invoices' | 'expenses' | 'reports'>('invoices')
  const [invoices, setInvoices] = useState<any[]>([])
  const [approvedJobs, setApprovedJobs] = useState<any[]>([])
  const [expenses, setExpenses] = useState<any[]>([])
  const [acct, setAcct] = useState<any>(null)
  const [report, setReport] = useState<any>(null)
  const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly'>('monthly')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  // Expense form
  const [expCat, setExpCat] = useState('tractor_diesel')
  const [expDesc, setExpDesc] = useState('')
  const [expAmt, setExpAmt] = useState('')
  const [expVendor, setExpVendor] = useState('')
  const [payDraft, setPayDraft] = useState<Record<number, { amount: string; method: string; ref: string }>>({})

  const loadAll = async () => {
    try {
      if (canFinancial) {
        const [invs, jobs, exps, summary] = await Promise.all([
          apiRequest('/api/v1/finance/invoices'),
          apiRequest('/api/v1/jobs?status_filter=approved'),
          apiRequest('/api/v1/finance/expenses'),
          apiRequest('/api/v1/finance/accounting-summary'),
        ])
        setInvoices(invs)
        setApprovedJobs(jobs)
        setExpenses(exps)
        setAcct(summary)
      }
      const rep = await apiRequest(`/api/v1/reports/summary?period=${period}`).catch(() => null)
      setReport(rep)
    } catch (e: any) {
      setErr(e.message)
    }
  }

  useEffect(() => {
    loadAll()
  }, [period])

  const generateInvoiceForJob = async (job: any) => {
    setErr('')
    setMsg('')
    try {
      const today = new Date().toISOString().slice(0, 10)
      const due = new Date(Date.now() + 15 * 86400000).toISOString().slice(0, 10)
      await apiRequest('/api/v1/finance/invoices/generate', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: job.customer_id,
          solar_plant_id: job.solar_plant_id,
          job_ids: [job.id],
          invoice_date: today,
          due_date: due,
        }),
      })
      setMsg(`GST Invoice generated for ${job.job_code}.`)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const recordPayment = async (inv: any) => {
    setErr('')
    const draft = payDraft[inv.id]
    const amount = Number(draft?.amount || inv.balance_due)
    if (!amount || amount <= 0) {
      setErr('Enter a valid payment amount.')
      return
    }
    try {
      await apiRequest('/api/v1/finance/payments', {
        method: 'POST',
        body: JSON.stringify({
          invoice_id: inv.id,
          payment_date: new Date().toISOString().slice(0, 10),
          amount,
          payment_method: draft?.method || 'upi',
          reference_number: draft?.ref || `TXN-${Date.now().toString().slice(-6)}`,
        }),
      })
      setMsg(`Payment of ₹${amount} recorded for ${inv.invoice_number}.`)
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const addExpense = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    try {
      await apiRequest('/api/v1/finance/expenses', {
        method: 'POST',
        body: JSON.stringify({
          expense_date: new Date().toISOString().slice(0, 10),
          category: expCat,
          description: expDesc,
          amount: Number(expAmt),
          vendor_name: expVendor || null,
        }),
      })
      setExpDesc('')
      setExpAmt('')
      setExpVendor('')
      setMsg('Expense recorded.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  if (!canFinancial) {
    return (
      <div className="bg-white rounded-3xl p-8 border border-slate-200 text-center max-w-lg mx-auto">
        <ShieldAlert className="w-12 h-12 text-amber-500 mx-auto" />
        <h2 className="text-xl font-extrabold text-slate-900 mt-3">Restricted Financial Module</h2>
        <p className="text-sm text-slate-500 mt-1">
          Invoices, payments, expenses, and P&L reports are restricted to Owner, Administrator, and Accountant roles.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900">Billing, Accounting & Reports</h2>
          <p className="text-sm text-slate-500">GST invoicing from QC-approved jobs, expense ledger, and PDF/Excel analytics.</p>
        </div>
        <div className="flex bg-white p-1 rounded-xl border border-slate-200 shadow-sm">
          {[
            { id: 'invoices', label: `Invoices (${invoices.length})` },
            { id: 'expenses', label: `Expenses (${expenses.length})` },
            { id: 'reports', label: 'Analytics & Exports' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setSubTab(t.id as any)}
              className={`px-3.5 py-2 rounded-lg text-xs sm:text-sm font-bold ${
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

      {acct && (
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          <StatBox label="Recognized Revenue" value={`₹${acct.recognized_revenue.toLocaleString('en-IN')}`} color="text-sky-700" />
          <StatBox label="Cash Received" value={`₹${acct.cash_received.toLocaleString('en-IN')}`} color="text-emerald-700" />
          <StatBox label="Outstanding" value={`₹${acct.outstanding_receivables.toLocaleString('en-IN')}`} color="text-amber-700" />
          <StatBox label="Operating Expenses" value={`₹${acct.operating_expenses.toLocaleString('en-IN')}`} color="text-rose-700" />
          <StatBox label="Net Operating Profit" value={`₹${acct.net_operating_profit.toLocaleString('en-IN')}`} color="text-violet-700" />
        </div>
      )}

      {subTab === 'invoices' && (
        <div className="space-y-4">
          {approvedJobs.length > 0 && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4">
              <h3 className="text-sm font-extrabold text-emerald-900 mb-2">
                QC-Approved Jobs Ready for Invoicing ({approvedJobs.length})
              </h3>
              <div className="flex flex-wrap gap-2">
                {approvedJobs.map((j) => (
                  <button
                    key={j.id}
                    onClick={() => generateInvoiceForJob(j)}
                    className="px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold shadow-sm hover:bg-emerald-700"
                  >
                    + Generate Invoice for {j.job_code} ({j.plant_name})
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-3">
            {invoices.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200 space-y-2">
                <p className="text-slate-700 font-bold text-base">No invoices available yet.</p>
                <p className="text-xs text-slate-500">
                  Approve a completed cleaning job in Quality Control to generate your first GST tax invoice.
                </p>
              </div>
            ) : invoices.map((inv) => (
              <div key={inv.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <Receipt className="w-4 h-4 text-emerald-600" />
                    <span className="font-extrabold text-slate-900">{inv.invoice_number}</span>
                    <span className="px-2 py-0.5 rounded-full text-[11px] font-extrabold bg-slate-100 text-slate-700 uppercase">
                      {inv.status}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-slate-700 mt-1">{inv.customer_name}</p>
                  <p className="text-xs text-slate-500">
                    Date: {formatDateIN(inv.invoice_date)} • Due: {formatDateIN(inv.due_date)} • Subtotal: ₹{inv.subtotal} • GST ({inv.gst_percent}%): ₹{inv.tax_amount}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="text-right mr-1">
                    <p className="text-lg font-extrabold text-slate-900">₹{inv.total_amount.toLocaleString('en-IN')}</p>
                    <p className="text-xs font-bold text-amber-700">Due: ₹{inv.balance_due.toLocaleString('en-IN')}</p>
                  </div>
                  <button
                    onClick={() => downloadProtectedFile(`/api/v1/finance/invoices/${inv.id}/pdf`, `${inv.invoice_number}.pdf`)}
                    className="px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold flex items-center gap-1"
                  >
                    <Download className="w-3.5 h-3.5" /> PDF
                  </button>
                  <a
                    href={`https://wa.me/?text=${encodeURIComponent(
                      `SolarCare Pro (Owner: Basavaraj Biradar)\nTax Invoice: ${inv.invoice_number}\nCustomer: ${inv.customer_name}\nDate: ${formatDateIN(inv.invoice_date)}\nTotal Amount: ₹${inv.total_amount}\nBalance Due: ₹${inv.balance_due}\nThank you for your business!`,
                    )}`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-2 rounded-xl bg-green-600 hover:bg-green-700 text-white text-xs font-bold flex items-center gap-1"
                  >
                    <MessageCircle className="w-3.5 h-3.5" /> WhatsApp
                  </a>
                  {inv.balance_due > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <input
                        type="number"
                        step="0.01"
                        placeholder={String(inv.balance_due)}
                        value={payDraft[inv.id]?.amount ?? ''}
                        onChange={(e) =>
                          setPayDraft((prev) => ({
                            ...prev,
                            [inv.id]: {
                              amount: e.target.value,
                              method: prev[inv.id]?.method || 'upi',
                              ref: prev[inv.id]?.ref || '',
                            },
                          }))
                        }
                        className="w-24 px-2 py-1.5 rounded-lg border border-slate-300 text-xs"
                      />
                      <select
                        value={payDraft[inv.id]?.method || 'upi'}
                        onChange={(e) =>
                          setPayDraft((prev) => ({
                            ...prev,
                            [inv.id]: {
                              amount: prev[inv.id]?.amount || String(inv.balance_due),
                              method: e.target.value,
                              ref: prev[inv.id]?.ref || '',
                            },
                          }))
                        }
                        className="px-2 py-1.5 rounded-lg border border-slate-300 text-xs"
                      >
                        <option value="upi">UPI</option>
                        <option value="bank_transfer">Bank</option>
                        <option value="cash">Cash</option>
                        <option value="cheque">Cheque</option>
                      </select>
                      <button
                        onClick={() => recordPayment(inv)}
                        className="px-3 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700"
                      >
                        Record Pay
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'expenses' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-2.5">
            {expenses.map((e) => (
              <div key={e.id} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm flex justify-between items-center">
                <div>
                  <span className="text-[11px] font-extrabold uppercase text-amber-700 bg-amber-50 px-2 py-0.5 rounded-md">
                    {e.category.replace(/_/g, ' ')}
                  </span>
                  <p className="text-sm font-bold text-slate-900 mt-1">{e.description}</p>
                  <p className="text-xs text-slate-500">{e.expense_date} • {e.vendor_name || 'Direct'}</p>
                </div>
                <p className="text-base font-extrabold text-rose-700">- ₹{e.amount.toLocaleString('en-IN')}</p>
              </div>
            ))}
          </div>

          <form onSubmit={addExpense} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
            <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <Plus className="w-4 h-4 text-rose-600" /> Record Expense
            </h3>
            <select value={expCat} onChange={(e) => setExpCat(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
              <option value="worker_salaries">Worker Salaries</option>
              <option value="tractor_diesel">Tractor Diesel</option>
              <option value="tractor_maintenance">Tractor Maintenance</option>
              <option value="water_expenses">Water Expenses</option>
              <option value="transportation">Transportation</option>
              <option value="equipment_purchases">Equipment Purchases</option>
              <option value="equipment_repairs">Equipment Repairs</option>
              <option value="office_expenses">Office Expenses</option>
              <option value="other">Other</option>
            </select>
            <input required value={expDesc} onChange={(e) => setExpDesc(e.target.value)} placeholder="Description *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <input required type="number" step="0.01" value={expAmt} onChange={(e) => setExpAmt(e.target.value)} placeholder="Amount (₹) *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <input value={expVendor} onChange={(e) => setExpVendor(e.target.value)} placeholder="Vendor Name" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
            <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-rose-600 to-orange-600 text-white font-bold text-sm">
              Save Expense
            </button>
          </form>
        </div>
      )}

      {subTab === 'reports' && (
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex gap-2">
              {(['daily', 'weekly', 'monthly'] as const).map((p) => (
                <button
                  key={p}
                  onClick={() => setPeriod(p)}
                  className={`px-4 py-2 rounded-xl text-xs font-extrabold uppercase ${
                    period === p ? 'bg-sky-600 text-white' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => downloadProtectedFile(`/api/v1/reports/export/pdf?period=${period}`, `solarcare_${period}_report.pdf`)}
                className="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-bold flex items-center gap-1.5"
              >
                <FileText className="w-4 h-4" /> Export PDF
              </button>
              <button
                onClick={() => downloadProtectedFile(`/api/v1/reports/export/excel?period=${period}`, `solarcare_${period}_report.xlsx`)}
                className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold flex items-center gap-1.5"
              >
                <FileSpreadsheet className="w-4 h-4" /> Export Excel
              </button>
            </div>
          </div>

          {report && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <StatBox label="Panels Cleaned" value={String(report.operations.total_panels_cleaned)} color="text-emerald-700" />
              <StatBox label="Jobs Done" value={String(report.operations.jobs_completed)} color="text-sky-700" />
              <StatBox label="Work Hours" value={String(report.operations.total_working_hours)} color="text-slate-800" />
              <StatBox label="Panels / Hr" value={String(report.operations.avg_panels_per_hour)} color="text-violet-700" />
              <StatBox label="Diesel (L)" value={String(report.operations.diesel_liters_used)} color="text-amber-700" />
              <StatBox label="Net Profit" value={`₹${(report.financials?.net_profit || 0).toLocaleString('en-IN')}`} color="text-emerald-700" />
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function StatBox({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-sm">
      <p className="text-[11px] font-bold text-slate-500 uppercase">{label}</p>
      <p className={`text-lg font-extrabold mt-1 ${color}`}>{value}</p>
    </div>
  )
}
