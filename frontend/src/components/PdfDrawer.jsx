import { useEffect } from 'react'
import { ExternalLink, FileText, X } from 'lucide-react'
import { fileUrl } from '../lib/api'

function cleanName(name) {
  if (!name) return 'Course Document'
  return String(name).replace(/^[a-f0-9]{16}_/i, '').replace(/_/g, ' ')
}

export default function PdfDrawer({ citation, onClose }) {
  useEffect(() => {
    if (!citation) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [citation, onClose])

  if (!citation || !citation.document_id) return null

  const page = citation.page && Number(citation.page) > 0 ? Number(citation.page) : null
  const url = `${fileUrl(citation.document_id)}${page ? `#page=${page}` : ''}`

  return (
    <aside
      className="fixed inset-y-0 right-0 z-50 w-full sm:w-[46vw] lg:w-[44vw] max-w-[720px] bg-white dark:bg-stone-900 border-l border-stone-200 dark:border-stone-800 shadow-2xl flex flex-col animate-surface-in"
      aria-label="PDF preview drawer"
    >
      <div className="h-14 px-4 border-b border-stone-200 dark:border-stone-800 flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <FileText className="w-4 h-4 text-teal-700 dark:text-teal-400 shrink-0" />
          <div className="min-w-0">
            <div className="text-[13.5px] font-semibold text-stone-900 dark:text-stone-100 truncate">
              {cleanName(citation.source)}
            </div>
            {page && (
              <div className="text-[11px] text-stone-500 dark:text-stone-400 tabular-nums">
                Page {page}
              </div>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-press inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-800 hover:bg-stone-50 dark:hover:bg-stone-700 text-[12px] font-medium text-stone-700 dark:text-stone-200"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Open tab</span>
          </a>
          <button
            type="button"
            onClick={onClose}
            className="btn-press p-1.5 rounded-lg border border-stone-200 dark:border-stone-700 text-stone-500 dark:text-stone-300 hover:bg-stone-100 dark:hover:bg-stone-800"
            aria-label="Close PDF preview"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <iframe
        key={url}
        src={url}
        title={`${cleanName(citation.source)}${page ? ` page ${page}` : ''}`}
        className="flex-1 w-full bg-stone-100 dark:bg-stone-950"
      />
    </aside>
  )
}
