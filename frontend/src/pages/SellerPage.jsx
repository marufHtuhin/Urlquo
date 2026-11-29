import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { AlertTriangle, Copy, Check, ExternalLink, Link2, Loader2, MessageCircle, Store } from 'lucide-react'
import api, { apiErrorMessage, redirectUrlFor } from '../lib/api'

function digitsOnly(value) {
  return (value || '').replace(/\D/g, '')
}

export default function SellerPage() {
  const { code } = useParams()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [bkashCopied, setBkashCopied] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const { data } = await api.get(`/public/links/${code}`)
        if (!cancelled) setData(data)
      } catch (err) {
        if (!cancelled) {
          setError(err?.response?.status === 404 ? 'This link does not exist.' : apiErrorMessage(err, 'Could not load this link.'))
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => { cancelled = true }
  }, [code])

  async function copyBkash(number) {
    try {
      await navigator.clipboard.writeText(number)
    } catch {
      const ta = document.createElement('textarea')
      ta.value = number
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    setBkashCopied(true)
    setTimeout(() => setBkashCopied(false), 2000)
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center gap-2 bg-zinc-50 text-sm text-zinc-500">
        <Loader2 size={18} className="animate-spin" /> Loading…
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4">
        <div className="card w-full max-w-md p-8 text-center">
          <AlertTriangle size={28} className="mx-auto mb-3 text-amber-500" />
          <h1 className="text-lg font-semibold">Link not found</h1>
          <p className="mt-1 text-sm text-zinc-500">{error || 'This link may have been removed.'}</p>
        </div>
      </div>
    )
  }

  if (data.expired) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-50 px-4">
        <div className="card w-full max-w-md p-8 text-center">
          <AlertTriangle size={28} className="mx-auto mb-3 text-amber-500" />
          <h1 className="text-lg font-semibold">This link has expired</h1>
          <p className="mt-1 text-sm text-zinc-500">The owner set an expiry date or click limit that has been reached.</p>
        </div>
      </div>
    )
  }

  const seller = data.seller
  const hasSeller = seller && (seller.title || seller.price_bdt != null || seller.description || seller.bkash_number || seller.whatsapp_number)
  const waNumber = digitsOnly(seller?.whatsapp_number)
  const waText = seller?.title
    ? `Hi, I want to order "${seller.title}"${seller.price_bdt != null ? ` (৳${seller.price_bdt})` : ''}.`
    : 'Hi, I want to order this product.'
  const visitUrl = redirectUrlFor(code)

  return (
    <div className="min-h-screen bg-zinc-50 px-4 py-10">
      <div className="mx-auto w-full max-w-lg">
        <div className="mb-5 flex items-center justify-center gap-2 text-zinc-900">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-white">
            <Link2 size={17} />
          </span>
          <span className="text-lg font-semibold tracking-tight">Urlquo</span>
        </div>

        {hasSeller ? (
          <div className="card overflow-hidden">
            <div className="border-b border-zinc-100 bg-emerald-50/60 px-6 py-4">
              <p className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-emerald-700">
                <Store size={13} /> Seller page
              </p>
              <h1 className="mt-1 text-xl font-semibold leading-snug">{seller.title || 'Product'}</h1>
              {seller.price_bdt != null && (
                <p className="mt-1 font-mono text-2xl font-semibold tabular-nums text-emerald-700">
                  ৳{Number(seller.price_bdt).toLocaleString()}
                </p>
              )}
            </div>
            <div className="space-y-4 px-6 py-5">
              {seller.description && <p className="text-sm leading-relaxed text-zinc-600">{seller.description}</p>}

              {seller.bkash_number && (
                <div className="rounded-lg border border-zinc-200 bg-zinc-50 px-4 py-3">
                  <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">Pay via bKash</p>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <span className="font-mono text-base font-medium tabular-nums">{seller.bkash_number}</span>
                    <button
                      type="button"
                      onClick={() => copyBkash(seller.bkash_number)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
                    >
                      {bkashCopied ? <Check size={13} className="text-emerald-600" /> : <Copy size={13} />}
                      {bkashCopied ? 'Copied' : 'Copy number'}
                    </button>
                  </div>
                  <p className="mt-1 text-xs text-zinc-400">Send money to this bKash number, then confirm on WhatsApp.</p>
                </div>
              )}

              {waNumber && (
                <a
                  href={`https://wa.me/${waNumber}?text=${encodeURIComponent(waText)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
                >
                  <MessageCircle size={16} /> Order on WhatsApp
                </a>
              )}

              <a
                href={visitUrl}
                className="btn-secondary w-full"
              >
                <ExternalLink size={15} /> Visit link
              </a>
            </div>
          </div>
        ) : (
          <div className="card p-8 text-center">
            <span className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
              <Link2 size={22} />
            </span>
            <h1 className="text-lg font-semibold">Short link</h1>
            <p className="mt-1 break-all font-mono text-sm text-zinc-500">{visitUrl}</p>
            <a href={visitUrl} className="btn-primary mt-5 w-full">
              <ExternalLink size={15} /> Visit link
            </a>
          </div>
        )}
      </div>
    </div>
  )
}
