import React, { useEffect, useState } from 'react'
import { AlertTriangle, Download, RefreshCw } from 'lucide-react'
import {
  checkAppUpdates,
  reportDeviceUpdateStatus,
  UpdateCheckResponse,
} from '../lib/appVersion'

/**
 * Seamless automatic update checker.
 * - Runs silently in the background on startup without nagging employees.
 * - Never interrupts attendance, production, QCI, or payroll workflows.
 * - Shows a blocking screen ONLY for Type C mandatory security updates.
 */
export function UpdateBanner({ refreshSignal }: { refreshSignal: number }) {
  const [info, setInfo] = useState<UpdateCheckResponse | null>(null)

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

  if (info.is_mandatory || info.release_type === 'mandatory_security') {
    return (
      <div className="fixed inset-0 z-50 bg-slate-900/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div className="bg-white rounded-3xl max-w-md w-full p-6 shadow-2xl space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-rose-100 text-rose-600 flex items-center justify-center">
            <AlertTriangle className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-extrabold text-slate-900">Mandatory Security Update Required</h2>
          <p className="text-sm text-slate-600">
            SolarCare Pro <strong>v{rel.version_name}</strong> is required to protect your account and business data.
          </p>
          {rel.release_notes && (
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 whitespace-pre-line">
              {rel.release_notes}
            </div>
          )}
          {rel.download_url ? (
            <a
              href={rel.download_url}
              className="w-full py-3 rounded-xl bg-rose-600 text-white font-extrabold text-sm text-center flex items-center justify-center gap-2"
            >
              <Download className="w-4 h-4" /> Update Now
            </a>
          ) : (
            <button
              onClick={() => window.location.reload()}
              className="w-full py-3 rounded-xl bg-rose-600 text-white font-extrabold text-sm flex items-center justify-center gap-2"
            >
              <RefreshCw className="w-4 h-4" /> Restart & Apply
            </button>
          )}
        </div>
      </div>
    )
  }

  return null
}
