import { useEffect, useState, useRef, useCallback } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Copy, Check, Menu as MenuIcon, X as XIcon } from 'lucide-react'
import KognitPrism from '../components/KognitPrism'

const GITHUB_URL = 'https://github.com/sarkarshrayan2-max/Kognit-'
const SETUP_CMD =
  'git clone https://github.com/sarkarshrayan2-max/Kognit-.git && cd Kognit- && ./setup.sh'

const NAV_LINKS = [
  { label: 'Retrieval', to: '/retrieval' },
  { label: 'Architecture', to: '/architecture' },
  { label: 'Docs', to: '/docs' },
  { label: 'GitHub', href: GITHUB_URL, external: true },
]

const navLinkCls =
  'kognit-focus btn-press text-[13px] text-zinc-400 hover:text-white transition-colors'

export default function LandingPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [copiedHero, setCopiedHero] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const buttonRef = useRef(null)
  const menuRef = useRef(null)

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

  const closeMenu = useCallback(() => setMenuOpen(false), [])

  const handleMenuClick = useCallback(
    (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        closeMenu()
      }
    },
    [closeMenu],
  )

  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === 'Escape') closeMenu()
    },
    [closeMenu],
  )

  useEffect(() => {
    document.addEventListener('mousedown', handleMenuClick)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleMenuClick)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [handleMenuClick, handleKeyDown])

  const renderNavLink = (link) => {
    if (link.external) {
      return (
        <a
          key={link.label}
          href={link.href}
          target="_blank"
          rel="noopener noreferrer"
          className={navLinkCls}
          onClick={closeMenu}
        >
          {link.label}
        </a>
      )
    }
    return (
      <Link
        key={link.label}
        to={link.to}
        className={navLinkCls}
        onClick={closeMenu}
      >
        {link.label}
      </Link>
    )
  }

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
    <div className="min-h-screen flex flex-col bg-[#000000] text-[#ededed] selection:bg-white/20 selection:text-white overflow-x-hidden">
      <div className="noise-overlay" aria-hidden="true" />

      {/* Top Navigation */}
      <header className="fixed top-0 inset-x-0 z-40 border-b border-white/[0.06] bg-black/75 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-5 sm:px-8 h-16 flex items-center justify-between">
          <Link
            to="/"
            className="flex items-center gap-2.5 group kognit-focus btn-press"
          >
            <span className="w-5 h-5 rounded-md border border-white/20 bg-white/5 flex items-center justify-center group-hover:border-white/40 transition-colors">
              <svg className="w-3 h-3 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                <path d="M12 2L2 7l10 5 10-5-10-5z" />
                <path d="M2 17l10 5 10-5" />
                <path d="M2 12l10 5 10-5" />
              </svg>
            </span>
            <span className="font-semibold tracking-[0.14em] text-sm text-[#f5f5f5]">KOGNIT</span>
          </Link>

          {/* Desktop navigation (Retrieval, Architecture, Docs, GitHub only — /admin stays hidden) */}
          <nav className="hidden md:flex items-center gap-7">
            {NAV_LINKS.map(renderNavLink)}
          </nav>

          <div className="flex items-center gap-4">
            <Link
              to="/app"
              className="btn-pill rounded-full px-4 py-1.5 text-[13px] font-medium text-[#f5f5f5] kognit-focus btn-press"
            >
              Get started
            </Link>
          </div>

          <button
            ref={buttonRef}
            type="button"
            aria-expanded={menuOpen}
            aria-controls="mobile-menu"
            aria-label="Toggle navigation menu"
            className="md:hidden inline-flex items-center justify-center w-9 h-9 rounded-md border border-white/10 bg-white/5 text-white hover:bg-white/10 kognit-focus btn-press"
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            {menuOpen ? (
              <XIcon className="w-5 h-5" />
            ) : (
              <MenuIcon className="w-5 h-5" />
            )}
          </button>
        </div>
      </header>

      {/* Mobile navigation menu (smooth open/close, accessible aria-expanded) */}
      <nav
        ref={menuRef}
        id="mobile-menu"
        className={`fixed inset-x-0 top-16 z-40 border-b border-white/[0.06] bg-black/90 backdrop-blur-xl mobile-menu-transition ${menuOpen ? 'translate-y-0 opacity-100 visible pointer-events-auto' : '-translate-y-full opacity-0 invisible pointer-events-none'}`}
        aria-label="Mobile navigation"
      >
        <div className="max-w-7xl mx-auto px-5 py-6 flex flex-col gap-4">
          {NAV_LINKS.map(renderNavLink)}
        </div>
      </nav>

      {/* Pure Hero (clean first page — detailed flows live on /retrieval, /architecture, /docs) */}
      <main className="relative flex-1 min-h-[100svh] flex items-center pt-20 pb-12 overflow-hidden">
        <div className="hero-beam" aria-hidden="true" />
        <div className="prism-glow hidden lg:block" aria-hidden="true" />

        <div className="relative z-10 max-w-7xl mx-auto px-5 sm:px-8 w-full">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-6 items-center">
            <div className="lg:col-span-6 space-y-7 pt-6 lg:pt-0">
              <div className="space-y-5">
                <div
                  className="hero-reveal"
                  style={{ '--hero-delay': '0ms' }}
                  aria-hidden="true"
                >
                  <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-white/15 bg-white/[0.04] text-[12px] font-mono tracking-[0.2em] uppercase text-zinc-300">
                    <span className="w-1.5 h-1.5 rounded-full bg-white/80" />
                    KOGNIT
                  </div>
                </div>

                <h1
                  className="hero-headline hero-reveal font-serif text-[3.35rem] sm:text-[4.6rem] xl:text-[5.25rem] leading-[0.98] tracking-[-0.02em] text-[#f5f5f5] font-normal text-balance"
                  style={{ '--hero-delay': '100ms' }}
                >
                  Answers grounded
                  <br />
                  in your courses
                </h1>

                <p
                  className="hero-reveal text-[15px] sm:text-[17px] leading-[1.6] text-zinc-400 max-w-[490px] font-light"
                  style={{ '--hero-delay': '200ms' }}
                >
                  Evidence-grounded academic RAG assistant built with FastAPI, LangGraph, Qdrant, PostgreSQL, Redis, and Groq.
                </p>
              </div>

              <div
                className="hero-reveal flex flex-wrap items-center gap-4 pt-1"
                style={{ '--hero-delay': '300ms' }}
              >
                <Link
                  to="/app"
                  className="btn-pill rounded-full px-6 py-2.5 text-[14px] font-medium text-[#f5f5f5] inline-flex items-center gap-2 kognit-focus btn-press"
                >
                  Get started
                </Link>
                <button
                  type="button"
                  onClick={copyCommand}
                  className="group inline-flex items-center gap-2 px-3 py-2 rounded-full text-[13.5px] text-zinc-400 hover:text-[#f5f5f5] transition-colors cursor-pointer kognit-focus btn-press"
                  title="Copy one-command setup"
                >
                  {copiedHero ? (
                    <Check className="w-4 h-4 text-emerald-400" />
                  ) : (
                    <Copy className="w-4 h-4 text-zinc-500 group-hover:text-zinc-200 transition-colors" />
                  )}
                  <span>{copiedHero ? 'Copied!' : 'Copy setup command'}</span>
                </button>
              </div>

              <div
                className="hero-reveal pt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11.5px] font-mono text-zinc-500"
                style={{ '--hero-delay': '400ms' }}
              >
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-zinc-400" />
                  qwen/qwen3.8-27b
                </span>
                <span>BGE-large + BM25</span>
                <span>RRF + Reranker</span>
                <span>MIT Licensed</span>
              </div>
            </div>

            <div
              className="hero-reveal lg:col-span-6 relative flex items-center justify-center"
              style={{ '--hero-delay': '500ms' }}
            >
              <KognitPrism />
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
