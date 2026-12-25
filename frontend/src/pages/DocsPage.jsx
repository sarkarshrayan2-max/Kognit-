import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { BookOpen, ChevronRight, FileText, Home } from 'lucide-react'

const ANCHORS = [
  { id: 'overview', label: 'Overview' },
  { id: 'for-students', label: 'For students' },
  { id: 'for-faculty', label: 'For faculty' },
  { id: 'how-answers-work', label: 'How answers are produced' },
  { id: 'tech-stack', label: 'Tech stack' },
  { id: 'limits', label: 'Limits' },
]

export default function DocsPage() {
  const { pathname } = useLocation()

  useEffect(() => {
    document.title = 'Kognit — Documentation'
  }, [])

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg)] text-[var(--ink)]">
      <header className="border-b border-[var(--border)] bg-[var(--bg)]">
        <div className="max-w-[760px] mx-auto px-6 py-5 flex items-center gap-2">
          <Link
            to="/"
            className="btn-press p-1 text-[var(--ink-muted)] hover:text-[var(--ink)]"
          >
            <Home className="w-4 h-4" />
          </Link>
          <span className="text-[11px] font-medium text-[var(--ink-muted)] uppercase tracking-wider">
            Documentation
          </span>
        </div>
      </header>

      <div className="flex-1 max-w-[760px] mx-auto px-6 py-12 lg:flex lg:gap-8">
        <nav className="hidden lg:block border-r border-[var(--border)] w-[200px] shrink-0">
          <ul className="space-y-1 pt-2">
            {ANCHORS.map((a) => (
              <li key={a.id}>
                <a
                  href={`${pathname}#${a.id}`}
                  className="block px-3 py-2 text-[13px] rounded-lg text-[var(--ink-soft)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink)] transition-colors"
                >
                  {a.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <main className="lg:pl-[220px]">
          <h1 className="text-[20px] font-bold tracking-tight mb-1">Documentation</h1>
          <p className="text-[var(--ink-soft)] text-[14px] mb-10 leading-relaxed">
            Public guide to Kognit, the evidence-grounded academic study assistant.
            Admin-only pages and internal setup are not covered here.
          </p>

          <section id="overview" className="mb-14">
            <h2 className="text-[16px] font-semibold mb-3">Overview</h2>
            <p className="text-[var(--ink-soft)] text-[14px] leading-relaxed max-w-[38ch]">
              Kognit helps students get answers from their own course material.
              Faculty upload PDFs for a course, students pick that course and ask a
              question, and Kognit retrieves the relevant passages, answers with
              citations, and runs an automated grounding check so each answer is
              labeled Verified or Needs Review.
            </p>
          </section>

          <section id="for-students" className="mb-14">
            <h2 className="text-[16px] font-semibold mb-3">For students</h2>
            <ol className="list-decimal pl-5 space-y-3 text-[14px] text-[var(--ink-soft)] leading-relaxed max-w-[38ch]">
              <li>
                Sign up or sign in at the <Link to="/app">student app</Link>.
              </li>
              <li>
                Pick your course from the dropdown and type a question in the
                composer.
              </li>
              <li>
                Read the answer. Each course-grounded answer cites the exact
                document and page it came from; click a citation to open the
                source page.
              </li>
              <li>
                Check the badge at the end of the answer.{' '}
                <strong>Verified</strong> means the answer is supported by its
                cited sources; <strong>Needs Review</strong> means treat it with
                caution and check the cited page yourself.
              </li>
            </ol>
          </section>

          <section id="for-faculty" className="mb-14">
            <h2 className="text-[16px] font-semibold mb-3">For faculty</h2>
            <p className="text-[14px] text-[var(--ink-soft)] leading-relaxed max-w-[38ch]">
              Course material is added by uploading a PDF through the admin
              console (admins and faculty only — the URL is typed directly, not
              linked from public pages). The PDF text and tables are extracted
              (OCR when needed), split into chunks, embedded, and stored in the
              course vector index so students can retrieve from that course.
            </p>
          </section>

          <section id="how-answers-work" className="mb-14">
            <h2 className="text-[16px] font-semibold mb-3">How answers are produced</h2>
            <p className="text-[14px] text-[var(--ink-soft)] leading-relaxed max-w-[38ch]">
              When you ask a question:
            </p>
            <ol className="list-decimal pl-5 space-y-2 text-[14px] text-[var(--ink-soft)] leading-relaxed max-w-[38ch] mt-4">
              <li>The question is condensed and its intent detected. Greetings, off-topic questions, and follow-ups about earlier messages are answered without retrieval.</li>
              <li>Long-term memory is loaded for the session.</li>
              <li>Hybrid retrieval runs dense (BGE-large) and sparse (BM25) search, fuses the results, and reranks with a BGE reranker.</li>
              <li>CRAG routing decides whether to use course material, add web sources, fall back to the web, or decline as out of scope.</li>
              <li>The answer is streamed from Groq.</li>
              <li>After streaming, the answer is verified against its sources and labeled Verified or Needs Review.</li>
            </ol>
          </section>

          <section id="tech-stack" className="mb-14">
            <h2 className="text-[16px] font-semibold mb-3">Tech stack</h2>
            <ul className="list-disc pl-5 space-y-2 text-[14px] text-[var(--ink-soft)] leading-relaxed max-w-[38ch]">
              <li>React 18 + Vite + Tailwind v4 frontend, served by nginx</li>
              <li>FastAPI backend with LangGraph orchestration</li>
              <li>Qdrant (vector store), PostgreSQL (users, courses, documents, chats), Redis (sessions, rate limits)</li>
              <li>Groq (language model), Tavily (web search on approved domains)</li>
            </ul>
          </section>

          <section id="limits" className="mb-14">
            <h2 className="text-[16px] font-semibold mb-3">Limits</h2>
            <ul className="list-disc pl-5 space-y-2 text-[14px] text-[var(--ink-soft)] leading-relaxed max-w-[38ch]">
              <li>Answers can be wrong. Always check the cited page before relying on an answer.</li>
              <li>Some answers use web sources from an approved list of domains; these are marked clearly and are not course material.</li>
              <li>Off-topic and out-of-scope questions are declined rather than guessed at.</li>
            </ul>
          </section>
        </main>
      </div>

      <footer className="border-t border-[var(--border)] bg-[var(--surface)] mt-auto py-6">
        <div className="max-w-[760px] mx-auto px-6 text-center text-[12px] text-[var(--ink-muted)]">
          <Link to="/app" className="text-[var(--ink)] hover:text-[var(--accent)]">Student app</Link>
          &nbsp;·&nbsp;
          <a href="https://github.com/sarkarshrayan2-max/Kognit-" target="_blank" rel="noopener noreferrer" className="text-[var(--ink)] hover:text-[var(--accent)]">GitHub</a>
        </div>
      </footer>
    </div>
  )
}
