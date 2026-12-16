import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { AlertBox, Badge, Card, Empty, ProgressBar, Spinner } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDate, fmtETB, titleCase } from '../lib/format'

export default function Projects() {
  const [projects, setProjects] = useState<any[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api('/projects').then(setProjects).catch((e) => setError(e.message)) }, [])
  if (error) return <AlertBox>{error}</AlertBox>
  if (!projects) return <Spinner />

  return (
    <div className="space-y-4">
      <PageHeader title="Projects under monitoring" subtitle="Track milestone progress, expenditure, evidence and early-warning risk for every financed project." />
      {!projects.length ? <Card><Empty title="No projects yet" hint="Approved applications can be converted into projects by credit or monitoring officers." /></Card> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => (
            <Link to={`/app/projects/${p.id}`} key={p.id} className="card transition hover:border-birhan-300 hover:shadow-md">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-bold text-slate-900">{p.title}</h3>
                  <p className="text-xs text-slate-500">{p.sme_name} · {p.region}</p>
                </div>
                <Badge value={p.status} />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-600">
                <span><span className="block text-slate-400">Approved budget</span><strong>{fmtETB(p.approved_budget, true)}</strong></span>
                <span><span className="block text-slate-400">Disbursed</span><strong>{fmtETB(p.disbursed_amount, true)}</strong></span>
                <span><span className="block text-slate-400">Period</span><strong>{fmtDate(p.start_date)} → {fmtDate(p.end_date)}</strong></span>
                <span><span className="block text-slate-400">Delay risk</span><strong>{(p.delay_risk * 100).toFixed(0)}%</strong></span>
              </div>
              <div className="mt-3">
                <div className="mb-1 flex justify-between text-xs text-slate-500"><span>Risk level</span><span className="font-semibold">{titleCase(p.risk_level)}</span></div>
                <ProgressBar value={p.delay_risk * 100} tone={p.risk_level === 'high' ? 'bg-rose-500' : p.risk_level === 'medium' ? 'bg-amber-500' : 'bg-emerald-500'} />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
