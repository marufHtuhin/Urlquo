import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  BarChart3, ChevronDown, ExternalLink, Link2, Loader2, Lock, MousePointerClick,
  Plus, Store, Timer, Trash2,
} from 'lucide-react'
import api, { apiErrorMessage, formatDate, normalizeList, shortUrlFor, toIsoOrNull } from '../lib/api'
import Header from '../components/Header'
import CopyButton from '../components/CopyButton'
import ErrorBox from '../components/ErrorBox'

const EMPTY_FORM = {
  url: '', alias: '', expires_at: '', max_clicks: '', password: '',
  sellerTitle: '', sellerPrice: '', sellerBkash: '', sellerWhatsapp: '', sellerDescription: '',
}

export default function Dashboard() {
  const navigate = useNavigate()
  const [links, setLinks] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const [creating, setCreating] = useState(false)
  const [showSeller, setShowSeller] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [deletingId, setDeletingId] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(null)

  async function loadLinks() {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/links', { params: { skip: 0, limit: 100 } })
      const { items, total: t } = normalizeList(data)
      setLinks(items)
      setTotal(t)
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load your links.'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadLinks() }, [])

  function set(field, value) {
    setForm((f) => ({ ...f, [field]: value }))
  }

  async function handleCreate(e) {
    e.preventDefault()
    setFormError('')
    setCreating(true)
    try {
      const payload = { url: form.url.trim() }
      if (form.alias.trim()) payload.alias = form.alias.trim()
      const exp = toIsoOrNull(form.expires_at)
      if (exp) payload.expires_at = exp
      if (form.max_clicks !== '') payload.max_clicks = Number(form.max_clicks)
      if (form.password) payload.password = form.password
      if (showSeller && (form.sellerTitle.trim() || form.sellerPrice !== '')) {
        payload.seller = {
          title: form.sellerTitle.trim(),
          price_bdt: form.sellerPrice === '' ? null : Number(form.sellerPrice),
          bkash_number: form.sellerBkash.trim() || null,
          whatsapp_number: form.sellerWhatsapp.trim() || null,
          description: form.sellerDescription.trim() || null,
        }
      }
      const { data } = await api.post('/links', payload)
      setForm(EMPTY_FORM)
      setShowSeller(false)
      await loadLinks()
      navigate(`/links/${data.id}`)
    } catch (err) {
      setFormError(apiErrorMessage(err, 'Could not create the link. Check the URL and alias.'))
    } finally {
      setCreating(false)
    }
  }

  async function handleDelete(id) {
    setDeletingId(id)
    try {
      await api.delete(`/links/${id}`)
      setConfirmDelete(null)
      setLinks((ls) => ls.filter((l) => l.id !== id))
      setTotal((t) => Math.max(0, t - 1))
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not delete the link.'))
    } finally {
      setDeletingId(null)
    }
  }

  const totalClicks = links.reduce((sum, l) => sum + (l.click_count || 0), 0)

  return (
    <div className="min-h-screen">
      <Header />
      <main className="mx-auto max-w-5xl px-4 py-6">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
            <p className="mt-1 text-sm text-zinc-500">
              <span className="font-mono tabular-nums font-medium text-zinc-700">{total}</span> links ·{' '}
              <span className="font-mono tabular-nums font-medium text-zinc-700">{totalClicks}</span> total clicks
            </p>
          </div>
        </div>

        {/* Create form */}
        <form onSubmit={handleCreate} className="card mb-6 p-5">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold">
            <Plus size={18} className="text-emerald-600" /> Create short link
          </h2>
          <ErrorBox message={formError} />
          <div className="space-y-4">
            <div>
              <label className="label" htmlFor="url">Long URL</label>
              <input
                id="url" type="url" required className="input"
                placeholder="https://example.com/very/long/page"
                value={form.url} onChange={(e) => set('url', e.target.value)}
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="label" htmlFor="alias">Custom alias <span className="font-normal text-zinc-400">(optional)</span></label>
                <input id="alias" type="text" className="input" placeholder="my-link"
                  value={form.alias} onChange={(e) => set('alias', e.target.value)} />
              </div>
              <div>
                <label className="label" htmlFor="expires_at">Expires at <span className="font-normal text-zinc-400">(optional)</span></label>
                <input id="expires_at" type="datetime-local" className="input"
                  value={form.expires_at} onChange={(e) => set('expires_at', e.target.value)} />
              </div>
              <div>
                <label className="label" htmlFor="max_clicks">Max clicks <span className="font-normal text-zinc-400">(optional)</span></label>
                <input id="max_clicks" type="number" min="1" step="1" className="input" placeholder="Unlimited"
                  value={form.max_clicks} onChange={(e) => set('max_clicks', e.target.value)} />
              </div>
              <div>
                <label className="label" htmlFor="password">Password <span className="font-normal text-zinc-400">(optional)</span></label>
                <input id="password" type="password" className="input" placeholder="Protect this link"
                  value={form.password} onChange={(e) => set('password', e.target.value)} />
              </div>
            </div>

            {/* Seller section */}
            <div className="rounded-lg border border-zinc-200">
              <button
                type="button"
                onClick={() => setShowSeller((v) => !v)}
                className="flex w-full items-center justify-between px-4 py-3 text-sm font-medium text-zinc-700 hover:bg-zinc-50"
                aria-expanded={showSeller}
              >
                <span className="flex items-center gap-2">
                  <Store size={16} className="text-emerald-600" />
                  Seller page <span className="font-normal text-zinc-400">(optional — turn the link into a product page)</span>
                </span>
                <ChevronDown size={16} className={`transition-transform ${showSeller ? 'rotate-180' : ''}`} />
              </button>
              {showSeller && (
                <div className="grid gap-4 border-t border-zinc-200 p-4 sm:grid-cols-2">
                  <div>
                    <label className="label" htmlFor="sellerTitle">Product title</label>
                    <input id="sellerTitle" type="text" className="input" placeholder="e.g. Handmade Jamdani Saree"
                      value={form.sellerTitle} onChange={(e) => set('sellerTitle', e.target.value)} />
                  </div>
                  <div>
                    <label className="label" htmlFor="sellerPrice">Price (BDT)</label>
                    <input id="sellerPrice" type="number" min="0" step="1" className="input" placeholder="e.g. 2500"
                      value={form.sellerPrice} onChange={(e) => set('sellerPrice', e.target.value)} />
                  </div>
                  <div>
                    <label className="label" htmlFor="sellerBkash">bKash number</label>
                    <input id="sellerBkash" type="tel" className="input" placeholder="01XXXXXXXXX"
                      value={form.sellerBkash} onChange={(e) => set('sellerBkash', e.target.value)} />
                  </div>
                  <div>
                    <label className="label" htmlFor="sellerWhatsapp">WhatsApp number</label>
                    <input id="sellerWhatsapp" type="tel" className="input" placeholder="01XXXXXXXXX"
                      value={form.sellerWhatsapp} onChange={(e) => set('sellerWhatsapp', e.target.value)} />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="label" htmlFor="sellerDescription">Description</label>
                    <textarea id="sellerDescription" rows={2} className="input resize-y" placeholder="Short description of the product"
                      value={form.sellerDescription} onChange={(e) => set('sellerDescription', e.target.value)} />
                  </div>
                </div>
              )}
            </div>

            <button type="submit" className="btn-primary" disabled={creating}>
              {creating && <Loader2 size={16} className="animate-spin" />}
              <Link2 size={16} /> Shorten link
            </button>
          </div>
        </form>

        {/* Link list */}
        <h2 className="mb-3 text-base font-semibold">Your links</h2>
        <ErrorBox message={error} />
        {loading ? (
          <div className="flex items-center justify-center gap-2 py-16 text-sm text-zinc-500">
            <Loader2 size={18} className="animate-spin" /> Loading links…
          </div>
        ) : links.length === 0 ? (
          <div className="card flex flex-col items-center px-6 py-14 text-center">
            <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
              <Link2 size={22} />
            </span>
            <p className="font-medium">No links yet</p>
            <p className="mt-1 max-w-sm text-sm text-zinc-500">
              Paste a long URL above and press “Shorten link” — your first short link will appear here.
            </p>
          </div>
        ) : (
          <ul className="space-y-3">
            {links.map((link) => {
              const short = shortUrlFor(link.code)
              const expired = link.expires_at && new Date(link.expires_at) < new Date()
              const maxed = link.max_clicks != null && (link.click_count || 0) >= link.max_clicks
              return (
                <li key={link.id} className="card p-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          onClick={() => navigate(`/links/${link.id}`)}
                          className="truncate font-mono text-sm font-medium text-emerald-700 hover:underline"
                          title={short}
                        >
                          {short.replace(/^https?:\/\//, '')}
                        </button>
                        <CopyButton text={short} />
                        <a href={short} target="_blank" rel="noreferrer" className="text-zinc-400 hover:text-zinc-600" title="Open short link">
                          <ExternalLink size={15} />
                        </a>
                      </div>
                      <p className="mt-1 truncate text-sm text-zinc-500" title={link.url}>{link.url}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">
                          <MousePointerClick size={12} />
                          <span className="font-mono tabular-nums">{link.click_count ?? 0}</span>&nbsp;clicks
                        </span>
                        <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">
                          Created {formatDate(link.created_at)}
                        </span>
                        {link.password_protected && (
                          <span className="badge border-amber-200 bg-amber-50 text-amber-700"><Lock size={12} /> Password</span>
                        )}
                        {link.expires_at && (
                          <span className={`badge ${expired ? 'border-red-200 bg-red-50 text-red-700' : 'border-zinc-200 bg-zinc-50 text-zinc-600'}`}>
                            <Timer size={12} /> {expired ? 'Expired' : `Expires ${formatDate(link.expires_at)}`}
                          </span>
                        )}
                        {link.max_clicks != null && (
                          <span className={`badge ${maxed ? 'border-red-200 bg-red-50 text-red-700' : 'border-zinc-200 bg-zinc-50 text-zinc-600'}`}>
                            Limit {link.click_count ?? 0}/{link.max_clicks}
                          </span>
                        )}
                        {link.seller && (
                          <span className="badge border-emerald-200 bg-emerald-50 text-emerald-700"><Store size={12} /> Seller page</span>
                        )}
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <button onClick={() => navigate(`/links/${link.id}`)} className="btn-secondary !px-3 !py-1.5">
                        <BarChart3 size={15} /> Stats
                      </button>
                      {confirmDelete === link.id ? (
                        <>
                          <button
                            onClick={() => handleDelete(link.id)}
                            disabled={deletingId === link.id}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
                          >
                            {deletingId === link.id ? <Loader2 size={14} className="animate-spin" /> : <Trash2 size={14} />}
                            Confirm
                          </button>
                          <button onClick={() => setConfirmDelete(null)} className="btn-secondary !px-3 !py-1.5">Cancel</button>
                        </>
                      ) : (
                        <button onClick={() => setConfirmDelete(link.id)} className="btn-danger" title="Delete link">
                          <Trash2 size={15} />
                        </button>
                      )}
                    </div>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </main>
    </div>
  )
}
