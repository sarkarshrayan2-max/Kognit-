import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart3,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  FileText,
  FolderOpen,
  LogOut,
  Menu,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { apiFetch, fileUrl, getToken, setToken } from '../lib/api'
import AuthPage from './AuthPage'
import ThemeToggle from '../components/ThemeToggle'

function formatBytes(bytes) {
  if (!bytes) return ''
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function SubjectBarChart({ data, valueKey, unitLabel, title, subtitle, colorClass = 'bg-teal-600 dark:bg-teal-500' }) {
  const maxVal = Math.max(1, ...data.map((d) => Number(d[valueKey] || 0)))
  const ticks = [maxVal, Math.round(maxVal / 2), 0]

  return (
    <div className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-6">
      <div className="mb-5">
        <h3 className="text-[15.5px] font-semibold">{title}</h3>
        <p className="text-[12.5px] text-[var(--ink-muted)] mt-0.5">{subtitle}</p>
      </div>

      <div className="flex gap-3 h-[260px]">
        {/* Y-axis ticks */}
        <div className="flex flex-col justify-between pb-8 text-[11px] text-[var(--ink-muted)] tabular-nums text-right w-8 shrink-0">
          {ticks.map((t, i) => (
            <span key={i}>{t}</span>
          ))}
        </div>

        {/* Chart area */}
        <div className="flex-1 relative flex flex-col">
          {/* Grid lines */}
          <div className="absolute inset-x-0 top-0 bottom-8 flex flex-col justify-between pointer-events-none">
            <div className="border-t border-dashed border-[var(--border)] w-full" />
            <div className="border-t border-dashed border-[var(--border)] w-full" />
            <div className="border-t border-[var(--border-strong)] w-full" />
          </div>

          {/* Bars */}
          <div className="flex-1 flex items-end justify-around gap-2 sm:gap-4 px-1 sm:px-3 relative z-10">
            {data.map((item) => {
              const val = Number(item[valueKey] || 0)
              const heightPct = val > 0 ? Math.max(6, Math.round((val / maxVal) * 100)) : 0
              return (
                <div
                  key={item.code}
                  className="flex-1 max-w-[64px] h-full flex flex-col items-center justify-end group"
                  title={`${item.code} (${item.name}): ${val} ${unitLabel}`}
                >
                  <span
                    className={`text-[11px] font-semibold tabular-nums mb-1 transition-colors ${
                      val === 0
                        ? 'text-amber-600 dark:text-amber-400'
                        : 'text-[var(--ink-soft)] group-hover:text-[var(--ink)]'
                    }`}
                  >
                    {val}
                  </span>
                  <div className="w-full h-[calc(100%-22px)] flex items-end">
                    <div
                      className={`w-full rounded-t-md transition-all duration-300 ${
                        val === 0 ? 'bg-amber-200/70 dark:bg-amber-900/50 h-[3px]' : `${colorClass} group-hover:opacity-90`
                      }`}
                      style={val > 0 ? { height: `${heightPct}%` } : undefined}
                    />
                  </div>
                </div>
              )
            })}
          </div>

          {/* X-axis labels */}
          <div className="h-8 flex items-center justify-around gap-2 sm:gap-4 px-1 sm:px-3">
            {data.map((item) => (
              <div
                key={item.code}
                className="flex-1 max-w-[64px] text-center text-[11px] font-medium text-[var(--ink-soft)] truncate"
                title={item.name}
              >
                {item.code}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default function AdminPage() {
  const [admin, setAdmin] = useState(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [authError, setAuthError] = useState('')

  const [courses, setCourses] = useState([])
  const [docs, setDocs] = useState([])
  const [refreshing, setRefreshing] = useState(false)
  const [activePage, setActivePage] = useState('home')
  const [homeExpanded, setHomeExpanded] = useState(true)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [search, setSearch] = useState('')
  const [courseFilter, setCourseFilter] = useState('')

  const [file, setFile] = useState(null)
  const [dragActive, setDragActive] = useState(false)
  const [uploadCourse, setUploadCourse] = useState('')
  const [unit, setUnit] = useState(1)
  const [visibility, setVisibility] = useState('global')
  const [uploading, setUploading] = useState(false)
  const [status, setStatus] = useState(null)

  const [showAddCourse, setShowAddCourse] = useState(false)
  const [newCourseCode, setNewCourseCode] = useState('')
  const [newCourseName, setNewCourseName] = useState('')
  const [newCourseDesc, setNewCourseDesc] = useState('')
  const [courseStatus, setCourseStatus] = useState(null)
  const [creatingCourse, setCreatingCourse] = useState(false)

  const fileInputRef = useRef(null)

  const verifyAdmin = async () => {
    const token = getToken('admin')
    if (!token) {
      setAdmin(null)
      setAuthChecked(true)
      return
    }
    try {
      const res = await apiFetch('/auth/me', {}, 'admin')
      if (!res.ok) {
        setToken(null, 'admin')
        setAdmin(null)
        setAuthChecked(true)
        return
      }
      const user = await res.json()
      if ((user.role || 'student').toLowerCase() !== 'admin') {
        setToken(null, 'admin')
        setAdmin(null)
        setAuthError('Access denied: this is a student account. Administrator privileges are required.')
        setAuthChecked(true)
        return
      }
      setAuthError('')
      setAdmin(user)
      await Promise.all([loadCourses(), loadDocs()])
    } catch {
      setAuthError('Could not reach the backend API.')
      setAdmin(null)
    } finally {
      setAuthChecked(true)
    }
  }

  const loadCourses = async () => {
    const res = await apiFetch('/courses', {}, 'admin')
    if (!res.ok) throw new Error('Failed to load courses.')
    const data = await res.json()
    const list = Array.isArray(data) ? data : data.courses || []
    setCourses(list)
    setUploadCourse((prev) => prev || list[0]?.code || '')
  }

  const loadDocs = async () => {
    const res = await apiFetch('/documents', {}, 'admin')
    if (!res.ok) throw new Error('Failed to load documents from the backend.')
    const data = await res.json()
    setDocs(data.documents || [])
  }

  const handleRefresh = async () => {
    if (refreshing) return
    setRefreshing(true)
    try {
      await Promise.all([loadCourses(), loadDocs()])
    } catch (err) {
      setStatus({ kind: 'error', text: err.message || 'Refresh failed.' })
    } finally {
      setRefreshing(false)
    }
  }

  useEffect(() => {
    verifyAdmin()
  }, [])

  const pickFile = (candidate) => {
    if (!candidate) return
    if (!candidate.name.toLowerCase().endsWith('.pdf')) {
      setStatus({ kind: 'error', text: 'Only PDF files are supported.' })
      return
    }
    setStatus(null)
    setFile(candidate)
  }

  const handleDrop = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)
    pickFile(e.dataTransfer?.files?.[0])
  }

  const pollJob = async (jobId, filename) => {
    for (let i = 0; i < 90; i++) {
      await new Promise((r) => setTimeout(r, 2000))
      const res = await apiFetch(`/documents/jobs/${encodeURIComponent(jobId)}`, {}, 'admin')
      if (!res.ok) continue
      const job = await res.json()
      if (job.status === 'completed') {
        setStatus({
          kind: 'success',
          text: `Indexed "${filename}" — ${job.chunks_indexed ?? 0} chunks created.`,
        })
        await loadDocs()
        return
      }
      if (job.status === 'duplicate') {
        setStatus({ kind: 'info', text: `"${filename}" is already indexed in this course.` })
        return
      }
      if (job.status === 'failed') {
        setStatus({
          kind: 'error',
          text: `Indexing failed for "${filename}": ${job.error || 'Unknown error'}`,
        })
        return
      }
      setStatus({ kind: 'info', text: `Processing "${filename}" (${job.status})...` })
    }
    setStatus({ kind: 'info', text: `Still processing "${filename}". Click Refresh shortly.` })
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!file || !uploadCourse) return
    setUploading(true)
    setStatus({ kind: 'info', text: `Uploading "${file.name}"...` })

    const formData = new FormData()
    formData.append('file', file)
    formData.append('course_code', uploadCourse)
    formData.append('unit', String(unit))
    formData.append('visibility', visibility)

    try {
      const res = await apiFetch('/documents/upload', { method: 'POST', body: formData }, 'admin')
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        setStatus({ kind: 'error', text: data.detail || 'Upload failed.' })
        return
      }
      const name = file.name
      setFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      setStatus({ kind: 'info', text: `Queued "${name}" for extraction and indexing...` })
      await pollJob(data.job_id, name)
    } catch (err) {
      setStatus({ kind: 'error', text: err.message || 'Upload error.' })
    } finally {
      setUploading(false)
    }
  }

  const handleCreateCourse = async (e) => {
    e.preventDefault()
    setCreatingCourse(true)
    setCourseStatus(null)
    try {
      const res = await apiFetch(
        '/courses',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            code: newCourseCode.trim().toUpperCase(),
            name: newCourseName.trim(),
            description: newCourseDesc.trim() || null,
          }),
        },
        'admin'
      )
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        setCourseStatus({ kind: 'error', text: data.detail || 'Could not create course.' })
        return
      }
      setCourseStatus({ kind: 'success', text: `Created course ${data.code} (${data.name}).` })
      setNewCourseCode('')
      setNewCourseName('')
      setNewCourseDesc('')
      await loadCourses()
      setUploadCourse(data.code)
    } catch (err) {
      setCourseStatus({ kind: 'error', text: err.message || 'Failed to create course.' })
    } finally {
      setCreatingCourse(false)
    }
  }

  const handleDelete = async (doc) => {
    if (!window.confirm(`Delete "${doc.original_filename}" from ${doc.course_code}?`)) return
    const res = await apiFetch(
      `/documents?source=${encodeURIComponent(doc.original_filename)}&course_code=${encodeURIComponent(doc.course_code || '')}`,
      { method: 'DELETE' },
      'admin'
    )
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      setStatus({ kind: 'error', text: err.detail || 'Delete failed.' })
      return
    }
    await loadDocs()
  }

  const handleLogout = () => {
    setToken(null, 'admin')
    setAdmin(null)
  }

  const navigateTo = (page) => {
    setActivePage(page)
    setSidebarOpen(false)
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg)] text-[13px] text-[var(--ink-muted)]">
        Loading Admin Console...
      </div>
    )
  }

  if (!admin) {
    return <AuthPage mode="admin" onAuthenticated={verifyAdmin} externalError={authError} />
  }

  const totalChunks = docs.reduce((sum, d) => sum + Number(d.chunk_count || 0), 0)
  const courseAnalytics = courses
    .map((c) => {
      const code = String(c.code || '').toUpperCase()
      const courseDocs = docs.filter((d) => String(d.course_code || '').toUpperCase() === code)
      const chunks = courseDocs.reduce((sum, d) => sum + Number(d.chunk_count || 0), 0)
      return { code, name: c.name || code, docCount: courseDocs.length, chunks }
    })
    .sort((a, b) => b.docCount - a.docCount || b.chunks - a.chunks || a.code.localeCompare(b.code))
  const coveredCourses = courseAnalytics.filter((c) => c.docCount > 0).length

  const filtered = docs.filter((d) => {
    const q = search.trim().toLowerCase()
    const matchName = !q || String(d.original_filename || '').toLowerCase().includes(q)
    const matchCourse = !courseFilter || String(d.course_code || '').toUpperCase() === courseFilter
    return matchName && matchCourse
  })

  const statusStyles = {
    success: 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-900 dark:text-emerald-300',
    error: 'border-red-200 bg-red-50 text-red-700 dark:bg-red-950/40 dark:border-red-900 dark:text-red-300',
    info: 'border-sky-200 bg-sky-50 text-sky-800 dark:bg-sky-950/40 dark:border-sky-900 dark:text-sky-300',
  }

  return (
    <div className="h-screen flex overflow-hidden bg-[var(--bg)] text-[var(--ink)]">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-stone-900/30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Left Sidebar Tree Navigation */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-[252px] shrink-0 bg-[var(--surface)] border-r border-[var(--border)] flex flex-col transition-transform duration-200 ease-out lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b border-[var(--border)]">
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 rounded-md bg-teal-700 text-white flex items-center justify-center text-[11px] font-semibold">
              K
            </div>
            <span className="text-[15px] font-semibold tracking-tight">kognit</span>
            <span className="inline-flex items-center gap-1 text-[10.5px] font-medium px-1.5 py-0.5 rounded-full bg-stone-900 dark:bg-stone-100 text-white dark:text-stone-900">
              <ShieldCheck className="w-2.5 h-2.5" />
              Admin
            </span>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="btn-press lg:hidden p-1 text-stone-400 hover:text-[var(--ink)]"
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tree view */}
        <nav className="flex-1 overflow-y-auto p-3" aria-label="Admin navigation">
          <div className="px-2 pb-1.5 text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
            Workspace
          </div>

          <button
            type="button"
            onClick={() => setHomeExpanded((v) => !v)}
            className="btn-press w-full flex items-center gap-1.5 px-2 py-2 rounded-lg text-[13.5px] font-medium text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
          >
            {homeExpanded ? (
              <ChevronDown className="w-3.5 h-3.5 text-[var(--ink-muted)] shrink-0" />
            ) : (
              <ChevronRight className="w-3.5 h-3.5 text-[var(--ink-muted)] shrink-0" />
            )}
            <FolderOpen className="w-4 h-4 text-teal-700 dark:text-teal-400 shrink-0" />
            <span>Home</span>
          </button>

          {homeExpanded && (
            <div className="ml-[15px] mt-1 pl-3 border-l border-[var(--border-strong)] space-y-1">
              <button
                type="button"
                onClick={() => navigateTo('home')}
                className={`relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors ${
                  activePage === 'home'
                    ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                    : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                }`}
              >
                <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                <Upload className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">Upload &amp; Documents</span>
              </button>

              <button
                type="button"
                onClick={() => navigateTo('analytics')}
                className={`relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors ${
                  activePage === 'analytics'
                    ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                    : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                }`}
              >
                <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                <BarChart3 className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">Analytics</span>
              </button>
            </div>
          )}
        </nav>

        <div className="p-3 border-t border-[var(--border)] space-y-2">
          <div className="flex items-center justify-between text-[12px] text-[var(--ink-soft)] px-1">
            <div className="flex items-center gap-2 min-w-0">
              <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
              <span className="truncate">{admin.name || admin.email}</span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="btn-press p-1 text-stone-400 hover:text-[var(--ink)] shrink-0"
              title="Sign out"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
          <Link
            to="/"
            className="btn-press w-full flex items-center justify-center px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[12.5px] font-medium text-[var(--ink-soft)] hover:text-[var(--ink)]"
          >
            Open Student UI
          </Link>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 shrink-0 px-5 lg:px-8 bg-[var(--surface)]/85 backdrop-blur border-b border-[var(--border)] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="btn-press lg:hidden p-1.5 rounded-lg border border-[var(--border)] text-[var(--ink-soft)]"
              aria-label="Open navigation"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="text-[13.5px] text-[var(--ink-muted)] flex items-center gap-1.5">
              <span>Home</span>
              <span>/</span>
              <span className="font-semibold text-[var(--ink)]">
                {activePage === 'home' ? 'Upload & Documents' : 'Analytics'}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={refreshing}
              className="btn-press inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] disabled:opacity-60 text-[12.5px] font-medium"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">{refreshing ? 'Refreshing...' : 'Refresh'}</span>
            </button>
            <ThemeToggle />
          </div>
        </header>

        <main className="flex-1 overflow-y-auto px-5 lg:px-8 py-7">
          {activePage === 'home' ? (
            /* HOME: Upload PDF + Knowledge Base Registry */
            <div className="space-y-6 animate-surface-in">
              <section className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-6">
                <h2 className="text-[17px] font-semibold">Upload course PDF</h2>
                <p className="text-[13px] text-[var(--ink-muted)] mt-0.5 mb-4">
                  Admin-only. Files are indexed with OCR fallback, Markdown table extraction, and structured chunking (<span className="font-mono text-[12px]">v2</span>).
                </p>
                <div className="mb-5 rounded-lg border border-amber-200/80 dark:border-amber-900/70 bg-amber-50/70 dark:bg-amber-950/30 px-3.5 py-2.5 text-[12.5px] text-amber-900 dark:text-amber-200">
                  <strong>Best results:</strong> KOGNIT works best on <strong>native (digital) PDFs</strong> and <strong>clean printed scans</strong>. Handwritten notes and complex diagrams are supported via Vision OCR fallback, though extraction accuracy may vary.
                </div>

                <form onSubmit={handleUpload} className="space-y-4">
                  <div
                    onDragOver={(e) => {
                      e.preventDefault()
                      setDragActive(true)
                    }}
                    onDragLeave={() => setDragActive(false)}
                    onDrop={handleDrop}
                    onClick={() => fileInputRef.current?.click()}
                    className={`btn-press cursor-pointer rounded-xl border-2 border-dashed p-7 text-center transition-colors ${
                      dragActive
                        ? 'border-teal-600 bg-[var(--accent-soft)]'
                        : 'border-[var(--border-strong)] hover:border-teal-600/60 bg-[var(--surface-subtle)]/50'
                    }`}
                  >
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".pdf"
                      className="hidden"
                      onChange={(e) => pickFile(e.target.files?.[0] || null)}
                    />
                    {file ? (
                      <div className="flex items-center justify-center gap-2.5 text-[13.5px]">
                        <FileText className="w-5 h-5 text-teal-600" />
                        <span className="font-medium">{file.name}</span>
                        <span className="text-[12px] text-[var(--ink-muted)] tabular-nums">
                          ({formatBytes(file.size)})
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation()
                            setFile(null)
                            if (fileInputRef.current) fileInputRef.current.value = ''
                          }}
                          className="p-0.5 text-stone-400 hover:text-red-500"
                          aria-label="Remove file"
                        >
                          <X className="w-4 h-4" />
                        </button>
                      </div>
                    ) : (
                      <div className="space-y-1">
                        <Upload className="w-5 h-5 mx-auto text-[var(--ink-muted)]" />
                        <div className="text-[13.5px] font-medium">
                          Drag &amp; drop a PDF here, or click to browse
                        </div>
                        <div className="text-[12px] text-[var(--ink-muted)]">PDF files up to 25 MB</div>
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
                    <div className="sm:col-span-5">
                      <label className="block text-[12px] font-medium text-[var(--ink-soft)] mb-1.5">
                        Course
                      </label>
                      <select
                        value={uploadCourse}
                        onChange={(e) => setUploadCourse(e.target.value)}
                        required
                        className="w-full px-3 py-2 text-[13.5px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600"
                      >
                        {courses.map((c) => (
                          <option key={c.code} value={c.code}>
                            {c.code}{c.name ? ` — ${c.name}` : ''}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="sm:col-span-2">
                      <label className="block text-[12px] font-medium text-[var(--ink-soft)] mb-1.5">
                        Unit
                      </label>
                      <input
                        type="number"
                        min={1}
                        max={12}
                        value={unit}
                        onChange={(e) => setUnit(Number(e.target.value))}
                        required
                        className="w-full px-2.5 py-2 text-[13.5px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600 tabular-nums"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <label className="block text-[12px] font-medium text-[var(--ink-soft)] mb-1.5">
                        Visibility
                      </label>
                      <select
                        value={visibility}
                        onChange={(e) => setVisibility(e.target.value)}
                        className="w-full px-2.5 py-2 text-[13px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600"
                      >
                        <option value="global">Global</option>
                        <option value="course">Course</option>
                      </select>
                    </div>
                    <div className="sm:col-span-3">
                      <button
                        type="submit"
                        disabled={uploading || !file}
                        className="btn-press w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-teal-700 hover:bg-teal-800 disabled:opacity-50 text-white text-[13.5px] font-medium"
                      >
                        <Upload className="w-4 h-4" />
                        <span>{uploading ? 'Indexing...' : 'Upload & Index'}</span>
                      </button>
                    </div>
                  </div>
                </form>

                {status && (
                  <div className={`mt-4 rounded-lg border px-3.5 py-2 text-[13px] ${statusStyles[status.kind]}`}>
                    {status.text}
                  </div>
                )}
              </section>

              {/* Uploaded Document List */}
              <section className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl overflow-hidden">
                <div className="p-5 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-[16px] font-semibold">Uploaded documents</h2>
                    <p className="text-[12.5px] text-[var(--ink-muted)] mt-0.5 tabular-nums">
                      Showing {filtered.length} of {docs.length} documents
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="relative">
                      <Search className="w-3.5 h-3.5 text-[var(--ink-muted)] absolute left-2.5 top-1/2 -translate-y-1/2" />
                      <input
                        type="search"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        placeholder="Filter filename..."
                        className="pl-8 pr-3 py-1.5 text-[13px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600 w-48"
                      />
                    </div>
                    <select
                      value={courseFilter}
                      onChange={(e) => setCourseFilter(e.target.value)}
                      className="px-2.5 py-1.5 text-[13px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600"
                    >
                      <option value="">All courses</option>
                      {courses.map((c) => (
                        <option key={c.code} value={c.code}>
                          {c.code}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-[13px]">
                    <thead>
                      <tr className="border-b border-[var(--border)] bg-[var(--surface-subtle)]/60 text-left text-[11.5px] font-medium text-[var(--ink-muted)]">
                        <th className="py-2.5 px-5">Document</th>
                        <th className="py-2.5 px-3">Course</th>
                        <th className="py-2.5 px-3">Unit</th>
                        <th className="py-2.5 px-3">Chunks</th>
                        <th className="py-2.5 px-3">Chunker</th>
                        <th className="py-2.5 px-5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {filtered.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="py-12 text-center text-[var(--ink-muted)]">
                            No matching documents found.
                          </td>
                        </tr>
                      ) : (
                        filtered.map((doc) => (
                          <tr key={doc.document_id} className="hover:bg-[var(--surface-subtle)]/50 transition-colors">
                            <td className="py-3 px-5">
                              <div className="flex items-center gap-2 font-medium">
                                <FileText className="w-4 h-4 text-teal-600 shrink-0" />
                                <span className="truncate max-w-[360px]" title={doc.original_filename}>
                                  {doc.original_filename}
                                </span>
                              </div>
                            </td>
                            <td className="py-3 px-3">
                              <span className="inline-block px-2 py-0.5 rounded-md bg-[var(--surface-subtle)] text-[var(--ink-soft)] text-[11.5px] font-medium">
                                {doc.course_code || '—'}
                              </span>
                            </td>
                            <td className="py-3 px-3 text-[var(--ink-soft)] tabular-nums">{doc.unit ?? '—'}</td>
                            <td className="py-3 px-3 font-medium tabular-nums">
                              {doc.chunk_count ?? 0}
                            </td>
                            <td className="py-3 px-3">
                              <span className="font-mono text-[11.5px] px-1.5 py-0.5 rounded bg-teal-50 dark:bg-teal-950/50 text-teal-800 dark:text-teal-300 border border-teal-200/70 dark:border-teal-800">
                                {doc.chunking_version || 'v1'}
                              </span>
                            </td>
                            <td className="py-3 px-5">
                              <div className="flex items-center justify-end gap-2">
                                <a
                                  href={fileUrl(doc.document_id)}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="btn-press inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[12px]"
                                >
                                  <ExternalLink className="w-3 h-3" />
                                  <span>View</span>
                                </a>
                                <button
                                  type="button"
                                  onClick={() => handleDelete(doc)}
                                  className="btn-press inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/40 hover:bg-red-100 dark:hover:bg-red-950/70 text-[12px] text-red-700 dark:text-red-300"
                                >
                                  <Trash2 className="w-3 h-3" />
                                  <span>Delete</span>
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          ) : (
            /* ANALYTICS PAGE — Stats + Medium Charts + Subject Cards */
            <div className="space-y-6 animate-surface-in">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-5">
                  <div className="text-[12px] text-[var(--ink-muted)]">Indexed documents</div>
                  <div className="text-[28px] font-semibold tracking-tight mt-1 tabular-nums">
                    {docs.length}
                  </div>
                </div>
                <div className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-5">
                  <div className="text-[12px] text-[var(--ink-muted)]">Total vector chunks</div>
                  <div className="text-[28px] font-semibold tracking-tight mt-1 tabular-nums">
                    {totalChunks}
                  </div>
                </div>
                <div className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-5">
                  <div className="text-[12px] text-[var(--ink-muted)]">Subjects covered</div>
                  <div className="text-[28px] font-semibold tracking-tight mt-1 tabular-nums">
                    {coveredCourses}
                    <span className="text-[16px] font-normal text-[var(--ink-muted)]"> / {courses.length}</span>
                  </div>
                </div>
                <div className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-5 flex items-start justify-between">
                  <div>
                    <div className="text-[12px] text-[var(--ink-muted)]">Active courses</div>
                    <div className="text-[28px] font-semibold tracking-tight mt-1 tabular-nums">
                      {courses.length}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowAddCourse((v) => !v)}
                    className="btn-press inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] hover:border-teal-600/50 text-[12px] font-medium"
                  >
                    {showAddCourse ? <X className="w-3.5 h-3.5" /> : <Plus className="w-3.5 h-3.5" />}
                    <span>{showAddCourse ? 'Close' : 'Add course'}</span>
                  </button>
                </div>
              </div>

              {showAddCourse && (
                <section className="animate-surface-in bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-5">
                  <h2 className="text-[15px] font-semibold mb-3">Create new course</h2>
                  <form onSubmit={handleCreateCourse} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
                    <div className="md:col-span-2">
                      <label className="block text-[12px] font-medium text-[var(--ink-soft)] mb-1">
                        Code
                      </label>
                      <input
                        type="text"
                        required
                        value={newCourseCode}
                        onChange={(e) => setNewCourseCode(e.target.value)}
                        placeholder="AI"
                        className="w-full px-3 py-2 text-[13.5px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600 uppercase"
                      />
                    </div>
                    <div className="md:col-span-4">
                      <label className="block text-[12px] font-medium text-[var(--ink-soft)] mb-1">
                        Course name
                      </label>
                      <input
                        type="text"
                        required
                        value={newCourseName}
                        onChange={(e) => setNewCourseName(e.target.value)}
                        placeholder="Artificial Intelligence"
                        className="w-full px-3 py-2 text-[13.5px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600"
                      />
                    </div>
                    <div className="md:col-span-4">
                      <label className="block text-[12px] font-medium text-[var(--ink-soft)] mb-1">
                        Description (optional)
                      </label>
                      <input
                        type="text"
                        value={newCourseDesc}
                        onChange={(e) => setNewCourseDesc(e.target.value)}
                        placeholder="Search, planning, and reasoning."
                        className="w-full px-3 py-2 text-[13.5px] rounded-lg border border-[var(--border)] bg-[var(--surface)] focus:outline-none focus:border-teal-600"
                      />
                    </div>
                    <div className="md:col-span-2">
                      <button
                        type="submit"
                        disabled={creatingCourse}
                        className="btn-press w-full py-2 px-4 rounded-lg bg-stone-900 dark:bg-stone-100 text-white dark:text-stone-900 text-[13px] font-medium disabled:opacity-50"
                      >
                        {creatingCourse ? 'Creating...' : 'Create'}
                      </button>
                    </div>
                  </form>
                  {courseStatus && (
                    <div className={`mt-3 rounded-lg border px-3 py-1.5 text-[12.5px] ${statusStyles[courseStatus.kind]}`}>
                      {courseStatus.text}
                    </div>
                  )}
                </section>
              )}

              {/* Medium Bar Graphs */}
              {courseAnalytics.length > 0 && (
                <>
                  <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    <SubjectBarChart
                      data={courseAnalytics}
                      valueKey="docCount"
                      unitLabel="PDFs"
                      title="Documents per subject"
                      subtitle="Total PDFs uploaded and indexed in each course"
                      colorClass="bg-teal-600 dark:bg-teal-500"
                    />
                    <SubjectBarChart
                      data={courseAnalytics}
                      valueKey="chunks"
                      unitLabel="vector chunks"
                      title="Vector chunks per subject"
                      subtitle="Total searchable chunks stored in Qdrant per course"
                      colorClass="bg-sky-600 dark:bg-sky-500"
                    />
                  </div>

                  {/* Clickable Subject Breakdown */}
                  <section className="bg-[var(--surface)] border border-[var(--border)] rounded-2xl p-6">
                    <div className="mb-4">
                      <h3 className="text-[15.5px] font-semibold">Subject coverage</h3>
                      <p className="text-[12.5px] text-[var(--ink-muted)] mt-0.5">
                        Click a subject to view its uploaded documents on the Home page.
                      </p>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                      {courseAnalytics.map((item) => (
                        <button
                          key={item.code}
                          type="button"
                          onClick={() => {
                            setCourseFilter(item.code)
                            setActivePage('home')
                          }}
                          className="btn-press text-left rounded-xl border border-[var(--border)] bg-[var(--surface)] hover:border-teal-600/50 hover:bg-[var(--surface-subtle)]/50 p-3.5 transition-colors"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[13.5px] font-semibold">{item.code}</span>
                            <span
                              className={`text-[12px] font-semibold tabular-nums ${
                                item.docCount === 0
                                  ? 'text-amber-700 dark:text-amber-400'
                                  : 'text-[var(--ink)]'
                              }`}
                            >
                              {item.docCount} {item.docCount === 1 ? 'PDF' : 'PDFs'}
                            </span>
                          </div>
                          <div className="mt-1 text-[12px] text-[var(--ink-muted)] truncate">
                            {item.name}
                          </div>
                          <div className="mt-2 flex items-center justify-between text-[11.5px] text-[var(--ink-muted)] tabular-nums">
                            <span>{item.chunks} chunks</span>
                            <span>
                              {item.docCount === 0
                                ? 'Needs PDFs'
                                : docs.length > 0
                                  ? `${Math.round((item.docCount / docs.length) * 100)}% share`
                                  : '0%'}
                            </span>
                          </div>
                        </button>
                      ))}
                    </div>
                  </section>
                </>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
