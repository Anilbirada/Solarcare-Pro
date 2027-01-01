import React, { useEffect, useState } from 'react'
import { Image, LogOut, Settings, Shield, Sliders, Smartphone, Upload, UserPlus } from 'lucide-react'
import { apiRequest, getServerBaseUrl } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { UpdatesPanel } from './UpdatesPage'

interface ProfileProps {
  reducedMotion: boolean
  setReducedMotion: (v: boolean) => void
  lowBandwidth: boolean
  setLowBandwidth: (v: boolean) => void
  onDataChanged: () => void
}

export function ProfileMediaPage({
  reducedMotion,
  setReducedMotion,
  lowBandwidth,
  setLowBandwidth,
  onDataChanged,
}: ProfileProps) {
  const { user, logout, canManage } = useAuth()
  const [cfg, setCfg] = useState<any>(null)
  const [media, setMedia] = useState<any[]>([])
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadPlacement, setUploadPlacement] = useState('dashboard_banner')
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [newUserName, setNewUserName] = useState('')
  const [newUserEmail, setNewUserEmail] = useState('')
  const [newUserPass, setNewUserPass] = useState('')
  const [newUserRole, setNewUserRole] = useState('supervisor')

  const load = async () => {
    try {
      const [s, m] = await Promise.all([
        apiRequest('/api/v1/settings'),
        apiRequest('/api/v1/media/library?active_only=false'),
      ])
      setCfg(s)
      setMedia(m)
    } catch (e: any) {
      setErr(e.message)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      const updated = await apiRequest('/api/v1/settings', {
        method: 'PUT',
        body: JSON.stringify(cfg),
      })
      setCfg(updated)
      setMsg('Business configuration saved.')
      onDataChanged()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const handleUploadMedia = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!uploadFile) return
    setErr('')
    try {
      const fd = new FormData()
      fd.append('title', uploadTitle)
      fd.append('placement', uploadPlacement)
      fd.append('file', uploadFile)
      await apiRequest('/api/v1/media/library/upload', { method: 'POST', body: fd })
      setUploadTitle('')
      setUploadFile(null)
      setMsg('Media asset uploaded to library.')
      load()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const toggleMedia = async (id: number) => {
    await apiRequest(`/api/v1/media/library/${id}/toggle`, { method: 'PATCH' })
    load()
  }

  const createStaffUser = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          full_name: newUserName,
          email: newUserEmail,
          password: newUserPass,
          role_name: newUserRole,
        }),
      })
      setNewUserName('')
      setNewUserEmail('')
      setMsg(`Staff login created (${newUserRole}).`)
    } catch (e: any) {
      setErr(e.message)
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-3xl p-6 border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-emerald-600 to-sky-600 text-white flex items-center justify-center text-xl font-extrabold">
            {user?.full_name.slice(0, 1)}
          </div>
          <div>
            <h2 className="text-xl font-extrabold text-slate-900">{user?.full_name}</h2>
            <p className="text-sm text-slate-500">{user?.email}</p>
            <span className="inline-flex items-center gap-1 mt-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700">
              <Shield className="w-3.5 h-3.5" /> {user?.role_display_name}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={logout}
            className="px-4 py-2.5 rounded-xl bg-rose-50 text-rose-700 border border-rose-200 text-xs font-extrabold flex items-center gap-1.5 hover:bg-rose-100"
          >
            <LogOut className="w-4 h-4" /> Sign Out
          </button>
        </div>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-bold">{msg}</div>}
      {err && <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-bold">{err}</div>}

      {/* Admin-Only Release Management Dashboard (Employees NEVER see manual update buttons) */}
      {canManage && <UpdatesPanel />}

      {/* Admin-Only APK Distribution Card */}
      {canManage && (
        <div className="bg-gradient-to-r from-emerald-600 to-sky-600 rounded-2xl p-5 text-white shadow-md flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-3 rounded-2xl bg-white/20">
              <Smartphone className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-base font-extrabold">SolarCare Pro Android App (APK)</h3>
              <p className="text-xs text-emerald-50 mt-0.5">
                Admin distribution copy — compatible future updates download automatically in the background.
              </p>
            </div>
          </div>
          <a
            href={`${getServerBaseUrl()}/downloads/SolarCarePro-release.apk`}
            download="SolarCarePro-release.apk"
            className="px-4 py-2.5 rounded-xl bg-white text-emerald-700 font-extrabold text-xs shadow-sm hover:bg-emerald-50"
          >
            Download APK
          </a>
        </div>
      )}

      {/* Create Staff User Account */}
      {canManage && (
        <form onSubmit={createStaffUser} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-3">
          <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
            <UserPlus className="w-4 h-4 text-emerald-600" /> Create Staff User Account (RBAC)
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <input required value={newUserName} onChange={(e) => setNewUserName(e.target.value)} placeholder="Full Name *" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            <input required type="email" value={newUserEmail} onChange={(e) => setNewUserEmail(e.target.value)} placeholder="Email *" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            <input required type="password" value={newUserPass} onChange={(e) => setNewUserPass(e.target.value)} placeholder="Initial Password *" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            <select value={newUserRole} onChange={(e) => setNewUserRole(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm">
              <option value="admin">Administrator</option>
              <option value="manager">Manager (Operations View)</option>
              <option value="supervisor">Supervisor</option>
              <option value="team_leader">Team Leader</option>
              <option value="worker">Field Worker</option>
              <option value="accountant">Accountant</option>
            </select>
          </div>
          <button type="submit" className="px-5 py-2.5 rounded-xl bg-slate-900 text-white font-bold text-xs">
            Create User Account
          </button>
        </form>
      )}

      {/* Accessibility & Performance Settings */}
      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
        <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2 mb-3">
          <Sliders className="w-4 h-4 text-emerald-600" /> Field Performance & Accessibility
        </h3>
        <div className="flex flex-wrap gap-6">
          <label className="flex items-center gap-2.5 text-sm font-semibold text-slate-700">
            <input type="checkbox" checked={reducedMotion} onChange={(e) => setReducedMotion(e.target.checked)} className="w-4 h-4 accent-emerald-600" />
            Reduced Motion (Disable Animations)
          </label>
          <label className="flex items-center gap-2.5 text-sm font-semibold text-slate-700">
            <input type="checkbox" checked={lowBandwidth} onChange={(e) => setLowBandwidth(e.target.checked)} className="w-4 h-4 accent-emerald-600" />
            Low-Bandwidth Mode (Hide Heavy Media on Rural Networks)
          </label>
        </div>
      </div>

      {/* Configurable Business Settings */}
      {cfg && canManage && (
        <form onSubmit={saveSettings} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4">
          <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
            <Settings className="w-4 h-4 text-sky-600" /> Configurable Business Parameters
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="text-xs font-bold text-slate-500">Company Name</label>
              <input value={cfg.company_name} onChange={(e) => setCfg({ ...cfg, company_name: e.target.value })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Business Owner</label>
              <input value={cfg.owner_name || 'Basavaraj Biradar'} onChange={(e) => setCfg({ ...cfg, owner_name: e.target.value })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Business Phone</label>
              <input value={cfg.company_phone || ''} onChange={(e) => setCfg({ ...cfg, company_phone: e.target.value })} placeholder="+91 ..." className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Business Email</label>
              <input value={cfg.company_email || ''} onChange={(e) => setCfg({ ...cfg, company_email: e.target.value })} placeholder="owner@domain.com" className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div className="sm:col-span-2">
              <label className="text-xs font-bold text-slate-500">Business Address</label>
              <input value={cfg.company_address || ''} onChange={(e) => setCfg({ ...cfg, company_address: e.target.value })} placeholder="Registered office address" className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Default Rate (₹/Panel)</label>
              <input type="number" step="0.05" value={cfg.default_cleaning_rate_per_panel} onChange={(e) => setCfg({ ...cfg, default_cleaning_rate_per_panel: Number(e.target.value) })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Working Hours / Day</label>
              <input type="number" step="0.5" value={cfg.default_working_hours_per_day} onChange={(e) => setCfg({ ...cfg, default_working_hours_per_day: Number(e.target.value) })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Working Days / Month</label>
              <input type="number" value={cfg.default_working_days_per_month} onChange={(e) => setCfg({ ...cfg, default_working_days_per_month: Number(e.target.value) })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Default GST (%)</label>
              <input type="number" step="0.5" value={cfg.default_gst_rate_percent} onChange={(e) => setCfg({ ...cfg, default_gst_rate_percent: Number(e.target.value) })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="text-xs font-bold text-slate-500">Company GSTIN</label>
              <input value={cfg.company_gstin || ''} onChange={(e) => setCfg({ ...cfg, company_gstin: e.target.value })} className="w-full mt-1 px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            </div>
          </div>
          <button type="submit" className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white font-bold text-sm">
            Save Business Configuration
          </button>
        </form>
      )}

      {/* Admin Media Library */}
      {canManage && (
        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4">
          <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
            <Image className="w-4 h-4 text-violet-600" /> Admin Media Library (Photos & Videos)
          </h3>
          <form onSubmit={handleUploadMedia} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <input required value={uploadTitle} onChange={(e) => setUploadTitle(e.target.value)} placeholder="Asset Title" className="px-3 py-2 rounded-xl border border-slate-300 text-sm" />
            <select value={uploadPlacement} onChange={(e) => setUploadPlacement(e.target.value)} className="px-3 py-2 rounded-xl border border-slate-300 text-sm">
              <option value="dashboard_banner">Dashboard Banner</option>
              <option value="welcome_screen">Welcome / Onboarding</option>
              <option value="cleaning_intro">Cleaning Intro</option>
              <option value="equipment_intro">Equipment Intro</option>
            </select>
            <input type="file" accept="image/*,video/mp4,video/webm" onChange={(e) => setUploadFile(e.target.files?.[0] || null)} className="text-xs" />
            <button type="submit" className="px-4 py-2 rounded-xl bg-violet-600 text-white font-bold text-xs flex items-center justify-center gap-1.5">
              <Upload className="w-4 h-4" /> Upload Asset
            </button>
          </form>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {media.map((m) => (
              <div key={m.id} className="rounded-xl border border-slate-200 overflow-hidden bg-slate-50">
                <img src={m.file_url} alt={m.title} className="w-full h-28 object-cover" />
                <div className="p-3 flex items-center justify-between gap-2">
                  <div>
                    <p className="text-xs font-extrabold text-slate-900">{m.title}</p>
                    <p className="text-[11px] text-slate-500">{m.placement}</p>
                  </div>
                  <button
                    onClick={() => toggleMedia(m.id)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-bold ${
                      m.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'
                    }`}
                  >
                    {m.is_active ? 'Active' : 'Inactive'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
