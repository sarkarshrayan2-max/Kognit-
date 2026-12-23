import { useEffect, useState } from 'react'
import AdminNav from '../../components/admin/AdminNav'
import { apiFetch } from '../../lib/api'

export default function AttendancePage() {
  const [batches, setBatches] = useState([])
  const [records, setRecords] = useState([])
  const [policy, setPolicy] = useState(null)
  const [file, setFile] = useState(null)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  const load = async () => {
    const [bRes, rRes, pRes] = await Promise.all([
      apiFetch('/management/attendance/batches', {}, 'admin'),
      apiFetch('/management/attendance/records?limit=50', {}, 'admin'),
      apiFetch('/management/attendance/policy', {}, 'admin'),
    ])
    if (bRes.ok) setBatches((await bRes.json()).batches || [])
    if (rRes.ok) setRecords((await rRes.json()).records || [])
    if (pRes.ok) setPolicy(await pRes.json())
  }

  useEffect(() => {
    load()
  }, [])

  const handleImport = async (e) => {
    e.preventDefault()
    if (!file) return
    setError('')
    setStatus('')
    const fd = new FormData()
    fd.append('file', file)
    const res = await apiFetch('/management/attendance/import', { method: 'POST', body: fd }, 'admin')
    const data = await res.json().catch(() => ({}))
    if (!res.ok) return setError(data.detail || 'CSV import failed.')
    setStatus(`Imported ${data.rows_imported}, skipped ${data.rows_skipped}, failed ${data.rows_failed}.`)
    setFile(null)
    load()
  }

  const handlePolicySave = async (e) => {
    e.preventDefault()
    setError('')
    setStatus('')
    const res = await apiFetch(
      '/management/attendance/policy',
      {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(policy),
      },
      'admin'
    )
    const data = await res.json().catch(() => ({}))
    if (!res.ok) return setError(data.detail || 'Policy update failed (super_admin required).')
    setStatus('Attendance policy updated.')
    setPolicy(data)
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-5">
        <h1 className="text-xl font-semibold">Attendance Management</h1>
        {error && <div className="p-3 rounded-lg bg-red-50 text-red-700 text-[13px]">{error}</div>}
        {status && <div className="p-3 rounded-lg bg-teal-50 text-teal-800 text-[13px]">{status}</div>}

        <div className="grid md:grid-cols-2 gap-4">
          <form onSubmit={handleImport} className="p-4 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 space-y-3">
            <h2 className="text-sm font-semibold">Import Attendance CSV</h2>
            <p className="text-[12px] text-stone-500">Required columns: <code>email,course_code,date,status</code> (present | absent | late | excused)</p>
            <input type="file" accept=".csv" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-[13px]" />
            <div>
              <button type="submit" disabled={!file} className="px-4 py-2 rounded-lg bg-teal-700 text-white text-[13px] disabled:opacity-50">
                Upload CSV
              </button>
            </div>
          </form>

          {policy && (
            <form onSubmit={handlePolicySave} className="p-4 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 space-y-3">
              <h2 className="text-sm font-semibold">Attendance Policy (super_admin)</h2>
              <div className="grid grid-cols-2 gap-2 text-[12.5px]">
                <label>Normal threshold (%)
                  <input type="number" value={policy.normal_threshold} onChange={(e) => setPolicy({ ...policy, normal_threshold: Number(e.target.value) })} className="w-full mt-1 px-2 py-1.5 rounded border border-stone-300" />
                </label>
                <label>Reduced threshold (%)
                  <input type="number" value={policy.reduced_threshold} onChange={(e) => setPolicy({ ...policy, reduced_threshold: Number(e.target.value) })} className="w-full mt-1 px-2 py-1.5 rounded border border-stone-300" />
                </label>
                <label>Reduced quota ratio
                  <input type="number" step="0.1" min="0.1" max="1" value={policy.reduced_quota_ratio} onChange={(e) => setPolicy({ ...policy, reduced_quota_ratio: Number(e.target.value) })} className="w-full mt-1 px-2 py-1.5 rounded border border-stone-300" />
                </label>
                <label>Below threshold action
                  <select value={policy.below_threshold_action} onChange={(e) => setPolicy({ ...policy, below_threshold_action: e.target.value })} className="w-full mt-1 px-2 py-1.5 rounded border border-stone-300">
                    <option value="warning">warning</option>
                    <option value="reduced_quota">reduced_quota</option>
                    <option value="temporary_restriction">temporary_restriction</option>
                    <option value="manual_review">manual_review</option>
                  </select>
                </label>
              </div>
              <button type="submit" className="px-4 py-2 rounded-lg bg-stone-900 text-white text-[13px]">Save policy</button>
            </form>
          )}
        </div>

        <section className="rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-stone-200 text-stone-500">
              <tr><th className="p-3">Date</th><th className="p-3">Student</th><th className="p-3">Course</th><th className="p-3">Status</th></tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {records.length === 0 ? (
                <tr><td colSpan={4} className="p-6 text-center text-stone-400">No attendance records yet.</td></tr>
              ) : (
                records.map((r) => (
                  <tr key={r.id}>
                    <td className="p-3">{r.date}</td>
                    <td className="p-3">{r.student_email}</td>
                    <td className="p-3">{r.course_code}</td>
                    <td className="p-3 capitalize">{r.status}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>
      </main>
    </div>
  )
}
