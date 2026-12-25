import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ArrowUp,
  LogOut,
  Menu,
  MessageSquare,
  Plus,
  Square,
  Trash2,
  X,
} from 'lucide-react'
import { apiFetch, logoutRequest, streamChat } from '../lib/api'
import AuthPage from './AuthPage'
import ChatMessage from '../components/ChatMessage'
import PdfDrawer from '../components/PdfDrawer'
import ThemeToggle from '../components/ThemeToggle'

function newSessionId() {
  return `kognit_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`
}

const STARTERS = {
  DBMS: [
    'What is relational calculus in DBMS?',
    'Explain normalization and why it reduces redundancy.',
    'What are the SQL aggregate functions?',
  ],
  COA: [
    'What is Booth’s algorithm?',
    'Explain cache memory in computer organization.',
    'How does instruction pipelining improve throughput?',
  ],
  ML: [
    'What is scaled dot-product attention?',
    'What is multi-head attention and why is it used?',
    'What is an activation function in neural networks?',
  ],
  DEFAULT: [
    'Summarize the core concepts from this course.',
    'Explain a key formula with a step-by-step example.',
    'Compare two important definitions from the notes.',
  ],
}

export default function StudentPage() {
  const { sessionId: routeSessionId } = useParams()
  const navigate = useNavigate()
  const [user, setUser] = useState(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [courses, setCourses] = useState([])
  const [courseCode, setCourseCode] = useState('')
  const [sessions, setSessions] = useState([])
  const [sessionId, setSessionId] = useState(() => routeSessionId || newSessionId())
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [chatError, setChatError] = useState('')
  const [previewCitation, setPreviewCitation] = useState(null)

  const endRef = useRef(null)
  const textareaRef = useRef(null)
  const abortRef = useRef(null)

  const bootstrap = async () => {
    try {
      const res = await apiFetch('/auth/me', {}, 'student')
      if (!res.ok) {
        setUser(null)
        setAuthChecked(true)
        return
      }
      const me = await res.json()
      setUser(me)
      await Promise.all([loadCourses(), loadSessions()])
      if (routeSessionId) {
        const opened = await openSession(routeSessionId, { updateUrl: false })
        if (!opened) {
          setSessionId(newSessionId())
          navigate('/app', { replace: true })
        }
      }
    } catch {
      setUser(null)
    } finally {
      setAuthChecked(true)
    }
  }

  const loadCourses = async () => {
    const res = await apiFetch('/courses', {}, 'student')
    if (!res.ok) return
    const data = await res.json()
    const list = Array.isArray(data) ? data : data.courses || []
    setCourses(list)
    setCourseCode((prev) => prev || list.find((c) => c.code === 'DBMS')?.code || list[0]?.code || '')
  }

  const loadSessions = async () => {
    const res = await apiFetch('/chat/sessions', {}, 'student')
    if (!res.ok) return
    const data = await res.json()
    setSessions(data.sessions || [])
  }

  const openSession = async (id, { updateUrl = true } = {}) => {
    abortRef.current?.abort()
    setChatError('')
    setSessionId(id)
    setSidebarOpen(false)
    if (updateUrl) {
      navigate(`/app/c/${encodeURIComponent(id)}`)
    }
    const res = await apiFetch(`/chat/session/${encodeURIComponent(id)}`, {}, 'student')
    if (!res.ok) return false
    const data = await res.json()
    if (data.course_code) setCourseCode(data.course_code)
    setMessages(
      (data.messages || []).map((m, idx) => ({
        id: m.id || idx,
        role: m.role,
        content: m.content || '',
        metadata: m.metadata || {},
      }))
    )
    return true
  }

  const deleteSession = async (e, id) => {
    e.stopPropagation()
    const res = await apiFetch(`/chat/session/${encodeURIComponent(id)}`, { method: 'DELETE' }, 'student')
    if (!res.ok) return
    setSessions((prev) => prev.filter((s) => s.session_id !== id))
    if (id === sessionId) startNewSession()
  }

  const startNewSession = () => {
    abortRef.current?.abort()
    setSessionId(newSessionId())
    setMessages([])
    setChatError('')
    setSidebarOpen(false)
    setPreviewCitation(null)
    navigate('/app')
    textareaRef.current?.focus()
  }

  const stopGeneration = () => {
    abortRef.current?.abort()
  }

  const handleLogout = async () => {
    abortRef.current?.abort()
    await logoutRequest('student')
    setUser(null)
    setMessages([])
    setSessions([])
    setPreviewCitation(null)
    navigate('/app', { replace: true })
  }

  useEffect(() => {
    bootstrap()
    return () => abortRef.current?.abort()
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: streaming ? 'auto' : 'smooth' })
  }, [messages, streaming])

  const sendMessage = async (rawQuestion) => {
    const question = (rawQuestion ?? input).trim()
    if (!question || streaming || !courseCode) return

    setChatError('')
    setInput('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'

    const history = messages.slice(-4).map((m) => ({
      role: m.role,
      content: m.content,
    }))

    const userMsg = { id: `u_${Date.now()}`, role: 'user', content: question }
    const assistantId = `a_${Date.now()}`
    const assistantMsg = {
      id: assistantId,
      role: 'assistant',
      content: '',
      streaming: true,
      metadata: {},
    }

    setMessages((prev) => [...prev, userMsg, assistantMsg])
    setStreaming(true)
    if (!routeSessionId) {
      navigate(`/app/c/${encodeURIComponent(sessionId)}`, { replace: true })
    }

    const controller = new AbortController()
    abortRef.current = controller

    try {
      await streamChat({
        payload: {
          query: question,
          course_code: courseCode,
          session_id: sessionId,
          history,
          top_k: 3,
        },
        signal: controller.signal,
        onEvent: (data) => {
          setMessages((prev) =>
            prev.map((m) => {
              if (m.id !== assistantId) return m
              if (data.type === 'token') {
                return { ...m, content: m.content + (data.content || '') }
              }
              if (data.type === 'metadata') {
                return {
                  ...m,
                  metadata: {
                    ...m.metadata,
                    crag_decision: data.crag_decision,
                    response_type: data.response_type,
                    citations: data.citations || [],
                    grounding: data.grounding || m.metadata.grounding,
                    standalone_query: data.standalone_query,
                  },
                }
              }
              if (data.type === 'verification') {
                return {
                  ...m,
                  metadata: {
                    ...m.metadata,
                    verification: data.verification || null,
                    grounding: data.grounding || m.metadata.grounding,
                  },
                }
              }
              if (data.type === 'error') {
                return {
                  ...m,
                  content: m.content || data.message || 'An error occurred.',
                }
              }
              return m
            })
          )
        },
      })
    } catch (err) {
      if (err.name === 'AbortError') {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: m.content ? `${m.content}\n\n*Generation stopped.*` : '*Generation stopped.*' }
              : m
          )
        )
      } else {
        setChatError(err.message || 'Could not reach KOGNIT backend.')
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: m.content || 'Unable to generate a response right now.' }
              : m
          )
        )
      }
    } finally {
      abortRef.current = null
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m))
      )
      setStreaming(false)
      loadSessions()
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const handleInputChange = (e) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg)] text-[13px] text-[var(--ink-muted)]">
        Loading KOGNIT...
      </div>
    )
  }

  const hasResetToken =
    typeof window !== 'undefined' &&
    new URLSearchParams(window.location.search).has('reset_token')

  if (!user || hasResetToken) {
    return <AuthPage mode="student" onAuthenticated={bootstrap} />
  }

  const starters = STARTERS[courseCode] || STARTERS.DEFAULT

  return (
    <div className="h-screen flex overflow-hidden bg-[var(--bg)] text-[var(--ink)]">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-stone-900/30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-[264px] shrink-0 bg-[var(--surface)] border-r border-[var(--border)] flex flex-col transition-transform duration-200 ease-out lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b border-[var(--border)]">
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 rounded-md bg-teal-700 text-white flex items-center justify-center text-[11px] font-semibold">
              K
            </div>
            <span className="text-[15px] font-semibold tracking-tight">kognit</span>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="btn-press lg:hidden p-1 text-stone-400 hover:text-stone-700 dark:hover:text-stone-200"
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-3">
          <button
            type="button"
            onClick={startNewSession}
            className="btn-press w-full flex items-center justify-center gap-2 py-2 px-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] hover:bg-[var(--surface-subtle)] text-[13px] font-medium"
          >
            <Plus className="w-4 h-4 text-[var(--ink-muted)]" />
            <span>New session</span>
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-2 pb-3">
          <div className="px-2.5 pt-2 pb-1.5 text-[11px] font-medium text-[var(--ink-muted)]">
            Session threads
          </div>
          {sessions.length === 0 ? (
            <div className="px-2.5 py-6 text-[12.5px] text-[var(--ink-muted)]">
              Your conversations will appear here.
            </div>
          ) : (
            <div className="space-y-0.5">
              {sessions.map((s) => {
                const active = s.session_id === sessionId
                return (
                  <div
                    key={s.session_id}
                    onClick={() => openSession(s.session_id)}
                    className={`group flex items-center gap-2 px-2.5 py-2 rounded-lg cursor-pointer text-[13px] transition-colors ${
                      active
                        ? 'bg-[var(--surface-subtle)] text-[var(--ink)] font-medium'
                        : 'text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)]'
                    }`}
                  >
                    <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-50" />
                    <span className="truncate flex-1">{s.title || 'New session'}</span>
                    <button
                      type="button"
                      onClick={(e) => deleteSession(e, s.session_id)}
                      className="opacity-0 group-hover:opacity-100 p-0.5 text-stone-400 hover:text-red-500 transition-opacity"
                      title="Delete session"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        <div className="px-3.5 py-3 border-t border-[var(--border)] flex items-center justify-between text-[12px] text-[var(--ink-soft)]">
          <div className="flex items-center gap-2 min-w-0">
            <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
            <span className="truncate">{user.name || user.email}</span>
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
      </aside>

      {/* Main Chat Pane */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <header className="h-14 shrink-0 px-4 lg:px-6 bg-[var(--surface)]/85 backdrop-blur border-b border-[var(--border)] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="btn-press lg:hidden p-1.5 rounded-lg border border-[var(--border)] text-[var(--ink-soft)]"
              aria-label="Open sidebar"
            >
              <Menu className="w-4 h-4" />
            </button>
            <span className="text-[14px] font-medium">Student Assistant</span>
            <select
              value={courseCode}
              onChange={(e) => setCourseCode(e.target.value)}
              className="px-2.5 py-1 text-[12.5px] font-medium rounded-lg border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--ink)] focus:outline-none focus:border-teal-600 cursor-pointer"
              aria-label="Select course"
            >
              {courses.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="text-[12px] text-[var(--ink-muted)] hidden md:inline">
              Course-grounded RAG · Hybrid RRF + Verification
            </span>
            <ThemeToggle />
          </div>
        </header>

        {/* Thread */}
        <main className="flex-1 overflow-y-auto px-4 lg:px-6">
          <div className="max-w-[780px] mx-auto py-8">
            {messages.length === 0 ? (
              <div className="pt-12 pb-6 animate-surface-in">
                <div className="w-10 h-10 rounded-xl bg-teal-700 text-white flex items-center justify-center text-base font-semibold mb-5">
                  K
                </div>
                <h1 className="text-[22px] font-semibold tracking-tight">
                  Ask anything about {courseCode || 'your course'}
                </h1>
                <p className="mt-1.5 text-[14.5px] text-[var(--ink-soft)] max-w-lg">
                  Every answer cites exact course pages, separates web fallbacks clearly, and runs automated grounding verification.
                </p>

                <div className="mt-7 grid sm:grid-cols-3 gap-2.5">
                  {starters.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => sendMessage(prompt)}
                      className="btn-press text-left p-3.5 rounded-xl border border-[var(--border)] bg-[var(--surface)] hover:border-teal-600/50 text-[13px] leading-snug text-[var(--ink-soft)] hover:text-[var(--ink)] transition-colors"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  onPreviewPdf={setPreviewCitation}
                />
              ))
            )}
            <div ref={endRef} />
          </div>
        </main>

        {/* Composer */}
        <footer className="shrink-0 px-4 lg:px-6 pb-4 pt-2 bg-[var(--bg)]">
          <div className="max-w-[780px] mx-auto">
            {chatError && (
              <div className="mb-2 rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900 px-3 py-1.5 text-[12px] text-red-700 dark:text-red-300">
                {chatError}
              </div>
            )}
            <div className="flex items-end gap-2 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 shadow-[0_2px_10px_rgba(0,0,0,0.04)] focus-within:border-[var(--border-strong)] transition-colors">
              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={handleInputChange}
                onKeyDown={handleKeyDown}
                placeholder={`Ask a ${courseCode || 'technical'} question...`}
                disabled={streaming}
                className="flex-1 resize-none bg-transparent text-[14.5px] leading-relaxed text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:outline-none max-h-[160px]"
              />
              {streaming ? (
                <button
                  type="button"
                  onClick={stopGeneration}
                  className="btn-press w-8 h-8 rounded-lg bg-stone-900 dark:bg-stone-100 hover:bg-stone-700 dark:hover:bg-stone-200 text-white dark:text-stone-900 flex items-center justify-center shrink-0"
                  aria-label="Stop generating"
                  title="Stop generating"
                >
                  <Square className="w-3.5 h-3.5 fill-current" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => sendMessage()}
                  disabled={!input.trim()}
                  className="btn-press w-8 h-8 rounded-lg bg-teal-700 hover:bg-teal-800 disabled:bg-[var(--surface-subtle)] disabled:text-[var(--ink-muted)] text-white flex items-center justify-center shrink-0"
                  aria-label="Send message"
                >
                  <ArrowUp className="w-4 h-4" />
                </button>
              )}
            </div>
            <div className="mt-2 text-center text-[11.5px] text-[var(--ink-muted)]">
              Press Enter to send · Shift+Enter for new line
            </div>
          </div>
        </footer>
      </div>

      {/* Inline PDF Preview Drawer */}
      <PdfDrawer citation={previewCitation} onClose={() => setPreviewCitation(null)} />
    </div>
  )
}
