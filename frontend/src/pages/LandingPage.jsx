import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import KognitPrism from '../components/KognitPrism'

const GITHUB_URL = 'https://github.com/sarkarshrayan2-max/Kognit-'
const SETUP_CMD =
  'git clone https://github.com/sarkarshrayan2-max/Kognit-.git && cd Kognit- && ./setup.sh'

export default function LandingPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [copiedHero, setCopiedHero] = useState(false)

  useEffect(() => {
    document.title = 'KOGNIT — Answers grounded in your courses'
  }, [])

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

  const copyCommand = async () => {
    let ok = false
    try {
      await navigator.clipboard.writeText(SETUP_CMD)
      ok = true
    } catch {
      const ta = document.createElement('textarea')
      ta.value = SETUP_CMD
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.focus()
      ta.select()
      ok = document.execCommand('copy')
      document.body.removeChild(ta)
    }
    if (ok) {
      setCopiedHero(true)
      setTimeout(() => setCopiedHero(false), 1800)
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-black text-[#ededed] selection:bg-white/20 selection:text-white overflow-x-hidden">
      <div className="noise-overlay" aria-hidden="true" />

      {/* Top Navigation */}
      <header className="fixed top-0 inset-x-0 z-40 border-b border-white/[0.06] bg-black/75 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-5 sm:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5 group">
            <span className="w-5 h-5 rounded-md border border-white/20 bg-white/5 flex items-center justify-center group-hover:border-white/40 transition-colors">
              <svg className="w-3 h-3 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                <path d="M12 2L2 7l10 5 10-5-10-5z" />
                <path d="M2 17l10 5 10-5" />
                <path d="M2 12l10 5 10-5" />
              </svg>
            </span>
            <span className="font-semibold tracking-[0.14em] text-sm text-[#f5f5f5]">KOGNIT</span>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-[13px] text-zinc-400">
            <Link to="/retrieval" className="hover:text-white transition-colors">Retrieval</Link>
            <Link to="/architecture" className="hover:text-white transition-colors">Architecture</Link>
            <Link to="/docs" className="hover:text-white transition-colors">Docs</Link>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-white transition-colors"
            >
              GitHub
            </a>
          </nav>

          <div className="flex items-center gap-4">
            <Link to="/app" className="btn-pill rounded-full px-4 py-1.5 text-[13px] font-medium text-[#f5f5f5]">
              Get started
            </Link>
          </div>
        </div>
      </header>

      {/* Pure Hero (clean first page) */}
      <main className="relative flex-1 min-h-[100svh] flex items-center pt-20 pb-12 overflow-hidden">
        <div className="hero-beam" aria-hidden="true" />
        <div className="prism-glow hidden lg:block" aria-hidden="true" />

        <div className="relative z-10 max-w-7xl mx-auto px-5 sm:px-8 w-full">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-6 items-center">
            <div className="lg:col-span-6 space-y-7 pt-6 lg:pt-0">
              <div className="space-y-5">
                <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-white/15 bg-white/[0.04] text-[12px] font-mono tracking-[0.2em] uppercase text-zinc-300">
                  <span className="w-1.5 h-1.5 rounded-full bg-white/80" />
                  KOGNIT
                </div>
                <h1 className="font-serif text-[3.35rem] sm:text-[4.6rem] xl:text-[5.25rem] leading-[0.98] tracking-[-0.02em] text-[#f5f5f5] font-normal">
                  Answers grounded
                  <br />
                  in your courses
                </h1>
                <p className="text-[15px] sm:text-[17px] leading-[1.6] text-zinc-400 max-w-[490px] font-light">
                  Evidence-grounded academic RAG assistant built with FastAPI, LangGraph, Qdrant, PostgreSQL, Redis, and Groq.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-4 pt-1">
                <Link to="/app" className="btn-pill rounded-full px-6 py-2.5 text-[14px] font-medium text-[#f5f5f5] inline-flex items-center gap-2">
                  Get started
                </Link>
                <button
                  type="button"
                  onClick={copyCommand}
                  className="group inline-flex items-center gap-2 px-3 py-2 rounded-full text-[13.5px] text-zinc-400 hover:text-[#f5f5f5] transition-colors cursor-pointer"
                  title="Copy one-command setup"
                >
                  <svg className="w-4 h-4 text-zinc-500 group-hover:text-zinc-200 transition-colors" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                  <span>{copiedHero ? 'Copied!' : 'Copy setup command'}</span>
                </button>
              </div>

              <div className="pt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11.5px] font-mono text-zinc-500">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-zinc-400" />
                  qwen/qwen3.8-27b
                </span>
                <span>BGE-large + BM25</span>
                <span>RRF + Reranker</span>
                <span>MIT Licensed</span>
              </div>
            </div>

            <div className="lg:col-span-6 relative flex items-center justify-center">
              <KognitPrism />
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
