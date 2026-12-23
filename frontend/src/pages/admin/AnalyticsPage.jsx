import { useEffect, useState } from 'react'
import AdminNav from '../../components/admin/AdminNav'
import { apiFetch } from '../../lib/api'

export default function AnalyticsPage() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    apiFetch('/management/analytics', {}, 'admin')
      .then(async (res) => {
        const json = await res.json().catch(() => ({}))
        if (!res.ok) throw new Error(json.detail || 'Failed loading analytics.')
        setData(json)
      })
      .catch((err) => setError(err.message))
  }, [])

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-5">
        <h1 className="text-xl font-semibold">Institutional Analytics</h1>
        {error && <div className="p-3 rounded-lg bg-red-50 text-red-700 text-[13px]">{error}</div>}
        {data && (
          <>
            {data.scope === 'institution' && (
              <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                {[
                  ['Total Users', data.total_users],
                  ['Active Users', data.active_users],
                  ['Suspended', data.suspended_users],
                  ['DAU / MAU', `${data.daily_active_users} / ${data.monthly_active_users}`],
                  ['Unanswered', data.unanswered_count],
                ].map(([label, val]) => (
                  <div key={label} className="p-4 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900">
                    <div className="text-[12px] text-stone-500">{label}</div>
                    <div className="text-2xl font-semibold mt-1">{val}</div>
                  </div>
                ))}
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-4">
              <section className="p-4 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900">
                <h2 className="text-sm font-semibold mb-3">Questions by Subject</h2>
                {(data.questions_by_subject || []).length === 0 ? (
                  <div className="text-[13px] text-stone-400">No question data yet.</div>
                ) : (
                  <ul className="space-y-2 text-[13px]">
                    {data.questions_by_subject.map((row) => (
                      <li key={row.course_code} className="flex justify-between">
                        <span>{row.course_code}</span>
                        <strong>{row.count}</strong>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {data.usage_totals && (
                <section className="p-4 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 space-y-2 text-[13px]">
                  <h2 className="text-sm font-semibold mb-3">AI Usage & Estimated Cost</h2>
                  <div className="flex justify-between"><span>Total Requests</span><strong>{data.usage_totals.requests}</strong></div>
                  <div className="flex justify-between"><span>Estimated Tokens</span><strong>{data.usage_totals.tokens}</strong></div>
                  <div className="flex justify-between"><span>Estimated Cost (USD)</span><strong>${data.usage_totals.estimated_cost_usd}</strong></div>
                </section>
              )}
            </div>
          </>
        )}
      </main>
    </div>
  )
}
