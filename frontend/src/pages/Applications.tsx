import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { AlertBox, Badge, Card, Empty, Field, Spinner } from '../components/ui'
import { PageHeader } from '../components/Layout'
import { fmtDate, fmtDateTime, fmtETB, statusColor, titleCase } from '../lib/format'

const STATUSES = ['all', 'submitted', 'under_review', 'info_requested', 'approved', 'declined', 'withdrawn']

export default function Applications() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const isSme = user?.role === 'sme'
  const canDecide = ['admin', 'credit_officer', 'fi_partner'].includes(user?.role || '')
  const canCreateProject = ['admin', 'credit_officer', 'monitoring_officer'].includes(user?.role || '')
  const [apps, setApps] = useState<any[] | null>(null)
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState<any>(null)
  const [error, setError] = useState(''); const [msg, setMsg] = useState('')
  const [decision, setDecision] = useState({ decision: 'under_review', note: '' })
  const [proj, setProj] = useState({ title: '', budget: '', start_date: new Date().toISOString().slice(0, 10), end_date: new Date(Date.now() + 180 * 86400000).toISOString().slice(0, 10) })
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try { const list = await api<any[]>('/applications'); setApps(list); if (selected) setSelected(list.find((a) => a.id === selected.id) || null) } catch (e: any) { setError(e.message) }
  }
  useEffect(() => { load() }, [])

  const open = async (id: number) => {
    try { const a = await api(`/applications/${id}`); setSelected(a); setDecision({ decision: a.status === 'submitted' ? 'under_review' : 'approved', note: '' }) } catch (e: any) { setError(e.message) }
  }

  const act = async (fn: () => Promise<any>, success: string) => {
    setBusy(true); setError(''); setMsg('')
    try { await fn(); setMsg(success); await load(); if (selected) { const a = await api(`/applications/${selected.id}`); setSelected(a) } }
    catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  const submitDecision = (e: FormEvent) => {
    e.preventDefault(); if (!selected) return
    act(() => api(`/applications/${selected.id}/decision`, { method: 'POST', body: JSON.stringify(decision) }), `Application ${selected.ref} moved to ${titleCase(decision.decision)}.`)
  }

  const createProject = (e: FormEvent) => {
    e.preventDefault(); if (!selected) return
    const budget = Number(proj.budget || selected.amount_requested)
    act(async () => {
      const p = await api('/projects', { method: 'POST', body: JSON.stringify({
        sme_id: selected.sme_id, application_id: selected.id, title: proj.title, description: `Project financed under ${selected.opportunity_title}.`,
        approved_budget: budget, start_date: proj.start_date, end_date: proj.end_date,
        milestones: [{ title: 'Implementation & handover', description: 'Main project milestone', planned_start: proj.start_date, planned_end: proj.end_date, planned_budget: budget }],
      }) })
      navigate(`/app/projects/${p.id}`)
    }, 'Project created and repayment schedule generated.')
  }

  if (!apps) return <Spinner />
  const filtered = filter === 'all' ? apps : apps.filter((a) => a.status === filter)

  return (
    <div className="space-y-4">
      <PageHeader title={isSme ? 'My applications' : 'Applications'} subtitle={isSme ? 'Track every application and respond to information requests.' : 'Review, request information, decide and convert approved applications into monitored projects.'} />
      {error && <AlertBox>{error}</AlertBox>}
      {msg && <AlertBox kind="success">{msg}</AlertBox>}
      {isSme && <div className="flex flex-wrap gap-2">{STATUSES.map((s) => <button key={s} onClick={() => setFilter(s)} className={`rounded-full border px-3 py-1 text-xs font-semibold ${filter === s ? 'border-birhan-600 bg-birhan-50 text-birhan-800' : 'border-slate-200 bg-white text-slate-600'}`}>{s === 'all' ? 'All' : titleCase(s)}</button>)}</div>}
      {!isSme && <div className="flex flex-wrap gap-2">{STATUSES.map((s) => <button key={s} onClick={() => setFilter(s)} className={`rounded-full border px-3 py-1 text-xs font-semibold ${filter === s ? 'border-birhan-600 bg-birhan-50 text-birhan-800' : 'border-slate-200 bg-white text-slate-600'}`}>{s === 'all' ? 'All' : titleCase(s)} <span className="opacity-60">({s === 'all' ? apps.length : apps.filter((a) => a.status === s).length})</span></button>)}</div>}

      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          {filtered.length ? (
            <ul className="max-h-[600px] space-y-2 overflow-auto">
              {filtered.map((a) => (
                <li key={a.id}>
                  <button onClick={() => open(a.id)} className={`w-full rounded-xl border p-3 text-left transition ${selected?.id === a.id ? 'border-birhan-500 bg-birhan-50' : 'border-slate-200 hover:bg-slate-50'}`}>
                    <div className="flex items-center justify-between gap-2"><span className="text-sm font-bold text-slate-800">{a.ref}</span><Badge value={a.status} /></div>
                    <p className="mt-1 text-sm text-slate-700">{a.sme_name}</p>
                    <p className="text-xs text-slate-500">{a.opportunity_title}</p>
                    <p className="mt-1 text-xs text-slate-500">{fmtETB(a.amount_requested, true)} · {a.tenor_months} months · {fmtDate(a.submitted_at)}</p>
                    {a.assessment_summary && <p className="mt-1 text-xs font-medium text-birhan-700">Score {a.assessment_summary.credit_score} · Band {a.assessment_summary.risk_band} · {titleCase(a.assessment_summary.review_decision || a.assessment_summary.recommendation)}</p>}
                  </button>
                </li>
              ))}
            </ul>
          ) : <Empty title="No applications" hint={isSme ? 'Apply from the financing marketplace.' : 'No applications in this status.'} />}
        </Card>

        <div className="space-y-5 lg:col-span-3">
          {!selected ? <Card><Empty title="Select an application" hint="Timeline, assessment summary and actions appear here." /></Card> : (
            <>
              <Card title={`${selected.ref} · ${selected.sme_name}`} subtitle={`${selected.opportunity_title} · ${selected.opportunity_provider}`} actions={<Badge value={selected.status} />}>
                <div className="grid gap-2 text-sm sm:grid-cols-3">
                  <p><span className="text-slate-500">Amount:</span> <strong>{fmtETB(selected.amount_requested)}</strong></p>
                  <p><span className="text-slate-500">Tenor:</span> <strong>{selected.tenor_months} months</strong></p>
                  <p><span className="text-slate-500">Match score:</span> <strong>{selected.match_score ?? '—'}%</strong></p>
                </div>
                <p className="mt-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-700"><span className="font-semibold">Purpose:</span> {selected.purpose}</p>
                {selected.decision_note && <p className="mt-2 text-sm text-slate-600"><span className="font-semibold">Decision note:</span> {selected.decision_note}</p>}
                {selected.assessment_summary && (
                  <div className="mt-3 rounded-lg border border-slate-200 p-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">Linked credit assessment</span>
                      <Link to={`/app/credit/${selected.assessment_summary.id}`} className="text-sm font-semibold text-birhan-700 hover:underline">Open full explanation →</Link>
                    </div>
                    <p className="mt-1 text-slate-600">Score {selected.assessment_summary.credit_score} · PD {(selected.assessment_summary.pd_score * 100).toFixed(1)}% · Band {selected.assessment_summary.risk_band} ({selected.assessment_summary.risk_label}) · Recommendation: {titleCase(selected.assessment_summary.recommendation)}</p>
                  </div>
                )}
                <div className="mt-4">
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Timeline</p>
                  <ol className="space-y-2">
                    {selected.events?.map((ev: any) => (
                      <li key={ev.id} className="flex gap-3 text-sm">
                        <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${statusColor(ev.to_status).split(' ')[0].replace('bg-', 'bg-')}`} />
                        <div><p className="font-medium text-slate-800">{titleCase(ev.to_status)} {ev.actor_name ? <span className="font-normal text-slate-500">by {ev.actor_name}</span> : null}</p><p className="text-xs text-slate-500">{fmtDateTime(ev.created_at)}{ev.note ? ` · ${ev.note}` : ''}</p></div>
                      </li>
                    ))}
                  </ol>
                </div>
                {isSme && ['submitted', 'under_review', 'info_requested'].includes(selected.status) && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {selected.status === 'info_requested' && <button className="btn-primary" disabled={busy} onClick={() => act(() => api(`/applications/${selected.id}/resubmit`, { method: 'POST' }), 'Marked as resubmitted with additional information.')}>Resubmit with information</button>}
                    <button className="btn-secondary" disabled={busy} onClick={() => act(() => api(`/applications/${selected.id}/withdraw`, { method: 'POST' }), 'Application withdrawn.')}>Withdraw</button>
                  </div>
                )}
              </Card>

              {!isSme && canDecide && ['submitted', 'under_review', 'info_requested'].includes(selected.status) && (
                <Card title="Decision">
                  <form onSubmit={submitDecision} className="space-y-3">
                    <Field label="Action">
                      <select className="input" value={decision.decision} onChange={(e) => setDecision({ ...decision, decision: e.target.value })}>
                        {selected.status === 'submitted' && <option value="under_review">Start review</option>}
                        <option value="info_requested">Request more information</option>
                        <option value="approved">Approve</option>
                        <option value="declined">Decline</option>
                      </select>
                    </Field>
                    <Field label="Note" hint="Required for information requests and declines.">
                      <textarea className="input" rows={3} value={decision.note} onChange={(e) => setDecision({ ...decision, note: e.target.value })} required minLength={3} />
                    </Field>
                    <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Submit decision'}</button>
                  </form>
                </Card>
              )}

              {!isSme && canCreateProject && selected.status === 'approved' && (
                <Card title="Convert to monitored project" subtitle="Creates a project, milestones and a repayment schedule. At least one milestone is required.">
                  <form onSubmit={createProject} className="space-y-3">
                    <Field label="Project title"><input className="input" value={proj.title} onChange={(e) => setProj({ ...proj, title: e.target.value })} required placeholder="e.g. Roasting line expansion" /></Field>
                    <div className="grid gap-3 sm:grid-cols-3">
                      <Field label="Approved budget (ETB)"><input className="input" type="number" min={1} value={proj.budget} onChange={(e) => setProj({ ...proj, budget: e.target.value })} placeholder={String(selected.amount_requested)} required /></Field>
                      <Field label="Start date"><input className="input" type="date" value={proj.start_date} onChange={(e) => setProj({ ...proj, start_date: e.target.value })} required /></Field>
                      <Field label="End date"><input className="input" type="date" value={proj.end_date} onChange={(e) => setProj({ ...proj, end_date: e.target.value })} required /></Field>
                    </div>
                    <button className="btn-primary" disabled={busy}>Create project</button>
                  </form>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
