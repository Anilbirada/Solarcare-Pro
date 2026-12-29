import React, { useEffect, useState } from 'react'
import { Building2, FileSignature, MapPin, Plus, Search, Sun } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { useAuth } from '../context/AuthContext'

export function CustomersPlantsPage() {
  const { canManage } = useAuth()
  const [subTab, setSubTab] = useState<'customers' | 'plants' | 'contracts'>('customers')
  const [search, setSearch] = useState('')
  const [customers, setCustomers] = useState<any[]>([])
  const [plants, setPlants] = useState<any[]>([])
  const [contracts, setContracts] = useState<any[]>([])
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  // Customer form
  const [cName, setCName] = useState('')
  const [cContact, setCContact] = useState('')
  const [cPhone, setCPhone] = useState('')
  const [cEmail, setCEmail] = useState('')
  const [cGstin, setCGstin] = useState('')
  const [cTerms, setCTerms] = useState('Net 15 Days')

  // Plant form
  const [pCustomerId, setPCustomerId] = useState('')
  const [pName, setPName] = useState('')
  const [pLocation, setPLocation] = useState('')
  const [pCapacity, setPCapacity] = useState('450')
  const [pModules, setPModules] = useState('819')
  const [pWattage, setPWattage] = useState('550')
  const [pRate, setPRate] = useState('1.30')
  const [pBlocks, setPBlocks] = useState('Block A, Block B, Block C, Block D')

  // Contract form
  const [ctCustomerId, setCtCustomerId] = useState('')
  const [ctPlantId, setCtPlantId] = useState('')
  const [ctType, setCtType] = useState('monthly')
  const [ctStart, setCtStart] = useState(new Date().toISOString().slice(0, 10))
  const [ctExpiry, setCtExpiry] = useState(
    new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10),
  )
  const [ctRate, setCtRate] = useState('1.30')

  const loadAll = async () => {
    try {
      const [c, p, ct] = await Promise.all([
        apiRequest(`/api/v1/customers${search ? `?search=${encodeURIComponent(search)}` : ''}`),
        apiRequest('/api/v1/plants'),
        apiRequest('/api/v1/contracts').catch(() => []),
      ])
      setCustomers(c)
      setPlants(p)
      setContracts(ct)
      if (!pCustomerId && c.length > 0) setPCustomerId(String(c[0].id))
      if (!ctCustomerId && c.length > 0) setCtCustomerId(String(c[0].id))
      if (!ctPlantId && p.length > 0) setCtPlantId(String(p[0].id))
    } catch (e: any) {
      setErr(e.message)
    }
  }

  useEffect(() => {
    loadAll()
  }, [search])

  const createCustomer = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/customers', {
        method: 'POST',
        body: JSON.stringify({
          company_name: cName,
          contact_person: cContact,
          mobile_number: cPhone,
          email: cEmail || null,
          gstin: cGstin || null,
          payment_terms: cTerms,
        }),
      })
      setCName('')
      setCContact('')
      setCPhone('')
      setCEmail('')
      setCGstin('')
      setMsg('Customer registered successfully.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const createPlant = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      const blockNames = pBlocks
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
      const totalMod = Number(pModules)
      const perBlock = blockNames.length > 0 ? Math.floor(totalMod / blockNames.length) : totalMod
      const sections = blockNames.map((name, idx) => ({
        name,
        module_count:
          idx === blockNames.length - 1 ? totalMod - perBlock * (blockNames.length - 1) : perBlock,
        module_wattage: Number(pWattage),
      }))
      await apiRequest('/api/v1/plants', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: Number(pCustomerId),
          name: pName,
          location: pLocation,
          capacity_kw: Number(pCapacity),
          total_modules: totalMod,
          default_module_wattage: Number(pWattage),
          cleaning_rate_per_panel: Number(pRate),
          sections,
        }),
      })
      setPName('')
      setPLocation('')
      setMsg('Solar plant & sections registered successfully.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const createContract = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/contracts', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: Number(ctCustomerId),
          solar_plant_id: Number(ctPlantId),
          contract_type: ctType,
          start_date: ctStart,
          expiry_date: ctExpiry,
          cleaning_frequency: ctType,
          rate_per_panel: Number(ctRate),
          gst_percent: 18,
        }),
      })
      setMsg('Customer contract created.')
      loadAll()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-900">Customers, Solar Plants & Contracts</h2>
          <p className="text-sm text-slate-500">Manage commercial accounts, multi-block solar farms, and AMC contracts.</p>
        </div>
        <div className="flex bg-white p-1 rounded-xl border border-slate-200 shadow-sm">
          {[
            { id: 'customers', label: `Customers (${customers.length})` },
            { id: 'plants', label: `Solar Plants (${plants.length})` },
            { id: 'contracts', label: `Contracts (${contracts.length})` },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setSubTab(t.id as any)}
              className={`px-3.5 py-2 rounded-lg text-xs sm:text-sm font-bold transition ${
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

      {subTab === 'customers' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-4">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search customer by company, contact, code, or mobile..."
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-slate-200 text-sm font-medium focus:ring-2 focus:ring-emerald-500 outline-none"
              />
            </div>

            {customers.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200 space-y-2">
                <p className="text-slate-700 font-bold text-base">
                  No customers registered yet. Add your first customer to get started.
                </p>
                <p className="text-xs text-slate-500">
                  Use the Add Customer form to register your first commercial solar farm client.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {customers.map((c) => (
                  <div key={c.id} className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-sm">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-[11px] font-extrabold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md">
                          {c.customer_code}
                        </span>
                        <h3 className="text-base font-extrabold text-slate-900 mt-1.5">{c.company_name}</h3>
                      </div>
                      <Building2 className="w-5 h-5 text-emerald-600 shrink-0" />
                    </div>
                    <p className="text-sm text-slate-600 mt-2 font-medium">
                      {c.contact_person} • {c.mobile_number}
                    </p>
                    <p className="text-xs text-slate-500 mt-1">
                      GSTIN: {c.gstin || 'Unregistered'} • {c.payment_terms}
                    </p>
                    <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-bold">
                      <span className="text-sky-700">{c.plant_count} Solar Plant(s)</span>
                      <span className="text-slate-400">{c.email || 'No email'}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {canManage && (
            <form onSubmit={createCustomer} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <Plus className="w-4 h-4 text-emerald-600" /> Add Customer
              </h3>
              <input required value={cName} onChange={(e) => setCName(e.target.value)} placeholder="Company Name *" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input required value={cContact} onChange={(e) => setCContact(e.target.value)} placeholder="Contact Person *" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input required value={cPhone} onChange={(e) => setCPhone(e.target.value)} placeholder="Mobile Number *" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input type="email" value={cEmail} onChange={(e) => setCEmail(e.target.value)} placeholder="Email Address" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input value={cGstin} onChange={(e) => setCGstin(e.target.value)} placeholder="GSTIN (Optional)" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input value={cTerms} onChange={(e) => setCTerms(e.target.value)} placeholder="Payment Terms" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white font-bold text-sm">
                Save Customer
              </button>
            </form>
          )}
        </div>
      )}

      {subTab === 'plants' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-4">
            {plants.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center text-slate-500 border border-slate-200">
                No solar plants registered yet.
              </div>
            ) : (
              plants.map((p) => (
                <div key={p.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <span className="text-[11px] font-extrabold text-sky-700 bg-sky-50 px-2 py-0.5 rounded-md">
                        {p.plant_code} • {p.capacity_kw} kW
                      </span>
                      <h3 className="text-lg font-extrabold text-slate-900 mt-1">{p.name}</h3>
                      <p className="text-xs font-semibold text-slate-500 flex items-center gap-1 mt-0.5">
                        <MapPin className="w-3.5 h-3.5 text-emerald-600" /> {p.location} • {p.customer_name}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-extrabold text-emerald-700">{p.total_modules} modules</p>
                      <p className="text-xs font-bold text-slate-500">
                        {p.default_module_wattage}W • ₹{p.cleaning_rate_per_panel}/panel
                      </p>
                    </div>
                  </div>

                  {p.sections?.length > 0 && (
                    <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {p.sections.map((s: any) => (
                        <div key={s.id} className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs">
                          <p className="font-extrabold text-slate-800">{s.name}</p>
                          <p className="text-emerald-700 font-bold">{s.module_count} panels ({s.module_wattage}W)</p>
                          <p className="text-[10px] text-slate-500 mt-0.5">Last: {s.last_cleaned_date || 'Pending'}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          {canManage && (
            <form onSubmit={createPlant} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <Sun className="w-4 h-4 text-amber-500" /> Register Solar Plant
              </h3>
              <select required value={pCustomerId} onChange={(e) => setPCustomerId(e.target.value)} className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="">Select Customer *</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.company_name}</option>
                ))}
              </select>
              <input required value={pName} onChange={(e) => setPName(e.target.value)} placeholder="Plant Name (e.g. 450 kW Farm) *" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <input required value={pLocation} onChange={(e) => setPLocation(e.target.value)} placeholder="Location *" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <div className="grid grid-cols-2 gap-2">
                <input required type="number" step="0.1" value={pCapacity} onChange={(e) => setPCapacity(e.target.value)} placeholder="Capacity (kW)" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input required type="number" value={pModules} onChange={(e) => setPModules(e.target.value)} placeholder="Total Modules" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input required type="number" value={pWattage} onChange={(e) => setPWattage(e.target.value)} placeholder="Wattage (W)" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input required type="number" step="0.05" value={pRate} onChange={(e) => setPRate(e.target.value)} placeholder="Rate ₹/panel" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <input value={pBlocks} onChange={(e) => setPBlocks(e.target.value)} placeholder="Blocks (comma separated)" className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-sky-600 to-blue-600 text-white font-bold text-sm">
                Register Plant & Blocks
              </button>
            </form>
          )}
        </div>
      )}

      {subTab === 'contracts' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3">
            {contracts.map((ct) => (
              <div key={ct.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
                <div>
                  <span className="text-[11px] font-extrabold bg-violet-50 text-violet-700 px-2 py-0.5 rounded-md">
                    {ct.contract_code} • {ct.contract_type.replace('_', ' ').toUpperCase()}
                  </span>
                  <h3 className="text-base font-extrabold text-slate-900 mt-1">{ct.plant_name}</h3>
                  <p className="text-xs text-slate-500">
                    {ct.customer_name} • {ct.start_date} → {ct.expiry_date}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-lg font-extrabold text-emerald-700">₹{ct.rate_per_panel}/panel</p>
                  <p className={`text-xs font-bold ${ct.days_until_expiry <= 30 ? 'text-amber-600' : 'text-slate-500'}`}>
                    {ct.days_until_expiry} days remaining • GST {ct.gst_percent}%
                  </p>
                </div>
              </div>
            ))}
          </div>

          {canManage && (
            <form onSubmit={createContract} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3 h-fit">
              <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
                <FileSignature className="w-4 h-4 text-violet-600" /> New Cleaning Contract
              </h3>
              <select required value={ctCustomerId} onChange={(e) => setCtCustomerId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="">Select Customer</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.company_name}</option>)}
              </select>
              <select required value={ctPlantId} onChange={(e) => setCtPlantId(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="">Select Solar Plant</option>
                {plants.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
              <select value={ctType} onChange={(e) => setCtType(e.target.value)} className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm">
                <option value="one_time">One-Time Cleaning</option>
                <option value="weekly">Weekly Contract</option>
                <option value="monthly">Monthly Contract</option>
                <option value="quarterly">Quarterly Contract</option>
                <option value="annual_amc">Annual Maintenance (AMC)</option>
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input type="date" value={ctStart} onChange={(e) => setCtStart(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
                <input type="date" value={ctExpiry} onChange={(e) => setCtExpiry(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
              </div>
              <input type="number" step="0.05" value={ctRate} onChange={(e) => setCtRate(e.target.value)} placeholder="Rate ₹/panel" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-purple-600 text-white font-bold text-sm">
                Create Contract
              </button>
            </form>
          )}
        </div>
      )}
    </div>
  )
}
