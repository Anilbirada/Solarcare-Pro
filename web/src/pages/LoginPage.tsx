import React, { useState } from 'react'
import { Lock, Mail, Server, ShieldCheck, Sun, Tractor, Users } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { getServerBaseUrl, setServerBaseUrl } from '../lib/api'

export function LoginPage() {
  const { login, loading } = useAuth()
  const [email, setEmail] = useState('owner@solarcarepro.in')
  const [password, setPassword] = useState('SolarCare@2026')
  const [serverUrl, setServerUrl] = useState(() => getServerBaseUrl())
  const [showServer, setShowServer] = useState(() => Boolean(getServerBaseUrl()))
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setServerBaseUrl(serverUrl)
    try {
      await login(email, password)
    } catch (err: any) {
      setError(err.message || 'Invalid credentials or server unreachable')
    }
  }

  return (
    <div className="min-h-screen solar-bg-mesh flex flex-col lg:flex-row">
      {/* Left Hero Showcase with authentic solar cleaning imagery */}
      <div className="lg:w-1/2 relative overflow-hidden bg-gradient-to-br from-emerald-700 via-teal-700 to-sky-700 text-white p-6 sm:p-10 flex flex-col justify-between">
        <img
          src="/media/solar-farm-wide.jpg"
          alt="Commercial Solar Farm"
          className="absolute inset-0 w-full h-full object-cover opacity-25 mix-blend-overlay"
        />
        <div className="relative z-10">
          <div className="inline-flex items-center gap-2.5 bg-white/15 backdrop-blur-md px-4 py-2 rounded-full border border-white/25">
            <Sun className="w-5 h-5 text-amber-300" />
            <span className="font-bold tracking-wide text-sm">SOLARCARE PRO ENTERPRISE</span>
          </div>
          <h1 className="mt-6 text-3xl sm:text-4xl font-extrabold leading-tight">
            Commercial Solar Panel Cleaning Operations & Billing Platform
          </h1>
          <p className="mt-3 text-emerald-50 text-base max-w-lg">
            Manage ground-mounted solar farms, tractor water-pressure crews, daily module production, quality control,
            GST invoices, and offline field sync in one unified mobile-first system.
          </p>
        </div>

        <div className="relative z-10 mt-8 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <Tractor className="w-6 h-6 text-amber-300 mb-2" />
            <p className="font-bold text-sm">Tractor & Fleet Ops</p>
            <p className="text-xs text-emerald-100 mt-0.5">Water-pressure rigs, fuel & service tracking</p>
          </div>
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <Users className="w-6 h-6 text-sky-200 mb-2" />
            <p className="font-bold text-sm">4-Worker Crews</p>
            <p className="text-xs text-emerald-100 mt-0.5">Sprayer, Brush, Wiper & Final Inspection</p>
          </div>
          <div className="bg-white/15 backdrop-blur-md rounded-2xl p-4 border border-white/20">
            <ShieldCheck className="w-6 h-6 text-emerald-200 mb-2" />
            <p className="font-bold text-sm">QC-Verified Billing</p>
            <p className="text-xs text-emerald-100 mt-0.5">Automated GST invoices & P&L analytics</p>
          </div>
        </div>
      </div>

      {/* Right Login Card */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md bg-white rounded-3xl shadow-xl border border-slate-200/80 p-7 sm:p-9">
          <h2 className="text-2xl font-extrabold text-slate-900">Sign in to SolarCare Pro</h2>
          <p className="text-sm text-slate-500 mt-1">Enter your company credentials to access your role workspace.</p>

          {error && (
            <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm font-semibold">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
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
                  placeholder="owner@solarcarepro.in"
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
                  placeholder="••••••••"
                />
              </div>
            </div>

            <button
              type="button"
              onClick={() => setShowServer((v) => !v)}
              className="text-xs font-bold text-emerald-700 hover:underline flex items-center gap-1.5"
            >
              <Server className="w-3.5 h-3.5" />
              {showServer ? 'Hide Server URL Settings' : 'Configure Backend Server URL (for Android APK)'}
            </button>

            {showServer && (
              <div>
                <label className="block text-xs font-bold text-slate-600 mb-1">
                  Backend Server URL (e.g. http://192.168.1.10:8000)
                </label>
                <input
                  type="url"
                  value={serverUrl}
                  onChange={(e) => setServerUrl(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-slate-900 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-emerald-500"
                  placeholder="Leave blank on web, or enter http://YOUR-LAPTOP-IP:8000"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3.5 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-sky-600 text-white font-bold text-base shadow-lg shadow-emerald-600/20 hover:opacity-95 active:scale-[0.99] transition disabled:opacity-60"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-100">
            <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
              Initial Owner Account (Change Password in Production)
            </p>
            <div className="text-xs text-slate-600 bg-slate-50 rounded-xl p-3 border border-slate-200 space-y-1">
              <div>
                <span className="font-bold">Owner:</span> owner@solarcarepro.in / SolarCare@2026
              </div>
              <div className="text-slate-500">
                After signing in, load clearly-labelled Dev Demo data from Profile → System Setup if needed.
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
