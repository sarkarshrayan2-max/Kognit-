import { useEffect, useState } from 'react'
import AdminNav from '../../components/admin/AdminNav'
import { apiFetch } from '../../lib/api'

export default function ActivityPage() {
  const [tab, setTab] = useState('activity')
  const [activity, setActivity] = useState([])
  const [disclosure, setDisclosure] = useState('')
  const [logs, setLogs] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    const load = async () => {
      setError('')
      const path = tab === 'activity' ? '/management/activity' : '/management/audit-logs'
      const res = await apiFetch(path, {}, 'admin')
      const data = await res.json().catch(() => ({}))
      if (!res.ok) return setError(data.detail || 'Could not load records.')
      if (tab === 'activity') {
        setActivity(data.activity || [])
        setDisclosure(data.disclosure || '')
      } else {
        setLogs(data.logs || [])
      }
    }
    load()
  }, [tab])

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold">Activity & Audit Trail</h1>
          <div className="flex gap-2">
            <button onClick={() => setTab('activity')} className={`px-3 py-1.5 rounded-lg text-[13px] ${tab === 'activity' ? 'bg-teal-700 text-white' : 'border border-stone-300'}`}>
              Student Activity
            </button>
            <button onClick={() => setTab('audit')} className={`px-3 py-1.5 rounded-lg text-[13px] ${tab === 'audit' ? 'bg-teal-700 text-white' : 'border border-stone-300'}`}>
              Audit Logs
            </button>
          </div>
        </div>
        {disclosure && tab === 'activity' && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[12px]">
            {disclosure}
          </div>
        )}
        {error && <div className="p-3 rounded-lg bg-red-50 text-red-700 text-[13px]">{error}</div>}

        <div className="overflow-x-auto rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900">
          {tab === 'activity' ? (
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-stone-200 text-stone-500">
                <tr>
                  <th className="p-3">Time</th>
                  <th className="p-3">Student</th>
                  <th className="p-3">Course</th>
                  <th className="p-3">Question</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {activity.length === 0 ? (
                  <tr><td colSpan={4} className="p-6 text-center text-stone-400">No recent activity.</td></tr>
                ) : (
                  activity.map((item) => (
                    <tr key={item.message_id}>
                      <td className="p-3 text-[12px] text-stone-500">{new Date(item.created_at).toLocaleString()}</td>
                      <td className="p-3">{item.user_email}</td>
                      <td className="p-3 font-medium">{item.course_code || '-'}</td>
                      <td className="p-3">{item.question}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          ) : (
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-stone-200 text-stone-500">
                <tr>
                  <th className="p-3">Time</th>
                  <th className="p-3">Action</th>
                  <th className="p-3">Actor Role</th>
                  <th className="p-3">Outcome</th>
                  <th className="p-3">Resource</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {logs.length === 0 ? (
                  <tr><td colSpan={5} className="p-6 text-center text-stone-400">No audit records yet.</td></tr>
                ) : (
                  logs.map((r) => (
                    <tr key={r.id}>
                      <td className="p-3 text-[12px] text-stone-500">{new Date(r.created_at).toLocaleString()}</td>
                      <td className="p-3 font-mono text-[12px]">{r.action}</td>
                      <td className="p-3">{r.actor_role || '-'}</td>
                      <td className="p-3">{r.outcome}</td>
                      <td className="p-3 text-[12px] text-stone-500">{r.target_resource || '-'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          )}
        </div>
      </main>
    </div>
  )
}
