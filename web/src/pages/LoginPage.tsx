import React, { useEffect, useState } from 'react'
import { Lock, Mail, Phone, Server, ShieldCheck, Sun, Tractor, User, Users } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiRequest, getServerBaseUrl, setServerBaseUrl } from '../lib/api'

export function LoginPage() {
  const { login, completeOwnerSetup, loading } = useAuth()
  const [needsSetup, setNeedsSetup] = useState<boolean | null>(null)
  const [mode, setMode] = useState<'login' | 'reset'>('login')

  // Login / Reset state (never pre-filled with dummy passwords)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  // First-time Owner Onboarding state (Basavaraj Biradar)
  const [ownerName, setOwnerName] = useState('Basavaraj Biradar')
  const [ownerPhone, setOwnerPhone] = useState('')
  const [ownerAddress, setOwnerAddress] = useState('')
  const [ownerGstin, setOwnerGstin] = useState('')

  const [serverUrl, setServerUrl] = useState(() => getServerBaseUrl())
  const [showServer, setShowServer] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')

  const checkSetup = async () => {
    try {
      const res = await apiRequest<{ needs_owner_setup: boolean; owner_name: string }>('/api/v1/auth/setup-status', {}, false)
      setNeedsSetup(res.needs_owner_setup)
      if (res.owner_name) setOwnerName(res.owner_name)
    } catch {
      setNeedsSetup(false)
    }
  }

  useEffect(() => {
    checkSetup()
  }, [])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setInfo('')
    setServerBaseUrl(serverUrl)
    try {
      await login(email.trim(), password)
    } catch (err: any) {
      setError(err.message || 'Invalid email or password')
    }
  }

  const handleOwnerSetup = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (password.length < 8) {
      setError('Password must be at least 8 characters long.')
      return
    }
    if (password !== confirmPassword) {
      setError('Password and confirmation do not match.')
      return
    }
    setServerBaseUrl(serverUrl)
    try {
      await completeOwnerSetup({
        full_name: ownerName.trim() || 'Basavaraj Biradar',
        email: email.trim(),
        phone: ownerPhone.trim(),
        password,
        confirm_password: confirmPassword,
        company_address: ownerAddress.trim() || undefined,
        company_gstin: ownerGstin.trim() || undefined,
      })
    } catch (err: any) {
      setError(err.message || 'Failed to complete owner registration')
    }
  }

  const handlePasswordReset = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setInfo('')
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    try {
      await apiRequest(
        '/api/v1/auth/password-reset',
        { method: 'POST', body: JSON.stringify({ email: email.trim(), new_password: password }) },
        false,
      )
      setInfo('Password updated successfully. Please sign in with your new password.')
      setPassword('')
      setConfirmPassword('')
      setMode('login')
    } catch (err: any) {
      setError(err.message || 'Password recovery failed')
    }
  }

  return (
    <div className="min-h-screen solar-bg-mesh flex flex-col lg:flex-row">
      {/* Left Hero Showcase */}
      <div className="lg:w-1/2 relative overflow-hidden bg-gradient-to-br from-emerald-700 via-teal-700 to-sky-700 text-white p-6 sm:p-10 flex flex-col justify-between">
        <img
          src="/media/solar-farm-wide.jpg"
          alt="Commercial Solar Farm"
          className="absolute inset-0 w-full h-full object-cover opacity-25 mix-blend-overlay"
        />
        <div className="relative z-10">
          <div className="inline-flex items-center gap-2.5 bg-white/15 backdrop-blur-md px-4 py-2 rounded-full border border-white/25">
            <Sun className="w-5 h-5 text-amber-300" />
            <span className="font-bold tracking-wide text-sm">SOLARCARE PRO • PRODUCTION</span>
          </div>
          <h1 className="mt-6 text-3xl sm:text-4xl font-extrabold leading-tight">
            Commercial Solar Panel Cleaning Operations & Billing Platform
          </h1>
          <p className="mt-3 text-emerald-50 text-base max-w-lg">
            Official Business Management Platform for <strong>Basavaraj Biradar</strong> — manage ground-mounted solar
            farms, tractor water-pressure crews, daily production, quality verification, GST billing, and offline field sync.
          </p>
        </div>

        <div className="relative z-10 mt-8 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <Tractor className="w-6 h-6 text-amber-300 mb-2" />
            <p className="font-bold text-sm">Tractor & Fleet Ops</p>
            <p className="text-xs text-emerald-100 mt-0.5">Water-pressure rigs, diesel & service tracking</p>
          </div>
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <Users className="w-6 h-6 text-sky-200 mb-2" />
            <p className="font-bold text-sm">4-Worker Crews</p>
            <p className="text-xs text-emerald-100 mt-0.5">Sprayer, Brush, Wiper & Final Inspection</p>
          </div>
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <ShieldCheck className="w-6 h-6 text-emerald-200 mb-2" />
            <p className="font-bold text-sm">QC-Verified Billing</p>
            <p className="text-xs text-emerald-100 mt-0.5">Exact Decimal GST invoices & P&L reports</p>
          </div>
        </div>
      </div>

      {/* Right Auth / Owner Onboarding Card */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md bg-white rounded-3xl shadow-xl border border-slate-200/80 p-7 sm:p-9">
          {needsSetup === null ? (
            <div className="py-12 text-center text-slate-500 font-semibold">Connecting to SolarCare Pro...</div>
          ) : needsSetup ? (
            <>
              <span className="inline-block px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-extrabold uppercase">
                First-Time Business Owner Setup
              </span>
              <h2 className="text-2xl font-extrabold text-slate-900 mt-2">Welcome, Basavaraj Biradar</h2>
              <p className="text-sm text-slate-500 mt-1">
                Create your Super Admin owner account to launch SolarCare Pro production operations.
              </p>

              {error && <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">{error}</div>}

              <form onSubmit={handleOwnerSetup} className="mt-5 space-y-3.5">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">Business Owner Name *</label>
                  <div className="relative">
                    <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                    <input required value={ownerName} onChange={(e) => setOwnerName(e.target.value)} className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm font-semibold" />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">Mobile Number *</label>
                  <div className="relative">
                    <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                    <input required value={ownerPhone} onChange={(e) => setOwnerPhone(e.target.value)} placeholder="+91 9XXXXXXXXX" className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">Business Email *</label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                    <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="yourname@domain.com" className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Create Password *</label>
                    <input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Min 8 chars" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Confirm Password *</label>
                    <input type="password" required minLength={8} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} placeholder="Re-enter" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                  </div>
                </div>
                <input value={ownerAddress} onChange={(e) => setOwnerAddress(e.target.value)} placeholder="Business Address (Optional — can add later)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                <input value={ownerGstin} onChange={(e) => setOwnerGstin(e.target.value)} placeholder="GSTIN (Optional — can add later)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-3.5 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-sky-600 text-white font-bold text-sm shadow-lg disabled:opacity-60"
                >
                  {loading ? 'Creating Owner Account...' : 'Complete Setup & Launch SolarCare Pro'}
                </button>
              </form>
            </>
          ) : mode === 'login' ? (
            <>
              <h2 className="text-2xl font-extrabold text-slate-900">Sign in to SolarCare Pro</h2>
              <p className="text-sm text-slate-500 mt-1">Owner: Basavaraj Biradar • Commercial Solar Panel Cleaning</p>

              {info && <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm font-semibold">{info}</div>}
              {error && <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">{error}</div>}

              <form onSubmit={handleLogin} className="mt-6 space-y-4">
                <div>
                  <label className="block text-sm font-bold text-slate-700 mb-1.5">Email Address</label>
                  <div className="relative">
                    <Mail className="w-5 h-5 text-slate-400 absolute left-3.5 top-3" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full pl-11 pr-4 py-3 rounded-xl border border-slate-300 text-slate-900 font-medium focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="Enter your registered email"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-bold text-slate-700 mb-1.5">Password</label>
                  <div className="relative">
                    <Lock className="w-5 h-5 text-slate-400 absolute left-3.5 top-3" />
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full pl-11 pr-4 py-3 rounded-xl border border-slate-300 text-slate-900 font-medium focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="Enter your password"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between text-xs">
                  <button
                    type="button"
                    onClick={() => setShowServer((v) => !v)}
                    className="font-bold text-slate-500 hover:text-emerald-700 flex items-center gap-1"
                  >
                    <Server className="w-3.5 h-3.5" /> Server URL
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setError('')
                      setMode('reset')
                    }}
                    className="font-bold text-emerald-700 hover:underline"
                  >
                    Forgot / Reset Password?
                  </button>
                </div>

                {showServer && (
                  <input
                    type="url"
                    value={serverUrl}
                    onChange={(e) => setServerUrl(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-slate-900 text-sm"
                    placeholder="https://solarcare-pro.onrender.com"
                  />
                )}

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-3.5 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-sky-600 text-white font-bold text-base shadow-lg shadow-emerald-600/20 hover:opacity-95 transition disabled:opacity-60"
                >
                  {loading ? 'Signing in...' : 'Sign In'}
                </button>
              </form>
            </>
          ) : (
            <>
              <h2 className="text-2xl font-extrabold text-slate-900">Password Recovery</h2>
              <p className="text-sm text-slate-500 mt-1">Enter your registered email and choose a new secure password.</p>
              {error && <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">{error}</div>}
              <form onSubmit={handlePasswordReset} className="mt-5 space-y-4">
                <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Registered Email *" className="w-full px-4 py-3 rounded-xl border border-slate-300 text-sm" />
                <input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="New Password (min 8 chars) *" className="w-full px-4 py-3 rounded-xl border border-slate-300 text-sm" />
                <input type="password" required minLength={8} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} placeholder="Confirm New Password *" className="w-full px-4 py-3 rounded-xl border border-slate-300 text-sm" />
                <button type="submit" className="w-full py-3 rounded-xl bg-emerald-600 text-white font-bold text-sm">
                  Update Password
                </button>
                <button type="button" onClick={() => setMode('login')} className="w-full py-2 text-xs font-bold text-slate-600">
                  ← Back to Sign In
                </button>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
