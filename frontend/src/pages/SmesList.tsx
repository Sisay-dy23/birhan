import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { AlertBox, Badge, Card, Empty, Spinner } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtETB, riskColor, titleCase } from '../lib/format'

export default function SmesList() {
  const [smes, setSmes] = useState<any[] | null>(null)
  const [q, setQ] = useState('')
  const [sector, setSector] = useState('')
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  useEffect(() => { api('/smes').then(setSmes).catch((e) => setError(e.message)) }, [])
  const filtered = useMemo(() => (smes || []).filter((s) =>
    (!q || s.business_name.toLowerCase().includes(q.toLowerCase()) || s.city.toLowerCase().includes(q.toLowerCase())) &&
    (!sector || s.sector === sector) && (!status || s.verification_status === status)
  ), [smes, q, sector, status])

  if (error) return <AlertBox>{error}</AlertBox>
  if (!smes) return <Spinner />

  const sectors = Array.from(new Set(smes.map((s) => s.sector)))
  return (
    <div className="space-y-4">
      <PageHeader title="Businesses" subtitle={`${smes.length} registered business profiles (synthetic demo). Search, filter and open a profile to verify or assess.`} />
      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <input className="input" placeholder="Search name or city…" value={q} onChange={(e) => setQ(e.target.value)} />
          <select className="input" value={sector} onChange={(e) => setSector(e.target.value)}>
            <option value="">All sectors</option>
            {sectors.map((s) => <option key={s}>{s}</option>)}
          </select>
          <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All verification statuses</option>
            <option value="verified">Verified</option><option value="pending">Pending</option><option value="rejected">Rejected</option><option value="unverified">Unverified</option>
          </select>
        </div>
        {filtered.length ? (
          <div className="overflow-auto">
            <table className="w-full min-w-[760px] text-sm">
              <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Business</th><th className="pb-2">Sector / region</th><th className="pb-2">Verification</th><th className="pb-2 text-right">Credit score</th><th className="pb-2 text-right">Latest PD</th><th className="pb-2">Owner</th></tr></thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={s.id} className="border-t border-slate-100 hover:bg-slate-50">
                    <td className="py-2.5">
                      <Link to={`/app/smes/${s.id}`} className="font-semibold text-birhan-800 hover:underline">{s.business_name}</Link>
                      <p className="text-xs text-slate-500">{s.city} · {s.employees} employees{s.women_owned ? ' · women-owned' : ''}{s.youth_owned ? ' · youth-owned' : ''}</p>
                    </td>
                    <td className="py-2.5 text-slate-600">{s.sector}<p className="text-xs text-slate-400">{s.region}</p></td>
                    <td className="py-2.5"><Badge value={s.verification_status} /></td>
                    <td className="py-2.5 text-right">
                      {s.last_assessment ? <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${riskColor(s.last_assessment.risk_band)}`}>{s.last_assessment.credit_score} · {s.last_assessment.risk_band}</span> : <span className="text-slate-400">—</span>}
                    </td>
                    <td className="py-2.5 text-right">{s.last_assessment ? `${(s.last_assessment.pd_score * 100).toFixed(1)}%` : '—'}</td>
                    <td className="py-2.5 text-xs text-slate-500">{s.owner_name || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <Empty title="No businesses match your filters" />}
      </Card>
    </div>
  )
}
