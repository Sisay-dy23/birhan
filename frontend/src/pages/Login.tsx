import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Icon } from '../components/ui'
import { Logo } from '../components/Layout'

const demos = [
  ['SME owner', 'selam@birhan.et'],
  ['Credit officer', 'credit@birhan.et'],
  ['Monitoring officer', 'monitoring@birhan.et'],
  ['FI partner', 'fi@birhan.et'],
  ['Administrator', 'admin@birhan.et'],
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('selam@birhan.et')
  const [password, setPassword] = useState('Birhan@2026')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(email, password)
      navigate('/app/dashboard')
    } catch (err: any) {
      setError(err.message || 'Sign in failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-2">
      <aside className="relative hidden overflow-hidden bg-birhan-900 p-10 text-white lg:flex lg:flex-col">
        <div className="pointer-events-none absolute inset-0" aria-hidden="true">
          <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-gold-400/15 blur-3xl" />
          <div className="absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-teal-500/15 blur-3xl" />
        </div>
        <Link to="/" className="relative flex items-center gap-2.5 text-xl font-bold tracking-tight">
          <Logo /> Birhan <span className="text-sm font-medium text-birhan-200">ብርሃን</span>
        </Link>
        <div className="relative my-auto max-w-md">
          <p className="text-xs font-bold uppercase tracking-widest text-gold-300">Financing intelligence for Ethiopia’s SMEs</p>
          <h1 className="mt-3 text-3xl font-black leading-tight">Light on every business decision.</h1>
          <p className="mt-4 leading-relaxed text-birhan-100">
            Explainable credit assessment, financing access and continuous project monitoring in one platform for the
            Development Bank of Ethiopia and its partners.
          </p>
          <ul className="mt-8 space-y-3 text-sm text-birhan-100">
            {['Human-in-the-loop credit decisions', 'Evidence-based project monitoring and early warnings', 'Built for mobile, low-bandwidth and assisted use'].map((t) => (
              <li key={t} className="flex items-center gap-2"><Icon name="check" className="h-4 w-4 text-gold-400" />{t}</li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-birhan-300">Demonstration prototype · synthetic data only</p>
      </aside>

      <div className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <Link to="/" className="mb-6 flex items-center justify-center gap-2 text-xl font-bold text-birhan-900 lg:hidden">
            <Logo /> Birhan <span className="text-sm font-medium text-slate-400">ብርሃን</span>
          </Link>
          <form onSubmit={submit} className="card space-y-4">
            <div>
              <h1 className="text-2xl font-bold text-birhan-900">Welcome back</h1>
              <p className="mt-1 text-sm text-slate-500">Sign in to your Birhan account. Demo accounts use the password <code className="rounded bg-slate-100 px-1">Birhan@2026</code>.</p>
            </div>
            {error && <AlertBox>{error}</AlertBox>}
            <label className="block">
              <span className="label">Email</span>
              <input className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </label>
            <label className="block">
              <span className="label">Password</span>
              <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </label>
            <button className="btn-primary w-full" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
            <p className="text-center text-sm text-slate-500">
              New business? <Link to="/register" className="link">Register your business</Link>
            </p>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Demo accounts — tap to fill</p>
              <div className="grid gap-1.5">
                {demos.map(([label, mail]) => (
                  <button
                    type="button"
                    key={mail}
                    onClick={() => { setEmail(mail); setPassword('Birhan@2026') }}
                    className={`flex items-center justify-between rounded-lg border bg-white px-3 py-1.5 text-left text-sm transition hover:border-birhan-300 ${email === mail ? 'border-gold-400 ring-1 ring-gold-200' : 'border-slate-200'}`}
                  >
                    <span className="font-medium text-slate-700">{label}</span>
                    <span className="text-xs text-slate-500">{mail}</span>
                  </button>
                ))}
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
