import { Link } from 'react-router-dom'
import { Link2 } from 'lucide-react'

export default function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4">
      <div className="text-center">
        <span className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
          <Link2 size={24} />
        </span>
        <p className="font-mono text-5xl font-semibold tabular-nums text-zinc-900">404</p>
        <h1 className="mt-2 text-lg font-semibold">Page not found</h1>
        <p className="mt-1 text-sm text-zinc-500">The page you are looking for does not exist.</p>
        <Link to="/" className="btn-primary mt-6">
          Go to dashboard
        </Link>
      </div>
    </div>
  )
}
