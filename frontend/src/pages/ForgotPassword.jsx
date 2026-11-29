import { useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { CheckCircle2, Link2, Loader2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiErrorMessage, forgotPassword } from '../lib/api'
import ErrorBox from '../components/ErrorBox'

export default function ForgotPassword() {
  const { user, loading: authLoading } = useAuth()
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  // Already signed in — go straight to the dashboard.
  if (!authLoading && user) return <Navigate to="/" replace />

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      // The API always returns 200 here, whether or not the account
      // exists — we show the same generic message either way.
      await forgotPassword({ email: email.trim() })
      setSubmitted(true)
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not send the reset code. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-600 text-white">
            <Link2 size={22} />
          </span>
          <h1 className="text-2xl font-semibold tracking-tight">Forgot password</h1>
          <p className="mt-1 text-sm text-zinc-500">We&apos;ll send you a code to reset it.</p>
        </div>
        <div className="card space-y-4 p-6">
          {submitted ? (
            <>
              <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-700" role="status">
                <CheckCircle2 size={16} className="mt-0.5 shrink-0" />
                <span>
                  If an account exists for this email, a reset code has been sent. Check your inbox.
                </span>
              </div>
              <Link to="/reset-password" className="btn-primary w-full">
                Have a code? Reset your password
              </Link>
              <p className="text-center text-sm text-zinc-500">
                <Link to="/login" className="font-medium text-emerald-700 hover:underline">
                  Back to log in
                </Link>
              </p>
            </>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <ErrorBox message={error} />
              <p className="text-sm text-zinc-500">
                Enter the email you signed up with and we&apos;ll send you a 6-digit reset code.
              </p>
              <div>
                <label className="label" htmlFor="email">Email</label>
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  autoFocus
                  className="input"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <button type="submit" className="btn-primary w-full" disabled={submitting}>
                {submitting && <Loader2 size={16} className="animate-spin" />}
                Send reset code
              </button>
              <p className="text-center text-sm text-zinc-500">
                Have a code?{' '}
                <Link to="/reset-password" className="font-medium text-emerald-700 hover:underline">
                  Reset your password
                </Link>
              </p>
              <p className="text-center text-sm text-zinc-500">
                <Link to="/login" className="font-medium text-emerald-700 hover:underline">
                  Back to log in
                </Link>
              </p>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
