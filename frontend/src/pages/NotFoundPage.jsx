import { useNavigate } from 'react-router-dom'
import { AlertCircle, Home, Search, BookOpen } from 'lucide-react'

export default function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--bg)] text-[var(--ink)] px-4">
      <div className="max-w-xl w-full text-center animate-surface-in">
        <div
          className="inline-flex items-center justify-center w-16 h-16 rounded-xl bg-[var(--accent-soft)] text-[var(--accent)] mb-6"
          aria-hidden="true"
        >
          <AlertCircle className="w-8 h-8" />
        </div>

        <h1 className="text-6xl font-bold tracking-tight lg:text-8xl">404</h1>
        <h2 className="mt-4 text-xl font-semibold">Page not found</h2>
        <p className="mt-2 text-[var(--ink-muted)] leading-relaxed">
          The page you're looking for doesn't exist. It may have moved or the link may be outdated.
        </p>

        <div className="mt-10 flex flex-col sm:flex-row gap-3 justify-center items-center">
          <button
            type="button"
            onClick={() => navigate('/', { replace: true })}
            className="btn-press inline-flex items-center gap-2 px-5 py-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--surface-subtle)] transition-colors"
            aria-label="Go back to the home page"
          >
            <Home className="w-4 h-4" /> Back home
          </button>
          <button
            type="button"
            onClick={() => navigate('/app', { replace: true })}
            className="btn-press inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[var(--accent)] text-white hover:bg-[var(--accent-hover)] transition-colors shadow-sm"
            aria-label="Start a new study session"
          >
            <Search className="w-4 h-4" /> Start a new session
          </button>
        </div>

        <div className="mt-12 pt-8 border-t border-[var(--border)]">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-[var(--ink-muted)] mb-4">
            Try asking about
          </h3>
          <div className="flex flex-wrap justify-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] text-xs font-medium text-[var(--ink-soft)]">
              <BookOpen className="w-3 h-3" aria-hidden="true" />DBMS
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] text-xs font-medium text-[var(--ink-soft)]">
              <BookOpen className="w-3 h-3" aria-hidden="true" />Computer Organization
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] text-xs font-medium text-[var(--ink-soft)]">
              <BookOpen className="w-3 h-3" aria-hidden="true" />Machine Learning
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] text-xs font-medium text-[var(--ink-soft)]">
              <BookOpen className="w-3 h-3" aria-hidden="true" />Operating Systems
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
