import React, { useEffect, useState } from 'react'
import { AlertTriangle, Download, RefreshCw, Sparkles, X } from 'lucide-react'
import {
  checkAppUpdates,
  reportDeviceUpdateStatus,
  UpdateCheckResponse,
} from '../lib/appVersion'

export function UpdateBanner({ refreshSignal }: { refreshSignal: number }) {
  const [info, setInfo] = useState<UpdateCheckResponse | null>(null)
  const [dismissed, setDismissed] = useState(false)

  useEffect(() => {
    checkAppUpdates()
      .then((res) => {
        setInfo(res)
        reportDeviceUpdateStatus(res.update_available ? 'available' : 'up_to_date')
      })
      .catch(() => {})
  }, [refreshSignal])

  if (!info || !info.update_available || !info.latest_release) return null
  const rel = info.latest_release

  // Type C: Mandatory Security Update (clear blocking overlay)
  if (info.is_mandatory || info.release_type === 'mandatory_security') {
    return (
      <div className="fixed inset-0 z-50 bg-slate-900/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div className="bg-white rounded-3xl max-w-md w-full p-6 shadow-2xl space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-rose-100 text-rose-600 flex items-center justify-center">
            <AlertTriangle className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-extrabold text-slate-900">Mandatory Security Update Required</h2>
          <p className="text-sm text-slate-600">
            SolarCare Pro <strong>v{rel.version_name}</strong> (Patch {rel.patch_number}) is required to continue safely.
          </p>
          {rel.release_notes && (
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 whitespace-pre-line">
              {rel.release_notes}
            </div>
          )}
          <div className="flex gap-2">
            {rel.download_url ? (
              <a
                href={rel.download_url}
                className="flex-1 py-3 rounded-xl bg-rose-600 text-white font-extrabold text-sm text-center flex items-center justify-center gap-2"
              >
                <Download className="w-4 h-4" /> Update Now
              </a>
            ) : (
              <button
                onClick={() => window.location.reload()}
                className="flex-1 py-3 rounded-xl bg-rose-600 text-white font-extrabold text-sm flex items-center justify-center gap-2"
              >
                <RefreshCw className="w-4 h-4" /> Restart & Apply
              </button>
            )}
          </div>
        </div>
      </div>
    )
  }

  if (dismissed) return null

  // Type A (OTA) & Type B (Recommended Full) — Non-intrusive banner so field work is NEVER interrupted
  return (
    <div className="mb-4 rounded-2xl p-4 bg-gradient-to-r from-emerald-600 to-sky-600 text-white shadow-md flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-start gap-2.5">
        <Sparkles className="w-5 h-5 text-amber-300 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-extrabold">
            SolarCare Pro v{rel.version_name}
            {rel.patch_number > 0 ? ` (Patch ${rel.patch_number})` : ''} is available!
          </p>
          <p className="text-xs text-emerald-50 mt-0.5 line-clamp-2">
            {rel.release_notes || 'A new SolarCare Pro update is available. Update now to access the latest improvements.'}
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2">
        {info.release_type === 'ota_patch' ? (
          <button
            onClick={() => {
              reportDeviceUpdateStatus('completed')
              window.location.reload()
            }}
            className="px-3.5 py-2 rounded-xl bg-white text-emerald-700 text-xs font-extrabold"
          >
            Restart & Apply
          </button>
        ) : (
          <a
            href={rel.download_url || '/downloads/SolarCarePro-release.apk'}
            className="px-3.5 py-2 rounded-xl bg-white text-emerald-700 text-xs font-extrabold"
          >
            Update Now
          </a>
        )}
        <button onClick={() => setDismissed(true)} className="p-1.5 rounded-lg bg-white/20 hover:bg-white/30">
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
