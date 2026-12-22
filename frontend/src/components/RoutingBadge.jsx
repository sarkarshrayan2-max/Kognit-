import { BookOpen, Globe, Layers, ShieldAlert, AlertTriangle, History } from 'lucide-react'

const STYLES = {
  CORRECT: {
    label: 'Course Source',
    icon: BookOpen,
    cls: 'bg-emerald-50 text-emerald-800 border-emerald-200/80',
  },
  COURSE_AND_WEB: {
    label: 'Course + Web',
    icon: Layers,
    cls: 'bg-sky-50 text-sky-800 border-sky-200/80',
  },
  WEB_FALLBACK: {
    label: 'Web Fallback',
    icon: Globe,
    cls: 'bg-amber-50 text-amber-800 border-amber-200/80',
  },
  INSUFFICIENT: {
    label: 'Limited Evidence',
    icon: AlertTriangle,
    cls: 'bg-amber-50 text-amber-800 border-amber-200/80',
  },
  OUT_OF_SCOPE: {
    label: 'Out of Scope',
    icon: ShieldAlert,
    cls: 'bg-stone-100 text-stone-700 border-stone-200',
  },
  OFF_TOPIC: {
    label: 'Off Topic',
    icon: ShieldAlert,
    cls: 'bg-stone-100 text-stone-700 border-stone-200',
  },
  CONVERSATIONAL: {
    label: 'Conversational',
    icon: BookOpen,
    cls: 'bg-stone-100 text-stone-600 border-stone-200',
  },
  CONVERSATION_HISTORY: {
    label: 'Chat History',
    icon: History,
    cls: 'bg-stone-100 text-stone-700 border-stone-200',
  },
  ERROR: {
    label: 'Error',
    icon: AlertTriangle,
    cls: 'bg-red-50 text-red-700 border-red-200',
  },
}

export default function RoutingBadge({ decision, standaloneQuery }) {
  if (!decision) return null
  const key = String(decision).toUpperCase()
  const cfg = STYLES[key] || {
    label: key,
    icon: BookOpen,
    cls: 'bg-stone-100 text-stone-700 border-stone-200',
  }
  const Icon = cfg.icon

  return (
    <div className="flex flex-wrap items-center gap-2 mb-2.5">
      <span
        className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[11px] font-medium rounded-full border ${cfg.cls}`}
      >
        <Icon className="w-3 h-3 shrink-0" />
        <span>{cfg.label}</span>
      </span>
      {standaloneQuery && (
        <span className="text-[11px] text-stone-400 truncate max-w-md" title={standaloneQuery}>
          {standaloneQuery}
        </span>
      )}
    </div>
  )
}
