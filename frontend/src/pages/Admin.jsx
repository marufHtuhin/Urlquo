import { Fragment, useCallback, useEffect, useMemo, useState } from 'react'
import {
  ChevronDown, ChevronLeft, ChevronRight, Link2, MousePointerClick,
  RefreshCw, Search, Users,
} from 'lucide-react'
import {
  apiErrorMessage, deleteAdminUser, formatDate, getAdminStats, getAdminUser,
  listAdminLinks, listAdminUsers, normalizeList, shortUrlFor, updateAdminUser,
} from '../lib/api'
import { useAuth } from '../context/AuthContext'
import Header from '../components/Header'
import ConfirmDialog from '../components/ConfirmDialog'
import ErrorBox from '../components/ErrorBox'
import CopyButton from '../components/CopyButton'

const PAGE_SIZE = 15

function UserStatusBadge({ isActive }) {
  return isActive ? (
    <span className="badge border-emerald-200 bg-emerald-50 text-emerald-700">
      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-600" />
      Active
    </span>
  ) : (
    <span className="badge border-zinc-200 bg-zinc-100 text-zinc-500">
      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-zinc-400" />
      Deactivated
    </span>
  )
}

function Pagination({ page, pageSize, total, onPageChange }) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  return (
    <div className="flex items-center justify-between px-4 py-3 text-sm text-zinc-500">
      <span>
        Page {page} of {pages} · {total} total
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn-secondary !px-2.5 !py-1.5"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Previous page"
        >
          <ChevronLeft size={15} />
        </button>
        <button
          type="button"
          className="btn-secondary !px-2.5 !py-1.5"
          disabled={page >= pages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Next page"
        >
          <ChevronRight size={15} />
        </button>
      </div>
    </div>
  )
}

function SkeletonRows({ rows = 5 }) {
  return (
    <div className="animate-pulse space-y-3 p-4">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-5 rounded bg-zinc-200" />
      ))}
    </div>
  )
}

export default function Admin() {
  const { user: currentUser } = useAuth()
  const [tab, setTab] = useState('users')

  // ---- Stats ----
  const [stats, setStats] = useState(null)
  const [statsLoading, setStatsLoading] = useState(true)
  const [statsError, setStatsError] = useState('')

  const loadStats = useCallback(async () => {
    setStatsLoading(true)
    setStatsError('')
    try {
      setStats(await getAdminStats())
    } catch (err) {
      setStatsError(apiErrorMessage(err, 'Could not load stats.'))
    } finally {
      setStatsLoading(false)
    }
  }, [])

  useEffect(() => { loadStats() }, [loadStats])

  // ---- Users tab ----
  const [users, setUsers] = useState([])
  const [userTotal, setUserTotal] = useState(0)
  const [usersPage, setUsersPage] = useState(1)
  const [usersLoading, setUsersLoading] = useState(true)
  const [usersError, setUsersError] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [query, setQuery] = useState('')
  const [expandedId, setExpandedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [toggleTarget, setToggleTarget] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState('')

  // Debounce the search input so we don't query on every keystroke.
  useEffect(() => {
    const t = setTimeout(() => {
      setQuery(searchInput.trim())
      setUsersPage(1)
    }, 350)
    return () => clearTimeout(t)
  }, [searchInput])

  const loadUsers = useCallback(async () => {
    setUsersLoading(true)
    setUsersError('')
    try {
      const data = await listAdminUsers({
        skip: (usersPage - 1) * PAGE_SIZE,
        limit: PAGE_SIZE,
        ...(query ? { q: query } : {}),
      })
      const { items, total } = normalizeList(data)
      setUsers(items)
      setUserTotal(total)
    } catch (err) {
      setUsersError(apiErrorMessage(err, 'Could not load users.'))
    } finally {
      setUsersLoading(false)
    }
  }, [usersPage, query])

  useEffect(() => { loadUsers() }, [loadUsers])

  // ---- Links tab ----
  const [links, setLinks] = useState([])
  const [linkTotal, setLinkTotal] = useState(0)
  const [linksPage, setLinksPage] = useState(1)
  const [linksLoading, setLinksLoading] = useState(false)
  const [linksError, setLinksError] = useState('')
  const [filterUserId, setFilterUserId] = useState('')
  // Dropdown options are fetched lazily the first time the links tab opens.
  const [userOptions, setUserOptions] = useState(null)
  useEffect(() => {
    if (tab !== 'links' || userOptions) return
    let cancelled = false
    listAdminUsers({ skip: 0, limit: 100 })
      .then((data) => {
        if (!cancelled) setUserOptions(normalizeList(data).items)
      })
      .catch(() => {
        if (!cancelled) setUserOptions([])
      })
    return () => {
      cancelled = true
    }
  }, [tab, userOptions])

  const loadLinks = useCallback(async () => {
    setLinksLoading(true)
    setLinksError('')
    try {
      const data = await listAdminLinks({
        skip: (linksPage - 1) * PAGE_SIZE,
        limit: PAGE_SIZE,
        ...(filterUserId ? { user_id: filterUserId } : {}),
      })
      const { items, total } = normalizeList(data)
      setLinks(items)
      setLinkTotal(total)
    } catch (err) {
      setLinksError(apiErrorMessage(err, 'Could not load links.'))
    } finally {
      setLinksLoading(false)
    }
  }, [linksPage, filterUserId])

  useEffect(() => {
    if (tab === 'links') loadLinks()
  }, [tab, loadLinks])

  const refreshAll = () => {
    loadStats()
    loadUsers()
    if (tab === 'links') loadLinks()
  }

  async function handleToggleDetail(u) {
    if (expandedId === u.id) {
      setExpandedId(null)
      setDetail(null)
      return
    }
    setExpandedId(u.id)
    setDetail(null)
    setDetailLoading(true)
    try {
      setDetail(await getAdminUser(u.id))
    } catch (err) {
      setActionError(apiErrorMessage(err, 'Could not load user details.'))
      setExpandedId(null)
    } finally {
      setDetailLoading(false)
    }
  }

  async function handleToggleActive() {
    if (!toggleTarget) return
    setActionLoading(true)
    setActionError('')
    try {
      const updated = await updateAdminUser(toggleTarget.id, {
        is_active: !toggleTarget.is_active,
      })
      setToggleTarget(null)
      loadUsers()
      loadStats()
      // Keep the open detail row in sync if it shows this user.
      if (expandedId === toggleTarget.id) {
        try {
          setDetail(await getAdminUser(toggleTarget.id))
        } catch {
          // Detail refresh failed; the list refresh above covers the change.
        }
      }
      return updated
    } catch (err) {
      setActionError(apiErrorMessage(err, 'Could not update user.'))
    } finally {
      setActionLoading(false)
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return
    setActionLoading(true)
    setActionError('')
    try {
      await deleteAdminUser(deleteTarget.id)
      setDeleteTarget(null)
      if (expandedId === deleteTarget.id) {
        setExpandedId(null)
        setDetail(null)
      }
      loadUsers()
      loadStats()
      if (tab === 'links') loadLinks()
    } catch (err) {
      setActionError(apiErrorMessage(err, 'Could not delete user.'))
    } finally {
      setActionLoading(false)
    }
  }

  // The API rejects changes to yourself or another admin — disable those
  // actions in the UI too, with the reason on hover.
  const isProtected = (u) => u.id === currentUser?.id || u.is_admin
  const protectedTitle = (u) =>
    u.id === currentUser?.id
      ? 'You cannot change your own account here'
      : 'Admin accounts cannot be changed here'

  const statItems = useMemo(
    () => [
      { title: 'Total users', value: stats?.total_users ?? '—', subtitle: 'Registered accounts' },
      { title: 'Total links', value: stats?.total_links ?? '—', subtitle: 'Across all users' },
      { title: 'Total clicks', value: stats?.total_clicks ?? '—', subtitle: 'All short links' },
    ],
    [stats],
  )

  return (
    <div className="min-h-screen">
      <Header />
      <main className="mx-auto max-w-5xl px-4 py-6">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Admin</h1>
            <p className="mt-1 text-sm text-zinc-500">Users and links across the platform.</p>
          </div>
          <div className="flex items-center gap-2">
            <div
              className="flex rounded-lg border border-zinc-200 bg-zinc-100 p-0.5"
              role="tablist"
              aria-label="Admin view"
            >
              <button
                type="button"
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${tab === 'users' ? 'bg-white text-zinc-900 shadow-sm' : 'text-zinc-500 hover:text-zinc-900'}`}
                onClick={() => setTab('users')}
                role="tab"
                aria-selected={tab === 'users'}
              >
                Users
              </button>
              <button
                type="button"
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${tab === 'links' ? 'bg-white text-zinc-900 shadow-sm' : 'text-zinc-500 hover:text-zinc-900'}`}
                onClick={() => setTab('links')}
                role="tab"
                aria-selected={tab === 'links'}
              >
                All links
              </button>
            </div>
            <button type="button" className="btn-secondary" onClick={refreshAll} disabled={statsLoading}>
              <RefreshCw size={15} className={statsLoading ? 'animate-spin' : ''} />
              Refresh
            </button>
          </div>
        </div>

        {/* Stats row */}
        <ErrorBox message={statsError} />
        <div className="mb-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
          {statItems.map((s) => (
            <div key={s.title} className="card p-4">
              <p className="text-sm text-zinc-500">{s.title}</p>
              <p className="mt-1 font-mono text-2xl font-semibold tabular-nums text-zinc-900">
                {statsLoading && !stats ? '…' : s.value}
              </p>
              <p className="mt-0.5 text-xs text-zinc-400">{s.subtitle}</p>
            </div>
          ))}
        </div>

        <ErrorBox message={actionError} />

        {tab === 'users' ? (
          <div>
            <div className="mb-4">
              <div className="relative max-w-md">
                <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-zinc-400" />
                <input
                  type="search"
                  className="input pl-9"
                  placeholder="Search users by email…"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  aria-label="Search users by email"
                />
              </div>
            </div>

            <div className="card">
              {usersLoading && users.length === 0 ? (
                <SkeletonRows rows={5} />
              ) : usersError ? (
                <div className="p-4">
                  <ErrorBox message={usersError} />
                  <button type="button" className="btn-secondary mt-3" onClick={loadUsers}>Retry</button>
                </div>
              ) : users.length === 0 ? (
                <div className="flex flex-col items-center px-6 py-14 text-center">
                  <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                    <Users size={22} />
                  </span>
                  <p className="font-medium">{query ? 'No users match this search' : 'No users yet'}</p>
                  <p className="mt-1 max-w-sm text-sm text-zinc-500">
                    {query ? 'Try a different email search.' : 'Registered users will appear here.'}
                  </p>
                  {query && (
                    <button
                      type="button"
                      className="btn-secondary mt-4"
                      onClick={() => {
                        setSearchInput('')
                        setQuery('')
                        setUsersPage(1)
                      }}
                    >
                      Clear search
                    </button>
                  )}
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse">
                      <thead>
                        <tr className="border-b border-zinc-100 text-left text-xs font-medium uppercase tracking-wider text-zinc-400">
                          <th className="px-4 py-3">Email</th>
                          <th className="px-4 py-3">Status</th>
                          <th className="px-4 py-3">Role</th>
                          <th className="px-4 py-3">Links</th>
                          <th className="px-4 py-3">Clicks</th>
                          <th className="px-4 py-3">Created</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100 text-sm">
                        {users.map((u) => (
                          <Fragment key={u.id}>
                            <tr className="hover:bg-zinc-50/60">
                              <td className="max-w-60 truncate px-4 py-3 font-medium text-zinc-900" title={u.email}>
                                {u.email}
                              </td>
                              <td className="px-4 py-3">
                                <UserStatusBadge isActive={u.is_active} />
                              </td>
                              <td className="px-4 py-3">
                                {u.is_admin ? (
                                  <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">Admin</span>
                                ) : (
                                  <span className="text-zinc-400">—</span>
                                )}
                              </td>
                              <td className="px-4 py-3 tabular-nums">{u.link_count ?? '—'}</td>
                              <td className="px-4 py-3 tabular-nums">{u.click_count ?? '—'}</td>
                              <td className="whitespace-nowrap px-4 py-3 text-zinc-500">{formatDate(u.created_at)}</td>
                              <td className="px-4 py-3">
                                <div className="flex items-center justify-end gap-3 whitespace-nowrap">
                                  <button
                                    type="button"
                                    className="inline-flex items-center gap-1 font-medium text-zinc-700 hover:text-zinc-900 hover:underline"
                                    onClick={() => handleToggleDetail(u)}
                                    aria-expanded={expandedId === u.id}
                                  >
                                    View
                                    <ChevronDown size={15} className={`transition-transform ${expandedId === u.id ? 'rotate-180' : ''}`} />
                                  </button>
                                  <button
                                    type="button"
                                    className="font-medium text-zinc-700 hover:text-zinc-900 hover:underline disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:no-underline"
                                    onClick={() => setToggleTarget(u)}
                                    disabled={isProtected(u)}
                                    title={isProtected(u) ? protectedTitle(u) : undefined}
                                  >
                                    {u.is_active ? 'Deactivate' : 'Activate'}
                                  </button>
                                  <button
                                    type="button"
                                    className="font-medium text-red-600 hover:text-red-700 hover:underline disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:no-underline"
                                    onClick={() => setDeleteTarget(u)}
                                    disabled={isProtected(u)}
                                    title={isProtected(u) ? protectedTitle(u) : undefined}
                                  >
                                    Delete
                                  </button>
                                </div>
                              </td>
                            </tr>
                            {expandedId === u.id && (
                              <tr key={`${u.id}-detail`} className="bg-zinc-50/60">
                                <td colSpan={7} className="px-4 py-4">
                                  {detailLoading || !detail ? (
                                    <SkeletonRows rows={2} />
                                  ) : (
                                    <div>
                                      <p className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                                        {detail.email} — {detail.link_count ?? (detail.links?.length ?? 0)} link
                                        {(detail.link_count ?? detail.links?.length ?? 0) === 1 ? '' : 's'} ·{' '}
                                        {detail.click_count ?? 0} clicks
                                      </p>
                                      {detail.links?.length ? (
                                        <ul className="mt-3 divide-y divide-zinc-100 rounded-lg border border-zinc-200 bg-white">
                                          {detail.links.map((l) => {
                                            const short = shortUrlFor(l.code)
                                            return (
                                              <li key={l.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
                                                <div className="min-w-0">
                                                  <p className="flex items-center gap-2 truncate font-mono text-sm font-medium text-emerald-700" title={short}>
                                                    {short.replace(/^https?:\/\//, '')}
                                                    <CopyButton text={short} />
                                                  </p>
                                                  <p className="mt-0.5 block max-w-md truncate text-xs text-zinc-500" title={l.url}>
                                                    {l.url}
                                                  </p>
                                                </div>
                                                <div className="flex items-center gap-2">
                                                  <span className="badge border-zinc-200 bg-zinc-50 text-zinc-600">
                                                    <MousePointerClick size={12} />
                                                    <span className="font-mono tabular-nums">{l.click_count ?? 0}</span>&nbsp;clicks
                                                  </span>
                                                  <span className="text-xs text-zinc-400">{formatDate(l.created_at)}</span>
                                                </div>
                                              </li>
                                            )
                                          })}
                                        </ul>
                                      ) : (
                                        <p className="mt-3 text-sm text-zinc-500">This user has no links yet.</p>
                                      )}
                                    </div>
                                  )}
                                </td>
                              </tr>
                            )}
                          </Fragment>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <div className="border-t border-zinc-100">
                    <Pagination page={usersPage} pageSize={PAGE_SIZE} total={userTotal} onPageChange={setUsersPage} />
                  </div>
                </>
              )}
            </div>
          </div>
        ) : (
          <div>
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <select
                value={filterUserId}
                onChange={(e) => {
                  setFilterUserId(e.target.value)
                  setLinksPage(1)
                }}
                className="input !w-auto max-w-xs"
                aria-label="Filter by user"
              >
                <option value="">All users</option>
                {(userOptions || []).map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.email}
                  </option>
                ))}
              </select>
              {filterUserId && (
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => {
                    setFilterUserId('')
                    setLinksPage(1)
                  }}
                >
                  Clear filter
                </button>
              )}
            </div>

            <div className="card">
              {linksLoading && links.length === 0 ? (
                <SkeletonRows rows={5} />
              ) : linksError ? (
                <div className="p-4">
                  <ErrorBox message={linksError} />
                  <button type="button" className="btn-secondary mt-3" onClick={loadLinks}>Retry</button>
                </div>
              ) : links.length === 0 ? (
                <div className="flex flex-col items-center px-6 py-14 text-center">
                  <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                    <Link2 size={22} />
                  </span>
                  <p className="font-medium">{filterUserId ? 'No links for this user' : 'No links yet'}</p>
                  <p className="mt-1 max-w-sm text-sm text-zinc-500">
                    {filterUserId ? 'This user has not created any links.' : 'Links created by any user will appear here.'}
                  </p>
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse">
                      <thead>
                        <tr className="border-b border-zinc-100 text-left text-xs font-medium uppercase tracking-wider text-zinc-400">
                          <th className="px-4 py-3">Short link</th>
                          <th className="px-4 py-3">Target URL</th>
                          <th className="px-4 py-3">Owner</th>
                          <th className="px-4 py-3">Clicks</th>
                          <th className="px-4 py-3">Created</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-100 text-sm">
                        {links.map((l) => {
                          const short = shortUrlFor(l.code)
                          return (
                            <tr key={l.id} className="hover:bg-zinc-50/60">
                              <td className="max-w-60 px-4 py-3">
                                <span className="flex items-center gap-2 truncate font-mono font-medium text-emerald-700" title={short}>
                                  {short.replace(/^https?:\/\//, '')}
                                  <CopyButton text={short} />
                                </span>
                              </td>
                              <td className="max-w-xs px-4 py-3">
                                <span className="block truncate font-mono text-xs text-zinc-500" title={l.url}>
                                  {l.url}
                                </span>
                              </td>
                              <td className="max-w-60 truncate px-4 py-3" title={l.owner_email || l.user_email}>
                                {l.owner_email || l.user_email || '—'}
                              </td>
                              <td className="px-4 py-3 tabular-nums">{l.click_count ?? 0}</td>
                              <td className="whitespace-nowrap px-4 py-3 text-zinc-500">{formatDate(l.created_at)}</td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="border-t border-zinc-100">
                    <Pagination page={linksPage} pageSize={PAGE_SIZE} total={linkTotal} onPageChange={setLinksPage} />
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </main>

      <ConfirmDialog
        open={!!toggleTarget}
        title={toggleTarget?.is_active ? `Deactivate ${toggleTarget?.email}?` : `Activate ${toggleTarget?.email}?`}
        message={
          toggleTarget?.is_active
            ? 'This user will be unable to sign in until reactivated. Their links and data are kept.'
            : 'This user will be able to sign in again.'
        }
        confirmLabel={toggleTarget?.is_active ? 'Deactivate' : 'Activate'}
        loading={actionLoading}
        onConfirm={handleToggleActive}
        onCancel={() => setToggleTarget(null)}
      />

      <ConfirmDialog
        open={!!deleteTarget}
        title={`Delete ${deleteTarget?.email}?`}
        message="This permanently deletes the user and ALL of their data — links, click history, and settings. This cannot be undone."
        confirmLabel="Delete user"
        danger
        loading={actionLoading}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
