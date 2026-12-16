import { Link } from 'react-router-dom'
import { Logo } from '../components/Layout'
import { Icon } from '../components/ui'

const pillars = [
  {
    icon: 'credit',
    tag: 'Challenge A',
    title: 'Smarter SME credit assessment',
    body: 'A transparent scorecard combines cash-flow trends, digital payment evidence and business profile signals. Every score comes with plain-language factors, affordability checks and a human decision — never an automatic black-box rejection.',
    points: ['Works with declared or verified monthly records', 'Explainable risk bands, DSCR and affordability checks', 'Human review, documented overrides and audit trail'],
  },
  {
    icon: 'projects',
    tag: 'Challenge B',
    title: 'Intelligent project monitoring',
    body: 'Borrowers submit milestone progress reports with receipts, photos and GPS-tagged evidence. Officers receive delay-risk indicators, expense anomaly flags and prioritised alerts with clear next steps.',
    points: ['Milestone, budget and disbursement tracking', 'Evidence hashing, duplicate detection and verification', 'Early-warning rules plus a delay-risk model'],
  },
  {
    icon: 'market',
    tag: 'Challenge C',
    title: 'Digital financing access',
    body: 'A mobile-friendly marketplace helps owners discover suitable funding, understand eligibility gaps before applying, submit applications and track every step — designed for low-bandwidth connections and assisted registration.',
    points: ['Transparent eligibility matching with reasons and gaps', 'Application timeline with information requests', 'Assisted registration and English/Amharic labels'],
  },
]

const lifecycle = ['Register', 'Verify', 'Assess', 'Match & apply', 'Approve', 'Monitor', 'Alert & intervene', 'Repay', 'Learn']

const roles = [
  { icon: 'business', title: 'For SMEs', body: 'Understand eligibility, prepare records, apply and submit project evidence from a phone.' },
  { icon: 'credit', title: 'For credit officers', body: 'Consistent, explainable assessments with affordability, data quality and human decision records.' },
  { icon: 'projects', title: 'For monitoring officers', body: 'Live project health, evidence verification and prioritised early warnings before problems grow.' },
  { icon: 'reports', title: 'For DBE & partners', body: 'Portfolio analytics, transparent reporting and an auditable trail across the whole lifecycle.' },
]

export default function Landing() {
  return (
    <div className="min-h-screen bg-white text-ink">
      <header className="sticky top-0 z-30 border-b border-birhan-100/70 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5 text-lg font-bold tracking-tight text-birhan-900">
            <Logo /> Birhan <span className="text-sm font-medium text-slate-400">ብርሃን</span>
          </Link>
          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 md:flex">
            <a href="#challenges" className="hover:text-birhan-900">What it solves</a>
            <a href="#lifecycle" className="hover:text-birhan-900">How it works</a>
            <a href="#trust" className="hover:text-birhan-900">Trust & data</a>
          </nav>
          <div className="flex items-center gap-2">
            <Link to="/login" className="btn-secondary">Sign in</Link>
            <Link to="/register" className="btn-gold">Get started</Link>
          </div>
        </div>
      </header>

      <section className="relative overflow-hidden bg-birhan-900 text-white">
        <div className="pointer-events-none absolute inset-0" aria-hidden="true">
          <div className="absolute -right-32 -top-32 h-[480px] w-[480px] rounded-full bg-gold-400/15 blur-3xl" />
          <div className="absolute -bottom-40 left-1/4 h-[420px] w-[420px] rounded-full bg-teal-500/15 blur-3xl" />
          <div className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-gold-400/50 to-transparent" />
        </div>
        <div className="relative mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-gold-400/30 bg-gold-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-gold-200">
            <span className="h-1.5 w-1.5 rounded-full bg-gold-400" /> DBE KAMA Cohort 1 · Competition prototype
          </p>
          <h1 className="max-w-3xl text-3xl font-black leading-tight tracking-tight sm:text-5xl">
            One financing intelligence platform for Ethiopia’s SMEs — <span className="text-gold-400">from first assessment to project handover.</span>
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-relaxed text-birhan-100 sm:text-lg">
            Birhan (ብርሃን, “light”) brings SME registration, explainable credit assessment, financing matching,
            application tracking and continuous project monitoring into a single system built for low-bandwidth,
            mobile-first use across Ethiopia.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/register" className="btn-gold px-5 py-2.5">Create a business profile <Icon name="arrow" /></Link>
            <Link to="/login" className="btn rounded-lg border border-white/25 px-5 py-2.5 text-white hover:bg-white/10">Explore a demo account</Link>
          </div>
          <div className="mt-12 grid max-w-3xl grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            {[
              ['3 challenges', 'One integrated lifecycle'],
              ['Explainable ML', 'Human-in-the-loop'],
              ['Mobile-first', 'Low-bandwidth design'],
              ['Audit trail', 'Role-based access'],
            ].map(([a, b]) => (
              <div key={a} className="rounded-xl border border-white/10 bg-white/5 p-3">
                <p className="font-bold text-white">{a}</p>
                <p className="text-birhan-200">{b}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="challenges" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="mb-10 max-w-3xl">
          <span className="text-xs font-bold uppercase tracking-widest text-teal-700">What Birhan solves</span>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-birhan-900 sm:text-3xl">The problem is not only missing collateral</h2>
          <p className="mt-3 leading-relaxed text-slate-600">
            Many Ethiopian SMEs have thin formal records, incomplete credit histories and limited collateral. Lenders therefore
            spend weeks on documentation, while approved projects are monitored through slow, paper-based reporting. Birhan
            turns the same business evidence into two connected capabilities: a faster, fairer appraisal and continuous project
            accountability after disbursement.
          </p>
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {pillars.map((p) => (
            <div key={p.title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-birhan-50 text-birhan-800">
                <Icon name={p.icon} className="h-5 w-5" />
              </span>
              <span className="mt-4 block text-xs font-bold uppercase tracking-widest text-teal-700">{p.tag}</span>
              <h3 className="mt-1 text-lg font-bold text-birhan-900">{p.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{p.body}</p>
              <ul className="mt-4 space-y-2 text-sm text-slate-700">
                {p.points.map((pt) => (
                  <li key={pt} className="flex gap-2"><Icon name="check" className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" />{pt}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      <section id="lifecycle" className="border-y border-slate-200 bg-canvas">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <span className="text-xs font-bold uppercase tracking-widest text-teal-700">Connected lifecycle</span>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-birhan-900 sm:text-3xl">How the platform works end to end</h2>
          <div className="mt-6 flex flex-wrap items-center gap-2 text-sm font-medium">
            {lifecycle.map((step, i) => (
              <span key={step} className="flex items-center gap-2">
                <span className="flex items-center gap-1.5 rounded-full border border-birhan-200 bg-white px-3 py-1.5 text-birhan-800 shadow-sm">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-birhan-800 text-[11px] font-bold text-gold-400">{i + 1}</span>
                  {step}
                </span>
                {i < lifecycle.length - 1 && <span className="text-slate-400">→</span>}
              </span>
            ))}
          </div>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {roles.map((r) => (
              <div key={r.title} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-gold-100 text-gold-700">
                  <Icon name={r.icon} className="h-4.5 w-4.5" />
                </span>
                <h3 className="mt-3 font-semibold text-birhan-900">{r.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600">{r.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="trust" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-700"><Icon name="lock" className="h-5 w-5" /></span>
            <h3 className="mt-3 font-bold text-birhan-900">Built for trust</h3>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">Role-based access, rate-limited sign-in, explicit data-processing consent, audit logs for sensitive actions and access-controlled evidence files.</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-birhan-50 text-birhan-800"><Icon name="spark" className="h-5 w-5" /></span>
            <h3 className="mt-3 font-bold text-birhan-900">Fair and explainable</h3>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">Every assessment lists contributing factors and data-quality flags. Gender, age and region are excluded from scoring features and used only for fairness auditing.</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gold-100 text-gold-700"><Icon name="globe" className="h-5 w-5" /></span>
            <h3 className="mt-3 font-bold text-birhan-900">Made for Ethiopian realities</h3>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">Works for formal, semi-formal and informal businesses, supports English and Amharic navigation, assisted registration and low-bandwidth mobile use.</p>
          </div>
        </div>

        <div className="mt-8 flex items-start gap-3 rounded-2xl border border-gold-200 bg-gold-50 p-6 text-sm text-gold-900">
          <Icon name="info" className="mt-0.5 h-5 w-5 shrink-0 text-gold-700" />
          <div>
            <h2 className="text-base font-bold text-birhan-900">Honest data notice</h2>
            <p className="mt-1 leading-relaxed">
              This prototype runs on a clearly labelled <strong>synthetic dataset</strong> and synthetic ML training data. Model
              metrics shown inside the app describe performance on synthetic data only and do not establish real-world accuracy.
              No real borrower data, no fabricated statistic and no live bank, Fayda or payment integration is claimed. External
              integration adapters are simulated and clearly marked. Production deployment requires lawful data-sharing agreements,
              validation on real portfolios and human oversight.
            </p>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white py-8 text-center text-sm text-slate-500">
        <div className="mx-auto flex max-w-6xl flex-col items-center gap-2 px-4">
          <span className="flex items-center gap-2 font-semibold text-birhan-900"><Logo size="sm" /> Birhan · ብርሃን</span>
          <p>DBE KAMA Cohort 1 prototype · Built with React, FastAPI, PostgreSQL/SQLite and scikit-learn</p>
        </div>
      </footer>
    </div>
  )
}
