import { Link } from 'react-router-dom'
import { useMemo, useState } from 'react'
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  FileText,
  Gauge,
  Home,
  Info,
  Lock,
  MessageSquare,
  Minus,
  Quote,
  Rocket,
  Search,
  Settings,
  Shield,
  ShieldCheck,
  LogIn,
  Terminal,
  Upload,
  Users,
  XCircle,
} from 'lucide-react'

const COMMANDS = `docker ps                                               # health & loopback ports
docker logs -f kognit-backend                           # live API & AUDIT logs
docker exec kognit-backend uv run --no-sync pytest -v   # full test suite
curl -sS http://localhost:8000/health                   # verify DB, Redis & Qdrant`

const ROLE_CARDS = [
  {
    id: 'super_admin',
    title: 'Super Admin',
    badge: 'bg-stone-900 text-white dark:bg-stone-100 dark:text-stone-900',
    summary: 'Full institutional authority over accounts, security policies, quotas, and courses.',
    can: [
      'Create, edit, suspend, reactivate, and deactivate admins, teachers, and students',
      'Promote/demote any role (except removing the last active super_admin)',
      'Edit role-wide chat quotas and institutional access policies',
      'Upload and delete PDFs across every course and view full audit logs',
      'View institution-wide analytics and student activity (audited)',
    ],
    cannot: [
      'Suspend or deactivate their own account',
      'Remove, suspend, or demote the last active super_admin',
    ],
  },
  {
    id: 'admin',
    title: 'Admin',
    badge: 'bg-teal-700 text-white dark:bg-teal-600 dark:text-white',
    summary: 'Day-to-day operations covering teachers, students, courses, and knowledge base.',
    can: [
      'Create, edit, suspend, reactivate, and deactivate teachers and students',
      'Assign teachers to courses and enroll students into subjects',
      'Override individual quotas for teachers and students',
      'Upload/delete PDFs in any course and view ingestion job status',
      'View student activity, audit logs, and institutional analytics',
    ],
    cannot: [
      'Create, promote anyone to, suspend, or modify super_admin or peer admin accounts',
      'Change role-wide quota defaults or protected system settings',
    ],
  },
  {
    id: 'teacher',
    title: 'Teacher',
    badge: 'bg-sky-100 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200',
    summary: 'Subject-level academic control scoped strictly to assigned courses.',
    can: [
      'Upload and delete PDFs only inside their assigned courses',
      'View recent student questions and unanswered counts for assigned subjects',
      'Verify student attendance externally and escalate concerns to an Admin',
      'Use the AI assistant within teacher quotas',
    ],
    cannot: [
      'Access user management, suspend accounts, or change roles',
      'Upload to, delete from, or view analytics of unassigned subjects',
      'View institution-wide analytics or audit logs',
    ],
  },
  {
    id: 'student',
    title: 'Student',
    badge: 'bg-stone-100 text-stone-700 dark:bg-stone-800 dark:text-stone-200',
    summary: 'Self-service learning access inside authorized subjects and configured quotas.',
    can: [
      'Register (subject to registration mode) or activate an invite',
      'Chat with the AI assistant in authorized courses within quotas',
      'View and delete their own chat history and preview course PDFs',
    ],
    cannot: [
      'Upload, modify, or delete any course PDF',
      'Access any /admin page or /management/* API endpoint',
      'View another student’s conversations or escalate their own role',
    ],
  },
]

const MATRIX_ROWS = [
  { group: 'Account & Role Governance' },
  ['Create / edit / demote super_admin', 'Yes', 'No', 'No', 'No'],
  ['Create / edit / deactivate admin', 'Yes', 'No', 'No', 'No'],
  ['Manage teachers & students', 'Yes', 'Yes', 'No', 'No'],
  ['Suspend / reactivate accounts', 'Yes*', 'Teachers & students', 'No', 'No'],
  ['Create user invitations', 'All roles', 'Teachers & students', 'No', 'No'],
  { group: 'Courses & Knowledge Base' },
  ['Create new courses', 'Yes', 'Yes', 'No', 'No'],
  ['Assign teachers / enroll students', 'Yes', 'Yes', 'No', 'No'],
  ['Upload / delete course PDFs', 'All courses', 'All courses', 'Assigned only', 'No'],
  ['View ingestion job status', 'Yes', 'Yes', 'No', 'No'],
  ['Preview / download course PDFs', 'Yes', 'Yes', 'Yes', 'Authenticated'],
  { group: 'Monitoring, Quotas & Chat' },
  ['Edit role-wide default quotas', 'Yes', 'No', 'No', 'No'],
  ['Override individual user quota', 'Yes', 'Teachers & students', 'No', 'No'],
  ['View student activity (30-day cap)', 'All (audited)', 'All (audited)', 'Assigned (audited)', 'Own only'],
  ['View persistent audit logs', 'Yes', 'Yes', 'No', 'No'],
  ['View analytics', 'Institution', 'Institution', 'Assigned only', 'No'],
  ['Use AI assistant (/chat/stream)', 'Yes (quota)', 'Yes (quota)', 'Yes (quota)', 'Yes (quota)'],
]

const ENV_VARS = [
  ['ENVIRONMENT', 'development', 'Set to production to enforce strong secrets, HSTS, fail-closed limits, and hide /docs.'],
  ['JWT_SECRET_KEY', 'dev default', 'Required 32+ char random secret in production (openssl rand -hex 32).'],
  ['COOKIE_SECURE', 'auto', 'false on HTTP localhost, true in production HTTPS.'],
  ['CORS_ORIGINS', 'localhost', 'Explicit comma-separated allowed origins (no wildcard * in production).'],
  ['RATE_LIMIT_FAIL_CLOSED', 'auto', 'true in production — returns 503 if Redis is unreachable.'],
  ['TRUSTED_PROXIES', 'empty', 'Reverse-proxy IP/CIDR list for trusted X-Forwarded-For parsing.'],
  ['REGISTRATION_MODE', 'open', 'open | approval_required | invite_only.'],
  ['ALLOWED_EMAIL_DOMAINS', 'empty', 'Comma-separated allowed signup domains.'],
  ['ENFORCE_COURSE_ENROLLMENT', 'false', 'Require explicit student enrollment before chatting in a course.'],
  ['ACTIVITY_RETENTION_DAYS', '30', 'Max days returned in detailed student activity views.'],
]

function MatrixBadge({ value }) {
  if (value === 'No') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11.5px] font-medium bg-stone-100 text-stone-500 dark:bg-stone-800/80 dark:text-stone-400">
        <Minus className="w-3 h-3" />
        No
      </span>
    )
  }
  if (value === 'Yes' || value === 'Yes*' || value === 'All courses' || value === 'Institution') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11.5px] font-medium bg-emerald-50 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300">
        <CheckCircle2 className="w-3 h-3" />
        {value}
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11.5px] font-medium bg-amber-50 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
      {value}
    </span>
  )
}

const DOC_TREE = [
  { id: 'overview', label: 'KOGNIT Docs', icon: Home, group: null },
  { id: 'getting-started', label: 'Getting Started', icon: Rocket, group: null },
  {
    group: 'User Guide',
    icon: BookOpen,
    items: [
      { id: 'signing-in', label: 'Signing in & cookies', icon: LogIn },
      { id: 'asking-questions', label: 'Asking questions', icon: Search },
      { id: 'citations', label: 'Citations & PDFs', icon: Quote },
      { id: 'conversations', label: 'Manage conversations', icon: MessageSquare },
    ],
  },
  {
    group: 'Admin Guide',
    icon: ShieldCheck,
    items: [
      { id: 'roles', label: 'Who can do what', icon: Shield },
      { id: 'matrix', label: 'Permission matrix', icon: FileText },
      { id: 'users-suspensions', label: 'Users & suspensions', icon: Users },
      { id: 'knowledge-base', label: 'Knowledge base & PDFs', icon: Upload },
      { id: 'activity-audit', label: 'Activity & audit logs', icon: Activity },
      { id: 'attendance', label: 'External attendance policy', icon: Info },
      { id: 'quotas', label: 'Quotas & limits', icon: Gauge },
      { id: 'safeguards', label: 'Security safeguards', icon: Lock },
      { id: 'env', label: 'Environment & setup', icon: Settings },
      { id: 'commands', label: 'Troubleshooting commands', icon: Terminal },
    ],
  },
]

const FLAT_PAGES = DOC_TREE.flatMap((entry) =>
  entry.group ? entry.items : [entry]
)

export default function DocumentationPage() {
  const [activeId, setActiveId] = useState('overview')
  const [filter, setFilter] = useState('')
  const [openGroups, setOpenGroups] = useState({ 'User Guide': true, 'Admin Guide': true })
  const [copied, setCopied] = useState(false)

  const toggleGroup = (name) =>
    setOpenGroups((prev) => ({ ...prev, [name]: !prev[name] }))

  const copyCommands = async () => {
    try {
      await navigator.clipboard.writeText(COMMANDS)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      // ignore clipboard errors
    }
  }

  const query = filter.trim().toLowerCase()
  const filteredTree = useMemo(() => {
    if (!query) return DOC_TREE
    return DOC_TREE.map((entry) => {
      if (!entry.group) {
        return entry.label.toLowerCase().includes(query) ? entry : null
      }
      const items = entry.items.filter((i) => i.label.toLowerCase().includes(query))
      return items.length ? { ...entry, items } : null
    }).filter(Boolean)
  }, [query])

  const currentIdx = FLAT_PAGES.findIndex((p) => p.id === activeId)
  const currentPage = FLAT_PAGES[currentIdx] || FLAT_PAGES[0]
  const prevPage = currentIdx > 0 ? FLAT_PAGES[currentIdx - 1] : null
  const nextPage = currentIdx < FLAT_PAGES.length - 1 ? FLAT_PAGES[currentIdx + 1] : null

  const renderContent = () => {
    switch (activeId) {
      case 'overview':
        return (
          <div className="space-y-8">
            <h1 className="text-[32px] font-bold tracking-tight leading-tight">KOGNIT Docs</h1>

            <div className="rounded-2xl border border-teal-200/80 dark:border-teal-900/60 bg-[#f0fdfa] dark:bg-teal-950/25 px-6 py-10 text-center space-y-2.5">
              <div className="inline-flex items-center gap-2.5">
                <div className="w-10 h-10 rounded-xl bg-teal-700 text-white flex items-center justify-center text-lg font-bold">
                  K
                </div>
                <span className="text-[30px] font-extrabold tracking-tight text-teal-800 dark:text-teal-300">
                  KOGNIT<span className="ml-1 px-2 py-0.5 rounded-md bg-teal-700 text-white text-[20px] align-middle">AI</span>
                </span>
              </div>
              <p className="text-[16px] font-semibold text-stone-900 dark:text-stone-100">
                Ask anything. <span className="text-teal-700 dark:text-teal-400">Get grounded answers from your course PDFs.</span>
              </p>
              <p className="text-[13px] text-stone-500 dark:text-stone-400">
                Evidence-verified academic assistant with hybrid retrieval, CRAG routing, and role-based administration.
              </p>
            </div>

            <div className="space-y-3 text-[14.5px] text-[var(--ink-soft)] leading-relaxed max-w-[68ch]">
              <p>
                KOGNIT is an academic knowledge platform that answers engineering questions from
                your institution’s own uploaded PDFs — citing exact documents and page numbers,
                and falling back to approved web sources only when needed.
              </p>
              <p>
                Role-based access, HttpOnly cookie authentication, CSRF protection, rate limits,
                and persistent audit logs keep content and user accounts under administrative control.
              </p>
            </div>

            <div className="space-y-3">
              <h2 className="text-[20px] font-semibold tracking-tight">Start here</h2>
              <div className="grid sm:grid-cols-2 gap-3.5">
                {[
                  ['env', 'Set up KOGNIT', 'Configure .env variables, bootstrap the first Super Admin, and verify services.'],
                  ['getting-started', 'Use KOGNIT', 'Sign in, pick a course, ask questions, check citations, and manage sessions.'],
                  ['roles', 'Manage KOGNIT', 'Understand who can do what, review the permission matrix, and manage accounts.'],
                  ['attendance', 'Attendance policy', 'Learn how teachers verify attendance externally without in-app registers.'],
                ].map(([target, title, desc]) => (
                  <button
                    key={target}
                    type="button"
                    onClick={() => setActiveId(target)}
                    className="btn-press text-left p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] hover:border-teal-600/40 hover:bg-[var(--surface-subtle)]/50 space-y-1"
                  >
                    <div className="text-[14px] font-semibold text-[var(--ink)]">{title}</div>
                    <p className="text-[12.5px] text-[var(--ink-soft)] leading-relaxed">{desc}</p>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )

      case 'getting-started':
        return (
          <div className="space-y-5">
            <h1 className="text-[28px] font-bold tracking-tight">Getting Started</h1>
            <p className="text-[14.5px] text-[var(--ink-soft)] leading-relaxed">
              KOGNIT runs locally via Docker Compose with five services: <code>postgres</code>, <code>redis</code>, <code>qdrant</code>, <code>backend</code>, and <code>frontend</code>.
            </p>
            <div className="grid sm:grid-cols-2 gap-3 text-[13px]">
              {[
                ['Student Assistant', 'http://localhost:5500/'],
                ['Admin Console', 'http://localhost:5500/admin'],
                ['API Docs (dev only)', 'http://localhost:8000/docs'],
                ['Health Check', 'http://localhost:8000/health'],
              ].map(([label, url]) => (
                <div key={label} className="p-3.5 rounded-xl border border-[var(--border)] bg-[var(--surface)]">
                  <div className="text-[11.5px] text-[var(--ink-muted)]">{label}</div>
                  <div className="font-mono text-[13px] font-medium mt-0.5">{url}</div>
                </div>
              ))}
            </div>
            <p className="text-[13.5px] text-[var(--ink-soft)] leading-relaxed">
              Internal database, Redis, and Qdrant ports are bound strictly to <code>127.0.0.1</code> so they are never exposed to the local network.
            </p>
          </div>
        )

      case 'signing-in':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Signing in &amp; cookies</h1>
            <p className="text-[14.5px] text-[var(--ink-soft)] leading-relaxed">
              Authentication uses <strong>HttpOnly</strong> cookies paired with a double-submit <code>X-CSRF-Token</code> header. Tokens are never stored in <code>localStorage</code>.
            </p>
            <ul className="list-disc pl-5 space-y-2 text-[14px] text-[var(--ink-soft)]">
              <li>Students and staff have separate scoped session cookies (<code>student</code> vs <code>admin</code>).</li>
              <li>Logging out revokes the token ID (<code>jti</code>) in Redis so it cannot be reused.</li>
              <li>Passwords must be 8–72 UTF-8 bytes with at least one letter and one number.</li>
            </ul>
          </div>
        )

      case 'asking-questions':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Asking questions</h1>
            <p className="text-[14.5px] text-[var(--ink-soft)] leading-relaxed">
              Select a subject before sending a question. KOGNIT runs hybrid dense + sparse retrieval, cross-encoder reranking, and CRAG routing to label every answer clearly:
            </p>
            <ul className="list-disc pl-5 space-y-1.5 text-[14px] text-[var(--ink-soft)]">
              <li><strong>Course Source</strong> — grounded directly in uploaded course PDFs.</li>
              <li><strong>Course + Web</strong> — course PDFs supplemented with approved external references.</li>
              <li><strong>Web Fallback</strong> — answered from approved external academic sources when PDFs lack coverage.</li>
            </ul>
          </div>
        )

      case 'citations':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Citations &amp; PDFs</h1>
            <p className="text-[14.5px] text-[var(--ink-soft)] leading-relaxed">
              Click any citation chip beneath an answer to inspect the exact excerpt and page number. Course PDFs open side-by-side in the built-in PDF preview drawer for authenticated users.
            </p>
          </div>
        )

      case 'conversations':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Manage conversations</h1>
            <p className="text-[14.5px] text-[var(--ink-soft)] leading-relaxed">
              Each chat thread gets its own shareable local URL (<code>/c/:sessionId</code>). Refreshing reopens the exact conversation. You can only view or delete your own conversations.
            </p>
          </div>
        )

      case 'roles':
        return (
          <div className="space-y-5">
            <div>
              <h1 className="text-[28px] font-bold tracking-tight">Who can do what</h1>
              <p className="text-[14px] text-[var(--ink-muted)] mt-1">
                Every request checks the user’s live database role and account status — never stale JWT claims.
              </p>
            </div>
            <div className="grid md:grid-cols-2 gap-4">
              {ROLE_CARDS.map((role) => (
                <article
                  key={role.id}
                  className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 flex flex-col gap-3.5"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-[15px] font-semibold">{role.title}</h2>
                      <span className={`font-mono text-[10.5px] font-medium px-2 py-0.5 rounded-full ${role.badge}`}>
                        {role.id}
                      </span>
                    </div>
                    <p className="text-[12.5px] text-[var(--ink-soft)] mt-1">{role.summary}</p>
                  </div>
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">Allowed</div>
                    <ul className="space-y-1.5 text-[12.5px] text-[var(--ink-soft)]">
                      {role.can.map((item) => (
                        <li key={item} className="flex items-start gap-2">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div className="space-y-1.5 pt-2 border-t border-[var(--border)]">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-rose-700 dark:text-rose-400">Not allowed</div>
                    <ul className="space-y-1.5 text-[12.5px] text-[var(--ink-muted)]">
                      {role.cannot.map((item) => (
                        <li key={item} className="flex items-start gap-2">
                          <XCircle className="w-3.5 h-3.5 text-rose-500/80 shrink-0 mt-0.5" />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </article>
              ))}
            </div>
          </div>
        )

      case 'matrix':
        return (
          <div className="space-y-4">
            <div>
              <h1 className="text-[28px] font-bold tracking-tight">Permission matrix</h1>
              <p className="text-[14px] text-[var(--ink-muted)] mt-1">
                Backend-enforced authority across all four roles.
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[12.5px]">
                  <thead className="bg-[var(--surface-subtle)] border-b border-[var(--border)] text-[var(--ink-muted)]">
                    <tr>
                      <th className="py-2.5 px-4 font-semibold">Action</th>
                      <th className="py-2.5 px-3 font-mono font-semibold">super_admin</th>
                      <th className="py-2.5 px-3 font-mono font-semibold">admin</th>
                      <th className="py-2.5 px-3 font-mono font-semibold">teacher</th>
                      <th className="py-2.5 px-3 font-mono font-semibold">student</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {MATRIX_ROWS.map((row, idx) =>
                      row.group ? (
                        <tr key={`grp-${idx}`} className="bg-[var(--surface-subtle)]/60">
                          <td colSpan={5} className="py-2 px-4 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                            {row.group}
                          </td>
                        </tr>
                      ) : (
                        <tr key={row[0]}>
                          <td className="py-2.5 px-4 font-medium">{row[0]}</td>
                          {row.slice(1).map((val, cIdx) => (
                            <td key={cIdx} className="py-2.5 px-3 whitespace-nowrap">
                              <MatrixBadge value={val} />
                            </td>
                          ))}
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
              <div className="px-4 py-2.5 border-t border-[var(--border)] text-[11.5px] text-[var(--ink-muted)]">
                * Super Admins cannot suspend, deactivate, or demote themselves or the last active <code>super_admin</code>.
              </div>
            </div>
          </div>
        )

      case 'users-suspensions':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Users &amp; suspensions</h1>
            <p className="text-[14.5px] text-[var(--ink-soft)] leading-relaxed">
              Manage accounts from <strong>Administration → Users</strong>. You can search by name/email, filter by role or status, create accounts, assign courses, and suspend or reactivate permitted users.
            </p>
            <ul className="list-disc pl-5 space-y-2 text-[14px] text-[var(--ink-soft)]">
              <li>Suspensions require a reason and immediately block login and active sessions.</li>
              <li>Optional expiry dates automatically reactivate the account on its next request.</li>
              <li>Use deactivation instead of hard deletion to preserve audit history.</li>
            </ul>
          </div>
        )

      case 'knowledge-base':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Knowledge base &amp; PDFs</h1>
            <ul className="list-disc pl-5 space-y-2 text-[14px] text-[var(--ink-soft)]">
              <li>Only valid, unencrypted PDFs are accepted (checked by extension, MIME type, <code>%PDF-</code> signature, and PyMuPDF structure).</li>
              <li>Limits: max <strong>25 MB</strong> and <strong>500 pages</strong> per upload; unit range <code>1–50</code>.</li>
              <li>Native digital PDFs and clean scanned documents produce the best retrieval quality.</li>
              <li><strong>Teachers</strong> can upload/delete only inside assigned courses. <strong>Admins</strong> and <strong>Super Admins</strong> can manage all courses.</li>
            </ul>
          </div>
        )

      case 'activity-audit':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Activity &amp; audit logs</h1>
            <ul className="list-disc pl-5 space-y-2 text-[14px] text-[var(--ink-soft)]">
              <li>Staff views of recent student questions are capped by <code>ACTIVITY_RETENTION_DAYS</code> (default 30 days).</li>
              <li>Every view of student activity writes an <code>activity.view</code> record to PostgreSQL <code>audit_logs</code>.</li>
              <li>Audit logs also capture logins, role changes, suspensions, course assignments, uploads, deletions, and quota updates.</li>
            </ul>
          </div>
        )

      case 'attendance':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">External attendance policy</h1>
            <div className="rounded-xl border border-teal-200 dark:border-teal-900 bg-[var(--accent-soft)] p-5 space-y-2.5 text-[14px] text-teal-950/90 dark:text-teal-100/90">
              <p>
                Attendance is <strong>intentionally managed outside KOGNIT</strong>. Teachers track and verify student attendance in the institution’s own registers or attendance portal.
              </p>
              <ul className="list-disc pl-5 space-y-1.5 text-[13.5px]">
                <li>When a teacher verifies an attendance issue externally, they notify an Admin or Super Admin.</li>
                <li>An Admin or Super Admin may apply a reversible <strong>individual quota override</strong> or a <strong>temporary suspension with reason and expiry date</strong>.</li>
                <li>Students should never be permanently blocked solely due to attendance without human review.</li>
              </ul>
            </div>
          </div>
        )

      case 'quotas':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Quotas &amp; limits</h1>
            <p className="text-[14px] text-[var(--ink-soft)]">
              Default Redis-enforced chat quotas per role (editable globally by <code>super_admin</code>):
            </p>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] divide-y divide-[var(--border)] text-[13.5px]">
              {[
                ['super_admin', '60 / min', '1,000 / day'],
                ['admin', '40 / min', '500 / day'],
                ['teacher', '25 / min', '300 / day'],
                ['student', '12 / min', '150 / day'],
              ].map(([role, perMin, perDay]) => (
                <div key={role} className="px-4 py-3 flex items-center justify-between">
                  <span className="font-mono text-[12.5px] font-medium">{role}</span>
                  <span className="tabular-nums text-[var(--ink-soft)]">{perMin} · {perDay}</span>
                </div>
              ))}
            </div>
          </div>
        )

      case 'safeguards':
        return (
          <div className="space-y-4">
            <h1 className="text-[28px] font-bold tracking-tight">Security safeguards</h1>
            <div className="grid sm:grid-cols-2 gap-3.5">
              {[
                ['Last Super Admin Lock', 'The last active super_admin account can never be demoted, suspended, or deactivated.'],
                ['No Privilege Escalation', 'Registration ignores any client-supplied role. Admins cannot touch super_admin or peer admins.'],
                ['Instant Suspension Cutoff', 'Suspended, pending, or deactivated accounts are blocked even with an existing JWT cookie.'],
                ['HttpOnly Cookies & CSRF', 'Tokens never touch localStorage. Mutations verify Origin/Referer and X-CSRF-Token.'],
                ['Fail-Closed Production Mode', 'Startup fails if JWT/DB secrets are weak, and rate limiting returns 503 if Redis is down.'],
                ['Persistent Audit Trail', 'All sensitive actions are stored in PostgreSQL audit_logs without passwords or tokens.'],
              ].map(([title, desc]) => (
                <div key={title} className="p-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] space-y-1">
                  <div className="flex items-center gap-1.5 text-[13.5px] font-semibold">
                    <Lock className="w-3.5 h-3.5 text-teal-700 dark:text-teal-400 shrink-0" />
                    {title}
                  </div>
                  <p className="text-[12.5px] text-[var(--ink-soft)] leading-relaxed">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        )

      case 'env':
        return (
          <div className="space-y-4">
            <div>
              <h1 className="text-[28px] font-bold tracking-tight">Environment &amp; setup</h1>
              <p className="text-[14px] text-[var(--ink-muted)] mt-1">
                Configure these keys in <code>.env</code> (never commit secrets). Restart the backend after edits.
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[12.5px]">
                  <thead className="bg-[var(--surface-subtle)] border-b border-[var(--border)] text-[var(--ink-muted)]">
                    <tr>
                      <th className="py-2.5 px-4 font-semibold">Variable</th>
                      <th className="py-2.5 px-3 font-semibold">Default</th>
                      <th className="py-2.5 px-4 font-semibold">Purpose</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {ENV_VARS.map(([name, def, purpose]) => (
                      <tr key={name}>
                        <td className="py-2.5 px-4 font-mono text-[12px] font-medium whitespace-nowrap">{name}</td>
                        <td className="py-2.5 px-3 font-mono text-[12px] text-[var(--ink-muted)] whitespace-nowrap">{def}</td>
                        <td className="py-2.5 px-4 text-[var(--ink-soft)]">{purpose}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )

      case 'commands':
        return (
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h1 className="text-[28px] font-bold tracking-tight">Troubleshooting commands</h1>
              <button
                type="button"
                onClick={copyCommands}
                className="btn-press inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[12.5px] font-medium"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
            <pre className="p-4 rounded-xl bg-stone-900 text-stone-100 text-[12.5px] leading-relaxed overflow-x-auto font-mono">
              {COMMANDS}
            </pre>
          </div>
        )

      default:
        return null
    }
  }

  return (
    <div className="h-screen flex flex-col overflow-hidden bg-[var(--bg)] text-[var(--ink)]">
      {/* Top breadcrumb header */}
      <header className="h-14 shrink-0 px-5 lg:px-8 bg-[var(--surface)] border-b border-[var(--border)] flex items-center justify-between gap-4">
        <div className="flex items-center gap-2 text-[13px] text-[var(--ink-muted)] min-w-0">
          <Link to="/admin" className="inline-flex items-center gap-1.5 hover:text-[var(--ink)] shrink-0">
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Admin</span>
          </Link>
          <span>/</span>
          <button
            type="button"
            onClick={() => setActiveId('overview')}
            className="hover:text-[var(--ink)] shrink-0"
          >
            KOGNIT Docs
          </button>
          {activeId !== 'overview' && (
            <>
              <span>/</span>
              <span className="font-semibold text-[var(--ink)] truncate">{currentPage.label}</span>
            </>
          )}
        </div>
        <Link
          to="/"
          className="btn-press px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[12px] font-medium text-[var(--ink-soft)] hover:text-[var(--ink)] shrink-0"
        >
          Student UI
        </Link>
      </header>

      {/* Single sidebar + reading pane */}
      <div className="flex-1 flex overflow-hidden">
        <aside className="hidden md:flex w-[264px] shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)] overflow-y-auto p-4 space-y-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)] px-1">
              KOGNIT Docs
            </div>

            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-[var(--ink-muted)]" />
              <input
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                placeholder="Filter pages"
                className="w-full pl-8 pr-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[12.5px] focus:outline-none focus:border-teal-600/50"
              />
            </div>

            <nav className="space-y-1 text-[13px]" aria-label="Documentation pages">
              {filteredTree.map((entry) => {
                if (!entry.group) {
                  const Icon = entry.icon
                  const active = activeId === entry.id
                  return (
                    <button
                      key={entry.id}
                      type="button"
                      onClick={() => setActiveId(entry.id)}
                      className={`btn-press w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-left transition-colors ${
                        active
                          ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-semibold'
                          : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5 shrink-0" />
                      <span className="truncate">{entry.label}</span>
                    </button>
                  )
                }

                const GroupIcon = entry.icon
                const isOpen = query ? true : openGroups[entry.group]
                return (
                  <div key={entry.group} className="pt-2">
                    <button
                      type="button"
                      onClick={() => toggleGroup(entry.group)}
                      className="btn-press w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
                    >
                      <span className="flex items-center gap-2 font-medium text-[12.5px]">
                        <GroupIcon className="w-3.5 h-3.5 shrink-0 text-[var(--ink-muted)]" />
                        {entry.group}
                      </span>
                      {isOpen ? (
                        <ChevronDown className="w-3.5 h-3.5 text-[var(--ink-muted)]" />
                      ) : (
                        <ChevronRight className="w-3.5 h-3.5 text-[var(--ink-muted)]" />
                      )}
                    </button>

                    {isOpen && (
                      <div className="ml-[17px] mt-1 pl-2.5 border-l border-[var(--border)] space-y-0.5">
                        {entry.items.map((item) => {
                          const ItemIcon = item.icon
                          const active = activeId === item.id
                          return (
                            <button
                              key={item.id}
                              type="button"
                              onClick={() => setActiveId(item.id)}
                              className={`btn-press w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-left text-[12.5px] transition-colors ${
                                active
                                  ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                                  : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                              }`}
                            >
                              <ItemIcon className="w-3.5 h-3.5 shrink-0 opacity-75" />
                              <span className="truncate">{item.label}</span>
                            </button>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              })}
            </nav>
          </aside>

          {/* Reading Pane */}
          <main className="flex-1 overflow-y-auto px-6 lg:px-10 py-8">
            <div key={activeId} className="w-full animate-surface-in space-y-10">
              {renderContent()}

              {/* Previous / Next navigation */}
              <footer className="pt-6 border-t border-[var(--border)] flex items-center justify-between gap-4 text-[13px]">
                {prevPage ? (
                  <button
                    type="button"
                    onClick={() => setActiveId(prevPage.id)}
                    className="btn-press inline-flex items-center gap-2 text-[var(--ink-soft)] hover:text-teal-700"
                  >
                    <ArrowLeft className="w-4 h-4" />
                    <span>{prevPage.label}</span>
                  </button>
                ) : <span />}
                {nextPage ? (
                  <button
                    type="button"
                    onClick={() => setActiveId(nextPage.id)}
                    className="btn-press inline-flex items-center gap-2 text-[var(--ink-soft)] hover:text-teal-700"
                  >
                    <span>{nextPage.label}</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                ) : <span />}
              </footer>
            </div>
          </main>
        </div>
      </div>
  )
}
