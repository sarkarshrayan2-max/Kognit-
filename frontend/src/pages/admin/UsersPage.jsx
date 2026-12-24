import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, RefreshCw, Search, ShieldAlert, CheckCircle2 } from 'lucide-react'
import AdminNav from '../../components/admin/AdminNav'
import { apiFetch } from '../../lib/api'

const ROLES = ['super_admin', 'admin', 'teacher', 'student']
const STATUSES = ['active', 'suspended', 'pending_approval', 'deactivated']

export default function UsersPage() {
  const [users, setUsers] = useState([])
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'student' })

  const loadUsers = async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams()
      if (search.trim()) params.set('search', search.trim())
      if (roleFilter) params.set('role', roleFilter)
      if (statusFilter) params.set('account_status', statusFilter)
      const res = await apiFetch(`/management/users?${params.toString()}`, {}, 'admin')
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.detail || 'Failed loading users.')
      setUsers(data.users || [])
      setTotal(data.total || 0)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadUsers()
  }, [roleFilter, statusFilter])

  const handleCreate = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    const res = await apiFetch(
      '/management/users',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      },
      'admin'
    )
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      setError(data.detail || 'Could not create user.')
      return
    }
    setNotice(`Created ${data.email} (${data.role}).`)
    setForm({ name: '', email: '', password: '', role: 'student' })
    setShowCreate(false)
    loadUsers()
  }

  const handleSuspend = async (userId) => {
    setError('')
    setNotice('')
    const reason = window.prompt('Enter suspension reason:')
    if (!reason || reason.trim().length < 3) return
    const res = await apiFetch(
      `/management/suspensions/${userId}/suspend`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: reason.trim() }),
      },
      'admin'
    )
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      setError(data.detail || 'Suspension failed.')
      return
    }
    setNotice(`Suspended ${data.email}.`)
    loadUsers()
  }

  const handleReactivate = async (userId, previousStatus) => {
    setError('')
    setNotice('')
    const res = await apiFetch(`/management/suspensions/${userId}/reactivate`, { method: 'POST' }, 'admin')
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      setError(data.detail || (previousStatus === 'pending_approval' ? 'Approval failed.' : 'Reactivation failed.'))
      return
    }
    const verb = previousStatus === 'pending_approval' ? 'Approved' : 'Reactivated'
    setNotice(`${verb} ${data.email}.`)
    loadUsers()
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">User Management</h1>
            <p className="text-[13px] text-stone-500">{total} total accounts</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowCreate((v) => !v)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 text-white text-[13px] font-medium"
            >
              <Plus className="w-4 h-4" /> Create user
            </button>
            <button
              onClick={loadUsers}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900 text-[13px]"
            >
              <RefreshCw className="w-4 h-4" /> Refresh
            </button>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg border border-red-200 bg-red-50 text-red-700 text-[13px] flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0" /> {error}
          </div>
        )}
        {notice && (
          <div className="p-3 rounded-lg border border-teal-200 bg-teal-50 text-teal-800 text-[13px] flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" /> {notice}
          </div>
        )}

        {showCreate && (
          <form onSubmit={handleCreate} className="p-4 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 grid sm:grid-cols-5 gap-3">
            <input
              required
              placeholder="Name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="px-3 py-2 rounded-lg border border-stone-300 dark:border-stone-700 bg-transparent text-[13px]"
            />
            <input
              required
              type="email"
              placeholder="Email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="px-3 py-2 rounded-lg border border-stone-300 dark:border-stone-700 bg-transparent text-[13px]"
            />
            <input
              required
              type="password"
              placeholder="Password (8+ chars)"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="px-3 py-2 rounded-lg border border-stone-300 dark:border-stone-700 bg-transparent text-[13px]"
            />
            <select
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
              className="px-3 py-2 rounded-lg border border-stone-300 dark:border-stone-700 bg-transparent text-[13px]"
            >
              {ROLES.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
            <button type="submit" className="px-4 py-2 rounded-lg bg-teal-700 text-white text-[13px] font-medium">
              Save user
            </button>
          </form>
        )}

        <div className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-stone-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadUsers()}
              placeholder="Search name or email..."
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900 text-[13px]"
            />
          </div>
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="px-3 py-2 rounded-lg border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900 text-[13px]"
          >
            <option value="">All roles</option>
            {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-lg border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900 text-[13px]"
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <button onClick={loadUsers} className="px-3 py-2 rounded-lg bg-stone-900 text-white text-[13px]">
            Filter
          </button>
        </div>

        <div className="overflow-x-auto rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-stone-200 dark:border-stone-800 text-stone-500">
              <tr>
                <th className="p-3">User</th>
                <th className="p-3">Role</th>
                <th className="p-3">Status</th>
                <th className="p-3">Last Login</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 dark:divide-stone-800">
              {loading ? (
                <tr><td colSpan={5} className="p-6 text-center text-stone-400">Loading users...</td></tr>
              ) : users.length === 0 ? (
                <tr><td colSpan={5} className="p-6 text-center text-stone-400">No users found.</td></tr>
              ) : (
                users.map((u) => (
                  <tr key={u.id}>
                    <td className="p-3">
                      <Link to={`/admin/users/${u.id}`} className="font-medium text-teal-700 dark:text-teal-400 hover:underline">
                        {u.name || u.email}
                      </Link>
                      <div className="text-[12px] text-stone-500">{u.email}</div>
                    </td>
                    <td className="p-3 uppercase text-[11px] font-semibold tracking-wide">{u.role}</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                        u.account_status === 'active'
                          ? 'bg-emerald-50 text-emerald-700'
                          : u.account_status === 'suspended'
                          ? 'bg-red-50 text-red-700'
                          : u.account_status === 'deactivated'
                          ? 'bg-stone-100 text-stone-600'
                          : 'bg-amber-50 text-amber-700'
                      }`}>
                        {u.account_status}
                      </span>
                    </td>
                    <td className="p-3 text-stone-500 text-[12px]">
                      {u.last_login_at ? new Date(u.last_login_at).toLocaleString() : 'Never'}
                    </td>
                    <td className="p-3 text-right space-x-2 whitespace-nowrap">
                      <Link to={`/admin/users/${u.id}`} className="text-[12px] text-stone-600 hover:underline">
                        Details
                      </Link>
                      {u.account_status === 'pending_approval' && (
                        <button
                          onClick={() => handleReactivate(u.id, u.account_status)}
                          className="text-[12px] font-medium text-emerald-700 hover:underline"
                        >
                          Approve
                        </button>
                      )}
                      {(u.account_status === 'suspended' || u.account_status === 'deactivated') && (
                        <button
                          onClick={() => handleReactivate(u.id, u.account_status)}
                          className="text-[12px] text-teal-700 hover:underline"
                        >
                          Reactivate
                        </button>
                      )}
                      {(u.account_status === 'active' || u.account_status === 'pending_approval') && (
                        <button onClick={() => handleSuspend(u.id)} className="text-[12px] text-red-600 hover:underline">
                          Suspend
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  )
}
