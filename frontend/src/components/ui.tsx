import type { ReactNode } from 'react'
import { statusColor, titleCase } from '../lib/format'

const ICON_PATHS: Record<string, string> = {
  dashboard: 'M3 3h7v7H3V3zm11 0h7v4h-7V3zM3 14h7v7H3v-7zm11-3h7v10h-7V11z',
  business: 'M3 21V8l6-4v17m0-9h6a2 2 0 012 2v7m-8 0h8M6 11h.01M6 15h.01',
  credit: 'M4 5h16v14H4zM4 10h16M8 15h3',
  market: 'M4 7l2-3h12l2 3M4 7v12h16V7M4 7h16M9 11h6',
  apps: 'M8 4h11v16H8zM5 7H3v13h12v-2M12 9h3m-3 4h3',
  projects: 'M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z',
  alerts: 'M12 3l9 16H3L12 3zm0 6v5m0 2h.01',
  reports: 'M4 20V10m5 10V4m5 16v-7m5 7V8',
  admin: 'M12 3l8 3v6c0 4.5-3.2 7.9-8 9-4.8-1.1-8-4.5-8-9V6l8-3zm-3 9l2 2 4-4',
  check: 'M5 13l4 4L19 7',
  info: 'M12 8h.01M11 12h1v5h1M12 3a9 9 0 100 18 9 9 0 000-18z',
  warn: 'M12 3l9 16H3L12 3zm0 6v5m0 2h.01',
  lock: 'M6 11h12v10H6V11zm3 0V7a3 3 0 016 0v4',
  globe: 'M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z',
  arrow: 'M5 12h14m-6-6l6 6-6 6',
  logout: 'M9 4H5a1 1 0 00-1 1v14a1 1 0 001 1h4m7-4l4-4-4-4m4 4H9',
  menu: 'M4 7h16M4 12h16M4 17h16',
  close: 'M6 6l12 12M18 6L6 18',
  upload: 'M12 16V4m-5 5l5-5 5 5M4 20h16',
  spark: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z',
}

export function Icon({ name, className = 'h-4 w-4' }: { name: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={ICON_PATHS[name] || ICON_PATHS.info} />
    </svg>
  )
}

export function Card({ title, subtitle, actions, children, className = '' }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children?: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && <h3 className="text-base font-semibold text-birhan-900">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  )
}

export function Badge({ value, children, className = '' }: { value?: string | null; children?: ReactNode; className?: string }) {
  const text = children ?? titleCase(value || '')
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-semibold ${value ? statusColor(value) : 'border-slate-200 bg-slate-100 text-slate-600'} ${className}`}>
      {text}
    </span>
  )
}

export function Stat({ label, value, hint, tone = 'default', icon }: { label: string; value: ReactNode; hint?: ReactNode; tone?: 'default' | 'good' | 'warn' | 'bad'; icon?: string }) {
  const toneCls = tone === 'good' ? 'text-teal-700' : tone === 'warn' ? 'text-amber-700' : tone === 'bad' ? 'text-rose-700' : 'text-birhan-900'
  const barCls = tone === 'good' ? 'bg-teal-500' : tone === 'warn' ? 'bg-gold-400' : tone === 'bad' ? 'bg-rose-500' : 'bg-birhan-800'
  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 pl-5 shadow-card">
      <span className={`absolute inset-y-0 left-0 w-1 ${barCls}`} />
      <div className="flex items-start justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</p>
        {icon && (
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-birhan-50 text-birhan-700">
            <Icon name={icon} />
          </span>
        )}
      </div>
      <p className={`mt-1 text-2xl font-bold tracking-tight ${toneCls}`}>{value}</p>
      {hint && <p className="mt-1 text-xs leading-snug text-slate-500">{hint}</p>}
    </div>
  )
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  )
}

export function AlertBox({ kind = 'error', children }: { kind?: 'error' | 'success' | 'info' | 'warning'; children: ReactNode }) {
  const cls = kind === 'error'
    ? 'border-rose-200 bg-rose-50 text-rose-800'
    : kind === 'success'
    ? 'border-teal-200 bg-teal-50 text-teal-800'
    : kind === 'warning'
    ? 'border-gold-200 bg-gold-50 text-gold-800'
    : 'border-birhan-200 bg-birhan-50 text-birhan-800'
  const icon = kind === 'success' ? 'check' : kind === 'warning' ? 'warn' : kind === 'info' ? 'info' : 'warn'
  return (
    <div role={kind === 'error' ? 'alert' : 'status'} className={`flex items-start gap-2 rounded-xl border px-3 py-2.5 text-sm ${cls}`}>
      <Icon name={icon} className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-10 text-sm text-slate-500">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-birhan-200 border-t-birhan-800" />
      {label}
    </div>
  )
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-4 py-8 text-center">
      <p className="text-sm font-semibold text-slate-600">{title}</p>
      {hint && <p className="mt-1 text-sm text-slate-500">{hint}</p>}
    </div>
  )
}

export function ProgressBar({ value, tone = 'bg-teal-500' }: { value: number; tone?: string }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
      <div className={`h-full rounded-full transition-all duration-500 ${tone}`} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  )
}

export function DemoBanner() {
  return (
    <div className="flex items-start gap-2 rounded-xl border border-gold-200 bg-gold-50 px-3 py-2 text-xs text-gold-800">
      <Icon name="info" className="mt-0.5 h-4 w-4 shrink-0" />
      <span><strong>Demonstration data:</strong> every SME, financial record, project and model metric in this prototype is synthetic unless stated otherwise.</span>
    </div>
  )
}

export function Tabs({ tabs, active, onChange }: { tabs: { id: string; label: string; count?: number }[]; active: string; onChange: (id: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-slate-100/80 p-1">
      {tabs.map((t) => (
        <button
          key={t.id}
          onClick={() => onChange(t.id)}
          className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${active === t.id ? 'bg-white text-birhan-900 shadow-sm ring-1 ring-birhan-100' : 'text-slate-600 hover:text-birhan-900'}`}
        >
          {t.label}
          {t.count !== undefined && <span className="ml-1.5 rounded-full bg-slate-200 px-1.5 text-xs text-slate-600">{t.count}</span>}
        </button>
      ))}
    </div>
  )
}

export function QualityBadge({ status }: { status: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    verified: { label: 'Verified source', cls: 'border-teal-200 bg-teal-50 text-teal-800' },
    unverified: { label: 'Unverified declaration', cls: 'border-gold-200 bg-gold-50 text-gold-800' },
    estimated: { label: 'Estimated', cls: 'border-birhan-200 bg-birhan-50 text-birhan-700' },
    missing: { label: 'Missing', cls: 'border-rose-200 bg-rose-50 text-rose-700' },
  }
  const m = map[status] || { label: titleCase(status), cls: 'border-slate-200 bg-slate-100 text-slate-600' }
  return <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${m.cls}`}>{m.label}</span>
}
