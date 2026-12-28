const SERVER_URL_KEY = 'solarcare_server_url'
const ACCESS_KEY = 'solarcare_access_token'
const REFRESH_KEY = 'solarcare_refresh_token'
const USER_KEY = 'solarcare_user'

export function getServerBaseUrl(): string {
  const saved = (localStorage.getItem(SERVER_URL_KEY) || '').trim().replace(/\/+$/, '')
  if (saved) return saved
  // When running inside Capacitor native Android/iOS WebView, connect directly to live Render production API
  if (typeof window !== 'undefined' && (window.location.protocol === 'capacitor:' || (window.location.hostname === 'localhost' && window.location.port === ''))) {
    return 'https://solarcare-pro.onrender.com'
  }
  return ''
}

export function setServerBaseUrl(url: string): void {
  const cleaned = url.trim().replace(/\/+$/, '')
  if (cleaned) {
    localStorage.setItem(SERVER_URL_KEY, cleaned)
  } else {
    localStorage.removeItem(SERVER_URL_KEY)
  }
}

export function resolveAssetUrl(path: string): string {
  if (!path) return ''
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  const base = getServerBaseUrl()
  if (path.startsWith('/uploads/') && base) return `${base}${path}`
  return path
}

export interface UserInfo {
  id: number
  full_name: string
  email: string
  phone?: string | null
  role_name: string
  role_display_name: string
  is_active: boolean
  employee_id?: number | null
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}

export function getStoredToken(): string | null {
  return localStorage.getItem(ACCESS_KEY)
}

export function getStoredUser(): UserInfo | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function saveAuth(data: AuthTokens): void {
  localStorage.setItem(ACCESS_KEY, data.access_token)
  localStorage.setItem(REFRESH_KEY, data.refresh_token)
  localStorage.setItem(USER_KEY, JSON.stringify(data.user))
}

export function clearAuth(): void {
  localStorage.removeItem(ACCESS_KEY)
  localStorage.removeItem(REFRESH_KEY)
  localStorage.removeItem(USER_KEY)
}

async function tryRefresh(): Promise<boolean> {
  const rt = localStorage.getItem(REFRESH_KEY)
  if (!rt) return false
  try {
    const res = await fetch(`${getServerBaseUrl()}/api/v1/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: rt }),
    })
    if (!res.ok) return false
    const data: AuthTokens = await res.json()
    saveAuth(data)
    return true
  } catch {
    return false
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {},
  retry = true,
): Promise<T> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  }
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`${getServerBaseUrl()}${path}`, { ...options, headers })

  if (res.status === 401 && retry) {
    const refreshed = await tryRefresh()
    if (refreshed) {
      return apiRequest<T>(path, options, false)
    }
    clearAuth()
    window.dispatchEvent(new Event('solarcare:unauthorized'))
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const err = await res.json()
      msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail || err)
    } catch {
      // keep default msg
    }
    throw new Error(msg)
  }

  if (res.status === 204) return undefined as T
  return res.json()
}

export async function downloadProtectedFile(path: string, filename: string): Promise<void> {
  const token = getStoredToken()
  const res = await fetch(`${getServerBaseUrl()}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error('Download failed')
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
