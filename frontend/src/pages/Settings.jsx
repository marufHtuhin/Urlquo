import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { CheckCircle2, Eye, EyeOff, KeyRound, Loader2, User } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiErrorMessage, changePassword, formatDate } from '../lib/api'
import Header from '../components/Header'
import ErrorBox from '../components/ErrorBox'

export default function Settings() {
  const { user, loading, updateToken } = useAuth()
  const location = useLocation()

  // Change password form.
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmNewPassword, setConfirmNewPassword] = useState('')
  const [showCurrentPassword, setShowCurrentPassword] = useState(false)
  const [showNewPassword, setShowNewPassword] = useState(false)
  const [showConfirmNewPassword, setShowConfirmNewPassword] = useState(false)
  const [passwordError, setPasswordError] = useState('')
  const [passwordSuccess, setPasswordSuccess] = useState('')
  const [changingPassword, setChangingPassword] = useState(false)

  // Delayed skeleton: only show the loading placeholder if the fetch takes
  // longer than ~250ms, so fast loads render straight into content with no
  // flash, while genuinely slow loads still show feedback.
  const [showSkeleton, setShowSkeleton] = useState(false)
  useEffect(() => {
    if (!loading || user) {
      setShowSkeleton(false)
      return
    }
    const t = setTimeout(() => setShowSkeleton(true), 250)
    return () => clearTimeout(t)
  }, [loading, user])

  // Jump to the Security section when linked from the header user menu
  // (/settings#security).
  useEffect(() => {
    if (location.hash === '#security' && !loading && user) {
      document.getElementById('security')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }, [location.hash, loading, user])

  async function handleChangePassword(e) {
    e.preventDefault()
    setPasswordError('')
    setPasswordSuccess('')
    if (newPassword.length < 6) {
      setPasswordError('New password must be at least 6 characters.')
      return
    }
    if (newPassword !== confirmNewPassword) {
      setPasswordError('Passwords do not match.')
      return
    }
    setChangingPassword(true)
    try {
      // The API returns a fresh token (the old one is invalidated
      // server-side) — swap it in so the session stays alive.
      const result = await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      })
      if (result?.access_token) updateToken(result.access_token)
      setCurrentPassword('')
      setNewPassword('')
      setConfirmNewPassword('')
      setPasswordSuccess('Password changed successfully. Other sessions have been signed out.')
    } catch (err) {
      // A 401 here means the current password was wrong — the session
      // itself is fine (the 401 interceptor skips this endpoint).
      if (err?.response?.status === 401) {
        setPasswordError('Current password is incorrect.')
      } else {
        setPasswordError(apiErrorMessage(err, 'Could not change your password. Please try again.'))
      }
    } finally {
      setChangingPassword(false)
    }
  }

  const passwordField = (id, label, value, setValue, show, setShow, autoComplete, hint) => (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      <div className="relative">
        <input
          id={id}
          type={show ? 'text' : 'password'}
          required
          autoComplete={autoComplete}
          className="input pr-10"
          value={value}
          onChange={(e) => setValue(e.target.value)}
        />
        <button
          type="button"
          aria-label={show ? 'Hide password' : 'Show password'}
          onClick={() => setShow((v) => !v)}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600"
        >
          {show ? <EyeOff size={17} /> : <Eye size={17} />}
        </button>
      </div>
      {hint && <p className="mt-1 text-xs text-zinc-500">{hint}</p>}
    </div>
  )

  return (
    <div className="min-h-screen">
      <Header />
      <main className="mx-auto max-w-5xl px-4 py-6">
        <div className="mb-6">
          <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
          <p className="mt-1 text-sm text-zinc-500">Your account and security.</p>
        </div>

        {loading && !user ? (
          showSkeleton ? (
            <div className="space-y-6">
              <div className="card animate-pulse p-5">
                <div className="h-4 w-32 rounded bg-zinc-200" />
                <div className="mt-4 h-4 w-64 rounded bg-zinc-200" />
                <div className="mt-2 h-4 w-48 rounded bg-zinc-200" />
              </div>
              <div className="card animate-pulse p-5">
                <div className="h-4 w-24 rounded bg-zinc-200" />
                <div className="mt-4 h-9 w-full rounded bg-zinc-200" />
                <div className="mt-3 h-9 w-full rounded bg-zinc-200" />
                <div className="mt-3 h-9 w-full rounded bg-zinc-200" />
              </div>
            </div>
          ) : null
        ) : (
          <div className="space-y-6">
            {/* Account */}
            <section className="card p-5">
              <h2 className="mb-4 flex items-center gap-2 text-base font-semibold">
                <User size={18} className="text-emerald-600" /> Account
              </h2>
              <dl className="space-y-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <dt className="text-zinc-500">Email</dt>
                  <dd className="font-medium text-zinc-900">{user?.email}</dd>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <dt className="text-zinc-500">Role</dt>
                  <dd>
                    {user?.is_admin ? (
                      <span className="badge border-emerald-200 bg-emerald-50 text-emerald-700">Admin</span>
                    ) : (
                      <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">User</span>
                    )}
                  </dd>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <dt className="text-zinc-500">Member since</dt>
                  <dd className="font-medium text-zinc-900">{formatDate(user?.created_at)}</dd>
                </div>
              </dl>
            </section>

            {/* Security */}
            <section className="card scroll-mt-20 p-5" id="security">
              <h2 className="mb-1 flex items-center gap-2 text-base font-semibold">
                <KeyRound size={18} className="text-emerald-600" /> Security
              </h2>
              <p className="mb-5 text-sm text-zinc-500">
                Change your password. Other sessions are signed out when you do.
              </p>
              <form onSubmit={handleChangePassword} className="max-w-md space-y-4">
                <ErrorBox message={passwordError} />
                {passwordSuccess && (
                  <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-700" role="status">
                    <CheckCircle2 size={16} className="mt-0.5 shrink-0" />
                    <span>{passwordSuccess}</span>
                  </div>
                )}
                {passwordField('current_password', 'Current password', currentPassword, setCurrentPassword, showCurrentPassword, setShowCurrentPassword, 'current-password')}
                {passwordField('new_password', 'New password', newPassword, setNewPassword, showNewPassword, setShowNewPassword, 'new-password', 'At least 6 characters.')}
                {passwordField('confirm_new_password', 'Confirm new password', confirmNewPassword, setConfirmNewPassword, showConfirmNewPassword, setShowConfirmNewPassword, 'new-password')}
                <div className="flex justify-end">
                  <button type="submit" className="btn-primary" disabled={changingPassword}>
                    {changingPassword && <Loader2 size={16} className="animate-spin" />}
                    Change password
                  </button>
                </div>
              </form>
            </section>
          </div>
        )}
      </main>
    </div>
  )
}
