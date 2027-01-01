import { apiRequest } from './api'

export const APP_VERSION_NAME = '2.1.0'
export const APP_VERSION_CODE = 3
export const APP_PATCH_NUMBER = 0
export const APP_CHANNEL = 'production'

const DEVICE_ID_KEY = 'solarcare_device_id'

export function getDeviceId(): string {
  let id = localStorage.getItem(DEVICE_ID_KEY)
  if (!id) {
    id = `dev_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`
    localStorage.setItem(DEVICE_ID_KEY, id)
  }
  return id
}

export function detectPlatform(): 'android' | 'ios' | 'web' {
  const ua = navigator.userAgent || ''
  if (/android/i.test(ua)) return 'android'
  if (/iphone|ipad|ipod/i.test(ua)) return 'ios'
  return 'web'
}

export interface UpdateCheckResponse {
  update_available: boolean
  update_status: string
  release_type: 'ota_patch' | 'recommended_full' | 'mandatory_security' | null
  is_mandatory?: boolean
  installed_version_code: number
  installed_patch_number: number
  latest_release: {
    id: number
    version_name: string
    version_code: number
    patch_number: number
    release_type: string
    download_url?: string | null
    release_notes?: string | null
    published_at?: string | null
    status: string
  } | null
  ota_auto_download?: boolean
  config_version: number
}

export async function checkAppUpdates(): Promise<UpdateCheckResponse> {
  const params = new URLSearchParams({
    platform: 'android',
    channel: APP_CHANNEL,
    version_code: String(APP_VERSION_CODE),
    patch_number: String(APP_PATCH_NUMBER),
    device_id: getDeviceId(),
  })
  return apiRequest<UpdateCheckResponse>(`/api/v1/updates/check?${params.toString()}`, {}, false)
}

export async function reportDeviceUpdateStatus(update_status: string, last_error?: string): Promise<void> {
  try {
    await apiRequest('/api/v1/updates/device-report', {
      method: 'POST',
      body: JSON.stringify({
        device_id: getDeviceId(),
        platform: detectPlatform(),
        installed_version_name: APP_VERSION_NAME,
        installed_version_code: APP_VERSION_CODE,
        installed_patch_number: APP_PATCH_NUMBER,
        update_status,
        last_error: last_error || null,
      }),
    })
  } catch {
    // Non-blocking telemetry
  }
}
