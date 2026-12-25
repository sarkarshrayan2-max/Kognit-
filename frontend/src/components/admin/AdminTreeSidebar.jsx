import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  BookOpen,
  ChevronDown,
  ChevronRight,
  FolderOpen,
  Gauge,
  LogOut,
  ShieldCheck,
  Upload,
  Users,
  X,
} from 'lucide-react'

const ADMIN_ITEMS = [
  { to: '/admin/users', label: 'Users', icon: Users },
  { to: '/admin/activity', label: 'Activity & Audit', icon: Activity },
  { to: '/admin/analytics', label: 'System Analytics', icon: BarChart3 },
  { to: '/admin/quotas', label: 'Quotas', icon: Gauge },
  { to: '/admin/docs', label: 'Documentation', icon: BookOpen },
]

export default function AdminTreeSidebar({
  sidebarOpen = false,
  onClose,
  activeKnowledgeTab,
  onSelectKnowledgeTab,
  userLabel,
  onLogout,
}) {
  const { pathname } = useLocation()
  const [homeExpanded, setHomeExpanded] = useState(true)
  const [adminExpanded, setAdminExpanded] = useState(true)

  const onKnowledgePage = pathname === '/admin'

  return (
    <>
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-stone-900/30 lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-[252px] shrink-0 bg-[var(--surface)] border-r border-[var(--border)] flex flex-col transition-transform duration-200 ease-out lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b border-[var(--border)] shrink-0">
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 rounded-md bg-teal-700 text-white flex items-center justify-center text-[11px] font-semibold">
              K
            </div>
            <span className="text-[15px] font-semibold tracking-tight text-[var(--ink)]">
              kognit
            </span>
            <span className="inline-flex items-center gap-1 text-[10.5px] font-medium px-1.5 py-0.5 rounded-full bg-stone-900 dark:bg-stone-100 text-white dark:text-stone-900">
              <ShieldCheck className="w-2.5 h-2.5" />
              Admin
            </span>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="btn-press lg:hidden p-1 text-stone-400 hover:text-[var(--ink)]"
              aria-label="Close sidebar"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto p-3" aria-label="Admin navigation">
          <div className="px-2 pb-1.5 text-[11px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
            Workspace
          </div>

          {/* Home Folder */}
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
              {onSelectKnowledgeTab ? (
                <button
                  type="button"
                  onClick={() => onSelectKnowledgeTab('home')}
                  className={`relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors ${
                    onKnowledgePage && activeKnowledgeTab === 'home'
                      ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                      : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                  }`}
                >
                  <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                  <Upload className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">Upload &amp; Documents</span>
                </button>
              ) : (
                <Link
                  to="/admin"
                  onClick={onClose}
                  className={`relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors ${
                    onKnowledgePage
                      ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                      : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                  }`}
                >
                  <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                  <Upload className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">Upload &amp; Documents</span>
                </Link>
              )}

              {onSelectKnowledgeTab ? (
                <button
                  type="button"
                  onClick={() => onSelectKnowledgeTab('analytics')}
                  className={`relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors ${
                    onKnowledgePage && activeKnowledgeTab === 'analytics'
                      ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                      : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                  }`}
                >
                  <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                  <BarChart3 className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">Course Analytics</span>
                </button>
              ) : (
                <Link
                  to="/admin"
                  onClick={onClose}
                  className="relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]"
                >
                  <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                  <BarChart3 className="w-3.5 h-3.5 shrink-0" />
                  <span className="truncate">Course Analytics</span>
                </Link>
              )}
            </div>
          )}

          {/* Administration Folder */}
          <button
            type="button"
            onClick={() => setAdminExpanded((v) => !v)}
            className="btn-press mt-3 w-full flex items-center gap-1.5 px-2 py-2 rounded-lg text-[13.5px] font-medium text-[var(--ink)] hover:bg-[var(--surface-subtle)]"
          >
            {adminExpanded ? (
              <ChevronDown className="w-3.5 h-3.5 text-[var(--ink-muted)] shrink-0" />
            ) : (
              <ChevronRight className="w-3.5 h-3.5 text-[var(--ink-muted)] shrink-0" />
            )}
            <FolderOpen className="w-4 h-4 text-teal-700 dark:text-teal-400 shrink-0" />
            <span>Administration</span>
          </button>

          {adminExpanded && (
            <div className="ml-[15px] mt-1 pl-3 border-l border-[var(--border-strong)] space-y-1">
              {ADMIN_ITEMS.map(({ to, label, icon: Icon }) => {
                const active = pathname.startsWith(to)
                return (
                  <Link
                    key={to}
                    to={to}
                    onClick={onClose}
                    className={`relative btn-press w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[13px] text-left transition-colors ${
                      active
                        ? 'bg-[var(--accent-soft)] text-teal-800 dark:text-teal-300 font-medium'
                        : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                    }`}
                  >
                    <span className="absolute -left-3 top-1/2 w-2.5 h-px bg-[var(--border-strong)]" />
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{label}</span>
                  </Link>
                )
              })}
            </div>
          )}
        </nav>

        <div className="p-3 border-t border-[var(--border)] space-y-2 shrink-0">
          {userLabel && (
            <div className="flex items-center justify-between text-[12px] text-[var(--ink-soft)] px-1">
              <div className="flex items-center gap-2 min-w-0">
                <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
                <span className="truncate">{userLabel}</span>
              </div>
              {onLogout && (
                <button
                  type="button"
                  onClick={onLogout}
                  className="btn-press p-1 text-stone-400 hover:text-[var(--ink)] shrink-0"
                  title="Sign out"
                >
                  <LogOut className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          )}
          <Link
            to="/app"
            className="btn-press w-full flex items-center justify-center px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[12.5px] font-medium text-[var(--ink-soft)] hover:text-[var(--ink)]"
          >
            Open Student UI
          </Link>
        </div>
      </aside>
    </>
  )
}
