import axios from 'axios'

/** Base URL of the API, including the trailing "/api" segment. */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api').replace(/\/$/, '')

/** Origin of the backend — short links live here, e.g. https://api.example.com/abc123 */
export const BACKEND_ORIGIN = API_BASE_URL.replace(/\/api$/, '')

/** Full short URL for a link code, served by the backend (302 redirect). */
export function shortUrlFor(code) {
  return `${BACKEND_ORIGIN}/${code}`
}

/** Backend redirect URL for a code, optionally with a password-unlock token. */
export function redirectUrlFor(code, token) {
  const url = shortUrlFor(code)
  return token ? `${url}?token=${encodeURIComponent(token)}` : url
}

const TOKEN_KEY = 'urlquo_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

let unauthorizedHandler = null
export function onUnauthorized(handler) {
  unauthorizedHandler = handler
}

const api = axios.create({ baseURL: API_BASE_URL })

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err?.response?.status === 401) {
      // Exception: a 401 from POST /auth/change-password only means the
      // current password was wrong — the session is still valid, so the
      // token must NOT be cleared and the user must NOT be logged out;
      // the form shows the error instead.
      const requestUrl = err.config?.url || ''
      if (!requestUrl.includes('/auth/change-password')) {
        setToken(null)
        if (unauthorizedHandler) unauthorizedHandler()
      }
    }
    return Promise.reject(err)
  },
)

export default api

/** Extract a human-readable message from an Axios error. */
export function apiErrorMessage(err, fallback = 'Something went wrong. Please try again.') {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  if (err?.response?.data?.message) return err.response.data.message
  if (err?.message) return err.message
  return fallback
}

/** Normalise GET /links which may return {items, total} or a plain array. */
export function normalizeList(data) {
  if (Array.isArray(data)) return { items: data, total: data.length }
  if (data && Array.isArray(data.items)) return { items: data.items, total: data.total ?? data.items.length }
  return { items: [], total: 0 }
}

/** Convert a datetime-local input value to an ISO string (or null when empty). */
export function toIsoOrNull(value) {
  if (!value) return null
  const d = new Date(value)
  return Number.isNaN(d.getTime()) ? null : d.toISOString()
}

/** Convert an ISO timestamp to a datetime-local input value. */
export function toDatetimeLocal(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function formatDate(value) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

export function formatDateTime(value) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

// ---- Auth (password management) ----
export const forgotPassword = (payload) =>
  api.post('/auth/forgot-password', payload).then((r) => r.data)

export const resetPassword = (payload) =>
  api.post('/auth/reset-password', payload).then((r) => r.data)

export const changePassword = (payload) =>
  api.post('/auth/change-password', payload).then((r) => r.data)

// ---- Admin (admin-only endpoints under /api/admin) ----
export const getAdminStats = () => api.get('/admin/stats').then((r) => r.data)

export const listAdminUsers = (params = {}) =>
  api.get('/admin/users', { params }).then((r) => r.data)

export const getAdminUser = (id) => api.get(`/admin/users/${id}`).then((r) => r.data)

export const updateAdminUser = (id, payload) =>
  api.patch(`/admin/users/${id}`, payload).then((r) => r.data)

export const deleteAdminUser = (id) => api.delete(`/admin/users/${id}`)

export const listAdminLinks = (params = {}) =>
  api.get('/admin/links', { params }).then((r) => r.data)
