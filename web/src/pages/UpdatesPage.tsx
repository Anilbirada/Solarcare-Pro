import React, { useEffect, useState } from 'react'
import { CheckCircle2, Download, Pause, Play, RefreshCw, RotateCcw, Shield, Smartphone } from 'lucide-react'
import { apiRequest } from '../lib/api'
import {
  APP_PATCH_NUMBER,
  APP_VERSION_CODE,
  APP_VERSION_NAME,
  checkAppUpdates,
  UpdateCheckResponse,
} from '../lib/appVersion'
import { useAuth } from '../context/AuthContext'

export function UpdatesPanel() {
  const { canManage } = useAuth()
  const [checkRes, setCheckRes] = useState<UpdateCheckResponse | null>(null)
  const [statusLabel, setStatusLabel] = useState('Idle')
  const [checking, setChecking] = useState(false)
  const [adminDash, setAdminDash] = useState<any>(null)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')

  // Publish release form (Admin/Owner only)
  const [relType, setRelType] = useState<'ota_patch' | 'recommended_full' | 'mandatory_security'>('ota_patch')
  const [verName, setVerName] = useState('2.0.0')
  const [verCode, setVerCode] = useState('2')
  const [patchNo, setPatchNo] = useState('1')
  const [rollout, setRollout] = useState('100')
  const [notes, setNotes] = useState('')

  const runCheck = async () => {
    setChecking(true)
    setStatusLabel('Checking...')
    try {
      const res = await checkAppUpdates()
      setCheckRes(res)
      setStatusLabel(res.update_available ? 'Update available' : 'Up to date')
    } catch {
      setStatusLabel('Update failed')
    } finally {
      setChecking(false)
    }
  }

  const loadAdmin = async () => {
    if (!canManage) return
    try {
      const d = await apiRequest('/api/v1/updates/admin/dashboard')
      setAdminDash(d)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    runCheck()
    loadAdmin()
  }, [])

  const publishRelease = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr('')
    setMsg('')
    try {
      await apiRequest('/api/v1/updates/admin/releases', {
        method: 'POST',
        body: JSON.stringify({
          platform: 'android',
          channel: 'production',
          release_type: relType,
          version_name: verName,
          version_code: Number(verCode),
          patch_number: Number(patchNo),
          min_supported_version_code: relType === 'mandatory_security' ? Number(verCode) : 1,
          download_url: relType === 'ota_patch' ? null : 'https://solarcare-pro.onrender.com/downloads/SolarCarePro-release.apk',
          rollout_percent: Number(rollout),
          release_notes: notes,
        }),
      })
      setNotes('')
      setMsg(`Published ${relType.replace('_', ' ')} v${verName} (Patch ${patchNo}).`)
      loadAdmin()
      runCheck()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const togglePause = async (rel: any) => {
    const next = rel.status === 'active' ? 'paused' : 'active'
    await apiRequest(`/api/v1/updates/admin/releases/${rel.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: next }),
    })
    loadAdmin()
  }

  const rollbackRelease = async (rel: any) => {
    const reason = window.prompt(`Enter rollback reason for v${rel.version_name} Patch ${rel.patch_number}:`)
    if (!reason || reason.trim().length < 3) return
    await apiRequest(`/api/v1/updates/admin/releases/${rel.id}/rollback`, {
      method: 'POST',
      body: JSON.stringify({ reason: reason.trim() }),
    })
    setMsg('Patch rolled back safely.')
    loadAdmin()
    runCheck()
  }

  const latest = checkRes?.latest_release

  return (
    <div className="space-y-5">
      {/* User-Facing: Settings → Application → Check for Updates */}
      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-emerald-50 text-emerald-700">
              <Smartphone className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-base font-extrabold text-slate-900">Application Updates — SolarCare Pro</h3>
              <p className="text-xs text-slate-500">Automatic OTA patches, server-driven config & full APK releases.</p>
            </div>
          </div>
          <span className={`px-3 py-1 rounded-full text-xs font-extrabold ${
            checkRes?.update_available ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
          }`}>
            {statusLabel}
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <InfoBox label="Installed Version" value={`v${APP_VERSION_NAME} (Build ${APP_VERSION_CODE})`} />
          <InfoBox label="Installed OTA Patch" value={`Patch ${APP_PATCH_NUMBER}`} />
          <InfoBox label="Latest Available" value={latest ? `v${latest.version_name} (Patch ${latest.patch_number})` : `v${APP_VERSION_NAME}`} />
          <InfoBox label="Remote Config" value={`v${checkRes?.config_version || 1}`} />
        </div>

        {latest?.release_notes && (
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700">
            <p className="font-extrabold text-slate-900 mb-1">What&apos;s New</p>
            <p>{latest.release_notes}</p>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <button
            onClick={runCheck}
            disabled={checking}
            className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${checking ? 'animate-spin' : ''}`} /> Check for Updates
          </button>
          {checkRes?.update_available && checkRes.release_type === 'ota_patch' && (
            <button onClick={() => window.location.reload()} className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5" /> Restart and Apply Update
            </button>
          )}
          <a
            href={latest?.download_url || '/downloads/SolarCarePro-release.apk'}
            className="px-4 py-2 rounded-xl bg-sky-600 text-white text-xs font-bold flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Download Latest APK
          </a>
        </div>
      </div>

      {/* Admin Release Management Dashboard (Owner / Admin Only) */}
      {canManage && adminDash && (
        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4">
          <h3 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
            <Shield className="w-5 h-5 text-violet-600" /> Admin Release Management Dashboard
          </h3>

          {msg && <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold">{msg}</div>}
          {err && <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold">{err}</div>}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <InfoBox label="Active Devices" value={String(adminDash.metrics.active_devices)} />
            <InfoBox label="Updated Devices" value={String(adminDash.metrics.updated_devices)} />
            <InfoBox label="Pending Devices" value={String(adminDash.metrics.pending_devices)} />
            <InfoBox label="Failed Updates" value={String(adminDash.metrics.failed_updates)} />
          </div>

          <form onSubmit={publishRelease} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
            <p className="text-xs font-extrabold text-slate-800 uppercase">Publish New Release / OTA Patch</p>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              <select value={relType} onChange={(e) => setRelType(e.target.value as any)} className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs font-bold">
                <option value="ota_patch">Type A: OTA Patch</option>
                <option value="recommended_full">Type B: Full Update</option>
                <option value="mandatory_security">Type C: Mandatory</option>
              </select>
              <input required value={verName} onChange={(e) => setVerName(e.target.value)} placeholder="Version Name" className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs" />
              <input required type="number" value={verCode} onChange={(e) => setVerCode(e.target.value)} placeholder="Build Code" className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs" />
              <input required type="number" value={patchNo} onChange={(e) => setPatchNo(e.target.value)} placeholder="Patch #" className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs" />
              <input required type="number" min="0" max="100" value={rollout} onChange={(e) => setRollout(e.target.value)} placeholder="Rollout %" className="px-2.5 py-2 rounded-lg border border-slate-300 text-xs" />
            </div>
            <input required value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Release notes (shown in What's New) *" className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs" />
            <button type="submit" className="px-4 py-2 rounded-xl bg-violet-600 text-white text-xs font-extrabold">
              Publish Release
            </button>
          </form>

          <div className="space-y-2">
            {(adminDash.releases || []).map((r: any) => (
              <div key={r.id} className="p-3 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <span className="font-extrabold text-slate-900">v{r.version_name} (Build {r.version_code}, Patch {r.patch_number})</span>
                  <span className="ml-2 px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-bold uppercase text-[10px]">
                    {r.release_type} • {r.status} • {r.rollout_percent}%
                  </span>
                  <p className="text-slate-500 mt-0.5">{r.release_notes}</p>
                </div>
                {r.status !== 'rolled_back' && (
                  <div className="flex gap-1.5">
                    <button onClick={() => togglePause(r)} className="px-2.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 font-bold flex items-center gap-1">
                      {r.status === 'active' ? <><Pause className="w-3 h-3" /> Pause</> : <><Play className="w-3 h-3" /> Resume</>}
                    </button>
                    <button onClick={() => rollbackRelease(r)} className="px-2.5 py-1.5 rounded-lg bg-rose-50 text-rose-700 font-bold flex items-center gap-1">
                      <RotateCcw className="w-3 h-3" /> Rollback
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function InfoBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
      <p className="text-[10px] font-bold text-slate-500 uppercase">{label}</p>
      <p className="font-extrabold text-slate-900 mt-0.5">{value}</p>
    </div>
  )
}
