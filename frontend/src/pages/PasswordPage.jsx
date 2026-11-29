import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { AlertTriangle, Eye, EyeOff, Link2, Loader2, Lock } from 'lucide-react'
import api, { apiErrorMessage, redirectUrlFor } from '../lib/api'
import ErrorBox from '../components/ErrorBox'

export default function PasswordPage() {
  const { code } = useParams()
  const [state, setState] = useState('loading') // loading | password | error
  const [error, setError] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function check() {
      try {
        const { data } = await api.get(`/public/links/${code}`)
        if (cancelled) return
        if (data.expired) {
          setError('This link has expired.')
          setState('error')
        } else if (data.password_required) {
          setState('password')
        } else {
          // No password needed — go straight to the backend redirect.
          window.location.href = redirectUrlFor(code)
        }
      } catch (err) {
        if (cancelled) return
        setError(
          err?.response?.status === 404
            ? 'This link does not exist.'
            : apiErrorMessage(err, 'Could not load this link.'),
        )
        setState('error')
      }
    }
    check()
    return () => { cancelled = true }
  }, [code])

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const { data } = await api.post(`/public/links/${code}/unlock`, { password })
      window.location.href = redirectUrlFor(code, data.token)
    } catch (err) {
      if (err?.response?.status === 401) setError('Wrong password. Please try again.')
      else setError(apiErrorMessage(err, 'Could not unlock this link.'))
    } finally {
      setBusy(false)
    }
  }

  if (state === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center gap-2 bg-zinc-50 text-sm text-zinc-500">
        <Loader2 size={18} className="animate-spin" /> Loading…
      </div>
    )
  }

  if (state === 'error') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4">
        <div className="card w-full max-w-md p-8 text-center">
          <AlertTriangle size={28} className="mx-auto mb-3 text-amber-500" />
          <h1 className="text-lg font-semibold">Link unavailable</h1>
          <p className="mt-1 text-sm text-zinc-500">{error}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-600 text-white">
            <Lock size={20} />
          </span>
          <h1 className="text-2xl font-semibold tracking-tight">Password protected</h1>
          <p className="mt-1 text-sm text-zinc-500">
            This short link <span className="font-mono text-zinc-700">{code}</span> needs a password to continue.
          </p>
        </div>
        <form onSubmit={handleSubmit} className="card space-y-4 p-6">
          <ErrorBox message={error} />
          <div>
            <label className="label" htmlFor="link-password">Password</label>
            <div className="relative">
              <input
                id="link-password"
                type={showPassword ? 'text' : 'password'}
                required
                autoFocus
                className="input pr-10"
                placeholder="Enter the link password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600"
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
          </div>
          <button type="submit" className="btn-primary w-full" disabled={busy}>
            {busy && <Loader2 size={16} className="animate-spin" />}
            Continue to link
          </button>
          <p className="flex items-center justify-center gap-1.5 text-center text-xs text-zinc-400">
            <Link2 size={12} /> Urlquo
          </p>
        </form>
      </div>
    </div>
  )
}
