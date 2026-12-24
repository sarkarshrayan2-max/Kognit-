import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import AdminNav from '../../components/admin/AdminNav'
import { apiFetch } from '../../lib/api'

export default function UserDetailsPage() {
  const { userId } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [role, setRole] = useState('')
  const [courseCode, setCourseCode] = useState('')
  const [notice, setNotice] = useState('')

  const load = async () => {
    setError('')
    const res = await apiFetch(`/management/users/${userId}`, {}, 'admin')
    const json = await res.json().catch(() => ({}))
    if (!res.ok) {
      setError(json.detail || 'Could not load user details.')
      return
    }
    setData(json)
    setRole(json.role)
  }

  useEffect(() => {
    load()
  }, [userId])

  const handleSuspend = async () => {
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
    const json = await res.json().catch(() => ({}))
    if (!res.ok) return setError(json.detail || 'Suspension failed.')
    setNotice(`Suspended ${json.email}.`)
    load()
  }

  const handleActivate = async () => {
    setError('')
    setNotice('')
    const wasPending = data?.account_status === 'pending_approval'
    const res = await apiFetch(`/management/suspensions/${userId}/reactivate`, { method: 'POST' }, 'admin')
    const json = await res.json().catch(() => ({}))
    if (!res.ok) return setError(json.detail || (wasPending ? 'Approval failed.' : 'Reactivation failed.'))
    setNotice(`${wasPending ? 'Approved' : 'Reactivated'} ${json.email}.`)
    load()
  }

  const updateRole = async () => {
    setError('')
    setNotice('')
    const res = await apiFetch(
      `/management/roles/${userId}`,
      {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role }),
      },
      'admin'
    )
    const json = await res.json().catch(() => ({}))
    if (!res.ok) return setError(json.detail || 'Role update failed.')
    setNotice(`Role updated to ${json.role}.`)
    load()
  }

  const assignCourse = async (e) => {
    e.preventDefault()
    if (!courseCode.trim()) return
    const res = await apiFetch(
      `/management/users/${userId}/courses`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ course_code: courseCode.trim().toUpperCase() }),
      },
      'admin'
    )
    const json = await res.json().catch(() => ({}))
    if (!res.ok) return setError(json.detail || 'Assignment failed.')
    setCourseCode('')
    setNotice(`Assigned course ${json.course_code}.`)
    load()
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-5">
        <Link to="/admin/users" className="inline-flex items-center gap-1.5 text-[13px] text-teal-700 hover:underline">
          <ArrowLeft className="w-4 h-4" /> Back to users
        </Link>

        {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-[13px]">{error}</div>}
        {notice && <div className="p-3 rounded-lg bg-teal-50 border border-teal-200 text-teal-800 text-[13px]">{notice}</div>}

        {data && (
          <div className="grid md:grid-cols-2 gap-4">
            <section className="p-5 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 space-y-3">
              <h1 className="text-lg font-semibold">{data.name || data.email}</h1>
              <div className="text-[13px] text-stone-500">{data.email}</div>
              <div className="text-[13px]">Status: <strong>{data.account_status}</strong></div>
              <div className="text-[13px]">Email verified: <strong>{data.email_verified ? 'Yes' : 'No'}</strong></div>
              <div className="flex items-center gap-2 pt-2">
                <select value={role} onChange={(e) => setRole(e.target.value)} className="px-3 py-1.5 rounded-lg border border-stone-300 text-[13px]">
                  {['super_admin', 'admin', 'teacher', 'student'].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
                <button onClick={updateRole} className="px-3 py-1.5 rounded-lg bg-teal-700 text-white text-[13px]">
                  Update role
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-2">
                {data.account_status === 'pending_approval' && (
                  <button onClick={handleActivate} className="px-3 py-1.5 rounded-lg bg-emerald-700 text-white text-[13px]">
                    Approve account
                  </button>
                )}
                {(data.account_status === 'suspended' || data.account_status === 'deactivated') && (
                  <button onClick={handleActivate} className="px-3 py-1.5 rounded-lg bg-teal-700 text-white text-[13px]">
                    Reactivate account
                  </button>
                )}
                {(data.account_status === 'active' || data.account_status === 'pending_approval') && (
                  <button onClick={handleSuspend} className="px-3 py-1.5 rounded-lg border border-red-300 text-red-700 text-[13px]">
                    Suspend account
                  </button>
                )}
              </div>
              {data.suspension_reason && (
                <div className="p-3 rounded-lg bg-amber-50 text-amber-800 text-[12px]">
                  Suspension reason: {data.suspension_reason}
                </div>
              )}
            </section>

            <section className="p-5 rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900 space-y-3">
              <h2 className="text-sm font-semibold">Effective Quota & Attendance</h2>
              <div className="text-[13px]">Per minute: <strong>{data.effective_quota?.per_minute_limit}</strong></div>
              <div className="text-[13px]">Per day: <strong>{data.effective_quota?.per_day_limit}</strong> ({data.effective_quota?.source})</div>
              <div className="text-[13px]">Attendance: <strong>{data.attendance?.percentage ?? 'No records'}%</strong> ({data.attendance?.policy_action})</div>
              <form onSubmit={assignCourse} className="flex gap-2 pt-2">
                <input
                  value={courseCode}
                  onChange={(e) => setCourseCode(e.target.value)}
                  placeholder="Course code (e.g. DBMS)"
                  className="flex-1 px-3 py-1.5 rounded-lg border border-stone-300 text-[13px]"
                />
                <button type="submit" className="px-3 py-1.5 rounded-lg bg-stone-900 text-white text-[13px]">
                  Assign
                </button>
              </form>
              <div className="text-[12px] text-stone-500">
                Courses: {[...(data.assigned_courses || []), ...(data.enrolled_courses || [])].join(', ') || 'None'}
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  )
}
