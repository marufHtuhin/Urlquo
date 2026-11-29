import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft, BarChart3, ExternalLink, Globe, Loader2, Lock, Monitor,
  MousePointerClick, QrCode, Store, Timer, Trash2,
} from 'lucide-react'
import {
  BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import api, {
  apiErrorMessage, formatDate, formatDateTime, shortUrlFor, toDatetimeLocal, toIsoOrNull,
} from '../lib/api'
import Header from '../components/Header'
import CopyButton from '../components/CopyButton'
import ErrorBox from '../components/ErrorBox'

function Breakdown({ title, icon, rows, keyLabel, emptyText }) {
  return (
    <div className="card p-4">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">{icon}{title}</h3>
      {!rows || rows.length === 0 ? (
        <p className="py-2 text-sm text-zinc-400">{emptyText}</p>
      ) : (
        <ul className="divide-y divide-zinc-100">
          {rows.map((row, i) => (
            <li key={i} className="flex items-center justify-between gap-3 py-2 text-sm">
              <span className="min-w-0 truncate text-zinc-700">{row[keyLabel] || 'Unknown'}</span>
              <span className="shrink-0 font-mono tabular-nums font-medium text-zinc-900">{row.clicks}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function LinkDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [link, setLink] = useState(null)
  const [stats, setStats] = useState(null)
  const [qrUrl, setQrUrl] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statsError, setStatsError] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  // Edit form state
  const [edit, setEdit] = useState({ expires_at: '', max_clicks: '', password: '', sellerTitle: '', sellerPrice: '', sellerBkash: '', sellerWhatsapp: '', sellerDescription: '' })
  const [saving, setSaving] = useState(false)
  const [saveMsg, setSaveMsg] = useState('')

  useEffect(() => {
    let cancelled = false
    let qrObjectUrl = null
    async function load() {
      setLoading(true)
      setError('')
      try {
        const { data } = await api.get(`/links/${id}`)
        if (cancelled) return
        setLink(data)
        setEdit({
          expires_at: toDatetimeLocal(data.expires_at),
          max_clicks: data.max_clicks ?? '',
          password: '',
          sellerTitle: data.seller?.title || '',
          sellerPrice: data.seller?.price_bdt ?? '',
          sellerBkash: data.seller?.bkash_number || '',
          sellerWhatsapp: data.seller?.whatsapp_number || '',
          sellerDescription: data.seller?.description || '',
        })
      } catch (err) {
        if (!cancelled) setError(apiErrorMessage(err, 'Could not load this link.'))
        setLoading(false)
        return
      }
      try {
        const { data } = await api.get(`/links/${id}/stats`)
        if (!cancelled) setStats(data)
      } catch (err) {
        if (!cancelled) setStatsError(apiErrorMessage(err, 'Could not load stats.'))
      }
      try {
        const res = await api.get(`/links/${id}/qr`, { responseType: 'blob' })
        if (!cancelled) {
          qrObjectUrl = URL.createObjectURL(res.data)
          setQrUrl(qrObjectUrl)
        }
      } catch {
        // QR is non-critical; the page works without it.
      }
      if (!cancelled) setLoading(false)
    }
    load()
    return () => {
      cancelled = true
      if (qrObjectUrl) URL.revokeObjectURL(qrObjectUrl)
    }
  }, [id])

  async function handleSave(e) {
    e.preventDefault()
    setSaving(true)
    setSaveMsg('')
    setError('')
    try {
      const payload = {}
      payload.expires_at = toIsoOrNull(edit.expires_at)
      payload.max_clicks = edit.max_clicks === '' ? null : Number(edit.max_clicks)
      payload.password = edit.password // empty string clears the password
      payload.seller = {
        title: edit.sellerTitle.trim(),
        price_bdt: edit.sellerPrice === '' ? null : Number(edit.sellerPrice),
        bkash_number: edit.sellerBkash.trim() || null,
        whatsapp_number: edit.sellerWhatsapp.trim() || null,
        description: edit.sellerDescription.trim() || null,
      }
      const { data } = await api.patch(`/links/${id}`, payload)
      setLink(data)
      setEdit((f) => ({ ...f, password: '' }))
      setSaveMsg('Changes saved.')
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not save changes.'))
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete() {
    setDeleting(true)
    try {
      await api.delete(`/links/${id}`)
      navigate('/')
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not delete the link.'))
      setDeleting(false)
      setConfirmDelete(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen">
        <Header />
        <div className="flex items-center justify-center gap-2 py-20 text-sm text-zinc-500">
          <Loader2 size={18} className="animate-spin" /> Loading link…
        </div>
      </div>
    )
  }

  if (error && !link) {
    return (
      <div className="min-h-screen">
        <Header />
        <main className="mx-auto max-w-5xl px-4 py-6">
          <ErrorBox message={error} />
          <Link to="/" className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700 hover:underline">
            <ArrowLeft size={15} /> Back to dashboard
          </Link>
        </main>
      </div>
    )
  }

  const short = shortUrlFor(link.code)
  const totalClicks = stats?.total_clicks ?? link.click_count ?? 0
  const byDay = (stats?.by_day || []).map((d) => ({ date: d.date, clicks: d.clicks }))
  const hasClicks = totalClicks > 0

  return (
    <div className="min-h-screen">
      <Header />
      <main className="mx-auto max-w-5xl px-4 py-6">
        <Link to="/" className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700 hover:underline">
          <ArrowLeft size={15} /> Back to dashboard
        </Link>
        <ErrorBox message={error} />

        {/* Link summary */}
        <div className="card mb-6 p-5">
          <div className="flex flex-wrap items-center gap-2">
            <a href={short} target="_blank" rel="noreferrer" className="font-mono text-base font-medium text-emerald-700 hover:underline">
              {short}
            </a>
            <CopyButton text={short} />
            <a href={short} target="_blank" rel="noreferrer" className="text-zinc-400 hover:text-zinc-600" title="Open short link">
              <ExternalLink size={16} />
            </a>
          </div>
          <p className="mt-2 break-all text-sm text-zinc-500">{link.url}</p>
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {link.password_protected && (
              <span className="badge border-amber-200 bg-amber-50 text-amber-700"><Lock size={12} /> Password protected</span>
            )}
            {link.expires_at && (
              <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600"><Timer size={12} /> Expires {formatDateTime(link.expires_at)}</span>
            )}
            {link.max_clicks != null && (
              <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">Click limit {link.click_count ?? 0}/{link.max_clicks}</span>
            )}
            {link.seller && (
              <span className="badge border-emerald-200 bg-emerald-50 text-emerald-700"><Store size={12} /> Seller page</span>
            )}
            <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">Created {formatDate(link.created_at)}</span>
          </div>
        </div>

        {/* Stats */}
        <div className="mb-6 grid gap-4 sm:grid-cols-3">
          <div className="card p-5">
            <p className="flex items-center gap-2 text-sm text-zinc-500"><MousePointerClick size={16} /> Total clicks</p>
            <p className="mt-1 font-mono text-3xl font-semibold tabular-nums">{totalClicks}</p>
          </div>
          <div className="card p-5">
            <p className="flex items-center gap-2 text-sm text-zinc-500"><Globe size={16} /> Countries</p>
            <p className="mt-1 font-mono text-3xl font-semibold tabular-nums">{(stats?.countries || []).length}</p>
          </div>
          <div className="card p-5">
            <p className="flex items-center gap-2 text-sm text-zinc-500"><BarChart3 size={16} /> Days with clicks</p>
            <p className="mt-1 font-mono text-3xl font-semibold tabular-nums">{byDay.length}</p>
          </div>
        </div>

        {/* Chart */}
        <div className="card mb-6 p-5">
          <h2 className="mb-4 text-base font-semibold">Clicks by day</h2>
          {statsError && <ErrorBox message={statsError} />}
          {!hasClicks ? (
            <div className="flex flex-col items-center py-12 text-center">
              <BarChart3 size={28} className="mb-2 text-zinc-300" />
              <p className="font-medium">No clicks yet</p>
              <p className="mt-1 max-w-sm text-sm text-zinc-500">
                Share your short link — clicks will appear here as soon as someone opens it.
              </p>
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={byDay} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
                  <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#71717a' }} tickLine={false} axisLine={false} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#71717a' }} tickLine={false} axisLine={false} />
                  <Tooltip formatter={(v) => [v, 'Clicks']} labelFormatter={(d) => `Date: ${d}`} />
                  <Line type="monotone" dataKey="clicks" stroke="#059669" strokeWidth={2} dot={{ r: 3, fill: '#059669' }} activeDot={{ r: 5 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Breakdowns */}
        <div className="mb-6 grid gap-4 md:grid-cols-2">
          <Breakdown title="Top referrers" icon={<Globe size={15} className="text-emerald-600" />} rows={stats?.referrers} keyLabel="referrer" emptyText="No referrer data yet." />
          <Breakdown title="Devices" icon={<Monitor size={15} className="text-emerald-600" />} rows={stats?.devices} keyLabel="device" emptyText="No device data yet." />
          <Breakdown title="Browsers" icon={<BarChart3 size={15} className="text-emerald-600" />} rows={stats?.browsers} keyLabel="browser" emptyText="No browser data yet." />
          <Breakdown title="Countries" icon={<Globe size={15} className="text-emerald-600" />} rows={stats?.countries} keyLabel="country" emptyText="No country data yet." />
        </div>

        {/* QR + edit */}
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="card p-5">
            <h2 className="mb-4 flex items-center gap-2 text-base font-semibold"><QrCode size={18} className="text-emerald-600" /> QR code</h2>
            {qrUrl ? (
              <img src={qrUrl} alt={`QR code for ${short}`} className="mx-auto h-48 w-48 rounded-lg border border-zinc-200 bg-white p-2" />
            ) : (
              <p className="py-10 text-center text-sm text-zinc-400">QR code unavailable.</p>
            )}
            <p className="mt-3 break-all text-center font-mono text-xs text-zinc-500">{short}</p>
          </div>

          <form onSubmit={handleSave} className="card p-5 lg:col-span-2">
            <h2 className="mb-4 text-base font-semibold">Edit link</h2>
            {saveMsg && <p className="mb-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{saveMsg}</p>}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="edit-expires">Expires at</label>
                <input id="edit-expires" type="datetime-local" className="input"
                  value={edit.expires_at} onChange={(e) => setEdit((f) => ({ ...f, expires_at: e.target.value }))} />
                <p className="mt-1 text-xs text-zinc-400">Leave blank to remove the expiry.</p>
              </div>
              <div>
                <label className="label" htmlFor="edit-max">Max clicks</label>
                <input id="edit-max" type="number" min="1" step="1" className="input" placeholder="Unlimited"
                  value={edit.max_clicks} onChange={(e) => setEdit((f) => ({ ...f, max_clicks: e.target.value }))} />
                <p className="mt-1 text-xs text-zinc-400">Leave blank for unlimited clicks.</p>
              </div>
              <div className="sm:col-span-2">
                <label className="label" htmlFor="edit-password">Password</label>
                <input id="edit-password" type="password" className="input" placeholder="Leave blank to keep, or clear the password"
                  value={edit.password} onChange={(e) => setEdit((f) => ({ ...f, password: e.target.value }))} />
                <p className="mt-1 text-xs text-zinc-400">Enter a new password to set one. Saving with this field empty clears the existing password.</p>
              </div>
              <div>
                <label className="label" htmlFor="edit-title">Seller title</label>
                <input id="edit-title" type="text" className="input"
                  value={edit.sellerTitle} onChange={(e) => setEdit((f) => ({ ...f, sellerTitle: e.target.value }))} />
              </div>
              <div>
                <label className="label" htmlFor="edit-price">Seller price (BDT)</label>
                <input id="edit-price" type="number" min="0" step="1" className="input"
                  value={edit.sellerPrice} onChange={(e) => setEdit((f) => ({ ...f, sellerPrice: e.target.value }))} />
              </div>
              <div>
                <label className="label" htmlFor="edit-bkash">bKash number</label>
                <input id="edit-bkash" type="tel" className="input"
                  value={edit.sellerBkash} onChange={(e) => setEdit((f) => ({ ...f, sellerBkash: e.target.value }))} />
              </div>
              <div>
                <label className="label" htmlFor="edit-wa">WhatsApp number</label>
                <input id="edit-wa" type="tel" className="input"
                  value={edit.sellerWhatsapp} onChange={(e) => setEdit((f) => ({ ...f, sellerWhatsapp: e.target.value }))} />
              </div>
              <div className="sm:col-span-2">
                <label className="label" htmlFor="edit-desc">Seller description</label>
                <textarea id="edit-desc" rows={2} className="input resize-y"
                  value={edit.sellerDescription} onChange={(e) => setEdit((f) => ({ ...f, sellerDescription: e.target.value }))} />
              </div>
            </div>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <button type="submit" className="btn-primary" disabled={saving}>
                {saving && <Loader2 size={16} className="animate-spin" />} Save changes
              </button>
              {confirmDelete ? (
                <>
                  <button type="button" onClick={handleDelete} disabled={deleting}
                    className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50">
                    {deleting ? <Loader2 size={15} className="animate-spin" /> : <Trash2 size={15} />} Confirm delete
                  </button>
                  <button type="button" onClick={() => setConfirmDelete(false)} className="btn-secondary">Cancel</button>
                </>
              ) : (
                <button type="button" onClick={() => setConfirmDelete(true)} className="btn-danger !px-4 !py-2">
                  <Trash2 size={15} /> Delete link
                </button>
              )}
            </div>
          </form>
        </div>
      </main>
    </div>
  )
}
