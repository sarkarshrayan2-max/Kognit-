import { useEffect, useState } from 'react'
import AdminNav from '../../components/admin/AdminNav'
import { apiFetch } from '../../lib/api'

export default function QuotaSettingsPage() {
  const [quotas, setQuotas] = useState([])
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  const load = async () => {
    const res = await apiFetch('/management/quotas/roles', {}, 'admin')
    const data = await res.json().catch(() => ({}))
    if (!res.ok) return setError(data.detail || 'Could not load quotas.')
    setQuotas(data.role_quotas || [])
  }

  useEffect(() => {
    load()
  }, [])

  const updateRow = (role, field, value) => {
    setQuotas((prev) => prev.map((q) => (q.role === role ? { ...q, [field]: Number(value) } : q)))
  }

  const saveRole = async (row) => {
    setError('')
    setStatus('')
    const res = await apiFetch(
      `/management/quotas/roles/${row.role}`,
      {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          per_minute_limit: row.per_minute_limit,
          per_day_limit: row.per_day_limit,
        }),
      },
      'admin'
    )
    const data = await res.json().catch(() => ({}))
    if (!res.ok) return setError(data.detail || 'Quota update failed (super_admin required).')
    setStatus(`Saved quotas for ${row.role}.`)
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-4">
        <h1 className="text-xl font-semibold">Role Quotas</h1>
        <p className="text-[13px] text-stone-500">Editing role-wide quotas requires <code>super_admin</code> privileges.</p>
        {error && <div className="p-3 rounded-lg bg-red-50 text-red-700 text-[13px]">{error}</div>}
        {status && <div className="p-3 rounded-lg bg-teal-50 text-teal-800 text-[13px]">{status}</div>}

        <div className="rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 divide-y divide-stone-100">
          {quotas.map((q) => (
            <div key={q.role} className="p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="font-semibold uppercase text-[12px] w-32">{q.role}</div>
              <label className="text-[12px] flex items-center gap-2">
                /min
                <input type="number" min="1" value={q.per_minute_limit} onChange={(e) => updateRow(q.role, 'per_minute_limit', e.target.value)} className="w-20 px-2 py-1 rounded border border-stone-300" />
              </label>
              <label className="text-[12px] flex items-center gap-2">
                /day
                <input type="number" min="1" value={q.per_day_limit} onChange={(e) => updateRow(q.role, 'per_day_limit', e.target.value)} className="w-24 px-2 py-1 rounded border border-stone-300" />
              </label>
              <button onClick={() => saveRole(q)} className="px-3 py-1.5 rounded-lg bg-teal-700 text-white text-[12.5px]">
                Save
              </button>
            </div>
          ))}
        </div>
      </main>
    </div>
  )
}
