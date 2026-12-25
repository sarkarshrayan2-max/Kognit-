import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ArrowRight, ShieldCheck } from 'lucide-react'
import { confirmPasswordResetRequest, loginRequest, registerRequest } from '../lib/api'

export default function AuthPage({ mode = 'student', onAuthenticated, externalError = '' }) {
  const isAdmin = mode === 'admin'
  const [searchParams, setSearchParams] = useSearchParams()
  const resetToken = searchParams.get('reset_token') || ''
  const inviteToken = searchParams.get('invite') || ''

  const [tab, setTab] = useState(inviteToken && !isAdmin ? 'register' : 'login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const displayedError = error || externalError
  const isResetMode = Boolean(resetToken) && !isAdmin

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    setLoading(true)
    try {
      if (isResetMode) {
        await confirmPasswordResetRequest(resetToken, password)
        setNotice('Password updated. You can now sign in with your new password.')
        setPassword('')
        setTab('login')
        setSearchParams({}, { replace: true })
        return
      }
      if (tab === 'register' && !isAdmin) {
        await registerRequest(name.trim(), email.trim(), password, inviteToken)
        if (inviteToken) setSearchParams({}, { replace: true })
      }
      const scope = isAdmin ? 'admin' : 'student'
      await loginRequest(email.trim(), password, scope)
      await onAuthenticated()
    } catch (err) {
      setError(err.message || 'Authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#fafaf9] px-4 py-12">
      <div className="w-full max-w-[400px] animate-surface-in">
        <div className="flex items-center gap-2.5 mb-8">
          <div className="w-8 h-8 rounded-lg bg-teal-700 text-white flex items-center justify-center text-sm font-semibold">
            K
          </div>
          <div>
            <div className="text-[17px] font-semibold tracking-tight text-stone-900 leading-none">
              kognit
            </div>
            <div className="text-[12px] text-stone-500 mt-1">
              {isAdmin ? 'Admin Knowledge Base' : 'Academic Study Assistant'}
            </div>
          </div>
        </div>

        <div className="bg-white border border-stone-200 rounded-2xl p-7 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <div className="flex items-center justify-between mb-5">
            <h1 className="text-[18px] font-semibold tracking-tight text-stone-900">
              {isAdmin
                ? 'Admin sign in'
                : isResetMode
                  ? 'Reset password'
                  : tab === 'login'
                    ? 'Sign in'
                    : 'Create account'}
            </h1>
            {isAdmin && (
              <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-stone-900 text-white">
                <ShieldCheck className="w-3 h-3" />
                Admin
              </span>
            )}
            {!isAdmin && !isResetMode && inviteToken && tab === 'register' && (
              <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-teal-50 text-teal-700 border border-teal-200">
                Invitation applied
              </span>
            )}
          </div>

          {!isAdmin && !isResetMode && (
            <div className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-stone-100 mb-5">
              <button
                type="button"
                onClick={() => {
                  setTab('login')
                  setError('')
                }}
                className={`btn-press py-1.5 text-[12.5px] font-medium rounded-md ${
                  tab === 'login'
                    ? 'bg-white text-stone-900 shadow-sm'
                    : 'text-stone-500 hover:text-stone-800'
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => {
                  setTab('register')
                  setError('')
                }}
                className={`btn-press py-1.5 text-[12.5px] font-medium rounded-md ${
                  tab === 'register'
                    ? 'bg-white text-stone-900 shadow-sm'
                    : 'text-stone-500 hover:text-stone-800'
                }`}
              >
                Register
              </button>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {!isAdmin && !isResetMode && tab === 'register' && (
              <div>
                <label className="block text-[12.5px] font-medium text-stone-700 mb-1.5">
                  Full name
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Alex Rivera"
                  className="w-full px-3 py-2 text-[14px] rounded-lg border border-stone-200 bg-white text-stone-900 placeholder:text-stone-400 focus:outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10"
                />
              </div>
            )}

            {!isResetMode && (
              <div>
                <label className="block text-[12.5px] font-medium text-stone-700 mb-1.5">
                  {isAdmin ? 'Admin email' : 'Email'}
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={isAdmin ? 'admin@kognit.local' : 'you@university.edu'}
                  className="w-full px-3 py-2 text-[14px] rounded-lg border border-stone-200 bg-white text-stone-900 placeholder:text-stone-400 focus:outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10"
                />
              </div>
            )}

            <div>
              <label className="block text-[12.5px] font-medium text-stone-700 mb-1.5">
                {isResetMode ? 'New password' : 'Password'}
              </label>
              <input
                type="password"
                required
                minLength={isResetMode || tab === 'register' ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isResetMode || tab === 'register' ? 'At least 8 characters' : 'Enter password'}
                className="w-full px-3 py-2 text-[14px] rounded-lg border border-stone-200 bg-white text-stone-900 placeholder:text-stone-400 focus:outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10"
              />
            </div>

            {notice && (
              <div className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-[12.5px] text-teal-800">
                {notice}
              </div>
            )}

            {displayedError && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[12.5px] text-red-700">
                {displayedError}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="btn-press w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-stone-900 hover:bg-stone-800 text-white text-[13.5px] font-medium disabled:opacity-50"
            >
              <span>
                {loading
                  ? 'Please wait...'
                  : isAdmin
                    ? 'Enter Admin Console'
                    : isResetMode
                      ? 'Update password'
                      : tab === 'login'
                        ? 'Sign in'
                        : 'Create account'}
              </span>
              {!loading && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>
        </div>

        <div className="mt-5 flex items-center justify-between text-[12px] text-stone-500">
          <span>
            {isAdmin
              ? 'Only administrator accounts can upload PDFs.'
              : 'Answers grounded in verified course materials.'}
          </span>
          {isAdmin ? (
            <Link to="/app" className="text-stone-700 hover:text-stone-900 font-medium">
              Student UI →
            </Link>
          ) : null}
        </div>
      </div>
    </div>
  )
}
