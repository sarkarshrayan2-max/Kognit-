import { useEffect } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowRight,
  FileText,
  Globe,
  ShieldCheck,
  Zap,
} from 'lucide-react'
import ThemeToggle from '../components/ThemeToggle'

const GITHUB_URL = 'https://github.com/sarkarshrayan2-max/Kognit-'

export default function LandingPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()

  useEffect(() => {
    document.title = 'Kognit — Answers from your course material'
  }, [])

  // Password-reset and invitation emails point at /app with a token.
  // The frontend does not handle these parameters yet; acknowledge them here
  // by continuing to the student app with the query string intact.
  useEffect(() => {
    const resetToken = searchParams.get('reset_token')
    const invite = searchParams.get('invite')
    if (resetToken || invite) {
      navigate(
        `/app?${resetToken ? `reset_token=${encodeURIComponent(resetToken)}` : `invite=${encodeURIComponent(invite)}`}`,
        { replace: true },
      )
    }
  }, [navigate, searchParams])

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg)] text-[var(--ink)]">
      <header
        className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--bg)]/80 backdrop-blur"
      >
        <div className="max-w-[760px] mx-auto px-6">
          <div className="flex flex-col lg:flex-row items-center justify-between gap-4 py-5">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-md bg-teal-700 text-white flex items-center justify-center text-xs font-semibold">
                K
              </div>
              <span className="text-[17px] font-semibold tracking-tight">
                kognit
              </span>
            </div>
            <nav className="hidden lg:flex flex-col lg:flex-row items-center gap-6 text-[13px] text-[var(--ink-soft)]">
              <Link
                to="#architecture"
                className="btn-press px-3 py-1.5 rounded-lg border border-transparent hover:border-[var(--border-strong)] hover:text-[var(--ink)] transition-colors"
              >
                Architecture
              </Link>
              <Link
                to="/docs"
                className="btn-press px-3 py-1.5 rounded-lg border border-transparent hover:border-[var(--border-strong)] hover:text-[var(--ink)] transition-colors"
              >
                Docs
              </Link>
            </nav>
            <div className="flex items-center gap-2 w-full lg:w-auto justify-end lg:justify-start">
              <ThemeToggle />
              <Link to="/app">
                <button
                  type="button"
                  className="btn-press inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] text-[13px] font-medium hover:bg-[var(--surface-subtle)] transition-colors"
                >
                  Student login <ArrowRight className="w-3 h-3" />
                </button>
              </Link>
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="max-w-[760px] mx-auto px-6 py-20 lg:py-28 text-center">
          <h1 className="text-[30px] lg:text-[44px] font-bold tracking-tight">
            Answers from your course material, with the page to prove it.
          </h1>
          <p className="mt-5 text-[var(--ink-soft)] text-[15px] leading-relaxed max-w-[2xl] mx-auto">
            Kognit is a study assistant built on your uploaded course material.
            Every answer cites the exact course page, runs an automated grounding
            check, and shows a Verified or Needs Review badge — so you know what
            to trust and what to double-check.
          </p>
          <div className="mt-12 flex flex-col sm:flex-row gap-4 justify-center">
            <Link to="/app">
              <button
                type="button"
                className="btn-press inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-[var(--accent)] text-white text-[14px] font-semibold hover:bg-[var(--accent-hover)] transition-colors shadow-sm"
              >
                Student login <ArrowRight className="w-4 h-4" />
              </button>
            </Link>
            <Link to="/docs">
              <button
                type="button"
                className="btn-press inline-flex items-center gap-2 px-5 py-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] text-[14px] font-semibold hover:bg-[var(--surface-subtle)] transition-colors"
              >
                Read the docs
              </button>
            </Link>
          </div>
        </section>

        {/* What it does */}
        <section className="border-y border-[var(--border)] bg-[var(--surface)]">
          <div className="max-w-[760px] mx-auto px-6 py-16 lg:py-24">
            <div className="text-center mb-14">
              <h2 className="text-[20px] font-semibold tracking-tight">What it does</h2>
              <p className="mt-3 text-[var(--ink-muted)] text-[14px]">
                Built for engineering coursework — DBMS, computer organization,
                machine learning, operating systems, and more.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
              {[
                {
                  icon: Zap,
                  title: 'Hybrid search over your PDFs',
                  body: 'Dense (BGE-large) and sparse (BM25) retrieval, rank fusion, and reranking across your course documents.',
                },
                {
                  icon: FileText,
                  title: 'Citations that open the page',
                  body: 'Every course answer links back to the exact document and page it came from.',
                },
                {
                  icon: ShieldCheck,
                  title: 'Verification badge',
                  body: 'Answers are checked against their sources after streaming and labeled Verified or Needs Review.',
                },
                {
                  icon: Globe,
                  title: 'Restricted web fallback',
                  body: 'When course material is not enough, only approved subject domains are searched, and web answers are marked clearly.',
                },
              ].map((item) => (
                <div
                  key={item.title}
                  className="border border-[var(--border)] rounded-xl p-6 bg-[var(--bg)] hover:border-[var(--border-strong)] transition-colors"
                >
                  <div className="w-8 h-8 rounded-lg bg-[var(--accent-soft)] text-[var(--accent)] flex items-center justify-center mb-4 shrink-0">
                    <item.icon className="w-5 h-5" />
                  </div>
                  <h3 className="text-[14px] font-semibold mb-2">{item.title}</h3>
                  <p className="text-[13px] text-[var(--ink-soft)] leading-relaxed">
                    {item.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* How it works */}
        <section className="max-w-[760px] mx-auto px-6 py-16 lg:py-24">
          <div className="text-center mb-14">
            <h2 className="text-[20px] font-semibold tracking-tight">How it works</h2>
            <p className="mt-3 text-[var(--ink-muted)] text-[14px]">
              From upload to a cited answer, in three steps.
            </p>
          </div>
          <div className="space-y-10">
            {[
              {
                n: '1',
                title: 'Faculty upload course PDFs',
                body: 'Text and tables are extracted (OCR when needed), split into chunks, embedded, and stored in the course vector index.',
              },
              {
                n: '2',
                title: 'Students pick a course and ask',
                body: 'Select your course, type a question, and send it. Greetings, off-topic questions, and follow-ups about earlier messages are answered without retrieval.',
              },
              {
                n: '3',
                title: 'Kognit retrieves, answers, and cites',
                body: 'Hybrid search finds the right passages, the answer is streamed, then verified against its sources — with the page to prove it.',
              },
            ].map((step) => (
              <div key={step.n} className="flex items-start gap-4">
                <div className="shrink-0 w-9 h-9 rounded-full bg-[var(--accent)] text-white flex items-center justify-center text-[15px] font-semibold flex-shrink-0">
                  {step.n}
                </div>
                <div>
                  <h3 className="text-[14.5px] font-semibold">{step.title}</h3>
                  <p className="mt-1.5 text-[14px] text-[var(--ink-soft)] leading-relaxed">
                    {step.body}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Architecture */}
        <section id="architecture" className="border-y border-[var(--border)] bg-[var(--bg)] py-16 lg:py-24">
          <div className="max-w-[760px] mx-auto px-6">
            <div className="text-center mb-14">
              <h2 className="text-[20px] font-semibold tracking-tight">Architecture</h2>
              <p className="mt-3 text-[var(--ink-muted)] text-[14px]">
                A student question flows through the LangGraph pipeline; course
                material is added through PDF ingestion.
              </p>
            </div>
            <div className="mx-auto" style={{ maxWidth: 700 }}>
              <ArchitectureDiagram />
            </div>
            <p className="mt-8 text-[12.5px] text-[var(--ink-muted)] leading-relaxed max-w-[64ch]">
              Text alternative: a student asks a question in the React app
              (served by nginx), which calls FastAPI. The LangGraph pipeline
              condenses the question and detects intent, loads long-term memory,
              runs hybrid retrieval (dense BGE-large and sparse BM25 with rank
              fusion and BGE reranking), routes via CRAG (course material, add
              web sources, fall back to web, or decline out of scope), generates
              and streams the answer with Groq, then verifies it against its
              sources and shows a Verified or Needs Review badge. Faculty and
              admins add material by uploading a PDF: text and tables are
              extracted (OCR when needed), chunked, embedded, and stored in
              Qdrant. Data stores are Qdrant (vectors), PostgreSQL (users,
              courses, documents, chats), and Redis (sessions and rate limits).
              External services are Groq (language model) and Tavily (web search
              limited to approved domains).
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-[var(--border)] bg-[var(--surface)] mt-auto">
        <div className="max-w-[760px] mx-auto px-6 py-10">
          <div className="flex flex-col lg:flex-row items-center justify-between gap-4 text-[12px] text-[var(--ink-muted)]">
            <div className="flex items-center gap-5 text-[var(--ink-soft)]">
              <Link
                to="/app"
                className="btn-press text-[var(--ink)] hover:text-[var(--accent)] font-medium transition-colors"
              >
                Student login
              </Link>
              <span className="mx-1">/</span>
              <Link
                to="/docs"
                className="btn-press text-[var(--ink)] hover:text-[var(--accent)] font-medium transition-colors"
              >
                Docs
              </Link>
              <span className="mx-1">/</span>
              <a
                href={GITHUB_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-press text-[var(--ink)] hover:text-[var(--accent)] font-medium transition-colors"
              >
                GitHub
              </a>
            </div>
            <p className="text-[var(--ink-soft)]">
              © 2026 Kognit. <a href={`${GITHUB_URL}#license`} className="text-[var(--ink)] hover:text-[var(--accent)]">MIT license</a>.
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}

function ArchitectureDiagram() {
  return (
    <div
      role="img"
      aria-label="Kognit architecture diagram"
      className="border border-[var(--border)] rounded-2xl bg-[var(--surface)] p-6 lg:p-8"
    >
      <div className="mx-auto" style={{ maxWidth: 560 }}>
        {/* Section: asking a question */}
        <div className="text-center mb-6">
          <h3 className="text-[14px] font-semibold text-[var(--ink-muted)] uppercase tracking-wider">
            Asking a question (Flow A)
          </h3>
        </div>
        <div className="flex flex-col items-center gap-3">
          <Box>Student</Box>
          <DownArrow />
          <Box>React web app (served by nginx)</Box>
          <DownArrow />
          <Box>FastAPI backend</Box>
          <DownArrow />
          <Box>LangGraph pipeline</Box>
        </div>

        <div className="mt-8 mb-2 border-t border-[var(--border)]/50 pt-4">
          <h3 className="text-[12.5px] font-semibold text-[var(--ink-muted)] uppercase tracking-wider mb-3">
            LangGraph pipeline steps
          </h3>
          <div className="flex flex-col gap-2">
            {[
              'Condense the question and detect intent — greetings, off-topic, and chat-history questions are answered here without retrieval.',
              'Load long-term memory.',
              'Hybrid retrieval: dense (BGE-large) + sparse (BM25), rank fusion, BGE reranker.',
              'CRAG routing: course material, add web sources, fall back to web, or decline out of scope.',
              'Generate and stream the answer (Groq).',
              'After streaming: verify against sources and show the badge.',
            ].map((text, i) => (
              <div
                key={i}
                className="flex items-start gap-3 border-l-2 border-l-[var(--border-strong)] pl-4 pr-2"
              >
                <span className="shrink-0 w-5 h-5 rounded-full border border-[var(--border)] bg-[var(--bg)] flex items-center justify-center text-[11px] font-semibold text-[var(--ink-soft)]">
                  {i + 1}
                </span>
                <p className="text-[12.5px] leading-relaxed text-[var(--ink)]">{text}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Section: adding material */}
        <div className="mt-10 mb-2 border-t border-[var(--border)]/50 pt-4">
          <h3 className="text-[12.5px] font-semibold text-[var(--ink-muted)] uppercase tracking-wider mb-3">
            Adding course material (Flow B)
          </h3>
          <div className="flex flex-col sm:flex-row items-center gap-2">
            <Box small>Faculty / admin</Box>
            <div className="flex items-center gap-2">
              <DownArrow className="sm:hidden" />
              <RightArrow className="hidden sm:flex" />
            </div>
            <Box small>Upload PDF</Box>
            <div className="flex items-center gap-2">
              <DownArrow className="sm:hidden" />
              <RightArrow className="hidden sm:flex" />
            </div>
            <Box small>Extract text &amp; tables</Box>
            <div className="flex items-center gap-2">
              <DownArrow className="sm:hidden" />
              <RightArrow className="hidden sm:flex" />
            </div>
            <Box small>(OCR when needed)</Box>
            <div className="flex items-center gap-2">
              <DownArrow className="sm:hidden" />
              <RightArrow className="hidden sm:flex" />
            </div>
            <Box small>Chunk → Embed</Box>
            <div className="flex items-center gap-2">
              <DownArrow className="sm:hidden" />
              <RightArrow className="hidden sm:flex" />
            </div>
            <Box small accent>Qdrant</Box>
          </div>
        </div>

        {/* Data stores */}
        <div className="mt-10">
          <h3 className="text-[12.5px] font-semibold text-[var(--ink-muted)] uppercase tracking-wider mb-4">
            Data stores
          </h3>
          <div className="grid sm:grid-cols-3 gap-3">
            <StoreBox title="Qdrant">Vectors — course chunks</StoreBox>
            <StoreBox title="PostgreSQL">Users, courses, documents, chats</StoreBox>
            <StoreBox title="Redis">Sessions, rate limits</StoreBox>
          </div>
        </div>

        {/* External services */}
        <div className="mt-6">
          <h3 className="text-[12.5px] font-semibold text-[var(--ink-muted)] uppercase tracking-wider mb-4">
            External services
          </h3>
          <div className="grid sm:grid-cols-2 gap-3">
            <StoreBox title="Groq">Language model</StoreBox>
            <StoreBox title="Tavily">Web search, approved domains only</StoreBox>
          </div>
        </div>
      </div>
    </div>
  )
}

function Box({ children, small, accent }) {
  return (
    <div
      className={`rounded-lg border border-[var(--border)] bg-[var(--bg)] p-2 text-center text-[12px] font-medium text-[var(--ink)] ${
        small ? 'px-2' : 'px-4'
      } ${accent ? 'bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent)]' : ''} ${small ? '' : 'max-w-xs'}`}
    >
      {children}
    </div>
  )
}

function StoreBox({ title, children }) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
      <div className="text-[11px] font-semibold text-[var(--ink-muted)] uppercase tracking-wider mb-1">
        {title}
      </div>
      <div className="text-[12px] text-[var(--ink)]">{children}</div>
    </div>
  )
}

function DownArrow() {
  return (
    <svg className="w-4 h-4 shrink-0 text-[var(--ink-muted)]" viewBox="0 0 16 16" fill="none">
      <path stroke="currentColor" stroke-linecap="round" stroke-width="1.5" d="M8 2v12 M12 6l-4 4-4-4" />
    </svg>
  )
}

function RightArrow() {
  return (
    <svg className="w-4 h-4 shrink-0 text-[var(--ink-muted)]" viewBox="0 0 16 16" fill="none">
      <path stroke="currentColor" stroke-linecap="round" stroke-width="1.5" d="M2 8h12 M10 2l4 4-4 4" />
    </svg>
  )
}
