import { useState } from 'react'
import { NavLink, Outlet, useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { getLang, setLang, t, type Lang } from '../lib/i18n'
import { Icon } from './ui'
import { Logo } from './Logo'

export { Logo }

const ROLE_LABEL: Record<string, string> = {
  sme: 'SME owner',
  credit_officer: 'Credit officer',
  monitoring_officer: 'Monitoring officer',
  fi_partner: 'Financial institution partner',
  admin: 'Administrator',
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [lang, setLangState] = useState<Lang>(getLang())
  if (!user) return null
  const isSme = user.role === 'sme'

  const links: { to: string; label: string; icon: string }[] = isSme
    ? [
        { to: '/app/dashboard', label: t('dashboard', lang), icon: 'dashboard' },
        { to: '/app/profile', label: lang === 'am' ? 'የእኔ ንግድ' : 'My business', icon: 'business' },
        { to: '/app/trust', label: lang === 'am' ? 'ታማኝነት እና ግላዊነት' : 'Trust & privacy', icon: 'lock' },
        { to: '/app/credit', label: t('credit', lang), icon: 'credit' },
        { to: '/app/marketplace', label: t('marketplace', lang), icon: 'market' },
        { to: '/app/applications', label: t('applications', lang), icon: 'apps' },
        { to: '/app/projects', label: t('projects', lang), icon: 'projects' },
        { to: '/app/alerts', label: t('alerts', lang), icon: 'alerts' },
      ]
    : [
        { to: '/app/dashboard', label: t('dashboard', lang), icon: 'dashboard' },
        { to: '/app/smes', label: lang === 'am' ? 'ንግዶች' : 'Businesses', icon: 'business' },
        ...(['admin', 'credit_officer'].includes(user.role)
          ? [{ to: '/app/verification', label: lang === 'am' ? 'ማረጋገጫ ሥራ ቦታ' : 'Verification', icon: 'check' }]
          : []),
        { to: '/app/credit', label: t('credit', lang), icon: 'credit' },
        { to: '/app/applications', label: t('applications', lang), icon: 'apps' },
        { to: '/app/projects', label: t('projects', lang), icon: 'projects' },
        { to: '/app/alerts', label: t('alerts', lang), icon: 'alerts' },
        { to: '/app/analytics', label: lang === 'am' ? 'ሪፖርቶች እና ሞዴሎች' : 'Reports & models', icon: 'reports' },
        ...(user.role === 'admin' ? [{ to: '/app/admin', label: lang === 'am' ? 'አስተዳደር' : 'Administration', icon: 'admin' }] : []),
      ]

  const toggleLang = () => {
    const next: Lang = lang === 'en' ? 'am' : 'en'
    setLang(next)
    setLangState(next)
  }

  const NavItems = ({ onClick }: { onClick?: () => void }) => (
    <nav className="flex flex-col gap-1" aria-label="Main navigation">
      {links.map((l) => (
        <NavLink
          key={l.to}
          to={l.to}
          onClick={onClick}
          className={({ isActive }) =>
            `group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
              isActive ? 'bg-white/10 text-white shadow-inner ring-1 ring-white/10' : 'text-birhan-200 hover:bg-white/5 hover:text-white'
            }`
          }
        >
          {({ isActive }) => (
            <>
              <span className={`flex h-7 w-7 items-center justify-center rounded-md ${isActive ? 'bg-gold-400 text-birhan-900' : 'bg-white/5 text-birhan-200 group-hover:text-gold-300'}`}>
                <Icon name={l.icon} className="h-4 w-4" />
              </span>
              <span className="truncate">{l.label}</span>
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )

  const initials = user.full_name.split(' ').map((s) => s[0]).slice(0, 2).join('').toUpperCase()

  return (
    <div className="min-h-screen bg-canvas">
      <header className="sticky top-0 z-30 border-b border-birhan-900 bg-birhan-800 text-white lg:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <Link to="/app/dashboard" className="flex items-center gap-2 text-lg font-bold tracking-tight">
            <Logo /> Birhan <span className="text-xs font-medium text-birhan-200">ብርሃን</span>
          </Link>
          <div className="flex items-center gap-2">
            <button onClick={toggleLang} aria-label="Switch language" className="rounded-md border border-white/20 px-2 py-1 text-xs font-semibold text-birhan-100 hover:bg-white/10">{lang === 'en' ? 'EN' : 'አማ'}</button>
            <button onClick={() => setOpen(!open)} aria-label="Toggle menu" className="flex items-center gap-1.5 rounded-md border border-white/20 px-2.5 py-1 text-sm font-semibold text-white hover:bg-white/10">
              <Icon name={open ? 'close' : 'menu'} /> {open ? (lang === 'am' ? 'ዝጋ' : 'Close') : (lang === 'am' ? 'ምናሌ' : 'Menu')}
            </button>
          </div>
        </div>
        {open && (
          <div className="border-t border-white/10 bg-birhan-900 px-3 py-3">
            <NavItems onClick={() => setOpen(false)} />
            <button
              onClick={() => { logout(); navigate('/') }}
              className="mt-2 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium text-rose-300 hover:bg-white/5"
            >
              <Icon name="logout" /> {t('signOut', lang)}
            </button>
          </div>
        )}
      </header>

      <div className="mx-auto flex max-w-[1440px]">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-birhan-800 px-4 py-5 text-white lg:flex">
          <Link to="/app/dashboard" className="mb-1 flex items-center gap-2.5 px-2 text-xl font-bold tracking-tight">
            <Logo /> Birhan <span className="text-sm font-medium text-birhan-200">ብርሃን</span>
          </Link>
          <p className="mb-6 px-2 pl-[46px] text-[11px] uppercase tracking-wider text-birhan-300">{ROLE_LABEL[user.role] || user.role}</p>
          <NavItems />
          <div className="mt-auto space-y-3 rounded-xl border border-white/10 bg-white/5 p-3">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gold-400 text-xs font-black text-birhan-900">{initials || 'ብ'}</span>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-white">{user.full_name}</p>
                <p className="truncate text-xs text-birhan-200">{user.organization || ROLE_LABEL[user.role] || user.role}</p>
              </div>
            </div>
            <div className="flex gap-2">
              <button onClick={toggleLang} className="flex-1 rounded-md border border-white/15 px-2 py-1 text-xs font-semibold text-birhan-100 hover:bg-white/10">
                {lang === 'en' ? 'አማርኛ' : 'English'}
              </button>
              <button onClick={() => { logout(); navigate('/') }} className="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-rose-300 hover:bg-white/10">
                <Icon name="logout" className="h-3.5 w-3.5" /> {t('signOut', lang)}
              </button>
            </div>
          </div>
        </aside>

        <main className="min-w-0 flex-1 px-4 py-5 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-6xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-birhan-900">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm leading-relaxed text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}
