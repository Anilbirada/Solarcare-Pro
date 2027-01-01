import React, { useEffect, useState } from 'react'
import { Eye, EyeOff, Lock, Mail, Phone, ShieldCheck, Sun, Tractor, User, Users } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export function LoginPage() {
  const { login, completeOwnerSetup, loading } = useAuth()
  const [needsSetup, setNeedsSetup] = useState<boolean | null>(null)
  const [mode, setMode] = useState<'login' | 'forgot'>('login')

  // Mobile Number + Password Login
  const [mobile, setMobile] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)

  // First-time Owner Onboarding (only shown on brand new DB)
  const [ownerName, setOwnerName] = useState('Basavaraj Biradar')
  const [ownerEmail, setOwnerEmail] = useState('')
  const [ownerAddress, setOwnerAddress] = useState('')
  const [ownerGstin, setOwnerGstin] = useState('')

  const [error, setError] = useState('')
  const [info, setInfo] = useState('')

  useEffect(() => {
    apiRequest<{ needs_owner_setup: boolean; owner_name: string }>('/api/v1/auth/setup-status', {}, false)
      .then((res) => {
        setNeedsSetup(res.needs_owner_setup)
        if (res.owner_name) setOwnerName(res.owner_name)
      })
      .catch(() => setNeedsSetup(false))
  }, [])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setInfo('')
    if (!mobile.trim()) {
      setError('Please enter your registered mobile number.')
      return
    }
    try {
      await login(mobile.trim(), password)
    } catch (err: any) {
      setError(err.message || 'Invalid mobile number or password')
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
    try {
      await completeOwnerSetup({
        full_name: ownerName.trim() || 'Basavaraj Biradar',
        email: ownerEmail.trim(),
        phone: mobile.trim(),
        password,
        confirm_password: confirmPassword,
        company_address: ownerAddress.trim() || undefined,
        company_gstin: ownerGstin.trim() || undefined,
      })
    } catch (err: any) {
      setError(err.message || 'Failed to complete owner registration')
    }
  }

  const handleForgot = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setInfo('')
    try {
      const res = await apiRequest<{ message: string }>(
        '/api/v1/auth/forgot-password',
        { method: 'POST', body: JSON.stringify({ mobile_number: mobile.trim() }) },
        false,
      )
      setInfo(res.message)
    } catch (err: any) {
      setError(err.message || 'Unable to process request right now.')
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
            <span className="font-bold tracking-wide text-sm">SOLARCARE PRO</span>
          </div>
          <h1 className="mt-6 text-3xl sm:text-4xl font-extrabold leading-tight">
            Commercial Solar Panel Cleaning Management
          </h1>
          <p className="mt-3 text-emerald-50 text-base max-w-lg">
            One unified secure login for <strong>Basavaraj Biradar</strong>, managers, and field employees — sign in
            with your registered mobile number and password.
          </p>
        </div>

        <div className="relative z-10 mt-8 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <Tractor className="w-6 h-6 text-amber-300 mb-2" />
            <p className="font-bold text-sm">Tractor & Water Ops</p>
            <p className="text-xs text-emerald-100 mt-0.5">Shifts, tables & tank tracking</p>
          </div>
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <Users className="w-6 h-6 text-sky-200 mb-2" />
            <p className="font-bold text-sm">Shift Attendance</p>
            <p className="text-xs text-emerald-100 mt-0.5">Morning & Evening admin control</p>
          </div>
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <ShieldCheck className="w-6 h-6 text-emerald-200 mb-2" />
            <p className="font-bold text-sm">Payroll & Billing</p>
            <p className="text-xs text-emerald-100 mt-0.5">Advances, payslips & GST invoices</p>
          </div>
        </div>
      </div>

      {/* Right Common Login Card */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md bg-white rounded-3xl shadow-xl border border-slate-200/80 p-7 sm:p-9">
          {needsSetup === null ? (
            <div className="py-12 text-center text-slate-500 font-semibold">Starting SolarCare Pro...</div>
          ) : needsSetup ? (
            <>
              <span className="inline-block px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-extrabold uppercase">
                First-Time Business Owner Setup
              </span>
              <h2 className="text-2xl font-extrabold text-slate-900 mt-2">Welcome, Basavaraj Biradar</h2>
              <p className="text-sm text-slate-500 mt-1">Create your Super Admin owner account.</p>

              {error && <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">{error}</div>}

              <form onSubmit={handleOwnerSetup} className="mt-5 space-y-3.5">
                <div className="relative">
                  <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input required value={ownerName} onChange={(e) => setOwnerName(e.target.value)} placeholder="Owner Name *" className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm font-semibold" />
                </div>
                <div className="relative">
                  <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input required type="tel" value={mobile} onChange={(e) => setMobile(e.target.value)} placeholder="10-Digit Mobile Number *" className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                </div>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input required type="email" value={ownerEmail} onChange={(e) => setOwnerEmail(e.target.value)} placeholder="Business Email *" className="w-full pl-10 pr-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <input required type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Password (min 8) *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                  <input required type="password" minLength={8} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} placeholder="Confirm Password *" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                </div>
                <input value={ownerAddress} onChange={(e) => setOwnerAddress(e.target.value)} placeholder="Business Address (Optional)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                <input value={ownerGstin} onChange={(e) => setOwnerGstin(e.target.value)} placeholder="GSTIN (Optional)" className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm" />
                <button type="submit" disabled={loading} className="w-full py-3.5 rounded-xl bg-gradient-to-r from-emerald-600 to-sky-600 text-white font-bold text-sm shadow-lg disabled:opacity-60">
                  {loading ? 'Creating Owner Account...' : 'Complete Setup & Launch'}
                </button>
              </form>
            </>
          ) : mode === 'login' ? (
            <>
              <p className="text-xs font-extrabold tracking-widest uppercase text-emerald-600">SOLARCARE PRO</p>
              <h2 className="text-3xl font-extrabold text-slate-900 mt-1">Welcome Back!</h2>
              <p className="text-sm text-slate-500 mt-1">Login to manage your solar cleaning operations.</p>

              {info && <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm font-semibold">{info}</div>}
              {error && <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">{error}</div>}

              <form onSubmit={handleLogin} className="mt-6 space-y-4">
                <div>
                  <label className="block text-sm font-bold text-slate-700 mb-1.5">Mobile Number</label>
                  <div className="relative">
                    <Phone className="w-5 h-5 text-slate-400 absolute left-3.5 top-3.5" />
                    <input
                      type="tel"
                      required
                      value={mobile}
                      onChange={(e) => setMobile(e.target.value)}
                      className="w-full pl-11 pr-4 py-3.5 rounded-xl border border-slate-300 text-slate-900 text-base font-semibold focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="Enter 10-digit mobile number"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-bold text-slate-700 mb-1.5">Password</label>
                  <div className="relative">
                    <Lock className="w-5 h-5 text-slate-400 absolute left-3.5 top-3.5" />
                    <input
                      type={showPassword ? 'text' : 'password'}
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full pl-11 pr-12 py-3.5 rounded-xl border border-slate-300 text-slate-900 text-base font-semibold focus:outline-none focus:ring-2 focus:ring-emerald-500"
                      placeholder="Enter your password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      className="absolute right-3 top-3 p-1 text-slate-500 hover:text-slate-800"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                    </button>
                  </div>
                </div>

                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => {
                      setError('')
                      setInfo('')
                      setMode('forgot')
                    }}
                    className="text-xs font-bold text-emerald-700 hover:underline"
                  >
                    Forgot Password?
                  </button>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-3.5 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-sky-600 text-white font-extrabold text-base shadow-lg shadow-emerald-600/20 hover:opacity-95 transition disabled:opacity-60"
                >
                  {loading ? 'Logging in...' : 'Login'}
                </button>
              </form>
            </>
          ) : (
            <>
              <h2 className="text-2xl font-extrabold text-slate-900">Forgot Password</h2>
              <p className="text-sm text-slate-500 mt-1">Enter your registered mobile number to request a password reset.</p>
              {info && <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm font-semibold">{info}</div>}
              {error && <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">{error}</div>}
              <form onSubmit={handleForgot} className="mt-5 space-y-4">
                <input
                  type="tel"
                  required
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                  placeholder="Registered Mobile Number *"
                  className="w-full px-4 py-3.5 rounded-xl border border-slate-300 text-sm font-semibold"
                />
                <button type="submit" className="w-full py-3 rounded-xl bg-emerald-600 text-white font-bold text-sm">
                  Submit Recovery Request
                </button>
                <button type="button" onClick={() => setMode('login')} className="w-full py-2 text-xs font-bold text-slate-600">
                  ← Back to Login
                </button>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
