import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Field, Icon } from '../components/ui'
import { Logo } from '../components/Layout'
import { REGIONS, SECTORS } from '../lib/format'

export default function Register() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: '', email: '', phone: '', password: '', language: 'en',
    business_name: '', sector: SECTORS[2], region: REGIONS[0], city: 'Addis Ababa',
  })
  const [assisted, setAssisted] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/auth/register', { method: 'POST', body: JSON.stringify(form) })
      await login(form.email, form.password)
      navigate('/app/profile')
    } catch (err: any) {
      setError(err.message || 'Registration failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-5">
      <aside className="relative hidden overflow-hidden bg-birhan-900 p-10 text-white lg:col-span-2 lg:flex lg:flex-col">
        <div className="pointer-events-none absolute inset-0" aria-hidden="true">
          <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-gold-400/15 blur-3xl" />
          <div className="absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-teal-500/15 blur-3xl" />
        </div>
        <Link to="/" className="relative flex items-center gap-2.5 text-xl font-bold tracking-tight">
          <Logo /> Birhan <span className="text-sm font-medium text-birhan-200">ብርሃን</span>
        </Link>
        <div className="relative my-auto">
          <p className="text-xs font-bold uppercase tracking-widest text-gold-300">For Ethiopian SMEs</p>
          <h1 className="mt-3 text-3xl font-black leading-tight">Your business, seen in a new light.</h1>
          <ol className="mt-6 space-y-4 text-sm text-birhan-100">
            {[
              'Create a profile for your business — no audited statements required.',
              'Record monthly revenue and expenses, or connect verified statements later.',
              'Get an explainable assessment and see which financing fits you.',
              'Track applications and submit project progress evidence from your phone.',
            ].map((t, i) => (
              <li key={t} className="flex gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold-400 text-xs font-bold text-birhan-900">{i + 1}</span>
                <span className="leading-relaxed">{t}</span>
              </li>
            ))}
          </ol>
        </div>
        <p className="relative text-xs text-birhan-300">Assisted registration is available for entrepreneurs who prefer in-person help.</p>
      </aside>

      <div className="flex items-center justify-center px-4 py-10 sm:px-8 lg:col-span-3">
        <div className="w-full max-w-2xl">
          <Link to="/" className="mb-6 flex items-center justify-center gap-2 text-xl font-bold text-birhan-900 lg:hidden">
            <Logo /> Birhan <span className="text-sm font-medium text-slate-400">ብርሃን</span>
          </Link>
          <form onSubmit={submit} className="card space-y-5">
            <div>
              <h1 className="text-2xl font-bold text-birhan-900">Register your business</h1>
              <p className="mt-1 text-sm text-slate-500">Create an owner account and a basic business profile. You can complete the remaining details after signing in.</p>
            </div>
            {error && <AlertBox>{error}</AlertBox>}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Full name"><input className="input" autoComplete="name" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} required minLength={2} /></Field>
              <Field label="Phone"><input className="input" value={form.phone} onChange={(e) => set('phone', e.target.value)} placeholder="+2519…" /></Field>
              <Field label="Email"><input className="input" type="email" autoComplete="email" value={form.email} onChange={(e) => set('email', e.target.value)} required /></Field>
              <Field label="Password" hint="At least 8 characters, with a letter and a number."><input className="input" type="password" autoComplete="new-password" value={form.password} onChange={(e) => set('password', e.target.value)} required minLength={8} /></Field>
              <Field label="Business name"><input className="input" value={form.business_name} onChange={(e) => set('business_name', e.target.value)} required /></Field>
              <Field label="Preferred language">
                <select className="input" value={form.language} onChange={(e) => set('language', e.target.value)}>
                  <option value="en">English</option>
                  <option value="am">አማርኛ (Amharic)</option>
                </select>
              </Field>
              <Field label="Sector">
                <select className="input" value={form.sector} onChange={(e) => set('sector', e.target.value)}>
                  {SECTORS.map((s) => <option key={s}>{s}</option>)}
                </select>
              </Field>
              <Field label="Region">
                <select className="input" value={form.region} onChange={(e) => set('region', e.target.value)}>
                  {REGIONS.map((r) => <option key={r}>{r}</option>)}
                </select>
              </Field>
              <Field label="City / town"><input className="input" value={form.city} onChange={(e) => set('city', e.target.value)} required /></Field>
            </div>
            <label className="flex items-start gap-2.5 rounded-xl border border-birhan-100 bg-birhan-50 p-3 text-sm text-birhan-800">
              <input type="checkbox" checked={assisted} onChange={(e) => setAssisted(e.target.checked)} className="mt-1 accent-birhan-800" />
              <span>This registration is being completed with the help of a business development officer or agent (assisted registration).</span>
            </label>
            <p className="text-xs leading-relaxed text-slate-500">
              By creating an account you consent to Birhan processing your business profile and monthly financial records for credit assessment and project monitoring (required core processing). Optional evidence — bank statements, mobile-money records, licences and tax documents — is never required to use Birhan. You decide in the Trust &amp; Privacy Center whether to share information with any financing institution. Birhan does not determine tax liability, does not file with tax authorities, and cannot promise that information is immune from lawful disclosure.
            </p>
            <button className="btn-gold w-full py-2.5" disabled={busy}>{busy ? 'Creating account…' : <>Create account <Icon name="arrow" /></>}</button>
            <p className="text-center text-sm text-slate-500">
              Already registered? <Link to="/login" className="link">Sign in</Link>
            </p>
          </form>
        </div>
      </div>
    </div>
  )
}
