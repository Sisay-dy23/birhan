import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, DemoBanner, Empty, ProgressBar, Spinner, Stat } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDate, fmtETB, fmtNum, fmtPct, riskColor, titleCase } from '../lib/format'

const RISK_COLORS: Record<string, string> = { A: '#2A9D8F', B: '#5BAE7E', C: '#E8B84A', D: '#D98A3D', E: '#C2413B' }

export default function Dashboard() {
  const { user } = useAuth()
  const [data, setData] = useState<any>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/dashboard').then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <AlertBox>{error}</AlertBox>
  if (!data) return <Spinner />
  return user?.role === 'sme' ? <SmeDashboard data={data} /> : <StaffDashboard data={data} />
}

function SmeDashboard({ data }: { data: any }) {
  const k = data.kpis
  const c = data.charts
  return (
    <div className="space-y-5">
      <PageHeader title={`Welcome, ${k.business_name || 'business owner'}`} subtitle={k.sme_id ? 'Your financing readiness, applications and monitored projects at a glance.' : 'Complete your business profile to unlock assessments and applications.'} />
      <DemoBanner />
      {!k.sme_id && (
        <Card><Empty title="No business profile yet" hint="Go to My business to create your profile." /><Link to="/app/profile" className="btn-primary mt-4">Complete profile</Link></Card>
      )}
      {k.sme_id && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat icon="credit" label="Credit score" value={k.credit_score ?? '—'} hint={k.credit_score ? `Risk band ${k.risk_band} · ${k.risk_label} · ${titleCase(k.recommendation)}` : 'Run an assessment'} />
            <Stat icon="check" label="Verification" value={titleCase(k.verification_status)} tone={k.verification_status === 'verified' ? 'good' : 'warn'} hint={`${k.months_of_financials} months of financial records`} />
            <Stat icon="apps" label="Open applications" value={k.open_applications} hint={`${k.approved_applications} approved`} />
            <Stat icon="projects" label="Active projects" value={k.active_projects} hint={`${k.open_alerts} open alert(s)`} tone={k.open_alerts ? 'warn' : 'default'} />
            <Stat label="Avg monthly revenue" value={fmtETB(k.avg_monthly_revenue, true)} hint="Most recent ≤12 months" />
            <Stat label="Liquidity buffer" value={`${k.liquidity_buffer_months} months`} hint="Cash / average monthly operating expenses" />
            <Stat icon="alerts" label="Outstanding repayments" value={fmtETB(k.outstanding_repayments, true)} hint={k.next_repayment ? `Next: ${fmtDate(k.next_repayment.due_date)} · ${fmtETB(k.next_repayment.amount_due, true)}` : 'Nothing scheduled'} tone={k.next_repayment?.status === 'late' || k.next_repayment?.status === 'missed' ? 'bad' : 'default'} />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Monthly cash flow" subtitle="Revenue vs operating expenses (ETB), from submitted records">
              {c.cashflow?.length ? (
                <ResponsiveContainer width="100%" height={260}>
                  <AreaChart data={c.cashflow}>
                    <defs>
                      <linearGradient id="rev" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#2A9D8F" stopOpacity={0.32} /><stop offset="100%" stopColor="#2A9D8F" stopOpacity={0} /></linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                    <Tooltip formatter={(v: any) => fmtETB(Number(v))} />
                    <Area type="monotone" dataKey="revenue" stroke="#227E73" fill="url(#rev)" name="Revenue" />
                    <Area type="monotone" dataKey="expenses" stroke="#E8B84A" fill="#E8B84A" fillOpacity={0.1} name="Operating expenses" />
                  </AreaChart>
                </ResponsiveContainer>
              ) : <Empty title="No financial records yet" />}
            </Card>
            <Card title="Projects: actual vs expected progress" subtitle="Planned time-elapsed comparison">
              {c.project_progress?.length ? (
                <div className="space-y-3">
                  {c.project_progress.map((p: any) => (
                    <div key={p.id}>
                      <div className="mb-1 flex items-center justify-between gap-2 text-sm">
                        <Link to={`/app/projects/${p.id}`} className="truncate font-medium text-birhan-800 hover:underline">{p.title}</Link>
                        <Badge value={p.risk_level}>{titleCase(p.risk_level)} risk</Badge>
                      </div>
                      <ProgressBar value={p.actual} tone={p.actual + 10 < p.expected ? 'bg-rose-500' : 'bg-birhan-600'} />
                      <p className="mt-1 text-xs text-slate-500">Actual {p.actual}% · Expected {p.expected}% · Delay risk {p.delay_risk}%</p>
                    </div>
                  ))}
                </div>
              ) : <Empty title="No projects under monitoring" />}
            </Card>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Recent alerts" actions={<Link to="/app/alerts" className="text-sm font-semibold text-birhan-700">View all</Link>}>
              {data.recent_alerts?.length ? (
                <ul className="space-y-2">
                  {data.recent_alerts.map((a: any) => (
                    <li key={a.id} className="rounded-lg border border-slate-200 p-3">
                      <div className="flex items-center justify-between gap-2"><span className="text-sm font-semibold text-slate-800">{a.title}</span><Badge value={a.severity} /></div>
                      <p className="mt-1 text-xs text-slate-500">{a.message}</p>
                    </li>
                  ))}
                </ul>
              ) : <Empty title="No alerts" />}
            </Card>
            <Card title="Repayment schedule" subtitle="Next scheduled instalments">
              {c.repayment_schedule?.length ? (
                <div className="max-h-64 overflow-auto">
                  <table className="w-full text-sm">
                    <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Due</th><th className="pb-2">Project</th><th className="pb-2 text-right">Amount</th><th className="pb-2 text-right">Status</th></tr></thead>
                    <tbody>
                      {c.repayment_schedule.filter((r: any) => r.status !== 'paid').slice(0, 8).map((r: any, i: number) => (
                        <tr key={i} className="border-t border-slate-100">
                          <td className="py-2">{fmtDate(r.due_date)}</td>
                          <td className="max-w-[140px] truncate py-2 text-slate-600">{r.project}</td>
                          <td className="py-2 text-right">{fmtETB(r.amount_due, true)}</td>
                          <td className="py-2 text-right"><Badge value={r.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <Empty title="No repayments scheduled" />}
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

function StaffDashboard({ data }: { data: any }) {
  const k = data.kpis
  const c = data.charts
  const bands = Object.entries(c.credit_bands || {}).map(([band, count]) => ({ band, count }))
  return (
    <div className="space-y-5">
      <PageHeader title="Institution dashboard" subtitle={`Signed in as ${data.role.replace(/_/g, ' ')} · portfolio overview across the financing lifecycle.`} />
      <DemoBanner />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat icon="business" label="Businesses registered" value={fmtNum(k.total_smes)} hint={`${k.verified_smes} verified · ${k.pending_verifications} pending`} />
        <Stat icon="credit" label="Credit assessed" value={fmtNum(k.assessed_smes)} hint={k.avg_model_pd !== null ? `Average model PD ${k.avg_model_pd}%` : undefined} />
        <Stat icon="apps" label="Open applications" value={fmtNum(k.applications_open)} hint={`${k.approvals} approved · ${k.declines} declined · approval rate ${k.approval_rate}%`} />
        <Stat icon="check" label="Approved value" value={fmtETB(k.approved_value, true)} hint={`Median decision ${k.median_decision_days ?? '—'} day(s)`} tone="good" />
        <Stat icon="projects" label="Active projects" value={fmtNum(k.projects_active)} hint={`Portfolio ${fmtETB(k.portfolio_approved_value, true)} · disbursed ${fmtETB(k.portfolio_disbursed, true)}`} />
        <Stat icon="warn" label="High-risk projects" value={fmtNum(k.projects_high_risk)} hint={`${k.projects_at_risk} at risk`} tone={k.projects_high_risk ? 'bad' : 'good'} />
        <Stat icon="alerts" label="Open alerts" value={fmtNum(k.open_alerts)} hint={`${k.high_severity_alerts} high/critical`} tone={k.open_alerts ? 'warn' : 'good'} />
        <Stat icon="reports" label="Overdue repayments" value={fmtNum(k.overdue_repayments)} hint={`Outstanding ${fmtETB(k.outstanding_repayments, true)}`} tone={k.overdue_repayments ? 'bad' : 'good'} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Applications by month" subtitle="Submitted vs approved (last 6 months)">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={c.monthly_applications}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="submitted" fill="#BCCCDC" name="Submitted" radius={[4, 4, 0, 0]} />
              <Bar dataKey="approved" fill="#102A43" name="Approved" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Credit risk bands" subtitle="Latest assessment per business">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={bands}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="band" tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="count" name="Businesses" radius={[4, 4, 0, 0]}>
                {bands.map((b: any) => <Cell key={b.band} fill={RISK_COLORS[b.band] || '#94a3b8'} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Project risk" subtitle="Active and planned projects">
          <div className="space-y-3">
            {Object.entries(c.projects_by_risk || {}).map(([level, count]: any) => {
              const total = Object.values(c.projects_by_risk || {}).reduce((a: number, b: any) => a + b, 0) as number
              return (
                <div key={level}>
                  <div className="mb-1 flex justify-between text-sm"><span className="font-medium text-slate-700">{level}</span><span>{count}</span></div>
                  <ProgressBar value={total ? (count / total) * 100 : 0} tone={level === 'High' ? 'bg-rose-500' : level === 'Medium' ? 'bg-amber-500' : 'bg-emerald-500'} />
                </div>
              )
            })}
            <div className="mt-4 border-t border-slate-100 pt-3 text-sm text-slate-600">
              <p className="font-semibold text-slate-800">Alert types (open)</p>
              {(c.alert_types || []).length ? c.alert_types.map((a: any) => <p key={a.name} className="mt-1 flex justify-between"><span className="capitalize">{a.name}</span><span>{a.count}</span></p>) : <p className="text-slate-400">None</p>}
            </div>
          </div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Financing funnel" subtitle="Registered → monitored, synthetic demo cohort">
          <div className="space-y-3">
            {(c.funnel || []).map((f: any, i: number) => {
              const max = c.funnel[0]?.count || 1
              return (
                <div key={f.stage}>
                  <div className="mb-1 flex justify-between text-sm"><span className="text-slate-700">{f.stage}</span><span className="font-semibold">{f.count}</span></div>
                  <ProgressBar value={(f.count / max) * 100} tone={['bg-birhan-700', 'bg-birhan-600', 'bg-birhan-500', 'bg-birhan-400', 'bg-birhan-300', 'bg-birhan-200'][i] || 'bg-birhan-500'} />
                </div>
              )
            })}
          </div>
        </Card>
        <Card title="Regional reach" subtitle="Registered businesses by region">
          <ResponsiveContainer width="100%" height={230}>
            <BarChart data={c.regions} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 10 }} />
              <Tooltip />
              <Bar dataKey="smes" fill="#102A43" name="Businesses" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Recent open alerts" actions={<Link to="/app/alerts" className="text-sm font-semibold text-birhan-700">View all</Link>}>
          {data.recent_alerts?.length ? (
            <ul className="space-y-2">
              {data.recent_alerts.map((a: any) => (
                <li key={a.id} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center justify-between gap-2"><span className="text-sm font-semibold text-slate-800">{a.title}</span><Badge value={a.severity} /></div>
                  <p className="mt-1 text-xs text-slate-500">{a.message}</p>
                </li>
              ))}
            </ul>
          ) : <Empty title="No open alerts" />}
        </Card>
        <Card title="Sector breakdown" subtitle="Businesses, applications and approved value">
          <div className="overflow-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs uppercase text-slate-500"><th className="pb-2">Sector</th><th className="pb-2 text-right">SMEs</th><th className="pb-2 text-right">Apps</th><th className="pb-2 text-right">Approved</th><th className="pb-2 text-right">Avg score</th></tr></thead>
              <tbody>
                {(c.sectors || []).map((s: any) => (
                  <tr key={s.name} className="border-t border-slate-100">
                    <td className="py-2 pr-2 text-slate-700">{s.name}</td>
                    <td className="py-2 text-right">{s.smes}</td>
                    <td className="py-2 text-right">{s.applications}</td>
                    <td className="py-2 text-right">{fmtETB(s.approved_value, true)}</td>
                    <td className="py-2 text-right">{s.avg_score ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  )
}
