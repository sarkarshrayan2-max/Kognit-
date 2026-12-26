import { Link, useLocation } from 'react-router-dom'

const NAV_LINKS = [
  { label: 'Retrieval', to: '/retrieval' },
  { label: 'Architecture', to: '/architecture' },
  { label: 'Docs', to: '/docs' },
]

export default function PublicHeader() {
  const { pathname } = useLocation()

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-black/80 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto px-5 sm:px-8 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5 kognit-focus btn-press">
          <span className="w-5 h-5 rounded-md border border-white/20 bg-white/5 flex items-center justify-center text-[11px] font-semibold">
            K
          </span>
          <span className="font-semibold tracking-[0.14em] text-sm text-[#f5f5f5]">KOGNIT</span>
        </Link>

        <nav className="hidden md:flex items-center gap-7 text-[13px] text-zinc-400">
          {NAV_LINKS.map((link) => (
            <Link
              key={link.to}
              to={link.to}
              className={
                pathname === link.to
                  ? 'text-white font-medium kognit-focus btn-press'
                  : 'hover:text-white transition-colors kognit-focus btn-press'
              }
            >
              {link.label}
            </Link>
          ))}
        </nav>

        <Link
          to="/app"
          className="btn-pill rounded-full px-4 py-1.5 text-[13px] font-medium text-[#f5f5f5] kognit-focus btn-press"
        >
          Get started
        </Link>
      </div>
    </header>
  )
}
